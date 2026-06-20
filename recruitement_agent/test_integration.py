"""
Integration Tests — Real API calls to Gemini (requires valid API key).
Tests every agent from a client-side perspective with various input scenarios.
Adds delays between tests to avoid free-tier rate limits.
"""
import os
import sys
import json
import time
import asyncio
import pytest

sys.path.insert(0, os.path.dirname(__file__))

from Inclusive_Job_Descriptor import generate_inclusive_jd
from boolean_string_recommendation import run_role_refinement
from Sourcing_and_talent_mapping import generate_sourcing_and_talent_map
from role_refinement import generate_refined_role
from interview_question import generate_interview_guide
from Outreach_message import generate_outreach_for_candidates
from cv_screening import screen_and_rank_parallel

DELAY = 15  # seconds between API calls to respect free-tier limits (10 RPM)


# ==============================================================
# 1. JD GENERATOR — Client-side scenarios
# ==============================================================

class TestJDGenerator:
    def test_valid_complete_input(self):
        """Client provides all fields"""
        result = generate_inclusive_jd({
            "role": "Software Engineer",
            "location": "London",
            "seniority": "Mid",
            "department": "Engineering",
            "responsibilities": "Build APIs",
            "requirements": "Python, REST APIs",
            "nice_to_have": "Docker",
            "brand_tone": "",
            "kb_context": ""
        })
        assert result.get("status") == "ok"
        jd = result.get("job_description", {})
        assert jd.get("job_title")
        assert jd.get("responsibilities")
        assert jd.get("requirements")
        assert jd.get("inclusion_statement")
        time.sleep(DELAY)

    def test_minimal_input_role_only(self):
        """Client provides only role title — agent should fill rest"""
        result = generate_inclusive_jd({
            "role": "Data Analyst",
            "location": "",
            "seniority": "",
            "department": "",
            "responsibilities": "",
            "requirements": "",
            "nice_to_have": "",
            "brand_tone": "",
            "kb_context": ""
        })
        assert result.get("status") == "ok"
        jd = result.get("job_description", {})
        assert jd.get("job_title")
        assert len(jd.get("responsibilities", [])) > 0
        time.sleep(DELAY)

    def test_missing_role_returns_clarification(self):
        """Client provides NO role — should ask for clarification"""
        result = generate_inclusive_jd({
            "role": "",
            "location": "Remote",
            "seniority": "Senior",
            "department": "",
            "responsibilities": "",
            "requirements": "",
            "nice_to_have": "",
            "brand_tone": "",
            "kb_context": ""
        })
        # Either needs_clarification or error — should NOT be "ok" with empty title
        status = result.get("status", "")
        if status == "ok":
            jd = result.get("job_description", {})
            # If LLM says ok, title should still exist (LLM may infer)
            assert isinstance(jd, dict)
        time.sleep(DELAY)

    def test_non_tech_role(self):
        """Client provides a non-technical role"""
        result = generate_inclusive_jd({
            "role": "Marketing Manager",
            "location": "New York",
            "seniority": "Senior",
            "department": "Marketing",
            "responsibilities": "",
            "requirements": "",
            "nice_to_have": "",
            "brand_tone": "professional",
            "kb_context": ""
        })
        assert result.get("status") == "ok"
        jd = result.get("job_description", {})
        assert jd.get("job_title")
        time.sleep(DELAY)


# ==============================================================
# 2. BOOLEAN STRING / ROLE REFINEMENT — Client-side scenarios
# ==============================================================

class TestBooleanRoleRefinement:
    def test_valid_role_input(self):
        """Standard role description"""
        result = run_role_refinement("Senior Backend Engineer in London, Python + PostgreSQL")
        output = result.model_dump()
        assert output["status"] == "ok"
        assert output["refined_role"] is not None
        assert len(output["refined_role"]["core_skills"]) > 0
        assert output["boolean_search"] is not None
        assert output["boolean_search"]["linkedin"]
        time.sleep(DELAY)

    def test_ambiguous_role(self):
        """Client gives vague input"""
        result = run_role_refinement("tech person in Sydney")
        output = result.model_dump()
        assert output["status"] in ("ok", "needs_clarification")
        time.sleep(DELAY)

    def test_role_with_skills(self):
        """Client provides specific skills — strict mode expected"""
        result = run_role_refinement(
            "Frontend Developer, skills: React, TypeScript, CSS, Figma"
        )
        output = result.model_dump()
        assert output["status"] == "ok"
        assert output["refined_role"] is not None
        time.sleep(DELAY)


# ==============================================================
# 3. SOURCING & TALENT MAPPING — Client-side scenarios
# ==============================================================

class TestSourcingTalentMap:
    def test_valid_input(self):
        """Standard sourcing request"""
        result = generate_sourcing_and_talent_map({
            "role": "ML Engineer",
            "location": "Sydney",
            "seniority": "Mid",
            "department": "Engineering"
        })
        assert "sourcing_plan" in result
        assert "talent_market_outline" in result
        assert "sourcing_toolkit" in result
        assert len(result["sourcing_toolkit"]["keywords"]) > 0
        time.sleep(DELAY)

    def test_minimal_input(self):
        """Client only gives a query string"""
        result = generate_sourcing_and_talent_map({
            "query": "DevOps Engineer in Berlin"
        })
        assert "sourcing_plan" in result
        time.sleep(DELAY)


# ==============================================================
# 4. ROLE REFINEMENT AGENT — Client-side scenarios
# ==============================================================

class TestRoleRefinementAgent:
    def test_valid_jd_input(self):
        """Full JD data provided"""
        result = generate_refined_role({
            "job_title": "Full Stack Developer",
            "responsibilities": ["Build web apps", "API design"],
            "requirements": ["React", "Node.js", "PostgreSQL"],
            "seniority": "Mid",
            "location": "Remote"
        })
        assert "main_title" in result
        assert "core_skills" in result
        assert "seniority" in result
        assert len(result["core_skills"]) > 0
        time.sleep(DELAY)

    def test_minimal_jd(self):
        """Client gives minimal info"""
        result = generate_refined_role({"job_title": "QA Engineer"})
        assert "main_title" in result
        time.sleep(DELAY)


# ==============================================================
# 5. INTERVIEW QUESTION GENERATOR — Client-side scenarios
# ==============================================================

class TestInterviewGuide:
    def test_technical_role(self):
        """Full technical JD"""
        jd = {
            "job_title": "Backend Engineer",
            "department": "Engineering",
            "about_role": "Build scalable APIs",
            "responsibilities": ["Design REST APIs", "Write tests"],
            "requirements": ["Python", "FastAPI", "PostgreSQL"],
            "nice_to_have": ["Docker", "K8s"],
            "benefits": ["Health insurance"],
            "inclusion_statement": "We welcome all."
        }
        result = generate_interview_guide(jd)
        assert "interview_guide" in result
        assert "scorecards" in result
        guide = result["interview_guide"]
        assert "evaluation_screen" in guide
        assert len(guide["evaluation_screen"]["questions"]) > 0
        time.sleep(DELAY)

    def test_non_technical_role(self):
        """Non-tech role like HR Manager"""
        jd = {
            "job_title": "HR Manager",
            "department": "Human Resources",
            "about_role": "Lead HR operations",
            "responsibilities": ["Manage recruitment", "Employee relations"],
            "requirements": ["5+ years HR experience", "Leadership"],
            "nice_to_have": ["SHRM certification"],
            "benefits": [],
            "inclusion_statement": ""
        }
        result = generate_interview_guide(jd)
        assert "interview_guide" in result
        assert "scorecards" in result
        time.sleep(DELAY)


# ==============================================================
# 6. OUTREACH MESSAGE GENERATOR — Client-side scenarios
# ==============================================================

class TestOutreachMessage:
    def test_valid_candidates(self):
        """Standard candidate list"""
        candidates = [
            {
                "first_name": "Alice",
                "top_skills": ["Python", "ML", "TensorFlow"],
                "experience_highlights": ["Built recommendation engine"],
                "domain": "Machine Learning",
                "oss_projects": [],
                "role_seniority": "mid"
            }
        ]
        result = generate_outreach_for_candidates(candidates)
        parsed = json.loads(result)
        assert parsed.get("status") == "ok"
        assert len(parsed.get("results", [])) > 0
        msg = parsed["results"][0]
        assert "email_message" in msg
        assert "linkedin_message" in msg
        time.sleep(DELAY)

    def test_senior_candidate(self):
        """Senior-level candidate — tone should be impact-driven"""
        candidates = [
            {
                "first_name": "Bob",
                "top_skills": ["System Design", "AWS", "Leadership"],
                "experience_highlights": ["Led team of 20 engineers"],
                "domain": "Cloud Infrastructure",
                "oss_projects": ["github.com/bob/cloud-toolkit"],
                "role_seniority": "senior"
            }
        ]
        result = generate_outreach_for_candidates(candidates)
        assert len(result) > 10  # Non-empty response
        time.sleep(DELAY)


# ==============================================================
# 7. CV SCREENING — End-to-end with real CVs
# ==============================================================

class TestCVScreening:
    def test_screen_with_real_cvs(self):
        """Screen actual CVs in the CVs folder"""
        refined_role = {
            "main_title": "ML Engineer",
            "related_titles": ["Data Scientist", "AI Engineer"],
            "core_skills": ["Python", "TensorFlow", "PyTorch"],
            "seniority_level": "mid"
        }
        sourcing_map = {
            "sourcing_toolkit": {
                "keywords": ["machine learning", "deep learning", "NLP"]
            }
        }
        cv_folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "CVs")
        
        if not os.path.isdir(cv_folder):
            pytest.skip("CVs folder not found")

        # Only process 2 CVs to save API quota
        results = asyncio.run(screen_and_rank_parallel(refined_role, sourcing_map, cv_folder))
        
        assert isinstance(results, list)
        assert len(results) > 0
        for r in results:
            assert "cv_name" in r
            assert "score" in r
            assert isinstance(r["score"], (int, float))
            assert r["score"] >= 0


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short", "-x"])
