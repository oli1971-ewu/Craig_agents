"""Finn — Change management support."""

import sys
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.agent_identity import system_prefix
from shared.llm_utils import generate_json


def generate_change_plan(change_description: str, *, kb_context: str = "") -> Dict[str, Any]:
    system = system_prefix("finn")
    prompt = f"""
Develop a structured change management plan (DRAFT) for PeopleOrbitAI HR (Finn).

Change initiative:
{change_description}

KB context: {kb_context[:6000] if kb_context else 'none'}

Return strict JSON:
{{
  "status": "ok",
  "stakeholder_map": [{{"group": "", "impact": "", "engagement": ""}}],
  "timeline": [{{"phase": "", "actions": [], "duration": ""}}],
  "training_recommendations": [],
  "communications_draft": "",
  "success_metrics": [],
  "notes": "Iterate with leadership; human approval required."
}}
"""
    try:
        return generate_json(prompt, system=system)
    except Exception as exc:
        return {"status": "error", "notes": str(exc)}
