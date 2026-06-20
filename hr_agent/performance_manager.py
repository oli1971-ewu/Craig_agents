"""Finn — Performance management: OKRs, review structures, development plans."""

import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.agent_identity import system_prefix
from shared.llm_utils import generate_json


def generate_okrs(
    objectives: str,
    *,
    role_level: str = "individual contributor",
    review_period: str = "quarter",
    kb_context: str = "",
) -> Dict[str, Any]:
    """Generate OKR framework from high-level objectives."""
    system = system_prefix("finn")
    prompt = f"""
Generate an OKR framework for PeopleOrbitAI HR (Finn).

Context/objectives:
{objectives}

Role level: {role_level}
Review period: {review_period}
KB context: {kb_context[:4000] if kb_context else 'none'}

Return strict JSON:
{{
  "status": "ok",
  "okrs": [
    {{
      "objective": "",
      "key_results": [
        {{"kr": "", "metric": "", "target": "", "progress_tracking": ""}}
      ]
    }}
  ],
  "alignment_notes": "",
  "suggested_checkpoints": [],
  "notes": "DRAFT — review with manager before finalising."
}}
"""
    try:
        return generate_json(prompt, system=system)
    except Exception as exc:
        return {"status": "error", "notes": str(exc)}


def generate_review_structure(
    role: str,
    *,
    review_type: str = "performance_review",
    period: str = "annual",
    kb_context: str = "",
) -> Dict[str, Any]:
    """Create a structured performance review or check-in template."""
    system = system_prefix("finn")
    prompt = f"""
Design a structured {review_type} template for PeopleOrbitAI HR (Finn).

Role: {role}
Period: {period}
KB context: {kb_context[:4000] if kb_context else 'none'}

Return strict JSON:
{{
  "status": "ok",
  "review_type": "{review_type}",
  "sections": [
    {{
      "section": "",
      "purpose": "",
      "questions": [],
      "rating_scale": {{"min": 1, "max": 5, "definitions": []}},
      "evidence_prompts": []
    }}
  ],
  "manager_prep": [],
  "employee_prep": [],
  "follow_up_actions": [],
  "notes": "DRAFT — customise for role level and team context."
}}
"""
    try:
        return generate_json(prompt, system=system)
    except Exception as exc:
        return {"status": "error", "notes": str(exc)}


def generate_development_plan(
    role: str,
    *,
    current_skills: str = "",
    career_goals: str = "",
    timeframe: str = "6 months",
    kb_context: str = "",
) -> Dict[str, Any]:
    """Create an individual development plan with feedback framework."""
    system = system_prefix("finn")
    prompt = f"""
Create an individual development plan for PeopleOrbitAI HR (Finn).

Role: {role}
Current skills / strengths: {current_skills}
Career goals / aspirations: {career_goals}
Timeframe: {timeframe}
KB context: {kb_context[:4000] if kb_context else 'none'}

Return strict JSON:
{{
  "status": "ok",
  "development_areas": [
    {{
      "area": "",
      "current_state": "",
      "target_state": "",
      "actions": [],
      "resources": [],
      "success_metric": "",
      "target_date": ""
    }}
  ],
  "feedback_framework": {{
    "frequency": "",
    "method": "",
    "who_provides": [],
    "template_prompts": []
  }},
  "check_in_schedule": [],
  "notes": "DRAFT — review with manager and align to team goals."
}}
"""
    try:
        return generate_json(prompt, system=system)
    except Exception as exc:
        return {"status": "error", "notes": str(exc)}
