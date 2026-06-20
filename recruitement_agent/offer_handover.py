"""Nell — Offer & onboarding handover checklist (feasible-light)."""

import json
import sys
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.agent_identity import system_prefix
from shared.llm_utils import generate_json


def generate_offer_handover(
    role: str,
    candidate: str,
    start_date: str,
    *,
    location: str = "",
    kb_context: str = "",
) -> Dict[str, Any]:
    system = system_prefix("nell")
    prompt = f"""
Create a feasible-light offer and onboarding handover checklist (Nell / PeopleOrbitAI).

Role: {role}
Candidate: {candidate}
Start date: {start_date}
Location: {location or "TBC"}
KB / SOP hints: {kb_context or "none"}

Return strict JSON:
{{
  "status": "ok",
  "offer_checklist": [{{"step": "", "owner": "", "status": "pending"}}],
  "onboarding_handover": [{{"step": "", "owner": ""}}],
  "follow_up_reminders": [],
  "notes": "Legal/HR sign-off required; no auto-issuance of contracts unless integrated."
}}
"""
    try:
        return generate_json(prompt, system=system)
    except Exception as exc:
        return {"status": "error", "notes": str(exc)}
