import json
import sys
from pathlib import Path
from typing import Dict, Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.llm_utils import get_gemini_model


# --------------------------------------------------------
# UNIVERSAL INTERVIEW GUIDE GENERATOR
# --------------------------------------------------------

def generate_interview_guide(jd_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Universal Interview Guide & Scorecard Generator.
    Works for ANY role (technical / non-technical / hybrid).
    Dynamically adapts from the JD JSON.
    """

    prompt = f"""
You are the NELL AGENT — a universal interview guide generator that works for ANY role and ANY seniority level.

Below is a Job Description in structured JSON format:
--------------------
{json.dumps(jd_data, indent=2)}
--------------------

### OBJECTIVE
Generate a COMPLETE interview guide + competency scorecards based ONLY on the job description (JD) content.

### WHAT YOU MUST DO
Extract from the JD:
- role type (technical, non-technical, hybrid)
- seniority (intern, junior, mid, senior, lead, director)
- competencies
- responsibilities
- required skills
- tools, knowledge areas, and domain expertise

And produce:
- realistic interview stages
- market-standard questions
- scenario-based assessments
- seniority-adjusted difficulty
- competency-based scorecards

### INTERVIEW STRUCTURE (FOR ALL ROLES)
1. **Evaluation Screen / First Round**
   - 6–10 questions covering:
     - fundamentals  
     - scenario/problem solving  
     - JD-specific skills  
     - behavioral/comms  
   - Difficulty based on seniority.

2. **Deep Dive Interview**
   - Technical roles → architecture, debugging, code/system reasoning  
   - Non-technical roles → strategy, planning, decision-making, domain expertise  
   - Hybrid → both domains  
   - Include 1 reasoning/assignment-style question (NO coding unless JD requires it)

3. **Panel Interview**
   - Collaboration  
   - Ownership  
   - Culture/communication  
   - Cross-functional work  
   - Conflict resolution  
   - Leadership signals (if applicable)

### QUESTION GENERATION RULES
- Use ONLY JD information — do NOT hallucinate requirements.
- Make questions realistic for modern hiring (2024–2025).
- Ensure all questions map to a competency (extracted from JD).
- Avoid trivia questions.

### SCORECARD RULES
For each interview stage produce a list of competencies:
Each competency must include:

{{
  "competency_name": "",
  "definition": "",
  "rubric": {{
      "1": "poor performance description",
      "3": "meets expectations description",
      "5": "excellent performance description"
  }},
  "evidence_box": ""
}}

### STRICT OUTPUT FORMAT (VALID JSON ONLY)
Return exactly this structure:

{{
  "role_title": "",
  "seniority": "",
  "interview_guide": {{
    "evaluation_screen": {{
      "purpose": "",
      "questions": [
        {{
          "question": "",
          "type": "technical | scenario | problem_solving | behavioral | domain_specific",
          "competency": ""
        }}
      ]
    }},
    "deep_dive_interview": {{
      "purpose": "",
      "questions": []
    }},
    "panel_interview": {{
      "purpose": "",
      "questions": []
    }}
  }},
  "scorecards": {{
    "evaluation_screen": [],
    "deep_dive_interview": [],
    "panel_interview": []
  }}
}}

### RULES
- Extract role_title and seniority from JD JSON.
- DO NOT include explanations.
- DO NOT output anything except valid JSON.
- DO NOT include protected attribute questions (age, gender, race, religion, etc.).
- All content must be aligned directly with JD content.

"""

    # --------------------------------------------------------
    # Call Gemini/OpenAI LLM
    # --------------------------------------------------------

    try:
      import google.generativeai as genai
      model = get_gemini_model("gemini-2.5-flash")
      response = model.generate_content(
        prompt,
        generation_config=genai.GenerationConfig(temperature=0, response_mime_type="application/json")
      )
      raw_output = response.text
      return json.loads(raw_output)
    except Exception as e:
      return {"status": "error", "notes": f"Interview guide generation failed: {e}"}


# --------------------------------------------------------
# OPTIONAL TEST
# --------------------------------------------------------
if __name__ == "__main__":

    # THIS structure exactly matches your screenshot
    jd_example = {
        "status": "ok",
        "missing_info": [],
        "job_description": {
            "job_title": "Mid-Level Machine Learning Engineer",
            "job_location": "Sydney",
            "department": "Engineering",
            "about_role": "Join our innovative Engineering team...",
            "responsibilities": [
                "Design, develop, and implement advanced AI agents leveraging LLM and RAG.",
                "Build and optimize machine learning pipelines using Python, TensorFlow, PyTorch.",
                "Apply MLOps to ensure robust, scalable systems using CI/CD and Docker.",
                "Collaborate with engineers, data scientists, and product managers.",
                "Monitor and iterate on deployed models ensuring reliability and cost-efficiency."
            ],
            "requirements": [
                "2+ years ML engineering experience.",
                "Strong Python and ML ecosystem knowledge.",
                "Deep learning experience (PyTorch or TensorFlow).",
                "Understanding of RAG, LLMs, LangChain, Hugging Face Transformers.",
                "Familiarity with AWS cloud environments."
            ],
            "nice_to_have": [
                "PhD or Master's degree.",
                "Distributed computing experience.",
                "Experience optimizing ML models for performance."
            ],
            "benefits": [
                "Competitive salary",
                "Health insurance",
                "Flexible working arrangements"
            ],
            "inclusion_statement": "We believe in diversity...",
            "notes": ""
        }
    }

    # Pass ONLY jd_example["job_description"]
    result = generate_interview_guide(jd_example["job_description"])

    print(json.dumps(result, indent=2))