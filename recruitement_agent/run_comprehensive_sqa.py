import os
import sys
import json
import asyncio
from datetime import datetime

# Import reportlab
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Preformatted
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

sys.path.insert(0, os.path.dirname(__file__))

# Import Agent functions
from orchestrator import talent_nell_pipeline
from cv_screening import screen_and_rank_parallel
from interview_question import generate_interview_guide
from Outreach_message import generate_outreach_for_candidates

# Define Scenarios
SCENARIOS = [
    {
        "id": "S1",
        "role_name": "Junior Data Analyst",
        "user_input": {
            "role": "Junior Data Analyst",
            "location": "Remote",
            "seniority": "Junior",
            "department": "Data",
            "responsibilities": "Clean and preprocess datasets, build simple linear regression models, create reports in Excel/PowerBI.",
            "requirements": "Python, Pandas, Excel, Basic SQL, Data Cleaning.",
            "nice_to_have": "Matplotlib, Tableau.",
            "brand_tone": "friendly and supportive",
            "kb_context": "We are a growing analytics team looking for eager-to-learn juniors."
        }
    },
    {
        "id": "S2",
        "role_name": "Mid AI Developer",
        "user_input": {
            "role": "AI Developer",
            "location": "Dhaka, Bangladesh",
            "seniority": "Mid",
            "department": "Engineering",
            "responsibilities": "Develop RAG architectures, Voice AI, and integrate LLMs using LangChain.",
            "requirements": "Python, PyTorch, TensorFlow, scikit-learn, LLMs, LangChain.",
            "nice_to_have": "Docker, MLOps, Hugging Face.",
            "brand_tone": "professional and technical",
            "kb_context": "Deep expertise in Large Language Models is required."
        }
    },
    {
        "id": "S3",
        "role_name": "Lead Software Engineer",
        "user_input": {
            "role": "Lead Software Engineer",
            "location": "Sydney, Australia",
            "seniority": "Lead",
            "department": "Platform",
            "responsibilities": "Lead cross-functional engineering teams. Architect scalable microservices on AWS.",
            "requirements": "Python, AWS, Microservices, Kubernetes, Team Leadership, System Design.",
            "nice_to_have": "CI/CD, DevOps practices.",
            "brand_tone": "authoritative yet inclusive",
            "kb_context": "Looking for a seasoned leader who can mentor junior developers and drive technical vision."
        }
    }
]

def run_scenario(scenario, cv_folder):
    """Executes all Nell AI features for a given scenario."""
    print(f"\n--- Running Scenario: {scenario['role_name']} ---")
    results = {"scenario": scenario["role_name"], "status": {}}
    
    # 1. Orchestrator Pipeline (JD, Sourcing, Refinement)
    try:
        pipeline_data = talent_nell_pipeline(scenario["user_input"])
        if pipeline_data.get("status") == "ok":
            results["status"]["Orchestrator"] = "PASSED"
            results["pipeline_data"] = pipeline_data
        else:
            results["status"]["Orchestrator"] = "FAILED"
            results["pipeline_data"] = pipeline_data
            return results # Abort further tests for this scenario if pipeline fails
    except Exception as e:
        results["status"]["Orchestrator"] = f"FAILED: {e}"
        return results

    # 2. Interview Guide
    try:
        jd = pipeline_data.get("jd", {}).get("job_description", {})
        guide = generate_interview_guide(jd)
        if "interview_guide" in guide:
            results["status"]["Interview Guide"] = "PASSED"
            results["interview_guide"] = guide
        else:
            results["status"]["Interview Guide"] = "FAILED"
    except Exception as e:
        results["status"]["Interview Guide"] = f"FAILED: {e}"

    # 3. Parallel CV Screening
    try:
        refined_role = pipeline_data.get("role_refinement", {}).get("refined_role", {})
        if not refined_role:
            refined_role = {"main_title": scenario["role_name"], "core_skills": scenario["user_input"]["requirements"].split(", ")}
            
        sourcing_map = pipeline_data.get("sourcing_map", {})
        ranked_cvs = asyncio.run(screen_and_rank_parallel(refined_role, sourcing_map, cv_folder))
        if len(ranked_cvs) > 0:
            results["status"]["CV Screening"] = "PASSED"
            results["ranked_cvs"] = ranked_cvs
        else:
            results["status"]["CV Screening"] = "FAILED (No CVs Processed)"
            results["ranked_cvs"] = []
    except Exception as e:
        results["status"]["CV Screening"] = f"FAILED: {e}"
        results["ranked_cvs"] = []

    # 4. Outreach Messaging
    try:
        if results.get("ranked_cvs") and len(results["ranked_cvs"]) > 0:
            # Pick top 2 candidates
            top_candidates = results["ranked_cvs"][:2]
            outreach_payload = []
            for c in top_candidates:
                prof = c.get("profile", {})
                outreach_payload.append({
                    "first_name": prof.get("first_name", "Candidate"),
                    "top_skills": prof.get("top_skills", []),
                    "experience_highlights": prof.get("experience_highlights", []),
                    "domain": prof.get("domain", ""),
                    "oss_projects": prof.get("oss_projects", []),
                    "role_seniority": prof.get("role_seniority", "")
                })
            
            outreach_raw = generate_outreach_for_candidates(outreach_payload)
            # The output should be valid JSON
            outreach_parsed = json.loads(outreach_raw)
            if outreach_parsed:
                results["status"]["Outreach Messaging"] = "PASSED"
                results["outreach"] = outreach_parsed
            else:
                results["status"]["Outreach Messaging"] = "FAILED"
        else:
            results["status"]["Outreach Messaging"] = "SKIPPED (No CVs)"
    except Exception as e:
        results["status"]["Outreach Messaging"] = f"FAILED: {e}"

    return results

def generate_comprehensive_pdf(all_results):
    pdf_filename = "Comprehensive_SQA_Report.pdf"
    doc = SimpleDocTemplate(pdf_filename, pagesize=letter)
    styles = getSampleStyleSheet()
    
    title_style = styles['Heading1']
    title_style.alignment = 1 
    h2_style = styles['Heading2']
    h3_style = styles['Heading3']
    normal_style = styles['Normal']
    log_style = ParagraphStyle('LogStyle', parent=styles['Code'], fontSize=8, leading=10)
    
    story = []
    
    # ------------------ TITLE ------------------
    story.append(Paragraph("Nell Recruitment Agent - Comprehensive SQA Report", title_style))
    story.append(Spacer(1, 10))
    story.append(Paragraph(f"<b>Execution Date:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", normal_style))
    story.append(Spacer(1, 20))
    
    # ------------------ EXECUTION SUMMARY ------------------
    story.append(Paragraph("Executive Summary", h2_style))
    summary = (
        "This report details the exhaustive Software Quality Assurance (SQA) testing of the Nell Recruitment Agent. "
        "The system was evaluated against three distinct role scenarios: Junior Data Analyst, Mid AI Developer, and "
        "Lead Software Engineer. For each scenario, the test executed JD Generation, Sourcing Maps, Boolean Role "
        "Refinement, Interview Guide Generation, Parallel CV Screening (against 16 real PDF CVs), and Outreach Messaging."
    )
    story.append(Paragraph(summary, normal_style))
    story.append(Spacer(1, 20))
    
    # ------------------ OVERALL STATUS MATRIX ------------------
    story.append(Paragraph("Overall Component Status Matrix", h2_style))
    matrix_data = [['Scenario', 'Orchestrator', 'Interview Guide', 'CV Screening', 'Outreach']]
    
    for res in all_results:
        st = res.get("status", {})
        matrix_data.append([
            res["scenario"], 
            st.get("Orchestrator", "N/A"),
            st.get("Interview Guide", "N/A"),
            st.get("CV Screening", "N/A"),
            st.get("Outreach Messaging", "N/A")
        ])
        
    t_matrix = Table(matrix_data, colWidths=[120, 90, 100, 90, 90])
    t_matrix.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    
    # Color coding
    for i in range(1, len(matrix_data)):
        for j in range(1, 5):
            val = matrix_data[i][j]
            if "PASSED" in val:
                t_matrix.setStyle(TableStyle([('TEXTCOLOR', (j, i), (j, i), colors.green)]))
            else:
                t_matrix.setStyle(TableStyle([('TEXTCOLOR', (j, i), (j, i), colors.red)]))
                
    story.append(t_matrix)
    story.append(Spacer(1, 20))
    story.append(PageBreak())
    
    # ------------------ SCENARIO DETAILS ------------------
    for res in all_results:
        story.append(Paragraph(f"Scenario Breakdown: {res['scenario']}", h2_style))
        
        # 1. Generated JD & Boolean Snapshot
        story.append(Paragraph("Role Refinement & JD Output", h3_style))
        try:
            jd_title = res.get("pipeline_data", {}).get("jd", {}).get("job_description", {}).get("job_title", "N/A")
            bool_linkedin = res.get("pipeline_data", {}).get("role_refinement", {}).get("boolean_search", {}).get("linkedin", "N/A")
            txt = f"Generated Job Title: {jd_title}\n\nLinkedIn Boolean String:\n{bool_linkedin}"
            story.append(Preformatted(txt, log_style))
        except Exception:
            story.append(Paragraph("Data unavailable.", normal_style))
        story.append(Spacer(1, 15))
        
        # 2. CV Screening Results
        story.append(Paragraph("CV Screening Results (Top 3 Matches)", h3_style))
        ranked_cvs = res.get("ranked_cvs", [])
        if ranked_cvs:
            cv_data = [['Rank', 'File', 'Score', 'Extracted Name']]
            for idx, cv in enumerate(ranked_cvs[:3]):
                name = cv.get('profile', {}).get('first_name', 'Unknown')
                cv_data.append([str(idx+1), cv.get('cv_name', ''), str(cv.get('score', 0)), name])
                
            t_cv = Table(cv_data, colWidths=[40, 150, 60, 150])
            t_cv.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ]))
            story.append(t_cv)
        else:
            story.append(Paragraph("No CVs processed.", normal_style))
            
        story.append(Spacer(1, 15))
        
        # 3. Outreach Message Sample
        story.append(Paragraph("AI Outreach Message Generation (Top Candidate)", h3_style))
        try:
            outreach = res.get("outreach", [])
            # Depends on whether outreach is list of dicts or dict with 'results'
            if isinstance(outreach, dict) and "results" in outreach:
                out_msg = outreach["results"][0]["linkedin_message"]
            elif isinstance(outreach, list) and len(outreach) > 0:
                out_msg = outreach[0].get("linkedin_message", "N/A")
            else:
                out_msg = "No message generated."
            story.append(Preformatted(str(out_msg), log_style))
        except Exception:
            story.append(Paragraph("Data unavailable.", normal_style))
            
        story.append(Spacer(1, 20))
        story.append(PageBreak())

    # Build PDF
    doc.build(story)
    print(f"\nReport generated successfully: {os.path.abspath(pdf_filename)}")

if __name__ == "__main__":
    cv_folder = os.path.join(os.path.dirname(__file__), "CVs")
    all_res = []
    for sc in SCENARIOS:
        res = run_scenario(sc, cv_folder)
        all_res.append(res)
        
    generate_comprehensive_pdf(all_res)
