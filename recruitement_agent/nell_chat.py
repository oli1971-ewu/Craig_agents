"""
Nell — conversational agent with intent routing and tool execution.
"""

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "recruitement_agent"))

from shared.agent_capabilities import nell_system_prompt
from shared.agent_identity import get_greeting
from shared.kb_rag import retrieve_context
from shared.llm_utils import generate_json, generate_text
from shared.session_store import (
    append_kb_context,
    append_message,
    create_session,
    get_history,
    get_kb_context,
    get_session,
)

from Inclusive_Job_Descriptor import generate_inclusive_jd
from Sourcing_and_talent_mapping import generate_sourcing_and_talent_map
from boolean_string_recommendation import run_role_refinement
from interview_question import generate_interview_guide
from cv_screening import screen_and_rank_parallel, extract_profile_async, fallback_profile, sanitize_cv
from Outreach_message import generate_outreach_for_candidates
from market_insights import generate_market_insights
from task_triage import triage_tasks
from offer_handover import generate_offer_handover
from orchestrator import talent_nell_pipeline, build_role_text


ROUTER_PROMPT = """
Analyze the user message for Nell (recruitment/TA). Return ONLY valid JSON:

{
  "intent": "<one of: chat, generate_jd, boolean_search, sourcing_map, interview_guide, outreach, cv_screen, market_insights, task_triage, offer_handover, full_pipeline, summarize_profiles>",
  "params": { },
  "needs_clarification": false,
  "clarification_question": ""
}

Extract params when obvious:
- generate_jd: role, location, seniority, department, responsibilities, requirements, nice_to_have, brand_tone
- boolean_search: role_text (full role description string)
- sourcing_map: role, location, seniority, department
- market_insights: role, location, seniority
- offer_handover: role, candidate, start_date, location
- task_triage: open_items (array of {task, due, owner})
- full_pipeline: role, location, seniority, department, responsibilities, requirements
- cv_screen: main_title, core_skills (comma string), seniority

Use intent "chat" for greetings, general advice, or when no specific tool fits.
"""


def _router(message: str, history: List[Dict], kb_snippet: str) -> Dict[str, Any]:
    hist = json.dumps(history[-8:], indent=2)
    prompt = f"""{ROUTER_PROMPT}

KB snippet (may be empty):
{kb_snippet[:4000] if kb_snippet else "(none)"}

Conversation:
{hist}

Latest user message:
{message}
"""
    try:
        return generate_json(prompt, system=nell_system_prompt())
    except Exception:
        return {"intent": "chat", "params": {}}


def _execute_tool(intent: str, params: Dict[str, Any], kb_context: str) -> Dict[str, Any]:
    params = params or {}
    kb = kb_context or params.get("kb_context", "")

    if intent == "generate_jd":
        data = {
            "role": params.get("role", ""),
            "location": params.get("location", ""),
            "seniority": params.get("seniority", ""),
            "department": params.get("department", ""),
            "responsibilities": params.get("responsibilities", ""),
            "requirements": params.get("requirements", ""),
            "nice_to_have": params.get("nice_to_have", ""),
            "brand_tone": params.get("brand_tone", ""),
            "kb_context": kb,
        }
        if not data["role"]:
            return {"status": "needs_clarification", "notes": "What is the role title?"}
        return generate_inclusive_jd(data)

    if intent == "boolean_search":
        text = params.get("role_text") or params.get("role", "")
        if not text:
            return {"status": "needs_clarification", "notes": "Please describe the role for Boolean search."}
        return run_role_refinement(text).model_dump()

    if intent == "sourcing_map":
        if not params.get("role"):
            return {"status": "needs_clarification", "notes": "What role should I build a sourcing map for?"}
        return generate_sourcing_and_talent_map(params)

    if intent == "interview_guide":
        jd = params.get("jd_data") or params.get("job_description")
        if not jd:
            return {"status": "needs_clarification", "notes": "Please provide JD JSON or generate a JD first."}
        return generate_interview_guide(jd)

    if intent == "outreach":
        cands = params.get("candidates", [])
        if not cands:
            return {"status": "needs_clarification", "notes": "Provide candidate profiles JSON array."}
        import json as _json
        return _json.loads(generate_outreach_for_candidates(cands))

    if intent == "market_insights":
        return generate_market_insights(
            params.get("role", ""),
            params.get("location", ""),
            seniority=params.get("seniority", ""),
            kb_context=kb,
        )

    if intent == "task_triage":
        return triage_tasks(params.get("open_items", []), agent="nell", context=params.get("context", ""))

    if intent == "offer_handover":
        return generate_offer_handover(
            params.get("role", ""),
            params.get("candidate", "Candidate"),
            params.get("start_date", "TBC"),
            location=params.get("location", ""),
            kb_context=kb,
        )

    if intent == "summarize_profiles":
        cv_folder = params.get("cv_folder") or os.path.join(ROOT, "CVs")
        if not os.path.isdir(cv_folder):
            return {"status": "error", "notes": f"CV folder not found: {cv_folder}"}
        summaries = []
        for fname in sorted(os.listdir(cv_folder)):
            if not fname.lower().endswith(('.txt', '.pdf')):
                continue
            fpath = os.path.join(cv_folder, fname)
            try:
                if fname.lower().endswith('.txt'):
                    text = open(fpath, 'r', encoding='utf-8', errors='ignore').read()
                else:
                    import pdfplumber
                    with pdfplumber.open(fpath) as pdf:
                        text = "\n".join(p.extract_text() or "" for p in pdf.pages)
            except Exception:
                try:
                    from PyPDF2 import PdfReader
                    reader = PdfReader(fpath)
                    text = "\n".join(p.extract_text() or "" for p in reader.pages)
                except Exception:
                    continue
            clean = sanitize_cv(text)
            profile = fallback_profile(clean)
            summaries.append({"filename": fname, "profile": profile})
        return {"status": "ok", "summaries": summaries, "count": len(summaries)}

    if intent == "full_pipeline":
        user_input = {
            "role": params.get("role", ""),
            "location": params.get("location", ""),
            "seniority": params.get("seniority", ""),
            "department": params.get("department", ""),
            "responsibilities": params.get("responsibilities", ""),
            "requirements": params.get("requirements", ""),
            "nice_to_have": params.get("nice_to_have", ""),
            "brand_tone": params.get("brand_tone", ""),
            "kb_context": kb,
        }
        if not user_input["role"]:
            return {"status": "needs_clarification", "notes": "What role should I run the pipeline for?"}
        return talent_nell_pipeline(user_input)

    return None


async def _execute_tool_async(intent: str, params: Dict[str, Any], kb_context: str) -> Dict[str, Any]:
    if intent == "summarize_profiles":
        cv_folder = params.get("cv_folder") or os.path.join(ROOT, "CVs")
        if not os.path.isdir(cv_folder):
            return {"status": "error", "notes": f"CV folder not found: {cv_folder}"}
        tasks = []
        for fname in sorted(os.listdir(cv_folder)):
            if not fname.lower().endswith(('.txt', '.pdf')):
                continue
            fpath = os.path.join(cv_folder, fname)
            tasks.append(_extract_single_profile(fpath))
        profiles = await asyncio.gather(*tasks) if tasks else []
        profiles = [p for p in profiles if p is not None]
        return {"status": "ok", "summaries": profiles, "count": len(profiles)}

    if intent != "cv_screen":
        return _execute_tool(intent, params, kb_context)


async def _extract_single_profile(fpath: str) -> Dict:
    try:
        if fpath.lower().endswith('.txt'):
            text = open(fpath, 'r', encoding='utf-8', errors='ignore').read()
        else:
            import pdfplumber
            with pdfplumber.open(fpath) as pdf:
                text = "\n".join(p.extract_text() or "" for p in pdf.pages)
    except Exception:
        try:
            from PyPDF2 import PdfReader
            reader = PdfReader(fpath)
            text = "\n".join(p.extract_text() or "" for p in reader.pages)
        except Exception:
            return None
    clean = sanitize_cv(text)
    profile = await extract_profile_async(clean)
    return {"filename": os.path.basename(fpath), "profile": profile}

    refined = {
        "main_title": params.get("main_title", params.get("role", "")),
        "core_skills": (
            (params.get("core_skills") or "").split(",")
            if isinstance(params.get("core_skills"), str)
            else params.get("core_skills", [])
        ),
        "seniority_level": params.get("seniority", "mid"),
        "related_titles": params.get("related_titles", []),
        "nice_to_have": [],
        "industry_focus": "",
    }
    sourcing = generate_sourcing_and_talent_map({
        "role": refined["main_title"],
        "location": params.get("location", ""),
        "seniority": params.get("seniority", ""),
    })
    cv_folder = params.get("cv_folder") or os.path.join(ROOT, "CVs")
    ranked = await screen_and_rank_parallel(refined, sourcing, cv_folder)
    return {"status": "ok", "ranked_candidates": ranked}


def _conversational_reply(message: str, history: List[Dict], kb_context: str, tool_result: Optional[Dict] = None) -> str:
    tool_block = ""
    if tool_result:
        tool_block = f"\n\nTool output (summarise clearly for the user, use markdown sparingly):\n{json.dumps(tool_result, indent=2)[:12000]}"

    hist = "\n".join(f"{m['role']}: {m['content'][:500]}" for m in history[-10:])
    prompt = f"""
Conversation so far:
{hist}

User: {message}
{tool_block}

Reply as Nell. Be warm, professional, and concise. If tool output is present, present key results clearly.
If user must confirm before generating content, ask explicitly.
"""
    return generate_text(prompt, system=nell_system_prompt())


async def handle_nell_message(
    message: str,
    *,
    session_id: Optional[str] = None,
    kb_context: str = "",
    user_id: Optional[str] = None,
) -> Dict[str, Any]:
    if not session_id:
        session_id = create_session("nell", user_id)
        greeting = get_greeting("nell")
        append_message(session_id, "assistant", greeting["greeting"])

    session = get_session(session_id)
    if not session:
        session_id = create_session("nell", user_id)

    stored_kb = get_kb_context(session_id)
    full_kb = "\n\n".join(filter(None, [stored_kb, kb_context]))
    retrieval = retrieve_context(message, kb_context=full_kb, namespace="nell", agent="nell")
    kb_snippet = retrieval.get("context") or full_kb

    append_message(session_id, "user", message)
    history = get_history(session_id)

    routed = _router(message, history, kb_snippet)
    intent = routed.get("intent", "chat")
    if routed.get("needs_clarification"):
        reply = routed.get("clarification_question") or "Could you share a bit more detail?"
        append_message(session_id, "assistant", reply)
        return {
            "status": "ok",
            "session_id": session_id,
            "agent": "Nell",
            "reply": reply,
            "intent": intent,
        }

    tool_result = None
    if intent != "chat":
        if intent in ("cv_screen", "summarize_profiles"):
            tool_result = await _execute_tool_async(intent, routed.get("params", {}), kb_snippet)
        else:
            tool_result = _execute_tool(intent, routed.get("params", {}), kb_snippet)

    reply = _conversational_reply(message, history, kb_snippet, tool_result)
    append_message(session_id, "assistant", reply, metadata={"intent": intent})

    return {
        "status": "ok",
        "session_id": session_id,
        "agent": "Nell",
        "brand": "PeopleOrbitAI",
        "reply": reply,
        "intent": intent,
        "tool_result": tool_result,
        "citations": retrieval.get("citations", []),
    }
