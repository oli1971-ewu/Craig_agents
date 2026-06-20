"""
Unit Tests — No API calls, test all helper/utility functions.
"""
import os
import sys
import json
import pytest

# Ensure module imports work
sys.path.insert(0, os.path.dirname(__file__))

from cv_screening import (
    sanitize_cv, compute_skill_score, compute_title_score,
    compute_seniority_score, compute_tech_depth_score,
    extract_first_name, fallback_profile
)
from boolean_string_recommendation import (
    stabilize_list, clean_boolean_string, extract_json_from_text,
    build_prompt
)


# ==============================================================
# 1. CV SCREENING — sanitize_cv
# ==============================================================

class TestSanitizeCV:
    def test_removes_email(self):
        text = "John Doe john@example.com Python Developer"
        result = sanitize_cv(text)
        assert "john@example.com" not in result
        assert "[email_removed]" in result

    def test_removes_phone(self):
        text = "Contact: +8801712345678"
        result = sanitize_cv(text)
        assert "+8801712345678" not in result
        assert "[phone_removed]" in result

    def test_removes_sensitive_fields(self):
        text = "Gender: Male\nSkills: Python"
        result = sanitize_cv(text)
        assert "[sensitive_removed]" in result

    def test_removes_nationality(self):
        text = "Nationality: Bangladeshi\nExperience: 5 years"
        result = sanitize_cv(text)
        assert "[sensitive_removed]" in result

    def test_preserves_skills(self):
        text = "Skills: Python, TensorFlow, Docker"
        result = sanitize_cv(text)
        assert "Python" in result

    def test_empty_input(self):
        assert sanitize_cv("") == ""

    def test_no_sensitive_data(self):
        text = "Experienced ML Engineer with 5 years background"
        result = sanitize_cv(text)
        assert result == text


# ==============================================================
# 2. CV SCREENING — compute_skill_score
# ==============================================================

class TestComputeSkillScore:
    def test_full_match(self):
        score, matched, missing = compute_skill_score(
            ["Python", "TensorFlow", "Docker"],
            ["Python", "TensorFlow", "Docker"]
        )
        assert score == 1.0
        assert len(missing) == 0

    def test_no_match(self):
        score, matched, missing = compute_skill_score(
            ["Java", "Spring"],
            ["Python", "TensorFlow"]
        )
        assert score == 0.0
        assert len(missing) == 2

    def test_partial_match(self):
        score, matched, missing = compute_skill_score(
            ["Python", "Java"],
            ["Python", "TensorFlow", "Docker"]
        )
        assert 0 < score < 1
        assert "Python" in matched
        assert "TensorFlow" in missing

    def test_case_insensitive(self):
        score, matched, _ = compute_skill_score(
            ["python", "tensorflow"],
            ["Python", "TensorFlow"]
        )
        assert score == 1.0

    def test_empty_candidate_skills(self):
        score, matched, missing = compute_skill_score([], ["Python"])
        assert score == 0.0

    def test_empty_core_skills(self):
        score, matched, missing = compute_skill_score(["Python"], [])
        assert score == 0.0

    def test_substring_match_in_text(self):
        """Skills found in CV text even if not in skills list"""
        score, matched, missing = compute_skill_score(
            [], ["Python"], candidate_text="I have 5 years of Python experience"
        )
        assert score == 1.0
        assert "Python" in matched

    def test_both_empty(self):
        score, matched, missing = compute_skill_score([], [])
        assert score == 0.0


# ==============================================================
# 3. CV SCREENING — compute_title_score
# ==============================================================

class TestComputeTitleScore:
    def test_exact_match(self):
        assert compute_title_score("ML Engineer", "ML Engineer", []) == 1.0

    def test_related_title_match(self):
        score = compute_title_score(
            "Data Scientist",
            "ML Engineer",
            ["Data Scientist", "AI Engineer"]
        )
        assert score == 0.8

    def test_no_match(self):
        assert compute_title_score("Chef", "ML Engineer", ["Data Scientist"]) == 0.0

    def test_case_insensitive(self):
        assert compute_title_score("ml engineer", "ML Engineer", []) == 1.0

    def test_empty_title(self):
        assert compute_title_score("", "ML Engineer", []) == 0.0


# ==============================================================
# 4. CV SCREENING — compute_seniority_score
# ==============================================================

class TestComputeSeniorityScore:
    def test_junior_match(self):
        score = compute_seniority_score(1, {"seniority_level": "junior"})
        assert score == 1.0

    def test_mid_match(self):
        score = compute_seniority_score(4, {"seniority_level": "mid-level"})
        assert score == 1.0

    def test_senior_match(self):
        score = compute_seniority_score(7, {"seniority_level": "senior"})
        assert score == 1.0

    def test_mismatch_returns_neutral(self):
        score = compute_seniority_score(10, {"seniority_level": "junior"})
        assert score == 0.5

    def test_string_input(self):
        score = compute_seniority_score(2, "junior")
        assert score == 1.0

    def test_empty_seniority(self):
        score = compute_seniority_score(3, {"seniority_level": ""})
        assert score == 0.5

    def test_alternate_key_names(self):
        score = compute_seniority_score(6, {"role_seniority": "senior"})
        assert score == 1.0


# ==============================================================
# 5. CV SCREENING — compute_tech_depth_score
# ==============================================================

class TestComputeTechDepthScore:
    def test_full_match(self):
        score = compute_tech_depth_score(["python", "docker"], ["python", "docker"])
        assert score == 1.0

    def test_no_match(self):
        score = compute_tech_depth_score(["java"], ["python", "docker"])
        assert score == 0.0

    def test_partial_match(self):
        score = compute_tech_depth_score(["python", "java"], ["python", "docker", "k8s"])
        assert 0 < score < 1

    def test_empty_keywords(self):
        score = compute_tech_depth_score(["python"], [])
        assert score == 0.0


# ==============================================================
# 6. CV SCREENING — extract_first_name
# ==============================================================

class TestExtractFirstName:
    def test_name_label(self):
        assert extract_first_name("Name: John Doe\nSkills: Python") == "John"

    def test_first_line_name(self):
        assert extract_first_name("Arif Rahman\nSoftware Engineer") == "Arif"

    def test_empty_cv(self):
        assert extract_first_name("") == ""

    def test_skips_resume_heading(self):
        result = extract_first_name("RESUME\nJane Smith\nDeveloper")
        assert result == "Jane"

    def test_all_caps_name(self):
        result = extract_first_name("JOHN DOE\nSenior Developer")
        assert result == "John"


# ==============================================================
# 7. CV SCREENING — fallback_profile
# ==============================================================

class TestFallbackProfile:
    def test_basic_cv(self):
        cv = "John Doe\nSenior ML Engineer\nSkills: Python, TensorFlow\n5 years experience"
        profile = fallback_profile(cv)
        assert profile["first_name"] == "John"
        assert "Python" in profile["top_skills"]
        assert profile["role_seniority"] == "senior"

    def test_empty_cv(self):
        profile = fallback_profile("")
        assert profile["first_name"] == ""
        assert profile["top_skills"] == []

    def test_junior_seniority(self):
        cv = "Fresh Graduate\nSkills: HTML, CSS\n1 year experience"
        profile = fallback_profile(cv)
        assert profile["role_seniority"] == "junior"

    def test_returns_required_keys(self):
        profile = fallback_profile("Some CV content")
        required = ["first_name", "top_skills", "experience_highlights", "domain", "oss_projects", "role_seniority"]
        for key in required:
            assert key in profile


# ==============================================================
# 8. BOOLEAN STRING — stabilize_list
# ==============================================================

class TestStabilizeList:
    def test_sorts_and_deduplicates(self):
        result = stabilize_list(["Python", "python", "Java", "Docker"])
        # set() is case-sensitive — both kept; sorted by str.lower
        assert result == ["Docker", "Java", "python", "Python"]

    def test_empty_list(self):
        assert stabilize_list([]) == []

    def test_none_input(self):
        assert stabilize_list(None) == []

    def test_single_item(self):
        assert stabilize_list(["Python"]) == ["Python"]


# ==============================================================
# 9. BOOLEAN STRING — clean_boolean_string
# ==============================================================

class TestCleanBooleanString:
    def test_removes_backslashes(self):
        result = clean_boolean_string('("Python" OR "Java") AND \\location')
        assert "\\" not in result

    def test_strips_whitespace(self):
        result = clean_boolean_string("  query  ")
        assert result == "query"

    def test_none_input(self):
        assert clean_boolean_string(None) == ""

    def test_non_string(self):
        assert clean_boolean_string(123) == ""


# ==============================================================
# 10. BOOLEAN STRING — extract_json_from_text
# ==============================================================

class TestExtractJsonFromText:
    def test_valid_json(self):
        result = extract_json_from_text('{"status": "ok"}')
        assert result["status"] == "ok"

    def test_json_with_markdown(self):
        text = '```json\n{"status": "ok"}\n```'
        result = extract_json_from_text(text)
        assert result["status"] == "ok"

    def test_invalid_json_raises(self):
        with pytest.raises((json.JSONDecodeError, ValueError)):
            extract_json_from_text("not json at all")

    def test_nested_json(self):
        text = '{"role": {"title": "Engineer"}}'
        result = extract_json_from_text(text)
        assert result["role"]["title"] == "Engineer"


# ==============================================================
# 11. BOOLEAN STRING — build_prompt
# ==============================================================

class TestBuildPrompt:
    def test_includes_user_input(self):
        result = build_prompt("ML Engineer in Sydney")
        assert "ML Engineer in Sydney" in result
        assert "### USER INPUT" in result

    def test_includes_system_prompt(self):
        result = build_prompt("test")
        assert "recruitment sourcing assistant" in result


# ==============================================================
# 12. ORCHESTRATOR — build_role_text
# ==============================================================

class TestBuildRoleText:
    def test_builds_text(self):
        from orchestrator import build_role_text
        jd = {
            "job_description": {
                "job_title": "ML Engineer",
                "job_location": "Sydney",
                "about_role": "Build ML systems",
                "responsibilities": ["Design pipelines"],
                "requirements": ["Python", "PyTorch"]
            }
        }
        sourcing = {
            "sourcing_toolkit": {
                "recommended_titles": ["Data Scientist"],
                "keywords": ["ML", "AI"],
                "channels": ["LinkedIn"]
            }
        }
        result = build_role_text(jd, sourcing)
        assert "ML Engineer" in result
        assert "Sydney" in result
        assert "Design pipelines" in result

    def test_handles_empty_data(self):
        from orchestrator import build_role_text
        result = build_role_text({}, {})
        assert isinstance(result, str)


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
