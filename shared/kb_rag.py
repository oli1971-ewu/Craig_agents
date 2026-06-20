"""
Knowledge-base retrieval for Nell and Finn.
Uses Pinecone when configured; otherwise falls back to inline kb_context.
"""

import os
from typing import Any, Dict, List, Optional


def pinecone_configured() -> bool:
    return bool(
        os.getenv("PINECONE_API_KEY")
        and os.getenv("PINECONE_INDEX")
    )


def retrieve_context(
    query: str,
    *,
    kb_context: str = "",
    namespace: Optional[str] = None,
    top_k: int = 6,
    agent: str = "nell",
) -> Dict[str, Any]:
    """
    Return retrieved chunks and a merged context string for LLM prompts.
    """
    citations: List[Dict[str, str]] = []
    chunks: List[str] = []

    if pinecone_configured():
        try:
            from pinecone import Pinecone

            pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
            index = pc.Index(os.getenv("PINECONE_INDEX", ""))
            ns = namespace or os.getenv("PINECONE_NAMESPACE", agent)
            # Embedding via Gemini when available
            vector = _embed_query(query)
            if vector:
                result = index.query(
                    vector=vector,
                    top_k=top_k,
                    include_metadata=True,
                    namespace=ns,
                )
                for match in result.get("matches", []):
                    meta = match.get("metadata") or {}
                    text = meta.get("text") or meta.get("chunk") or ""
                    if text:
                        chunks.append(text)
                        citations.append({
                            "source": meta.get("source", "knowledge_base"),
                            "section": meta.get("section", ""),
                            "score": str(round(match.get("score", 0), 4)),
                        })
        except Exception as exc:
            return {
                "status": "partial",
                "source": "pinecone_error",
                "error": str(exc),
                "context": kb_context,
                "citations": citations,
                "chunks": chunks,
            }

    if kb_context and kb_context.strip():
        chunks.append(kb_context.strip())
        citations.append({"source": "request_kb_context", "section": "", "score": "1.0"})

    merged = "\n\n---\n\n".join(chunks) if chunks else ""
    return {
        "status": "ok" if merged else "empty",
        "source": "pinecone" if pinecone_configured() and chunks else "inline",
        "context": merged,
        "citations": citations,
        "chunks": chunks,
    }


def _embed_query(query: str) -> Optional[List[float]]:
    """Embed query text for Pinecone search."""
    try:
        import google.generativeai as genai
        from shared.llm_utils import _ensure_env

        _ensure_env()
        result = genai.embed_content(
            model="models/text-embedding-004",
            content=query,
        )
        return result["embedding"]
    except Exception:
        return None
