import os
import re
import json
import logging
import asyncio
from typing import Dict, Any, List

from dotenv import load_dotenv
import google.generativeai as genai

# Load .env and configure Gemini
load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY")
genai.configure(api_key=API_KEY)

# Optional PDF extraction libraries. We'll try pdfplumber first, then PyPDF2.
try:
    import pdfplumber
    _PDF_LIB = "pdfplumber"
except Exception:
    try:
        from PyPDF2 import PdfReader
        _PDF_LIB = "pypdf2"
    except Exception:
        _PDF_LIB = None

logging.basicConfig(level=logging.INFO)


# ---------------------------------------------------
# 1. REMOVE PERSONAL IDENTIFIERS BEFORE SENDING TO LLM
# ---------------------------------------------------

def sanitize_cv(cv_text: str) -> str:
    cv_text = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.\w+", "[email_removed]", cv_text)
    cv_text = re.sub(r"\+?\d[\d\-\s]{7,}\d", "[phone_removed]", cv_text)
    cv_text = re.sub(r"\b(Male|Female|Gender|Nationality|DOB|Marital|Address|Citizen)\b.*",
                     "[sensitive_removed]", cv_text, flags=re.I)

    # ❗ Removed name masking to preserve first name
    # cv_text = re.sub(r"[A-Z][a-z]+\s[A-Z][a-z]+", "[name_removed]", cv_text)

    return cv_text



# ---------------------------------------------------
# 2. GEMINI SUMMARISER (Bias-Reduced)
# ---------------------------------------------------

SUMMARY_PROMPT = """
Extract ONLY job-relevant, non-sensitive information from the CV.
Remove all personal identifiers such as names, age, gender, marital status, nationality, email, phone, address.
Return JSON in EXACTLY this format:

{
    "first_name": "...",
    "top_skills": ["..."],
    "experience_highlights": ["..."],
    "domain": "...",
    "oss_projects": ["..."],
    "role_seniority": "mid"
}

CV CONTENT:
------------
{cv}
------------
"""

async def extract_profile_async(cv_text: str) -> Dict[str, Any]:
    """
    Parallel-safe LLM call using asyncio + Gemini
    """
    model = genai.GenerativeModel("gemini-2.5-flash")

    loop = asyncio.get_event_loop()
    # SUMMARY_PROMPT contains literal JSON braces; using str.format() raises
    # KeyError for those braces. Replace only the `{cv}` placeholder instead.
    prompt = SUMMARY_PROMPT.replace("{cv}", cv_text)

    try:
        response = await loop.run_in_executor(
            None,
            lambda: model.generate_content(
                prompt,
                generation_config=genai.GenerationConfig(response_mime_type="application/json")
            )
        )

        raw = response.text
        try:
            parsed = json.loads(raw)
        except Exception:
            logging.warning("Failed to parse model JSON response; falling back to rule-based extraction")
            return fallback_profile(cv_text)

        # If first_name missing from model response, try to heuristically extract it
        if not parsed.get("first_name"):
            fn = extract_first_name(cv_text)
            if fn:
                parsed["first_name"] = fn

        # Return the parsed/new-format profile
        return parsed
    except Exception as e:
        logging.warning("LLM call failed: %s. Using fallback profile extraction.", str(e))
        return fallback_profile(cv_text)


def fallback_profile(cv_text: str) -> Dict[str, Any]:
    """Very small heuristic to extract a profile when LLM is unavailable.

    - title: first short line with words capitalized
    - skills: text after a 'Skills' header split by commas
    - experience_years: first integer followed by 'year' or 'yrs'
    """
    skills = []
    experience_years = 0
    title = ""

    # Title: use first non-empty line with <=6 words
    for line in cv_text.splitlines():
        s = line.strip()
        if not s:
            continue
        if 1 <= len(s.split()) <= 6 and any(c.isalpha() for c in s):
            title = s
            break

    # Skills block
    m = re.search(r"Skills[:\-]?\s*(.+)", cv_text, flags=re.IGNORECASE)
    if m:
        raw = m.group(1)
        # stop at next heading-like punctuation
        raw = re.split(r"\n|\r|\.|\\n", raw)[0]
        skills = [t.strip() for t in re.split(r",|;|\\|/", raw) if t.strip()]

    # Experience years
    m2 = re.search(r"(\d{1,2})\+?\s*(?:years|yrs|year)", cv_text, flags=re.IGNORECASE)
    if m2:
        try:
            experience_years = int(m2.group(1))
        except Exception:
            experience_years = 0

    seniority_hint = ""
    if experience_years >= 5:
        seniority_hint = "senior"
    elif experience_years >= 3:
        seniority_hint = "mid"
    elif experience_years > 0:
        seniority_hint = "junior"

    # Build the new-format profile the LLM is expected to produce, then return it.
    new_profile = {
        "first_name": "",
        "top_skills": skills,
        "experience_highlights": [],
        "domain": "",
        "oss_projects": [],
        "role_seniority": seniority_hint
    }

    # Fill experience_highlights with the title and a short summary if available
    # Avoid treating the name line as an experience highlight. If the title equals the
    # extracted first name (or starts with it), skip adding as a highlight.
    fn = extract_first_name(cv_text)
    if title:
        title_is_name = False
        if fn:
            # compare lowercased tokens
            t0 = title.split()[0].lower()
            if t0 == fn.lower():
                title_is_name = True
        if not title_is_name:
            new_profile["experience_highlights"].append(title)
    if experience_years:
        new_profile["experience_highlights"].append(f"{experience_years} years experience")

    # Extract action-oriented sentences as experience highlights (common verbs)
    verbs = r"\b(developed|built|implemented|designed|led|improved|created|deployed|trained|fine-tuned|managed|optimized|reduced|automated)\b"
    sentences = re.split(r"(?<=[\.\!\?])\s+", cv_text)
    highlights = []
    for s in sentences:
        if re.search(verbs, s, flags=re.IGNORECASE):
            short = s.strip()
            if 30 < len(short) <= 300 and short not in new_profile["experience_highlights"]:
                highlights.append(short)
            elif len(short) <= 30 and short not in new_profile["experience_highlights"]:
                # short phrase could still be meaningful
                highlights.append(short)
        if len(highlights) >= 3:
            break

    for h in highlights:
        if h not in new_profile["experience_highlights"]:
            new_profile["experience_highlights"].append(h)

    # Try to extract a few experience highlights from an 'Experience' section
    exp_section = None
    m_exp = re.search(r"Experience[:\-\n]+([\s\S]{20,400}?)\n\n", cv_text, flags=re.IGNORECASE)
    if m_exp:
        exp_section = m_exp.group(1)
    else:
        # fallback: look for lines under headings like 'Work Experience' or 'Professional Experience'
        m_exp2 = re.search(r"(Work Experience|Professional Experience|Experience)[:\-\n]+([\s\S]{20,400}?)\n\n", cv_text, flags=re.IGNORECASE)
        if m_exp2:
            exp_section = m_exp2.group(2)

    if exp_section:
        # grab the first 3 non-empty lines as highlights
        lines = [l.strip() for l in re.split(r"\n|\r", exp_section) if l.strip()]
        for ln in lines[:3]:
            if ln not in new_profile["experience_highlights"]:
                new_profile["experience_highlights"].append(ln)

    # Domain / Industry extraction via simple heuristics
    m_dom = re.search(r"\b(Domain|Industry|Sector)[:\-]?\s*([A-Za-z0-9 &]+)", cv_text, flags=re.IGNORECASE)
    if m_dom:
        new_profile["domain"] = m_dom.group(2).strip()

    # OSS / Projects detection: look for GitHub/GitLab or Projects header
    oss = []
    for m in re.finditer(r"(https?://(?:www\.)?(?:github|gitlab)\.com/[A-Za-z0-9_\-./]+)", cv_text, flags=re.IGNORECASE):
        oss.append(m.group(1))

    if not oss:
        m_proj = re.search(r"Projects?[:\-]\s*([\s\S]{1,200}?)\n\n", cv_text, flags=re.IGNORECASE)
        if m_proj:
            rawp = m_proj.group(1)
            # split by commas or newlines
            cand = [p.strip() for p in re.split(r",|\n|;", rawp) if p.strip()]
            oss.extend(cand[:5])

    new_profile["oss_projects"] = oss
    # Try to ensure experience_highlights is never empty: fallback to the first non-empty
    # line that isn't a bare name or contact label.
    if not new_profile["experience_highlights"]:
        for line in cv_text.splitlines():
            s = line.strip()
            if not s:
                continue
            if re.search(r"^(Email|Phone|Address|Name)[:\s]", s, flags=re.I):
                continue
            # skip names
            if fn and s.lower().startswith(fn.lower()):
                continue
            # use this as a minimal highlight
            new_profile["experience_highlights"].append(s)
            break

    # Try to heuristically extract a first name from the CV text
    fn = extract_first_name(cv_text)
    if fn:
        new_profile["first_name"] = fn

    return new_profile


def extract_first_name(cv_text: str) -> str:
    """Heuristic extraction of a candidate's first name from CV text.

    Attempts (in order):
    - Lines like 'Name: First Last'
    - First non-empty line if it looks like a name
    - LinkedIn/email username (if present) — but emails are removed by sanitize, so this is secondary
    """
    if not cv_text:
        return ""

    # 1) Name: pattern
    m = re.search(r"\bName[:\-]?\s*([A-Z][a-zA-Z'-]+)", cv_text)
    if m:
        return m.group(1).strip().title()

    # 2) First non-empty line that looks like a name
    for line in cv_text.splitlines():
        s = line.strip()
        if not s:
            continue
        # skip common headings
        if re.search(r"resume|curriculum vitae|cv", s, flags=re.I):
            continue
        # skip lines that are clearly labels like 'Email:' or 'Phone:'
        if re.search(r"^\w+[:@]", s):
            continue
        # consider this line if it's 1-4 words composed of letters
        parts = re.split(r"\s+", s)
        if 1 <= len(parts) <= 4 and all(re.fullmatch(r"[A-Za-z'-]+", p) for p in parts):
            return parts[0].title()
        # if the line is ALL CAPS and contains words, take first word
        if s.isupper():
            parts = re.split(r"\s+", s)
            if parts and parts[0].upper() not in ("CV", "RESUME"):
                return parts[0].title()

    return ""


# ---------------------------------------------------
# 3. RULE-BASED SCORING FUNCTIONS
# ---------------------------------------------------

def compute_skill_score(candidate_skills: List[str], core_skills: List[str], candidate_text: str = ""):
    """
    Compute skill match score.

    Matching logic (robust):
    - First try exact token matches against `candidate_skills` (case-insensitive).
    - If not matched there, try substring search for each core skill inside `candidate_text`.
    Returns (score, matched_list, missing_list) where matched/missing are in the same order as core_skills.
    """
    candidate_lower = [s.lower() for s in candidate_skills]
    core_lower = [s.lower() for s in core_skills]
    text_lower = candidate_text.lower() if candidate_text else ""

    matched = []
    missing = []

    for orig_core, core in zip(core_skills, core_lower):
        is_matched = False
        # exact-token or token-contained-in-token match
        for c in candidate_lower:
            if core == c or core in c or c in core:
                is_matched = True
                break

        # fallback: substring search in entire CV text
        if not is_matched and text_lower:
            if core in text_lower:
                is_matched = True

        if is_matched:
            matched.append(orig_core.strip())
        else:
            missing.append(orig_core.strip())

    score = len(matched) / len(core_lower) if core_lower else 0.0
    return score, matched, missing


def compute_title_score(candidate_title: str, main_title: str, related_titles: List[str]):
    c = candidate_title.lower().strip()
    if c == main_title.lower().strip():
        return 1.0
    if c in [t.lower().strip() for t in related_titles]:
        return 0.8
    return 0.0


def compute_seniority_score(candidate_years: int, refined_role: Dict[str, Any]):
    # Accept multiple possible key names produced by different agents
    if isinstance(refined_role, str):
        level = refined_role.lower()
    else:
        level = (
            refined_role.get("seniority_level") or
            refined_role.get("seniority") or
            refined_role.get("role_seniority") or
            refined_role.get("seniority_hint") or
            ""
        )
        level = (level or "").lower()

    if "junior" in level and candidate_years < 3:
        return 1.0
    if "mid" in level and 3 <= candidate_years < 6:
        return 1.0
    if "senior" in level and candidate_years >= 5:
        return 1.0

    # If no clear match, give a neutral score so skills can dominate
    return 0.5


def compute_tech_depth_score(candidate_skills: List[str], keywords: List[str]):
    c = [s.lower() for s in candidate_skills]
    k = [s.lower() for s in keywords]
    hits = len([x for x in k if x in c])
    return min(hits / max(len(k), 1), 1.0)


# ---------------------------------------------------
# 4. PARALLEL CV PROCESSOR
# ---------------------------------------------------

async def process_single_cv(cv_path: str, refined_role: Dict[str, Any], sourcing_map: Dict[str, Any]):
    # Read text from .txt or extract from .pdf
    raw_cv = ""
    lower = cv_path.lower()
    if lower.endswith('.txt'):
        with open(cv_path, "r", encoding="utf-8", errors="ignore") as f:
            raw_cv = f.read()
    elif lower.endswith('.pdf'):
        if _PDF_LIB == "pdfplumber":
            try:
                with pdfplumber.open(cv_path) as pdf:
                    pages = [p.extract_text() or "" for p in pdf.pages]
                    raw_cv = "\n".join(pages)
            except Exception as e:
                logging.warning(f"Failed to extract PDF via pdfplumber: {cv_path} -- {e}")
        elif _PDF_LIB == "pypdf2":
            try:
                reader = PdfReader(cv_path)
                texts = []
                for p in reader.pages:
                    try:
                        texts.append(p.extract_text() or "")
                    except Exception:
                        texts.append("")
                raw_cv = "\n".join(texts)
            except Exception as e:
                logging.warning(f"Failed to extract PDF via PyPDF2: {cv_path} -- {e}")
        else:
            logging.warning("No PDF extraction library available (install pdfplumber or PyPDF2). Skipping PDF: %s", cv_path)
    else:
        logging.warning("Unsupported file type, skipping: %s", cv_path)

    if not raw_cv:
        # Return a minimal record so script can continue; score 0
        return {
            "cv_name": os.path.basename(cv_path),
            "score": 0.0,
            "matched": [],
            "missing": []
        }

    # Step 1 — Sanitize
    clean = sanitize_cv(raw_cv)

    # Step 2 — Summarise via Gemini (Async)
    # The extractor now returns the new-format profile with keys like
    # `top_skills`, `experience_highlights`, `role_seniority`, etc.
    profile = await extract_profile_async(clean)

    # Normalize new-format profile into variables expected by the scorer
    # Keep backwards compatibility: accept older keys if present.
    # Use only evaluation-relevant profile fields. Remove noisy/duplicative keys like `top_skills` or `role_seniority`.
    # Keep: first_name, experience_highlights, domain, oss_projects
    experience_highlights = profile.get("experience_highlights") or profile.get("key_achievements") or []
    domain = profile.get("domain") or ""
    oss_projects = profile.get("oss_projects") or []
    first_name = profile.get("first_name") or extract_first_name(clean)

    # Derive values for legacy scoring functions
    candidate_title = ""
    if experience_highlights:
        # use the first highlight as a rough title/summary
        candidate_title = experience_highlights[0]

    # attempt to parse years from experience_highlights text
    exp_text = " ".join(experience_highlights) if isinstance(experience_highlights, (list, tuple)) else str(experience_highlights)
    m2 = re.search(r"(\d{1,2})\+?\s*(?:years|yrs|year)", exp_text, flags=re.IGNORECASE)
    experience_years = 0
    if m2:
        try:
            experience_years = int(m2.group(1))
        except Exception:
            experience_years = 0

    # Step 3 — Score using your deterministic functions
    # Be tolerant to different refined_role schemas (role_refinement.py vs manual input)
    core = refined_role.get("core_skills") or refined_role.get("coreSkills") or refined_role.get("core", [])
    main_title = refined_role.get("main_title") or refined_role.get("mainTitle") or refined_role.get("title") or ""
    related_titles = (
        refined_role.get("related_titles")
        or refined_role.get("alternate_titles")
        or refined_role.get("alternate_titles")
        or []
    )
    keywords = (
        (sourcing_map.get("sourcing_toolkit") or {}).get("keywords")
        or sourcing_map.get("keywords")
        or []
    )

    # Ensure lists are well-formed
    if not isinstance(core, list):
        core = [s.strip() for s in str(core).split(",") if s.strip()]
    if not isinstance(related_titles, list):
        related_titles = [t.strip() for t in str(related_titles).split(",") if t.strip()]
    if not isinstance(keywords, list):
        keywords = [k.strip() for k in str(keywords).split(",") if k.strip()]

    # Candidate skills used for matching (keep local for scoring)
    candidate_skills = profile.get("top_skills") or profile.get("skills") or []

    # Use both the extracted skills list and the full sanitized CV text for matching
    skill_score, matched_core, missing_core = compute_skill_score(candidate_skills, core, candidate_text=clean)
    title_score = compute_title_score(candidate_title, main_title, related_titles)
    seniority_score = compute_seniority_score(experience_years, refined_role)
    tech_score = compute_tech_depth_score(candidate_skills, keywords)

    # Prioritize skill matches while still rewarding technical depth and reasonable seniority
    final_score = (
        skill_score * 0.6 +   # most important
        tech_score * 0.2 +    # technical depth / keywords
        seniority_score * 0.1 +
        title_score * 0.1
    ) * 100

    # Clean and prioritise experience highlights to focus on Projects and Work experience
    cleaned_highlights: List[str] = []
    proj_keywords = re.compile(r"\b(project|projects|github|portfolio|freelance|personal project|open[- ]source)\b", flags=re.I)

    for h in (experience_highlights or []):
        if not h:
            continue
        # skip raw skills blocks
        if re.search(r"^\s*Skills\b", h, flags=re.I):
            # try to extract following project/experience lines if present
            parts = re.split(r"Experience\b", h, flags=re.I)
            if len(parts) > 1:
                cand = parts[1].strip()
            else:
                continue
        else:
            cand = h.strip()

        # split large blocks into lines and pick lines that look like project/work items
        lines = [ln.strip() for ln in re.split(r"\n|\r|\u2022|\u2023|\-|•", cand) if ln.strip()]
        for ln in lines:
            if len(cleaned_highlights) >= 6:
                break
            # prefer lines mentioning project-related keywords or action verbs
            if proj_keywords.search(ln) or re.search(r"\b(built|developed|implemented|designed|deployed|contributed|trained|fine-tuned)\b", ln, flags=re.I):
                # avoid adding name-only lines
                if first_name and ln.lower().startswith(first_name.lower()):
                    continue
                if ln not in cleaned_highlights:
                    cleaned_highlights.append(ln)
        if len(cleaned_highlights) >= 6:
            break

    # Add OSS/project URLs or project titles if not already present
    for p in oss_projects:
        short = p.strip()
        if short and short not in cleaned_highlights:
            cleaned_highlights.append(short)
        if len(cleaned_highlights) >= 6:
            break

    # Final fallback: if still empty, use existing experience_highlights but prune name/skills headers
    if not cleaned_highlights:
        for h in experience_highlights:
            if not h:
                continue
            if first_name and h.strip().lower().startswith(first_name.lower()):
                continue
            if re.search(r"^\s*Skills\b", h, flags=re.I):
                continue
            cleaned_highlights.append(h.strip())
            if len(cleaned_highlights) >= 4:
                break

    # Build a compact profile suitable for downstream evaluation
    compact_profile = {
        "first_name": first_name,
        "top_skills": candidate_skills,
        "experience_highlights": cleaned_highlights,
        "domain": domain,
        "oss_projects": oss_projects,
        # include missing core skills in the profile for display/analysis
        "missing_skills": missing_core,
        # preserve any role_seniority if the LLM provided it (optional)
        "role_seniority": profile.get("role_seniority") or profile.get("seniority") or profile.get("role_level") or ""
    }

    return {
        "cv_name": os.path.basename(cv_path),
        "score": round(final_score, 2),
        # `matched` exposed to callers should be the candidate's skill list;
        # scoring uses `matched_core`/`missing_core` internally.
        "matched": candidate_skills,
        "missing": missing_core,
        "profile": compact_profile
    }


# ---------------------------------------------------
# 5. PARALLEL SCREENING WRAPPER
# ---------------------------------------------------

async def screen_and_rank_parallel(refined_role: Dict[str, Any], sourcing_map: Dict[str, Any], cv_folder:  str = None):
    # Determine the default CVs folder relative to this script if none provided
    if cv_folder is None:
        script_dir = os.path.dirname(os.path.abspath(__file__))
        agents_dir = os.path.abspath(os.path.join(script_dir, ".."))
        cv_folder = os.path.join(agents_dir, "CVs")

    if not os.path.isdir(cv_folder):
        raise FileNotFoundError(f"CV folder not found: {cv_folder}")

    tasks = []
    for file in os.listdir(cv_folder):
        if file.lower().endswith(('.txt', '.pdf')):
            cv_path = os.path.join(cv_folder, file)
            logging.info("Found CV: %s", cv_path)
            tasks.append(process_single_cv(cv_path, refined_role, sourcing_map))

    results = await asyncio.gather(*tasks) if tasks else []
    return sorted(results, key=lambda x: x["score"], reverse=True)


# ---------------------------------------------------
# 6. CHATBOT INTERFACE (CLI)
# ---------------------------------------------------

def chatbot_runner():
    print("\n🟢 CV Screening Chatbot (Gemini Version)")
    print("Provide role information to evaluate CVs.\n")

    main_title = input("Main Title (e.g., Machine Learning Engineer): ").strip()
    related_titles = input("Related Titles (comma-separated): ").split(",")
    core_skills = input("Core Skills (comma-separated): ").split(",")
    seniority_level = input("Seniority (junior/mid/senior): ").strip()
    keywords = input("Keywords for scoring (comma-separated): ").split(",")

    refined_role = {
        "main_title": main_title,
        "related_titles": [t.strip() for t in related_titles],
        "core_skills": [s.strip() for s in core_skills],
        "seniority_level": seniority_level
    }

    sourcing_map = {
        "sourcing_toolkit": {
            "keywords": [k.strip() for k in keywords]
        }
    }

    # Dynamically resolve the CVs folder relative to this script
    script_dir = os.path.dirname(os.path.abspath(__file__))
    default_cv_dir = os.path.join(os.path.dirname(script_dir), "CVs")

    print("\n🔄 Screening CVs...\n")
    print(f"Using CV folder: {default_cv_dir}")

    ranked = asyncio.run(screen_and_rank_parallel(refined_role, sourcing_map, default_cv_dir))

    print("=== FINAL RANKING ===\n")
    for r in ranked:
        print("-" * 40)
        print(f"📄 {r['cv_name']}")
        print(f"⭐ Score: {r['score']}")
        profile = r.get('profile', {}) or {}
        # Ensure output ordering for readability
        display = {
            "first_name": profile.get("first_name", ""),
            "top_skills": profile.get("top_skills", []),
            "experience_highlights": profile.get("experience_highlights", []),  
            "domain": profile.get("domain", ""),
            "oss_projects": profile.get("oss_projects", []),
            "missing_skills": profile.get("missing_skills", []),
            "role_seniority": profile.get("role_seniority", "")
        }
        try:
            print(json.dumps(display, indent=2, ensure_ascii=False))
        except Exception:
            print(display)
        print()


# ---------------------------------------------------
# 7. RUN DIRECTLY
# ---------------------------------------------------

if __name__ == "__main__":
    chatbot_runner()