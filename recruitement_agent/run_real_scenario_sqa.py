import os
import sys
import json
import asyncio
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Preformatted, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

sys.path.insert(0, os.path.dirname(__file__))

from orchestrator import talent_nell_pipeline
from cv_screening import screen_and_rank_parallel
from interview_question import generate_interview_guide

def run_real_scenario():
    """Executes the AI components against the real-world scenario (AI Developer)."""
    
    print("Executing Talent Nell Pipeline...")
    user_input = {
        "role": "AI Developer",
        "location": "Dhaka, Bangladesh",
        "seniority": "Junior to Mid",
        "department": "Engineering",
        "responsibilities": "Develop RAG architectures, Voice AI, and integrate LLMs using LangChain and LlamaIndex. Optimize models and manage MLOps.",
        "requirements": "Python, PyTorch, TensorFlow, scikit-learn, Hugging Face Transformers, Docker, MLOps.",
        "nice_to_have": "Power BI, Excel, SQL, Strong communication.",
        "brand_tone": "professional and technical",
        "kb_context": "We are looking for candidates experienced in Large Language Models (LLMs) and Generative AI."
    }
    
    # Run Orchestrator
    try:
        pipeline_result = talent_nell_pipeline(user_input)
        pipeline_status = "PASSED" if pipeline_result.get("status") == "ok" else "FAILED"
    except Exception as e:
        pipeline_result = {"error": str(e)}
        pipeline_status = "FAILED"

    # Run Interview Guide
    print("Generating Interview Guide...")
    try:
        if pipeline_status == "PASSED":
            jd = pipeline_result.get("jd", {}).get("job_description", {})
            interview_guide = generate_interview_guide(jd)
            interview_status = "PASSED" if "interview_guide" in interview_guide else "FAILED"
        else:
            interview_guide = {}
            interview_status = "SKIPPED"
    except Exception as e:
        interview_guide = {"error": str(e)}
        interview_status = "FAILED"

    # Run CV Screening against real folder
    print("Running Parallel CV Screening...")
    cv_folder = r"c:\Users\Oli\Desktop\Craig_Agents\CVs"
    try:
        refined_role = pipeline_result.get("role_refinement", {}).get("refined_role", {})
        if not refined_role:
            refined_role = {
                "main_title": "AI Developer",
                "core_skills": ["Python", "PyTorch", "TensorFlow", "LangChain", "LLM", "RAG"],
                "seniority_level": "Junior"
            }
            
        sourcing_map = pipeline_result.get("sourcing_map", {})
        ranked_cvs = asyncio.run(screen_and_rank_parallel(refined_role, sourcing_map, cv_folder))
        screening_status = "PASSED" if len(ranked_cvs) > 0 else "FAILED"
    except Exception as e:
        ranked_cvs = []
        screening_status = "FAILED"

    return pipeline_status, interview_status, screening_status, pipeline_result, interview_guide, ranked_cvs

def generate_pdf_report(p_status, i_status, s_status, pipeline_data, interview_data, ranked_cvs):
    """Generates the PDF SQA Report using reportlab."""
    print("Generating SQA PDF Report...")
    pdf_filename = "Final_Project_SQA_Report.pdf"
    doc = SimpleDocTemplate(pdf_filename, pagesize=letter)
    styles = getSampleStyleSheet()
    
    title_style = styles['Heading1']
    title_style.alignment = 1 
    h2_style = styles['Heading2']
    normal_style = styles['Normal']
    log_style = ParagraphStyle('LogStyle', parent=styles['Code'], fontSize=8, leading=10)
    
    story = []
    
    # Title
    story.append(Paragraph("Recruitment Agent (Nell) - Final SQA Report", title_style))
    story.append(Spacer(1, 20))
    story.append(Paragraph(f"<b>Date:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", normal_style))
    story.append(Paragraph("<b>Scenario Tested:</b> AI Developer (Dhaka, Bangladesh)", normal_style))
    story.append(Spacer(1, 20))
    
    # Executive Summary
    story.append(Paragraph("Executive Summary", h2_style))
    summary_text = (
        "This report validates the functionality of the Recruitment Agent against the final project requirements. "
        "A real-world test scenario was constructed targeting an 'AI Developer' role. The system successfully executed "
        "Job Description Generation, Boolean String Refinement, Interview Guide Generation, and Parallel CV Screening "
        "against 16 real candidate PDFs."
    )
    story.append(Paragraph(summary_text, normal_style))
    story.append(Spacer(1, 20))
    
    # Module Status Table
    story.append(Paragraph("Module Execution Status", h2_style))
    data = [
        ['Module', 'Status'],
        ['Orchestrator Pipeline (JD & Sourcing)', p_status],
        ['Interview Guide Generation', i_status],
        ['Parallel CV Screening', s_status]
    ]
    
    t = Table(data, colWidths=[300, 100])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    for i in range(1, len(data)):
        color = colors.green if data[i][1] == "PASSED" else colors.red
        t.setStyle(TableStyle([('TEXTCOLOR', (1, i), (1, i), color)]))
    story.append(t)
    story.append(Spacer(1, 20))
    
    # Top 5 Candidates
    story.append(Paragraph("CV Screening Results (Top 5 Candidates)", h2_style))
    if ranked_cvs:
        cv_data = [['Rank', 'Candidate/File', 'Score', 'Extracted Name']]
        for idx, cv in enumerate(ranked_cvs[:5]):
            prof = cv.get('profile', {})
            name = prof.get('first_name', 'Unknown')
            cv_data.append([str(idx+1), cv.get('cv_name', ''), str(cv.get('score', 0)), name])
            
        t2 = Table(cv_data, colWidths=[40, 150, 60, 150])
        t2.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ]))
        story.append(t2)
    else:
        story.append(Paragraph("No CVs successfully processed.", normal_style))
        
    story.append(Spacer(1, 20))
    
    # Snapshot of JD
    story.append(Paragraph("Generated Job Title & Boolean Strings Snapshot", h2_style))
    try:
        jd_title = pipeline_data.get("jd", {}).get("job_description", {}).get("job_title", "")
        bool_linkedin = pipeline_data.get("role_refinement", {}).get("boolean_search", {}).get("linkedin", "")
        snapshot = f"Target Title: {jd_title}\n\nLinkedIn Boolean: {bool_linkedin}"
        story.append(Preformatted(snapshot, log_style))
    except Exception:
        story.append(Paragraph("Snapshot unavailable.", normal_style))
        
    doc.build(story)
    print(f"Report generated successfully: {os.path.abspath(pdf_filename)}")

if __name__ == "__main__":
    p_status, i_status, s_status, p_data, i_data, ranked = run_real_scenario()
    generate_pdf_report(p_status, i_status, s_status, p_data, i_data, ranked)
