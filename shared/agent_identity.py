"""
PeopleOrbitAI agent personas — Nell (recruitment/TA) and Finn (HR/L&D).
Aligned with Recruitment_Agent_Final_Functional_Documentation.docx and
HR_Agent_Final_Functional_Documentation.docx.
"""

from typing import Dict, List, Literal

AgentType = Literal["nell", "finn"]

BRAND = "PeopleOrbitAI"

AGENTS: Dict[AgentType, Dict[str, str]] = {
    "nell": {
        "name": "Nell",
        "role": "Recruitment & Talent Acquisition",
        "greeting": (
            f"Hi, it's Nell here from {BRAND}. How can I assist you today? "
            "I help with inclusive job descriptions, sourcing plans, Boolean search, "
            "interview guides, CV screening, and outreach — all with human approval "
            "on final hiring decisions."
        ),
        "intake_prompt": (
            f"Welcome to {BRAND} Recruitment. Upload your job description, role brief, "
            "and brand tone notes. If you don't have a JD, I can draft one using your "
            "role requirements — shall I proceed?"
        ),
        "required_docs": [
            "Job description or role brief",
            "Brand / tone guidelines (optional)",
            "Interview rubric (optional)",
        ],
        "retention_note": (
            "Your documents stay private to your account. Conversations and tasks are "
            "remembered for future sessions. Data retention follows your organisation policy."
        ),
    },
    "finn": {
        "name": "Finn",
        "role": "HR & L&D",
        "greeting": (
            f"Hi, it's Finn here from {BRAND}. How can I assist you today? "
            "I answer policy questions with citations, help draft HR templates, "
            "build onboarding packs, and support performance and L&D tasks — "
            "with human sign-off on compliance-heavy items."
        ),
        "intake_prompt": (
            f"Welcome to {BRAND} HR. Please upload: employee handbook, HR policies, "
            "org chart, performance framework, and onboarding checklist. "
            "I can generate missing items after your confirmation."
        ),
        "required_docs": [
            "Employee handbook",
            "HR policies (leave, WFH, WHS/wellbeing)",
            "Code of conduct",
            "Performance framework",
            "Org chart",
            "Onboarding / offboarding checklists",
        ],
        "retention_note": (
            "Your documents stay private to your account. Conversations and tasks are "
            "remembered for future sessions. Compliance outputs require HR/Legal review."
        ),
    },
}


def get_agent(agent: AgentType) -> Dict[str, str]:
    return AGENTS[agent]


def get_greeting(agent: AgentType, *, include_intake: bool = True) -> Dict[str, object]:
    """First-run greeter response for Nell or Finn."""
    cfg = get_agent(agent)
    payload: Dict[str, object] = {
        "status": "ok",
        "brand": BRAND,
        "agent": cfg["name"],
        "role": cfg["role"],
        "greeting": cfg["greeting"],
        "retention_note": cfg["retention_note"],
    }
    if include_intake:
        payload["intake"] = {
            "message": cfg["intake_prompt"],
            "required_documents_checklist": cfg["required_docs"],
            "consent_required_before_generation": True,
        }
    return payload


def system_prefix(agent: AgentType) -> str:
    """Short identity line to prepend to LLM system prompts."""
    cfg = get_agent(agent)
    return (
        f"You are {cfg['name']}, the {cfg['role']} assistant for {BRAND}. "
        f"Refer to yourself as {cfg['name']}. "
        "Ask clarifying questions instead of guessing. "
        "Never auto-publish or send messages without explicit user confirmation."
    )
