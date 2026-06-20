import os
import sys
import json
import time
import pytest

sys.path.insert(0, os.path.dirname(__file__))

from Inclusive_Job_Descriptor import generate_inclusive_jd
from Sourcing_and_talent_mapping import generate_sourcing_and_talent_map
from boolean_string_recommendation import run_role_refinement
from Outreach_message import generate_outreach_for_candidates

DELAY = 15


class TestCustomerStyleRecruitment:
    def test_senior_software_engineer_recruitment_flow(self):
        """Customer scenario: senior software engineer full recruitment pipeline."""
        user_input = {
            "role": "Senior Software Engineer",
            "location": "London",
            "seniority": "Senior",
            "department": "Engineering",
            "responsibilities": "Design and build scalable backend systems.",
            "requirements": "Python, AWS, microservices architecture.",
            "nice_to_have": "Kubernetes, observability.",
            "brand_tone": "professional and inclusive",
            "kb_context": "Our team values autonomy, ownership, and strong engineering practices."
        }

        jd_result = generate_inclusive_jd(user_input)
        assert jd_result.get("status") == "ok"
        jd = jd_result.get("job_description", {})
        assert jd.get("job_title")
        assert jd.get("job_location")
        assert jd.get("department")
        assert isinstance(jd.get("responsibilities"), list)
        assert isinstance(jd.get("requirements"), list)
        assert jd.get("inclusion_statement")

        sourcing_input = {
            "role": jd["job_title"],
            "location": jd["job_location"],
            "seniority": user_input["seniority"],
            "department": jd["department"],
            "raw_user_input": user_input
        }
        sourcing_map = generate_sourcing_and_talent_map(sourcing_input)
        assert sourcing_map.get("role")
        assert sourcing_map.get("sourcing_toolkit")
        assert isinstance(sourcing_map["sourcing_toolkit"].get("keywords"), list)
        assert isinstance(sourcing_map["sourcing_toolkit"].get("channels"), list)

        role_payload = (
            f"{jd['job_title']} in {jd['job_location']} with skills "
            f"{', '.join(d for d in jd.get('requirements', []) if isinstance(d, str))}"
        )
        refined = run_role_refinement(role_payload)
        refined_data = refined.model_dump()
        assert refined_data["status"] == "ok"
        assert refined_data["refined_role"]["main_title"]
        assert refined_data["boolean_search"]["linkedin"]
        time.sleep(DELAY)

    def test_entry_level_marketing_coordinator_flow(self):
        """Customer scenario: entry-level marketing coordinator recruitment."""
        user_input = {
            "role": "Marketing Coordinator",
            "location": "New York",
            "seniority": "Junior",
            "department": "Marketing",
            "responsibilities": "Support campaign coordination and content scheduling.",
            "requirements": "Strong communication, social media familiarity.",
            "nice_to_have": "Graphic design basics.",
            "brand_tone": "friendly and welcoming",
            "kb_context": "The company is growing quickly and wants a collaborative, adaptable marketing team member."
        }

        jd_result = generate_inclusive_jd(user_input)
        assert jd_result.get("status") == "ok"
        jd = jd_result.get("job_description", {})
        assert jd.get("job_title")
        assert jd.get("about_role")
        assert jd.get("nice_to_have") is not None
        assert jd.get("benefits") is not None
        assert jd.get("inclusion_statement")

        outreach_candidates = [
            {
                "first_name": "Mia",
                "top_skills": ["Social Media", "Content Creation", "Analytics"],
                "experience_highlights": ["Managed Instagram growth for a student startup."],
                "domain": "Marketing",
                "oss_projects": [],
                "role_seniority": "junior"
            },
            {
                "first_name": "Jamal",
                "top_skills": ["Email Marketing", "Copywriting", "Excel"],
                "experience_highlights": ["Produced weekly newsletter campaigns."],
                "domain": "Marketing",
                "oss_projects": [],
                "role_seniority": "junior"
            }
        ]
        outreach_text = generate_outreach_for_candidates(outreach_candidates)
        parsed_outreach = json.loads(outreach_text)

        if isinstance(parsed_outreach, list):
            assert len(parsed_outreach) == 2
            msg = parsed_outreach[0]
        else:
            assert parsed_outreach.get("status") == "ok"
            assert len(parsed_outreach.get("results", [])) == 2
            msg = parsed_outreach["results"][0]

        assert "email_message" in msg
        assert "linkedin_message" in msg
        time.sleep(DELAY)

    def test_boolean_search_and_role_refinement_for_product_manager(self):
        """Customer scenario: product manager role refinement and boolean search."""
        raw_input = (
            "Product Manager in fintech with experience in roadmap planning, stakeholder management, "
            "analytics, and agile ceremonies."
        )
        refined = run_role_refinement(raw_input)
        refined_data = refined.model_dump()
        assert refined_data["status"] == "ok"
        assert refined_data["refined_role"] is not None
        assert "product" in refined_data["refined_role"]["main_title"].lower()
        assert refined_data["boolean_search"]["linkedin"]
        assert refined_data["boolean_search"]["job_boards"]
        time.sleep(DELAY)
