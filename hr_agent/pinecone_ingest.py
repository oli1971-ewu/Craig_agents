"""
Finn/Nell — Chunk, embed, and upsert documents into Pinecone.
Supports PDF and plain text from a local folder (e.g. hr_agent/Docs).
"""

import hashlib
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")
load_dotenv(Path(__file__).parent / ".env")


def _chunk_text(text: str, chunk_size: int = 600, overlap: int = 80) -> List[str]:
    words = text.split()
    if not words:
        return []
    chunks = []
    start = 0
    while start < len(words):
        end = min(start + chunk_size, len(words))
        chunks.append(" ".join(words[start:end]))
        if end >= len(words):
            break
        start = max(0, end - overlap)
    return chunks


def _read_file(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        try:
            import pdfplumber
            parts = []
            with pdfplumber.open(path) as pdf:
                for page in pdf.pages:
                    parts.append(page.extract_text() or "")
            return "\n".join(parts)
        except Exception:
            from PyPDF2 import PdfReader
            reader = PdfReader(str(path))
            return "\n".join(p.extract_text() or "" for p in reader.pages)
    if suffix in {".txt", ".md"}:
        return path.read_text(encoding="utf-8", errors="ignore")
    return ""


def ingest_folder(
    folder: str,
    *,
    namespace: str = "finn",
    agent: str = "finn",
) -> Dict[str, Any]:
    """Index all supported files under folder into Pinecone."""
    api_key = os.getenv("PINECONE_API_KEY")
    index_name = os.getenv("PINECONE_INDEX")
    if not api_key or not index_name:
        return {
            "status": "error",
            "notes": "Set PINECONE_API_KEY and PINECONE_INDEX to enable indexing.",
        }

    import google.generativeai as genai
    from pinecone import Pinecone

    genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
    pc = Pinecone(api_key=api_key)
    index = pc.Index(index_name)

    folder_path = Path(folder)
    if not folder_path.is_dir():
        return {"status": "error", "notes": f"Folder not found: {folder}"}

    vectors = []
    file_count = 0
    chunk_count = 0

    for path in folder_path.rglob("*"):
        if path.suffix.lower() not in {".pdf", ".txt", ".md"}:
            continue
        text = _read_file(path)
        if not text.strip():
            continue
        file_count += 1
        for i, chunk in enumerate(_chunk_text(text)):
            emb = genai.embed_content(
                model="models/text-embedding-004",
                content=chunk,
            )["embedding"]
            vid = hashlib.sha256(f"{path.name}:{i}".encode()).hexdigest()[:32]
            vectors.append({
                "id": vid,
                "values": emb,
                "metadata": {
                    "text": chunk[:3500],
                    "source": path.name,
                    "section": str(i),
                    "agent": agent,
                },
            })
            chunk_count += 1

    if not vectors:
        return {"status": "ok", "files": 0, "chunks": 0, "notes": "No indexable files found."}

    batch_size = 50
    for i in range(0, len(vectors), batch_size):
        index.upsert(vectors=vectors[i : i + batch_size], namespace=namespace)

    return {
        "status": "ok",
        "namespace": namespace,
        "files": file_count,
        "chunks": chunk_count,
        "notes": f"Upserted {chunk_count} chunks into {index_name}/{namespace}.",
    }
