"""
Talent Nell Orchestrator
-------------------------

This file coordinates the three independent agents:

1. JD Agent  (generate_inclusive_jd)
2. Sourcing Map Agent (generate_sourcing_and_talent_map)
3. Boolean + Role Refinement Agent (run_role_refinement)

The agents remain independent modules.
The orchestrator unifies them into a single workflow.
"""

import json
from typing import Dict, Any

# Import your existing agents
from Inclusive_Job_Descriptor import generate_inclusive_jd
from Sourcing_and_talent_mapping import generate_sourcing_and_talent_map
from boolean_string_recommendation import run_role_refinement


# -------------------------------------------------------------
# Helper: Build text input for Boolean / Role Refinement Agent
# -------------------------------------------------------------
def build_role_text(jd_result: Dict[str, Any], sourcing_map: Dict[str, Any]) -> str:
    jd = jd_result.get("job_description", {})

    title = jd.get("job_title", "")
    location = jd.get("job_location", "")
    about_role = jd.get("about_role", "")
    responsibilities = jd.get("responsibilities", []) or []
    requirements = jd.get("requirements", []) or []

    toolkit = sourcing_map.get("sourcing_toolkit", {})
    rec_titles = toolkit.get("recommended_titles", []) or []
    keywords = toolkit.get("keywords", []) or []
    channels = toolkit.get("channels", []) or []

    parts = [
        f"Job Title: {title}",
        f"Location: {location}",
        "",
        "About the Role:",
        about_role,
        "",
        "Responsibilities:",
        "\n".join(f"- {r}" for r in responsibilities),
        "",
        "Requirements:",
        "\n".join(f"- {r}" for r in requirements),
        "",
        "Recommended Titles:",
        ", ".join(rec_titles),
        "",
        "Keywords:",
        ", ".join(keywords),
        "",
        "Sourcing Channels:",
        ", ".join(channels)
    ]

    return "\n".join([p for p in parts if p and p.strip()])


# -------------------------------------------------------------
# MAIN PIPELINE
# -------------------------------------------------------------
def talent_nell_pipeline(user_input: Dict[str, Any]) -> Dict[str, Any]:
    """
    PRODUCTION-FRIENDLY AUTONOMOUS PIPELINE

    Steps:
    1. JD Agent → generates inclusive job description
    2. Sourcing Map Agent → generates sourcing & talent mapping
    3. Boolean Agent → generates refined role + boolean strings

    Output:
    A single standardized memory object that your chatbot/UI will use.
    """

    # 1) Generate Job Description
    jd_result = generate_inclusive_jd(user_input)
    if jd_result.get("status") != "ok":
        return {"status": "error", "step": "jd_generation_failed", "detail": jd_result}

    jd = jd_result.get("job_description", {})

    # 2) Build sourcing agent input
    sourcing_input = {
        "role": jd.get("job_title") or user_input.get("role", ""),
        "location": jd.get("job_location") or user_input.get("location", ""),
        "seniority": user_input.get("seniority", ""),
        "department": user_input.get("department", ""),
        "raw_user_input": user_input
    }

    # Generate sourcing + talent map
    sourcing_map = generate_sourcing_and_talent_map(sourcing_input)

    # 3) Send merged JD + sourcing features to Boolean Agent
    role_text = build_role_text(jd_result, sourcing_map)
    refinement_output = run_role_refinement(role_text)
    refinement_dict = refinement_output.model_dump()

    # FINAL MEMORY OBJECT
    return {
        "status": "ok",
        "jd": jd_result,
        "sourcing_map": sourcing_map,
        "role_refinement": refinement_dict
    }


# -------------------------------------------------------------
# CLI TEST (for debugging)
# -------------------------------------------------------------
if __name__ == "__main__":
    print("\n=== Nell Talent Nell – Orchestrator Test ===\n")

    user_input = {
        "role": input("Role Title: "),
        "location": input("Location: "),
        "seniority": input("Seniority: "),
        "department": input("Department: "),
        "responsibilities": input("Responsibilities (optional): "),
        "requirements": input("Requirements (optional): "),
        "nice_to_have": input("Nice to have (optional): "),
        "brand_tone": "",
        "kb_context": ""
    }

    result = talent_nell_pipeline(user_input)

    print("\n--- FINAL MEMORY OBJECT ---")
    print(json.dumps(result, indent=2))
    print()
