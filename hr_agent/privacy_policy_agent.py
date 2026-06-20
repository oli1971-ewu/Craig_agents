"""Finn — Privacy policy agent (DRAFT guidance, not legal advice)."""

import sys
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.agent_identity import system_prefix
from shared.kb_rag import retrieve_context
from shared.llm_utils import generate_json


def generate_privacy_policy(
    topic: str = "",
    *,
    jurisdiction: str = "AU",
    org_size: str = "SME",
    existing_policy: str = "",
    kb_context: str = "",
) -> Dict[str, Any]:
    retrieval = retrieve_context(
        f"privacy data protection {topic} {jurisdiction}",
        kb_context=kb_context,
        namespace="finn",
        agent="finn",
    )
    system = system_prefix("finn")
    prompt = f"""
Draft or review a privacy policy section for PeopleOrbitAI HR (Finn).
This is NOT legal advice — consult privacy counsel before adopting.

Topic: {topic or 'general privacy policy'}
Jurisdiction: {jurisdiction}
Organisation size: {org_size}
Existing policy (if any): {existing_policy[:6000] if existing_policy else 'none'}

KB context:
{retrieval.get('context') or 'general knowledge only'}

Return strict JSON:
{{
  "status": "ok",
  "topic": "",
  "jurisdiction": "",
  "disclaimer": "DRAFT — consult legal counsel before adopting.",
  "policy_sections": [
    {{
      "heading": "",
      "content": "",
      "references": []
    }}
  ],
  "key_obligations": [],
  "data_handling_notes": [],
  "breach_notification_steps": [],
  "record_keeping_requirements": [],
  "citations": []
}}
"""
    try:
        result = generate_json(prompt, system=system)
        result["disclaimer"] = "DRAFT — consult legal counsel before adopting."
        return result
    except Exception as exc:
        return {"status": "error", "notes": str(exc)}


def privacy_impact_assessment(
    processing_activity: str,
    *,
    jurisdiction: str = "AU",
    kb_context: str = "",
) -> Dict[str, Any]:
    retrieval = retrieve_context(
        f"privacy impact assessment {processing_activity} {jurisdiction}",
        kb_context=kb_context,
        namespace="finn",
        agent="finn",
    )
    system = system_prefix("finn")
    prompt = f"""
Perform a light Data Protection / Privacy Impact Assessment (DPIA/PIA) for PeopleOrbitAI HR (Finn).
This is a DRAFT only — not a legally binding assessment.

Processing activity:
{processing_activity}

Jurisdiction: {jurisdiction}

KB context:
{retrieval.get('context') or 'general knowledge only'}

Return strict JSON:
{{
  "status": "ok",
  "processing_activity": "",
  "jurisdiction": "",
  "disclaimer": "DRAFT — consult privacy counsel before finalising.",
  "data_flow_summary": "",
  "risk_flags": [],
  "mitigation_suggestions": [],
  "retention_timeline_notes": [],
  "consent_requirements": [],
  "citations": []
}}
"""
    try:
        result = generate_json(prompt, system=system)
        result["disclaimer"] = "DRAFT — consult privacy counsel before finalising."
        return result
    except Exception as exc:
        return {"status": "error", "notes": str(exc)}
