"""
Sourcing & Talent Mapping Agent
Generates sourcing plans and talent market outlines using shared LLM utilities.
"""

import json
import sys
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.llm_utils import generate_json


SOURCING_SYSTEM_PROMPT = """
You are Nell, an expert technical sourcer.

Your task:
Generate a sourcing plan and talent market outline based ONLY on the user input.
You MUST follow the exact JSON schema below.

STRICT JSON SCHEMA (DO NOT CHANGE):
{
  "role": "",
  "sourcing_plan": {
    "overview": "",
    "target_audience": "",
    "goals": [],
    "timeline": "",
    "budget": ""
  },
  "talent_market_outline": {
    "geography": "",
    "market_size": "",
    "availability": "",
    "competition": "",
    "trends": []
  },
  "sourcing_toolkit": {
    "recommended_titles": [],
    "keywords": [],
    "channels": [],
    "target_companies": [],
    "spreadsheet_template": {
      "columns": []
    }
  }
}

RULES:
- Return ONLY valid JSON matching the schema above.
- Do NOT add, remove, or rename keys.
- Use snake_case only.
- Every field must be filled with a relevant value based on the user input.
- No explanations. No markdown. JSON ONLY.
- No scraping. Ethical sourcing only.
"""


def generate_sourcing_and_talent_map(user_input: dict) -> dict:
    """
    Generate a STRICT sourcing plan + talent mapping JSON.
    Schema-locked for consistent output.
    """
    final_prompt = (
        SOURCING_SYSTEM_PROMPT
        + "\n\n### USER INPUT:\n"
        + json.dumps(user_input, indent=2)
    )
    return generate_json(final_prompt, system=SOURCING_SYSTEM_PROMPT)


# -----------------------
# Execution Entry Point
# -----------------------

if __name__ == "__main__":
    print("\n=== Nell Talent Sourcing Assistant ===\n")
    print("Enter a role description, job title, or sourcing notes.")
    print("Example: 'Senior Data Engineer in London, Python + Spark'")
    print("Type 'exit' to quit.")
    print("------------------------------------------------------------\n")

    while True:
        user_input_text = input("Describe the role: ").strip()

        if user_input_text.lower() in ("exit", "quit"):
            print("\nExiting. Goodbye!\n")
            break

        if not user_input_text:
            print("Please type something.\n")
            continue

        user_input_dict = {"query": user_input_text}

        try:
            result = generate_sourcing_and_talent_map(user_input_dict)
            print("\n--- SOURCING PLAN RESULT ---")
            print(json.dumps(result, indent=2))
            print("\n")
        except Exception as e:
            print("\nERROR:", str(e), "\n")
