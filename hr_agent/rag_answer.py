"""Finn — RAG answering with citations."""

import json
import sys
from pathlib import Path
from typing import Any, Dict, Optional

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.agent_identity import system_prefix
from shared.kb_rag import retrieve_context
from shared.llm_utils import generate_json


def answer_hr_question(
    query: str,
    *,
    kb_context: str = "",
    namespace: Optional[str] = None,
    jurisdiction: str = "AU",
    conversation_history: Optional[list] = None,
) -> Dict[str, Any]:
    """
    Answer an HR policy question using KB retrieval + citations.
  If policy is not found, offer template generation — never invent policy.
    """
    retrieval = retrieve_context(
        query,
        kb_context=kb_context,
        namespace=namespace or "finn",
        agent="finn",
    )
    context = retrieval.get("context", "")
    history_block = ""
    if conversation_history:
        history_block = f"\nRecent conversation:\n{json.dumps(conversation_history[-6:], indent=2)}\n"

    system = system_prefix("finn")
    prompt = f"""
Answer the HR question using ONLY the knowledge base context below.
Jurisdiction filter: {jurisdiction}

If the answer is not supported by the context:
- Set status to "not_found"
- Do NOT invent policy numbers or legal claims
- Suggest contacting HR or generating a DRAFT template after confirmation

Knowledge base context:
{context or "(empty — no indexed documents yet)"}
{history_block}

User question: {query}

Return strict JSON:
{{
  "status": "ok" | "not_found" | "needs_clarification",
  "answer": "",
  "citations": [{{"source": "", "section": "", "effective_date": ""}}],
  "confidence": "high" | "medium" | "low",
  "follow_ups": [],
  "notes": ""
}}
"""
    try:
        result = generate_json(prompt, system=system)
        result["retrieval"] = {
            "source": retrieval.get("source"),
            "chunk_count": len(retrieval.get("chunks", [])),
        }
        return result
    except Exception as exc:
        return {"status": "error", "notes": str(exc)}
