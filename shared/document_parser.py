"""Parse PDF, DOCX, TXT, MD, XLSX for Nell & Finn knowledge intake."""

import hashlib
import re
from pathlib import Path
from typing import Any, Dict, List, Optional


SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".doc", ".txt", ".md", ".xlsx", ".xls", ".csv"}


def parse_file(file_path: str) -> Dict[str, Any]:
    path = Path(file_path)
    if not path.exists():
        return {"status": "error", "notes": f"File not found: {file_path}"}

    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        return {
            "status": "error",
            "notes": f"Unsupported type: {suffix}. Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}",
        }

    try:
        if suffix == ".pdf":
            text = _read_pdf(path)
        elif suffix in {".docx", ".doc"}:
            text = _read_docx(path)
        elif suffix in {".xlsx", ".xls", ".csv"}:
            text = _read_spreadsheet(path)
        else:
            text = path.read_text(encoding="utf-8", errors="ignore")
    except Exception as exc:
        return {"status": "error", "notes": str(exc)}

    text = _normalize(text)
    metadata = _extract_metadata(text, path.name)

    return {
        "status": "ok",
        "filename": path.name,
        "file_hash": hashlib.sha256(text.encode()).hexdigest()[:16],
        "text": text,
        "char_count": len(text),
        "metadata": metadata,
        "parse_summary": (
            f"Parsed {path.name} → doctype={metadata.get('doctype')}, "
            f"sections≈{metadata.get('section_count')}, "
            f"jurisdiction={metadata.get('jurisdiction', 'unknown')}"
        ),
    }


def parse_uploads(file_paths: List[str]) -> Dict[str, Any]:
    results = []
    combined = []
    for fp in file_paths:
        parsed = parse_file(fp)
        results.append(parsed)
        if parsed.get("status") == "ok":
            combined.append(
                f"--- {parsed['filename']} ---\n{parsed['text'][:12000]}"
            )
    return {
        "status": "ok",
        "files": results,
        "combined_context": "\n\n".join(combined),
        "file_count": len([r for r in results if r.get("status") == "ok"]),
    }


def _read_pdf(path: Path) -> str:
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


def _read_docx(path: Path) -> str:
    from docx import Document
    doc = Document(str(path))
    parts = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text.strip() for cell in row.cells))
    return "\n".join(parts)


def _read_spreadsheet(path: Path) -> str:
    import pandas as pd
    suffix = path.suffix.lower()
    if suffix == ".csv":
        df = pd.read_csv(path)
        return df.to_string()
    dfs = pd.read_excel(path, sheet_name=None)
    parts = []
    for name, df in dfs.items():
        parts.append(f"Sheet: {name}\n{df.to_string()}")
    return "\n\n".join(parts)


def _normalize(text: str) -> str:
    text = re.sub(r"\r\n?", "\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _extract_metadata(text: str, filename: str) -> Dict[str, Any]:
    lower = text.lower()
    fname = filename.lower()
    doctype = "general"
    if any(k in fname or k in lower[:500] for k in ("handbook", "policy", "conduct")):
        doctype = "hr_policy"
    elif any(k in fname for k in ("jd", "job", "description", "role")):
        doctype = "job_description"
    elif "resume" in fname or "cv" in fname:
        doctype = "resume"

    jurisdiction = "AU" if "australia" in lower or " fair work" in lower else ""
    if "gdpr" in lower or "europe" in lower:
        jurisdiction = jurisdiction or "EU"

    sections = len(re.findall(r"^(?:\d+\.|#{1,3}\s|[A-Z][A-Z\s]{4,}$)", text, re.M))
    return {
        "doctype": doctype,
        "jurisdiction": jurisdiction or "unspecified",
        "section_count": max(sections, 1),
        "effective_date": _guess_date(text),
    }


def _guess_date(text: str) -> str:
    m = re.search(r"(?:effective|updated|version).*?(\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}\s+\w+\s+\d{4})", text, re.I)
    return m.group(1) if m else ""
