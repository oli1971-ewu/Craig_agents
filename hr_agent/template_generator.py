"""Finn — Template generator for missing HR documents (with confirmation)."""

import json
import sys
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.agent_identity import system_prefix
from shared.llm_utils import generate_json


def generate_hr_template(
    category: str,
    *,
    jurisdiction: str = "AU",
    org_size: str = "SME",
    confirmed: bool = False,
    extra_requirements: str = "",
) -> Dict[str, Any]:
    if not confirmed:
        return {
            "status": "needs_confirmation",
            "notes": (
                "Finn will generate a DRAFT template only after you confirm. "
                "Reply with confirmed=true to proceed."
            ),
            "category": category,
        }

    system = system_prefix("finn")
    prompt = f"""
Generate a compliant HR document DRAFT for PeopleOrbitAI client use.

Category: {category}
Jurisdiction: {jurisdiction}
Organisation size: {org_size}
Extra requirements: {extra_requirements or "none"}

Structure: Purpose, Scope, Roles, Procedure, References.
Watermark every section header with: DRAFT — Requires HR/Legal Sign-off

Return strict JSON:
{{
  "status": "ok",
  "category": "",
  "jurisdiction": "",
  "draft_title": "",
  "draft_body": "",
  "approval_checklist": [],
  "notes": "DRAFT only — not legal advice."
}}
"""
    try:
        return generate_json(prompt, system=system)
    except Exception as exc:
        return {"status": "error", "notes": str(exc)}
