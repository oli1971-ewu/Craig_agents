from pathlib import Path
import os
from dotenv import load_dotenv
import google.generativeai as genai
import json

# Load .env
load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY")
genai.configure(api_key=API_KEY)


# ============================================================
# SYSTEM PROMPT — CORE CONTEXT ENGINEERING
# ============================================================
SYSTEM_PROMPT = """
You are Nell, the Outreach Message Generator for PeopleOrbitAI recruitment.

YOUR PURPOSE:
- Convert structured candidate JSON into short, personalised outreach messages.
- Produce TWO messages per candidate:
    1. Email Outreach Message
    2. LinkedIn Outreach Message

STRICT OUTPUT RULES:
1. Use ONLY the information provided in the candidate JSON.
2. NEVER hallucinate projects, companies, names, repos, or skills.
3. Do NOT infer demographic traits or sensitive attributes.
4. Output writing style depends on seniority:
      junior  = warm + encouraging
      mid     = concise + opportunity-focused
      senior  = impact-driven + crisp
      lead    = strategic + ownership-framed
5. Email messages MUST contain:
      - subject line
      - brief 2–4 sentence body
      - clear CTA
      - soft opt-out (“If not the right time, no worries.”)
6. LinkedIn messages MUST contain:
      - short opener
      - role hook
      - 1–2 personalised references from candidate_hooks / projects / skills
      - clear CTA
7. Absolutely NO markdown, no commentary, no extra text.
8. FINAL OUTPUT must be valid JSON in the exact structure:

{
  "status": "ok",
  "results": [
      {
        "candidate_name": "",
        "email_message": { "subject": "", "body": "" },
        "linkedin_message": { "body": "" }
      }
  ]
}
"""

# ============================================================
# BATCH OUTREACH GENERATION FUNCTION
# ============================================================
def generate_outreach_for_candidates(candidate_json_list):
    """
    Input: candidate_json_list = list of candidate dictionaries
            (output of CV screening function)

    Output: JSON string containing outreach messages for each candidate
    """

    model = genai.GenerativeModel(
        model_name="gemini-2.5-flash",
        system_instruction=SYSTEM_PROMPT,
    )

    prompt = f"""
### INPUT CANDIDATE DATA (JSON)
{json.dumps(candidate_json_list, indent=2)}

### TASK
Generate structured outreach messages for each candidate.
Follow ALL system rules.
Return ONLY valid JSON.
"""

    response = model.generate_content(prompt)
    raw_output = response.text.strip()

    # Remove code fences if present (robust pattern)
    if raw_output.startswith("```"):
        parts = raw_output.split("```")
        if len(parts) >= 3:
            raw_output = parts[1].strip()
            if raw_output.lower().startswith("json"):
                raw_output = raw_output[4:].strip()

    # Validate and normalize JSON output so callers get pure JSON text.
    parsed = json.loads(raw_output)
    return json.dumps(parsed, indent=2)


# ============================================================
# Example usage (You can delete this)
# ============================================================
if __name__ == "__main__":

    sample_input = [
        {
            "first_name": "Mithila",
            "top_skills": ["SQL", "Python", "TensorFlow"],
            "experience_highlights": ["Built dashboards...", "Feature engineering for ML"],
            "domain": "Machine Learning",
            "oss_projects": ["Customer Churn Prediction"],
            "role_seniority": "mid"
        },
        {
            "first_name": "Nafis",
            "top_skills": ["Transformers", "PEFT", "LLaMAIndex"],
            "experience_highlights": ["Fine-tuned LLMs", "Built RAG systems"],
            "domain": "LLMs",
            "oss_projects": [],
            "role_seniority": "senior"
        }
    ]

    output = generate_outreach_for_candidates(sample_input)
    print(output)
