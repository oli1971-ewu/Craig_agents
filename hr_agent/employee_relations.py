"""Finn — Employee relations & conflict management (DRAFT guidance)."""

import sys
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.agent_identity import system_prefix
from shared.llm_utils import generate_json


def generate_er_guidance(situation: str, *, kb_context: str = "") -> Dict[str, Any]:
    system = system_prefix("finn")
    prompt = f"""
Provide employee relations coaching guidance (DRAFT — not legal advice) for PeopleOrbitAI HR (Finn).

Situation:
{situation}

KB context: {kb_context[:8000] if kb_context else 'none'}

Return strict JSON:
{{
  "status": "ok",
  "summary": "",
  "recommended_steps": [],
  "conversation_script": "",
  "documentation_checklist": [],
  "bias_reduction_tips": [],
  "escalation_triggers": [],
  "notes": "DRAFT — consult HR/Legal/ER specialists before action."
}}
"""
    try:
        return generate_json(prompt, system=system)
    except Exception as exc:
        return {"status": "error", "notes": str(exc)}
