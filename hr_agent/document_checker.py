"""Finn — Document requirements checker (gap report)."""

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.agent_identity import system_prefix
from shared.llm_utils import generate_json

CRITICAL_CATEGORIES = [
    "employee_handbook",
    "hr_policies",
    "code_of_conduct",
    "performance_framework",
    "org_chart",
    "onboarding_checklist",
    "offboarding_checklist",
]

OPTIONAL_CATEGORIES = [
    "dei_guidelines",
    "remuneration_bands",
    "lms_templates",
    "whs_assessments",
]


def check_document_gaps(
    file_inventory: List[Dict[str, Any]],
    *,
    jurisdiction: str = "AU",
) -> Dict[str, Any]:
    """
    Map uploaded files to required HR doc categories and return gaps.
    file_inventory items: { "filename": "...", "category": "..." (optional) }
    """
    system = system_prefix("finn")
    prompt = f"""
You are Finn, the HR document checker for PeopleOrbitAI.

Given this file inventory, map each file to HR categories and list gaps.

Critical categories: {json.dumps(CRITICAL_CATEGORIES)}
Optional categories: {json.dumps(OPTIONAL_CATEGORIES)}
Jurisdiction: {jurisdiction}

File inventory:
{json.dumps(file_inventory, indent=2)}

Return strict JSON:
{{
  "status": "ok",
  "mapped_files": [{{"filename": "", "category": "", "effective_date": ""}}],
  "gaps": {{
    "critical": [{{"category": "", "suggestion": ""}}],
    "optional": [{{"category": "", "suggestion": ""}}]
  }},
  "template_proposals": ["..."],
  "notes": "Mark any generated templates as DRAFT — requires HR/Legal review."
}}
"""
    try:
        return generate_json(prompt, system=system)
    except Exception as exc:
        return {"status": "error", "notes": str(exc)}
