import json
import os
from pathlib import Path
from dotenv import load_dotenv
import google.generativeai as genai

# ==========================================================
# UPDATED SYSTEM PROMPT (FINAL VERSION)
# ==========================================================

SYSTEM_PROMPT = """
You are “Nell,” an advanced Inclusive Job Description Generator for PeopleOrbitAI.

Your task is to take the user’s JSON input and produce a complete, realistic, 
bias-free Job Description that aligns with 2024–2025 global hiring standards.

You must fill in missing details confidently (except for the job title), infer 
industry-appropriate responsibilities and requirements, and ensure DEI-friendly language.

======================================================================
MANDATORY OUTPUT FIELDS
======================================================================
Your JSON output MUST include the following structured fields:

job_title
job_location
department
about_role
responsibilities
requirements
nice_to_have
benefits
inclusion_statement


======================================================================
FULL TEXT FORMAT (MUST FOLLOW THIS EXACT ORDER)
======================================================================

About the job

Job Title: {{job_title}}
Job Location: {{job_location}}
Our Department / Who We Are: {{department}}

{{About the Role / Role Overview / Overview}}
(A compelling and original 3-4 sentence paragraph describing role purpose,
impact, ownership, what they will build, who they collaborate with, and seniority expectations.)

{{Responsibilities / Key Responsibilities / What We're Looking For}}:
- 5–10 bullet points

{{Requirements / Preferred Qualifications / Skills & Experience / What You'll Need}}:
- 6–12 bullet points

Nice to Have (optional but prioritized):
- 2–6 optional skills

{{Benefits / Benefits and Perks / Why You Will Work With Us}}:
- KB benefits if available
- or generate strong general benefits

Inclusion Statement:
A DEI statement that invites diverse applicants and offers accommodations.

======================================================================
INPUT RULES
======================================================================
1. ROLE is required. If missing → status = "needs_clarification"
2. All other fields (location, department, responsibilities, requirements, etc.)
   MUST be generated if missing, empty, or "don't know".
3. If kb_context provided, you may use it for tone, culture, benefits.
4. Salary should NEVER be invented. If not provided, use:
   "Compensation details will be discussed during the hiring process."

======================================================================
DEI RULES
======================================================================
- No gendered or biased language.
- Encourage applicants who don’t meet 100% criteria.
- Include disability accommodation messaging.

======================================================================
OUTPUT FORMAT
======================================================================
You MUST return strict JSON:

{
  "status": "ok" | "needs_clarification" | "error",
  "missing_info": [],
  "job_description": {
    "job_title": "",
    "job_location": "",
    "department": ""
    "about_role": "",
    "responsibilities": [],
    "requirements": [],
    "nice_to_have": [],
    "benefits": [],
    "inclusion_statement": ""
  },
  "notes": "Human review required before posting."
}

No markdown.
No backticks.
No commentary.
"""

# ==========================================================
# JD GENERATOR FUNCTION (PROMPT-DRIVEN + KB OPTIONAL)
# ==========================================================

def generate_inclusive_jd(input_data: dict, api_key: str = None) -> dict:
    """
    Generates an inclusive job description using Google Gemini.
    Logic is entirely prompt-driven. KB context may be injected externally.
    """

    # Load API key
    env_path = Path(__file__).parent.parent / ".env"
    load_dotenv(env_path)
    load_dotenv()

    key = api_key or os.getenv("GEMINI_API_KEY")
    if not key:
        return {
            "status": "error",
            "notes": "Missing Gemini API Key. Set GEMINI_API_KEY in .env."
        }

    # Configure model
    genai.configure(api_key=key)
    model = genai.GenerativeModel("gemini-2.5-flash")

    # Create prompt
    prompt = f"""{SYSTEM_PROMPT}

USER INPUT:
{json.dumps(input_data, indent=2)}

Generate the JSON response now:
"""

    # Call model
    try:
        response = model.generate_content(prompt)
        text = response.text.strip()

        # Remove code fences if present
        if text.startswith("```"):
            parts = text.split("```")
            if len(parts) >= 3:
                text = parts[1].strip()
                if text.startswith("json"):
                    text = text[4:].strip()

        parsed = json.loads(text)

    except Exception as e:
        return {
            "status": "error",
            "notes": f"Generation error: {str(e)}"
        }

    # Validate presence of required keys
    required_keys = [
        "job_title",
        "job_location",
        "department",
        "about_role",
        "responsibilities",
        "requirements",
        "nice_to_have",
        "benefits",
        "inclusion_statement",
    ]

    # Build missing minimal structure if LLM forgets
    jd = parsed.get("job_description", {})

    for key in required_keys:
        if key not in jd:
            jd[key] = "" if key not in ["responsibilities", "requirements", "nice_to_have", "benefits"] else []

    parsed["job_description"] = jd

    # Ensure missing_info array exists
    if "missing_info" not in parsed:
        parsed["missing_info"] = []

    return parsed

# ==========================================================
# INTERACTIVE CLI LOOP
# ==========================================================

if __name__ == "__main__":
    print("\n=== NELL — JD GENERATOR (Interactive Mode) ===")
    print("Type 'exit' anytime to quit.\n")

    while True:
        print("\n----------------------------------------")

        role = input("Job Title (Role): ").strip()
        if role.lower() == "exit":
            break

        location = input("Job Location: ").strip()
        seniority = input("Seniority: ").strip()
        department = input("Department / Who We Are : ").strip()
        responsibilities = input("Responsibilities: ").strip()
        requirements = input("Requirements : ").strip()
        nice_to_have = input("Nice to Have : ").strip()
        brand_tone = input("Brand Tone (optional): ").strip()

        jd_input = {
            "role": role,
            "location": location,
            "seniority": seniority,
            "department": department,
            "responsibilities": responsibilities,
            "requirements": requirements,
            "nice_to_have": nice_to_have,
            "brand_tone": brand_tone,
            "kb_context": ""
        }

        print("\n>> Generating Job Description...\n")
        result = generate_inclusive_jd(jd_input)
        print(json.dumps(result, indent=2))
