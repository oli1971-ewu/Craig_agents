"""Finn — L&D course outline & TNA helper."""

import sys
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.agent_identity import system_prefix
from shared.kb_rag import retrieve_context
from shared.llm_utils import generate_json


def generate_ld_outline(
    audience: str,
    objectives: str,
    *,
    time_budget: str = "90 minutes",
    kb_context: str = "",
) -> Dict[str, Any]:
    retrieval = retrieve_context(
        f"training L&D {objectives} {audience}",
        kb_context=kb_context,
        namespace="finn",
        agent="finn",
    )
    system = system_prefix("finn")
    prompt = f"""
Create an L&D course outline and light Training Needs Analysis (TNA) for PeopleOrbitAI.

Audience: {audience}
Objectives: {objectives}
Time budget: {time_budget}

KB context:
{retrieval.get('context') or '(use best practice)'}

Return strict JSON:
{{
  "status": "ok",
  "course_title": "",
  "modules": [{{"title": "", "duration": "", "outcomes": [], "activities": [], "assessment": ""}}],
  "tna_bullets": [],
  "accessibility_notes": [],
  "references": [],
  "notes": "Verify effective dates on any cited policies."
}}
"""
    try:
        return generate_json(prompt, system=system)
    except Exception as exc:
        return {"status": "error", "notes": str(exc)}
