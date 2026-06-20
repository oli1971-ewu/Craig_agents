"""Finn — Onboarding pack & day-one schedule builder (light)."""

import json
import sys
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.agent_identity import system_prefix
from shared.kb_rag import retrieve_context
from shared.llm_utils import generate_json


def build_onboarding_pack(
    role: str,
    start_date: str,
    *,
    manager: str = "",
    location: str = "",
    equipment_needs: str = "",
    kb_context: str = "",
) -> Dict[str, Any]:
    retrieval = retrieve_context(
        f"onboarding SOP checklist {role}",
        kb_context=kb_context,
        namespace="finn",
        agent="finn",
    )
    system = system_prefix("finn")
    prompt = f"""
Build a light onboarding pack from the knowledge base context.

Role: {role}
Start date: {start_date}
Manager: {manager or "TBC"}
Location: {location or "TBC"}
Equipment: {equipment_needs or "standard laptop"}

KB context:
{retrieval.get("context") or "(use general best practice if empty)"}

Return strict JSON:
{{
  "status": "ok",
  "checklist": [{{"task": "", "owner": "", "due": ""}}],
  "welcome_email_draft": "",
  "day_one_agenda": [],
  "it_tickets": [],
  "manager_briefing_bullets": [],
  "missing_sops": [],
  "notes": "No auto-ticketing unless integrated; human approval required."
}}
"""
    try:
        return generate_json(prompt, system=system)
    except Exception as exc:
        return {"status": "error", "notes": str(exc)}
