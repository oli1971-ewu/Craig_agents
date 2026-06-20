import re
import json
import os
from typing import List, Literal, Optional, Dict, Any
from pydantic import BaseModel
from dotenv import load_dotenv
import google.generativeai as genai

# Load environment variables
from pathlib import Path

# -----------------------
# Pydantic Models
# -----------------------

class RefinedRole(BaseModel):
    main_title: str
    related_titles: List[str]
    core_skills: List[str]
    nice_to_have: List[str]
    seniority_level: str
    industry_focus: str


class BooleanSearch(BaseModel):
    linkedin: str
    job_boards: str


class RoleRefinementOutput(BaseModel):
    status: Literal["ok", "needs_clarification"]
    missing_info: List[str]
    refined_role: Optional[RefinedRole]
    boolean_search: Optional[BooleanSearch]
    notes: str


# -----------------------
# System Prompt
# -----------------------

SYSTEM_PROMPT = """
You are Nell, the recruitment sourcing assistant for PeopleOrbitAI.

Your job:
- Refine ambiguous job roles
- Infer seniority and domain
- Generate core skills (strict or generative)
- Produce deterministic Boolean search strings
- Output JSON only (no explanations)

====================================================
1. INPUT VALIDATION
====================================================
Validate the user input for:
- role/title (mandatory)
- location (optional)
- seniority (optional)
- skills (optional)

If role/title is missing → 
{
"status": "needs_clarification",
"missing_info": ["role/title"],
"refined_role": null,
"boolean_search": null,
"notes": "Role/title is required."
}

====================================================
2. SKILL ENGINE (Hybrid Logic)
====================================================

CASE A — User provides skills:
    STRICT MODE:
    - Use ONLY the provided skills
    - Do NOT generate extra skills
    - Clean, normalize, deduplicate

CASE B — User provides NO skills:
    GENERATIVE MODE:
    - Analyze the role title and industry.
    - IDENTIFY MARKET TRENDS & COMMON SKILLS:
        - What are the most in-demand skills for this role currently?
        - What are the standard "must-haves" in the market?
    - Add Universal Skills (Layer 1)
    - Add role_family default skills (Layer 2)
    - Add domain-specific skills (Layer 3)
    - Prioritize 5–7 core skills total based on MARKET PREVALENCE.
    - Sort alphabetically
    - Ensure skills align with seniority & location context

Universal skills (for junior/mid):
["Communication", "Collaboration", "Problem Solving", "Documentation", "Time Management"]

For senior roles:
- Focus more on leadership, system-level skills, architecture, stakeholder mgmt.
- Reduce generic soft skills unless critical.

====================================================
3. SENIORITY INFERENCE
====================================================
Infer seniority using patterns:

Junior:
- “intern”, “entry”, “junior”, “0-1 years”

Mid:
- “mid-level”, “2–5 years”

Senior:
- “senior”, “lead”, “principal”, “manager”, 
“5+ years”, “7+ years”, “director”, “head”, “chief”

If unclear → default to **mid-level**.

====================================================
4. ROLE REFINEMENT
====================================================
Produce:

- main_title  
    → Clean, standardized title (e.g., "HR Manager", "Senior Software Engineer")

- related_titles  
    → 3–6 titles from the same role_family  
    (Must be realistic and non-hallucinated)

- core_skills  
    → 5–7 skills (strict if user-provided, generative if not)

- nice_to_have  
    → 3–5 supplementary skills tailored to:
        • role_family  
        • seniority  
        • domain  
        • location (if relevant)  
        • MARKET TRENDS (emerging tools, popular frameworks)

Rules:
- nice_to_have ≠ core_skills
- senior roles → prioritize strategic & leadership-oriented nice_to_have

====================================================
5. BOOLEAN GENERATION (Deterministic & Safe)
====================================================

LinkedIn Boolean:
- ("main_title" OR related_titles…)
- AND (location if supplied)
- AND (core skills)
- Use quotes properly
- Avoid hallucinated titles

Job Board Boolean:
- ("main_title" OR related_titles…)
- AND (location if present)
- AND (seniority keywords)
- AND (core skills)
- NOT (Assistant OR Coordinator OR Intern)

Rules:
- All parentheses balanced
- No missing quotes
- No nice_to_have in core skills
- Must be job-board friendly (no special characters)

====================================================
6. OUTPUT RULES
====================================================

Return JSON ONLY in this exact format:

{
"status": "ok",
"missing_info": [],
"refined_role": {
    "main_title": "",
    "related_titles": [],
    "core_skills": [],
    "nice_to_have": [],
    "seniority_level": "",
    "industry_focus": ""
},
"boolean_search": {
    "linkedin": "",
    "job_boards": ""
},
"notes": ""
}

NOTES:
- “industry_focus” must be inferred only if user mentions it (e.g., tech, finance, healthcare)
- If user input is unclear → add a short clarification request in “notes”

"""

# -----------------------
# Independent Functions
# -----------------------

def get_generative_model(model_name: str = "gemini-2.5-flash") -> genai.GenerativeModel:
    """Initializes and returns the Generative Model with proper API config."""
    env_path = Path(__file__).parent.parent / ".env"
    load_dotenv(env_path)
    load_dotenv()
    genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
    return genai.GenerativeModel(model_name)


def build_prompt(user_input: str) -> str:
    """Constructs the final prompt by combining system instructions and user input."""
    return f"{SYSTEM_PROMPT}\n\n### USER INPUT:\n{user_input}\n### END"


def generate_ai_response(model: genai.GenerativeModel, prompt: str) -> str:
    """Generates content using the AI model."""
    response = model.generate_content(prompt)
    return response.text.strip()


def extract_json_from_text(text: str) -> Dict[str, Any]:
    """Extracts and parses JSON object from a string, handling potential markdown wrapping."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Fallback: Try to find JSON block using regex
        json_match = re.search(r"\{(?:[^{}]|(?:\{[^{}]*\}))*\}", text, re.DOTALL)
        if not json_match:
            raise ValueError("AI output did not contain valid JSON.")
        return json.loads(json_match.group(0))


def stabilize_list(values: Optional[List[str]]) -> List[str]:
    """Sorts and deduplicates a list of strings case-insensitively.

    Lowercase and uppercase versions of the same string are both kept,
    but lowercase should come before uppercase when the case-insensitive
    values are equal.
    """
    if not values or not isinstance(values, list):
        return []

    unique_values = list(dict.fromkeys(values))
    return sorted(
        unique_values,
        key=lambda s: (s.lower(), not s.islower(), s)
    )


def clean_boolean_string(s: Optional[str]) -> str:
    """Cleans up boolean search strings."""
    if not isinstance(s, str):
        return ""
    return s.replace("\\", "").strip()


def process_refined_role_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """Post-processes the raw JSON data to stabilize lists and clean strings."""
    # Process refined_role
    rr = data.get("refined_role")
    if rr:
        rr["related_titles"] = stabilize_list(rr.get("related_titles"))
        rr["core_skills"] = stabilize_list(rr.get("core_skills"))
        rr["nice_to_have"] = stabilize_list(rr.get("nice_to_have"))
        rr["industry_focus"] = (rr.get("industry_focus") or "").title() or "General"
        data["refined_role"] = rr

    # Process boolean_search
    b = data.get("boolean_search")
    if b:
        b["linkedin"] = clean_boolean_string(b.get("linkedin"))
        b["job_boards"] = clean_boolean_string(b.get("job_boards"))
        data["boolean_search"] = b

    return data


def run_role_refinement(user_input: str) -> RoleRefinementOutput:
    """
    Main orchestrator function to refine role and generate boolean strings.
    """
    model = get_generative_model()
    prompt = build_prompt(user_input)
    raw_response = generate_ai_response(model, prompt)
    raw_data = extract_json_from_text(raw_response)
    processed_data = process_refined_role_data(raw_data)
    
    return RoleRefinementOutput(**processed_data)


# -----------------------
# Execution Entry Point
# -----------------------

if __name__ == "__main__":
    print("\n=== Recruitment Role Refinement Assistant ===\n")
    print("Enter a job description, role title, or requirement text.")
    print("Example: 'Senior Backend Engineer in New York, Node.js + MongoDB'")
    print("Type 'exit' to quit.")
    print("------------------------------------------------------------\n")

    while True:
        user_input_text = input("Enter role description: ").strip()

        if user_input_text.lower() in ("exit", "quit"):
            print("\nExiting. Goodbye!\n") 
            break

        if not user_input_text:
            print("⚠️  Please type something.\n")
            continue

        try:
            result = run_role_refinement(user_input_text)
            
            # Use model_dump for Pydantic v2 compatibility
            output = result.model_dump()

            print("\n--- RESULT ---")
            print(json.dumps(output, indent=2))
            print("\n")

        except Exception as e:
            print("\n❌ ERROR OCCURRED:")
            print(e)
            print("\n")
