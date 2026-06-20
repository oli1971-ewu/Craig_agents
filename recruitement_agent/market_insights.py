"""Nell — Labor market insights & salary benchmarks (light)."""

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


def generate_market_insights(
    role: str,
    location: str,
    *,
    seniority: str = "",
    kb_context: str = "",
) -> Dict[str, Any]:
    retrieval = retrieve_context(
        f"salary market demand {role} {location} {seniority}",
        kb_context=kb_context,
        namespace="nell",
        agent="nell",
    )
    system = system_prefix("nell")
    prompt = f"""
Provide directional labor market insights for recruitment (Nell / PeopleOrbitAI).

Role: {role}
Location: {location}
Seniority: {seniority or "not specified"}

Use KB context when available; otherwise use general market knowledge and state assumptions clearly.
Do NOT claim live scraping. Include recency assumptions.

KB context:
{retrieval.get("context") or "(none)"}

Return strict JSON:
{{
  "status": "ok",
  "role": "",
  "location": "",
  "salary_range": {{"currency": "", "min": "", "max": "", "basis": ""}},
  "demand_signals": [],
  "assumptions": [],
  "sources": [],
  "notes": "Directional only — verify with approved compensation data."
}}
"""
    try:
        return generate_json(prompt, system=system)
    except Exception as exc:
        return {"status": "error", "notes": str(exc)}
