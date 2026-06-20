"""
Finn — conversational HR/L&D agent with intent routing and tool execution.
"""

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.agent_capabilities import finn_system_prompt
from shared.agent_identity import get_greeting
from shared.kb_rag import retrieve_context
from shared.llm_utils import generate_json, generate_text
from shared.session_store import (
    append_message,
    create_session,
    get_history,
    get_kb_context,
    get_session,
)

from hr_agent.document_checker import check_document_gaps
from hr_agent.rag_answer import answer_hr_question
from hr_agent.template_generator import generate_hr_template
from hr_agent.onboarding_pack import build_onboarding_pack
from hr_agent.policy_assistant import draft_or_redline_policy, rewrite_smart_goals
from hr_agent.ld_assistant import generate_ld_outline
from hr_agent.employee_relations import generate_er_guidance
from hr_agent.change_management import generate_change_plan
from hr_agent.compliance_advisor import compliance_check
from hr_agent.privacy_policy_agent import generate_privacy_policy, privacy_impact_assessment
from hr_agent.culture_initiatives import generate_culture_initiative, generate_evp_aligned_communication
from hr_agent.performance_manager import generate_okrs, generate_review_structure, generate_development_plan
from recruitement_agent.task_triage import triage_tasks


ROUTER_PROMPT = """
Analyze the user message for Finn (HR/L&D). Return ONLY valid JSON:

{
  "intent": "<one of: chat, hr_answer, document_check, hr_template, onboarding_pack, policy_redline, smart_goals, okrs, review_structure, development_plan, ld_outline, employee_relations, change_management, compliance_check, privacy_policy, privacy_impact_assessment, culture_initiative, evp_communication, task_triage>",
  "params": { },
  "needs_clarification": false,
  "clarification_question": ""
}

Extract params when obvious. Use "chat" for greetings and general HR advice.
For hr_template set confirmed=true only if user explicitly agreed to generate.
- okrs: objectives/goals, role_level, review_period
- review_structure: role, review_type (performance_review|check_in|360), period
- development_plan: role, current_skills, career_goals, timeframe
"""


def _router(message: str, history: List[Dict], kb_snippet: str) -> Dict[str, Any]:
    hist = json.dumps(history[-8:], indent=2)
    prompt = f"""{ROUTER_PROMPT}

KB snippet:
{kb_snippet[:4000] if kb_snippet else "(none)"}

Conversation:
{hist}

Latest user message:
{message}
"""
    try:
        return generate_json(prompt, system=finn_system_prompt())
    except Exception:
        return {"intent": "chat", "params": {}}


def _execute_tool(intent: str, params: Dict[str, Any], kb_context: str, file_inventory: List) -> Dict[str, Any]:
    params = params or {}
    kb = kb_context or params.get("kb_context", "")

    if intent == "hr_answer":
        return answer_hr_question(
            params.get("query", params.get("question", "")),
            kb_context=kb,
            jurisdiction=params.get("jurisdiction", "AU"),
        )

    if intent == "document_check":
        inv = params.get("file_inventory") or file_inventory
        return check_document_gaps(inv, jurisdiction=params.get("jurisdiction", "AU"))

    if intent == "hr_template":
        return generate_hr_template(
            params.get("category", "leave_policy"),
            jurisdiction=params.get("jurisdiction", "AU"),
            org_size=params.get("org_size", "SME"),
            confirmed=params.get("confirmed", False),
            extra_requirements=params.get("extra_requirements", ""),
        )

    if intent == "onboarding_pack":
        return build_onboarding_pack(
            params.get("role", ""),
            params.get("start_date", ""),
            manager=params.get("manager", ""),
            location=params.get("location", ""),
            equipment_needs=params.get("equipment_needs", ""),
            kb_context=kb,
        )

    if intent == "policy_redline":
        return draft_or_redline_policy(
            params.get("existing_policy", ""),
            params.get("desired_changes", ""),
            jurisdiction=params.get("jurisdiction", "AU"),
            confirmed=params.get("confirmed", True),
        )

    if intent == "smart_goals":
        return rewrite_smart_goals(
            params.get("goals", ""),
            role_level=params.get("role_level", "individual contributor"),
            review_period=params.get("review_period", "annual"),
        )

    if intent == "ld_outline":
        return generate_ld_outline(
            params.get("audience", ""),
            params.get("objectives", ""),
            time_budget=params.get("time_budget", "90 minutes"),
            kb_context=kb,
        )

    if intent == "employee_relations":
        return generate_er_guidance(
            params.get("situation", ""),
            kb_context=kb,
        )

    if intent == "change_management":
        return generate_change_plan(
            params.get("change_description", ""),
            kb_context=kb,
        )

    if intent == "compliance_check":
        return compliance_check(
            params.get("topic", ""),
            jurisdiction=params.get("jurisdiction", "AU"),
            kb_context=kb,
        )

    if intent == "privacy_policy":
        return generate_privacy_policy(
            params.get("topic", ""),
            jurisdiction=params.get("jurisdiction", "AU"),
            org_size=params.get("org_size", "SME"),
            existing_policy=params.get("existing_policy", ""),
            kb_context=kb,
        )

    if intent == "privacy_impact_assessment":
        return privacy_impact_assessment(
            params.get("processing_activity", ""),
            jurisdiction=params.get("jurisdiction", "AU"),
            kb_context=kb,
        )

    if intent == "culture_initiative":
        return generate_culture_initiative(
            params.get("initiative_type", "engagement"),
            company_values=params.get("company_values", ""),
            evp=params.get("evp", ""),
            objectives=params.get("objectives", ""),
            kb_context=kb,
        )

    if intent == "evp_communication":
        return generate_evp_aligned_communication(
            params.get("topic", ""),
            audience=params.get("audience", "all staff"),
            tone=params.get("tone", "professional"),
            kb_context=kb,
        )

    if intent == "okrs":
        return generate_okrs(
            params.get("objectives", params.get("goals", "")),
            role_level=params.get("role_level", "individual contributor"),
            review_period=params.get("review_period", "quarter"),
            kb_context=kb,
        )

    if intent == "review_structure":
        return generate_review_structure(
            params.get("role", ""),
            review_type=params.get("review_type", "performance_review"),
            period=params.get("period", "annual"),
            kb_context=kb,
        )

    if intent == "development_plan":
        return generate_development_plan(
            params.get("role", ""),
            current_skills=params.get("current_skills", ""),
            career_goals=params.get("career_goals", ""),
            timeframe=params.get("timeframe", "6 months"),
            kb_context=kb,
        )

    if intent == "task_triage":
        return triage_tasks(params.get("open_items", []), agent="finn", context=params.get("context", ""))

    return None


def _conversational_reply(message: str, history: List[Dict], kb_context: str, tool_result: Optional[Dict] = None) -> str:
    tool_block = ""
    if tool_result:
        tool_block = f"\n\nTool output:\n{json.dumps(tool_result, indent=2)[:12000]}"

    hist = "\n".join(f"{m['role']}: {m['content'][:500]}" for m in history[-10:])
    prompt = f"""
Conversation:
{hist}

User: {message}
{tool_block}

Reply as Finn. Be supportive and clear. Cite policies when tool output includes citations.
Mark drafts as requiring HR/Legal review. Not legal advice.
"""
    return generate_text(prompt, system=finn_system_prompt())


async def handle_finn_message(
    message: str,
    *,
    session_id: Optional[str] = None,
    kb_context: str = "",
    user_id: Optional[str] = None,
    jurisdiction: str = "AU",
) -> Dict[str, Any]:
    if not session_id:
        session_id = create_session("finn", user_id)
        greeting = get_greeting("finn")
        append_message(session_id, "assistant", greeting["greeting"])

    session = get_session(session_id)
    if not session:
        session_id = create_session("finn", user_id)
        session = get_session(session_id)

    stored_kb = get_kb_context(session_id)
    full_kb = "\n\n".join(filter(None, [stored_kb, kb_context]))
    retrieval = retrieve_context(message, kb_context=full_kb, namespace="finn", agent="finn")
    kb_snippet = retrieval.get("context") or full_kb

    file_inventory = json.loads(session.get("file_inventory") or "[]")

    append_message(session_id, "user", message)
    history = get_history(session_id)

    routed = _router(message, history, kb_snippet)
    intent = routed.get("intent", "chat")

    if routed.get("needs_clarification"):
        reply = routed.get("clarification_question") or "Could you provide more context?"
        append_message(session_id, "assistant", reply)
        return {"status": "ok", "session_id": session_id, "agent": "Finn", "reply": reply, "intent": intent}

    tool_result = None
    if intent == "hr_answer" and not routed.get("params", {}).get("query"):
        routed["params"] = {"query": message, "jurisdiction": jurisdiction}

    if intent != "chat":
        tool_result = _execute_tool(intent, routed.get("params", {}), kb_snippet, file_inventory)

    reply = _conversational_reply(message, history, kb_snippet, tool_result)
    append_message(session_id, "assistant", reply, metadata={"intent": intent})

    return {
        "status": "ok",
        "session_id": session_id,
        "agent": "Finn",
        "brand": "PeopleOrbitAI",
        "reply": reply,
        "intent": intent,
        "tool_result": tool_result,
        "citations": retrieval.get("citations", []),
    }
