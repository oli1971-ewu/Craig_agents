"""Finn — Organizational culture initiatives (DRAFT proposals)."""

import sys
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.agent_identity import system_prefix
from shared.llm_utils import generate_json


def generate_culture_initiative(
    initiative_type: str = "engagement",
    *,
    company_values: str = "",
    evp: str = "",
    objectives: str = "",
    kb_context: str = "",
) -> Dict[str, Any]:
    system = system_prefix("finn")
    prompt = f"""
Propose an organizational culture initiative (DRAFT) for PeopleOrbitAI HR (Finn).
This is a proposal only — requires leadership review before adoption.

Initiative type: {initiative_type}
Company values: {company_values or 'not specified'}
EVP (Employee Value Proposition): {evp or 'not specified'}
Objectives: {objectives or 'not specified'}

KB context: {kb_context[:6000] if kb_context else 'none'}

Return strict JSON:
{{
  "status": "ok",
  "initiative_type": "",
  "title": "",
  "description": "",
  "objectives": [],
  "key_activities": [],
  "success_metrics": [],
  "recognition_elements": [],
  "communications_plan": "",
  "timeline_estimate": "",
  "notes": "DRAFT — leadership review required before adoption."
}}
"""
    try:
        return generate_json(prompt, system=system)
    except Exception as exc:
        return {"status": "error", "notes": str(exc)}


def generate_evp_aligned_communication(
    topic: str,
    *,
    audience: str = "all staff",
    tone: str = "professional",
    kb_context: str = "",
) -> Dict[str, Any]:
    system = system_prefix("finn")
    prompt = f"""
Draft an EVP-aligned internal communication (DRAFT) for PeopleOrbitAI HR (Finn).

Topic: {topic}
Audience: {audience}
Tone: {tone}

KB context: {kb_context[:6000] if kb_context else 'none'}

Return strict JSON:
{{
  "status": "ok",
  "subject": "",
  "message_body": "",
  "key_messages": [],
  "call_to_action": "",
  "notes": "DRAFT — review before sending."
}}
"""
    try:
        return generate_json(prompt, system=system)
    except Exception as exc:
        return {"status": "error", "notes": str(exc)}
