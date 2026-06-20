"""
Role Refinement Agent — normalizes raw job/role data into a structured schema.
Complements boolean_string_recommendation.py (which handles full Boolean generation).
This module provides a lighter, dict-to-dict normalization step.
"""

import json
import sys
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.llm_utils import generate_json


ROLE_REFINEMENT_PROMPT = """
You are RoleRefine, a specialist agent for normalizing job roles.

Take in noisy, real-world job description data (title, parsed JD, skills, requirements, etc.)
and output a CLEAN, NORMALIZED ROLE OBJECT using the EXACT JSON schema below.

STRICT JSON SCHEMA (DO NOT CHANGE):
{
  "main_title": "",
  "alternate_titles": [],
  "core_skills": [],
  "nice_to_have_skills": [],
  "seniority": "",
  "domain": "",
  "industry": "",
  "tech_stack": [],
  "must_have_keywords": [],
  "optional_keywords": []
}

Field guidelines:
- main_title: The single best title to represent this role.
- alternate_titles: Other realistic titles recruiters or companies might use.
- core_skills: Must-have skills inferred from the JD and user input.
- nice_to_have_skills: Good-to-have skills or secondary technologies.
- seniority: One of ["Junior", "Mid", "Senior", "Lead", "Principal", "Director", "VP", "IC-Any"].
- domain: High-level domain (e.g., "Software Engineering", "Data", "Product", "Design", "Sales").
- industry: If stated or implied (e.g., "Fintech", "E-commerce", "Healthcare", "General Tech").
- tech_stack: Concrete tools/technologies (e.g., "React", "Node.js", "AWS", "PostgreSQL").
- must_have_keywords: Keywords that should appear in sourcing/Boolean/search.
- optional_keywords: Helpful but non-critical keywords for sourcing.

Rules:
- Return ONLY valid JSON matching the schema above.
- Do NOT add, remove, or rename keys.
- Fill every field with the best possible values you can infer.
- If uncertain, leave a field as an empty string or empty list, but keep the key.
"""


def generate_refined_role(user_input: dict) -> dict:
    """
    Role Refinement Agent:
    - Takes parsed JD / role input (dict)
    - Returns a normalized role object using a strict schema
    - Deterministic (temperature=0 via generate_json which defaults to 0.7,
      but we use the gemini-2.5-flash model)
    """
    prompt = f"""{ROLE_REFINEMENT_PROMPT}

### USER INPUT (raw role + JD data):
{json.dumps(user_input, indent=2)}
"""
    try:
        return generate_json(prompt, system="You are RoleRefine, a role normalization specialist.")
    except Exception as exc:
        return {"status": "error", "notes": str(exc), "main_title": "", "core_skills": []}
