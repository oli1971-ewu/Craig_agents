"""Finn — Compliance flags (not legal advice)."""

import sys
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.agent_identity import system_prefix
from shared.kb_rag import retrieve_context
from shared.llm_utils import generate_json


def compliance_check(topic: str, *, jurisdiction: str = "AU", kb_context: str = "") -> Dict[str, Any]:
    retrieval = retrieve_context(
        f"compliance legal {topic} {jurisdiction}",
        kb_context=kb_context,
        namespace="finn",
        agent="finn",
    )
    system = system_prefix("finn")
    prompt = f"""
Flag compliance considerations for HR (Finn / PeopleOrbitAI). This is NOT legal advice.

Topic: {topic}
Jurisdiction: {jurisdiction}

KB context:
{retrieval.get('context') or 'general knowledge only'}

Return strict JSON:
{{
  "status": "ok",
  "topic": "",
  "jurisdiction": "",
  "relevant_frameworks": [],
  "risk_flags": [],
  "best_practices": [],
  "record_keeping_notes": [],
  "disclaimer": "Guidance only — consult qualified legal counsel.",
  "citations": []
}}
"""
    try:
        result = generate_json(prompt, system=system)
        result["disclaimer"] = "Guidance only — consult qualified legal counsel."
        return result
    except Exception as exc:
        return {"status": "error", "notes": str(exc)}
