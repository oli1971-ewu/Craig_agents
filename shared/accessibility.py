"""
Lightweight accessibility & inclusive-language checks for agent outputs.
Performs deterministic scans — not a substitute for formal WCAG audit.
"""

import re
from typing import Dict, List


INCLUSIVE_TERMS = {
    "master": "primary / main / expert",
    "slave": "secondary / replica / follower",
    "whitelist": "allowlist",
    "blacklist": "denylist",
    "manpower": "workforce / staffing / personnel",
    "chairman": "chairperson / chair",
    "salesman": "salesperson / sales representative",
    "crazy": "unexpected / challenging / extreme",
    "sanity check": "confidence check / quick check",
    "dummy": "placeholder / sample / example",
    "grandfather": "legacy / existing / exempt",
    "guerrilla": "non-standard / unconventional",
    "guru": "expert / specialist",
    "ninja": "expert / specialist",
    "rockstar": "talented / highly skilled",
}

READABILITY_HARD_WORDS = re.compile(
    r"\b(utilize|leverage|synergize|paradigm|facilitate|implement|"
    r"optimize|streamline|holistic|robust|dynamic|scalable)\b",
    re.I,
)


def check_inclusive_language(text: str) -> Dict[str, List[str]]:
    issues = []
    for term, replacement in INCLUSIVE_TERMS.items():
        pattern = re.compile(rf"\b{term}\b", re.I)
        matches = pattern.findall(text)
        if matches:
            issues.append(
                f"'{term}' found — consider using: {replacement}"
            )
    return {
        "has_inclusive_issues": len(issues) > 0,
        "issues": issues,
        "count": len(issues),
    }


def check_readability(text: str) -> Dict[str, object]:
    hard = READABILITY_HARD_WORDS.findall(text)
    return {
        "hard_word_count": len(hard),
        "hard_words_found": list(set(hard)),
        "suggestion": (
            "Consider simpler alternatives for harder-to-read words."
            if hard
            else "Readability looks acceptable."
        ),
    }


def check_bias_indicators(text: str) -> Dict[str, List[str]]:
    issues = []
    gender_patterns = re.findall(
        r"\b(he will|she will|his|her|him|herself|himself)\b", text, re.I
    )
    if gender_patterns:
        issues.append(
            "Gender-specific pronouns found — consider 'they/them/their' or rephrase."
        )

    age_patterns = re.findall(
        r"\b(young|old|fresh grad|recent grad|digital native|overqualified)\b", text, re.I
    )
    if age_patterns:
        issues.append(
            "Age-related terms found — consider if truly job-relevant."
        )

    return {
        "has_bias_indicators": len(issues) > 0,
        "issues": issues,
        "count": len(issues),
    }


def accessibility_check(text: str) -> Dict[str, object]:
    inclusive = check_inclusive_language(text)
    readability = check_readability(text)
    bias = check_bias_indicators(text)

    suggestions = []
    suggestions.extend(inclusive["issues"])
    if readability["hard_word_count"] > 3:
        suggestions.append(readability["suggestion"])
    suggestions.extend(bias["issues"])

    return {
        "status": "ok",
        "inclusive_language": inclusive,
        "readability": readability,
        "bias_indicators": bias,
        "total_suggestions": len(suggestions),
        "summary": (
            "No issues found."
            if not suggestions
            else f"Found {len(suggestions)} suggestion(s): " + "; ".join(suggestions[:5])
        ),
    }
