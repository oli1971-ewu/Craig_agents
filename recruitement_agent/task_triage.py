"""Nell / Finn — Task triage & daily digest (light)."""

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Literal

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.agent_identity import system_prefix
from shared.llm_utils import generate_json

AgentType = Literal["nell", "finn"]


def triage_tasks(
    open_items: List[Dict[str, Any]],
    *,
    agent: AgentType = "nell",
    context: str = "",
) -> Dict[str, Any]:
    system = system_prefix(agent)
    prompt = f"""
Summarise and prioritise open hiring/HR tasks for PeopleOrbitAI agent {agent.upper()}.

Open items (JSON):
{json.dumps(open_items, indent=2)}

Extra context: {context or "none"}

Return strict JSON:
{{
  "status": "ok",
  "prioritised_tasks": [{{"task": "", "priority": "high|medium|low", "owner": "", "due": ""}}],
  "daily_digest": "",
  "reminder_suggestions": [],
  "notes": "Ask before scheduling or sending messages; no background actions without consent."
}}
"""
    try:
        return generate_json(prompt, system=system)
    except Exception as exc:
        return {"status": "error", "notes": str(exc)}
