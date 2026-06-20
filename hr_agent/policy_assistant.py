"""Finn — Policy drafting / redline assistant."""

import json
import sys
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.agent_identity import system_prefix
from shared.llm_utils import generate_json


def draft_or_redline_policy(
    existing_policy: str,
    desired_changes: str,
    *,
    jurisdiction: str = "AU",
    confirmed: bool = True,
) -> Dict[str, Any]:
    if not confirmed:
        return {
            "status": "needs_confirmation",
            "notes": "Confirm before Finn redlines policy text.",
        }

    system = system_prefix("finn")
    prompt = f"""
Redline or update HR policy text for PeopleOrbitAI.

Jurisdiction: {jurisdiction}
Existing policy:
{existing_policy}

Desired changes:
{desired_changes}

Return strict JSON:
{{
  "status": "ok",
  "redline_summary": [],
  "updated_draft": "",
  "conflicts": [],
  "notes": "DRAFT — Requires HR/Legal sign-off before publish."
}}
"""
    try:
        return generate_json(prompt, system=system)
    except Exception as exc:
        return {"status": "error", "notes": str(exc)}


def rewrite_smart_goals(
    goals: str,
    *,
    role_level: str = "individual contributor",
    review_period: str = "annual",
) -> Dict[str, Any]:
    system = system_prefix("finn")
    prompt = f"""
Rewrite goals to SMART format for PeopleOrbitAI HR (Finn).

Goals: {goals}
Role level: {role_level}
Review period: {review_period}

Return strict JSON:
{{
  "status": "ok",
  "smart_goals": [{{"goal": "", "metric": "", "evidence_prompts": []}}],
  "calibration_notes": "",
  "notes": "Manager approval required; no forced ratings."
}}
"""
    try:
        return generate_json(prompt, system=system)
    except Exception as exc:
        return {"status": "error", "notes": str(exc)}
