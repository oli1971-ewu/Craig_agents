import os
import sys
import json
import time
import pytest
import asyncio

sys.path.insert(0, os.path.dirname(__file__))

from orchestrator import talent_nell_pipeline
from interview_question import generate_interview_guide
from cv_screening import screen_and_rank_parallel

DELAY = 5

class TestComprehensiveCustomerScenarios:
    def test_end_to_end_data_scientist_pipeline(self):
        """
        Customer Scenario: A hiring manager wants to hire a Lead Data Scientist.
        This tests the full orchestrator flow: JD -> Sourcing Map -> Role Refinement.
        """
        user_input = {
            "role": "Lead Data Scientist",
            "location": "Remote (US)",
            "seniority": "Lead",
            "department": "AI Research",
            "responsibilities": "Lead a team of data scientists to build LLM-based agents. Architect RAG pipelines.",
            "requirements": "Python, PyTorch, LangChain, experience with generative AI models in production.",
            "nice_to_have": "Kubernetes, MLOps, open-source contributions.",
            "brand_tone": "innovative and inclusive",
            "kb_context": "We are a fast-paced AI startup looking for hands-on technical leaders."
        }

        # 1. Test Orchestrator Flow
        result = talent_nell_pipeline(user_input)
        
        assert result.get("status") == "ok", f"Pipeline failed: {result}"
        
        jd = result.get("jd", {}).get("job_description", {})
        assert jd.get("job_title"), "JD missing title"
        assert len(jd.get("responsibilities", [])) > 0, "JD missing responsibilities"
        
        sourcing = result.get("sourcing_map", {})
        assert sourcing.get("sourcing_toolkit"), "Sourcing map missing toolkit"
        
        refinement = result.get("role_refinement", {})
        assert refinement.get("status") == "ok", "Role refinement failed"
        assert refinement.get("boolean_search"), "Missing boolean strings"
        
        time.sleep(DELAY)

    def test_interview_guide_generation(self):
        """
        Customer Scenario: After generating a JD, the hiring manager needs an interview guide.
        """
        jd_input = {
            "job_title": "Lead Data Scientist",
            "job_location": "Remote (US)",
            "department": "AI Research",
            "about_role": "Lead our AI research efforts...",
            "responsibilities": [
                "Lead a team of data scientists to build LLM-based agents.",
                "Architect RAG pipelines."
            ],
            "requirements": [
                "Python, PyTorch, LangChain",
                "Experience with generative AI models in production."
            ],
            "nice_to_have": [
                "Kubernetes",
                "MLOps"
            ],
            "benefits": ["Remote work", "Competitive salary"],
            "inclusion_statement": "We are an equal opportunity employer."
        }

        guide = generate_interview_guide(jd_input)
        
        assert guide.get("role_title"), "Missing role title in guide"
        assert "interview_guide" in guide, "Missing interview guide sections"
        assert "evaluation_screen" in guide["interview_guide"], "Missing evaluation screen"
        assert "scorecards" in guide, "Missing scorecards"
        assert "evaluation_screen" in guide["scorecards"], "Missing scorecard for evaluation screen"
        
        # Verify that questions are actually generated
        questions = guide["interview_guide"]["evaluation_screen"].get("questions", [])
        assert len(questions) > 0, "No questions generated for evaluation screen"
        
        time.sleep(DELAY)

    def test_cv_screening_and_ranking(self):
        """
        Customer Scenario: The recruiter receives CVs and uses the AI to screen and rank them 
        against the refined role requirements.
        """
        refined_role = {
            "main_title": "Lead Data Scientist",
            "related_titles": ["Senior Data Scientist", "Principal Data Scientist"],
            "core_skills": ["Python", "PyTorch", "LangChain", "LLM", "RAG"],
            "seniority_level": "Lead"
        }
        
        sourcing_map = {
            "sourcing_toolkit": {
                "keywords": ["Generative AI", "Machine Learning", "Transformers"]
            }
        }
        
        cv_dir = os.path.join(os.path.dirname(__file__), "CVs")
        assert os.path.exists(cv_dir), "CVs directory not found"
        
        # Run async screening using asyncio
        ranked_results = asyncio.run(screen_and_rank_parallel(refined_role, sourcing_map, cv_dir))
        
        # We expect at least the two dummy CVs we created (senior and junior)
        assert len(ranked_results) >= 2, "Failed to process the dummy CVs"
        
        # The senior CV should score higher than the junior CV
        senior_score = 0
        junior_score = 0
        
        for res in ranked_results:
            if "senior" in res["cv_name"].lower():
                senior_score = res["score"]
            elif "junior" in res["cv_name"].lower():
                junior_score = res["score"]
                
        assert senior_score > junior_score, f"Expected senior CV to score higher. Senior: {senior_score}, Junior: {junior_score}"
        
        # Check that the profile extraction worked
        top_candidate = ranked_results[0]
        profile = top_candidate.get("profile", {})
        assert profile.get("first_name"), "Failed to extract first name"
        
        time.sleep(DELAY)
