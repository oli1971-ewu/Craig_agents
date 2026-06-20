import os
import sys
import subprocess
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Preformatted, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

def run_tests_and_capture_output():
    """Runs pytest and captures the output."""
    print("Running comprehensive test suite...")
    test_file = os.path.join(os.path.dirname(__file__), "test_comprehensive_customer.py")
    
    # Run pytest and capture output
    result = subprocess.run(
        [sys.executable, "-m", "pytest", test_file, "-v", "--tb=short"],
        capture_output=True,
        text=True
    )
    
    return result.stdout, result.returncode

def parse_pytest_output(output):
    """Simple parser to extract passed/failed counts and details."""
    lines = output.split('\n')
    passed = 0
    failed = 0
    results = []
    
    for line in lines:
        if "::test_" in line:
            parts = line.split("::")
            if len(parts) >= 2:
                test_name_and_status = parts[1].strip()
                if "PASSED" in test_name_and_status:
                    passed += 1
                    test_name = test_name_and_status.split(" ")[0]
                    results.append((test_name, "PASSED"))
                elif "FAILED" in test_name_and_status:
                    failed += 1
                    test_name = test_name_and_status.split(" ")[0]
                    results.append((test_name, "FAILED"))
                    
    return passed, failed, results

def generate_pdf(output, returncode, passed, failed, results):
    """Generates the PDF report using reportlab."""
    pdf_filename = "Customer_Style_SQA_Report.pdf"
    doc = SimpleDocTemplate(pdf_filename, pagesize=letter)
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = styles['Heading1']
    title_style.alignment = 1 # Center
    
    h2_style = styles['Heading2']
    h3_style = styles['Heading3']
    normal_style = styles['Normal']
    
    # Story holds all the elements of the PDF
    story = []
    
    # Title
    story.append(Paragraph("Software Quality Assurance (SQA) Report", title_style))
    story.append(Paragraph("Craig Agents - AI Feature Audit", title_style))
    story.append(Spacer(1, 20))
    
    # Metadata
    story.append(Paragraph(f"<b>Date:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", normal_style))
    story.append(Paragraph(f"<b>Status:</b> {'SUCCESS' if returncode == 0 else 'FAILED'}", normal_style))
    story.append(Spacer(1, 10))
    
    # Executive Summary
    story.append(Paragraph("Executive Summary", h2_style))
    summary_text = (
        "This report details the automated testing of the AI recruitment pipeline from a "
        "customer perspective. The end-to-end tests cover Job Description Generation, "
        "Sourcing and Talent Mapping, Role Refinement (Boolean Strings), Interview Guide "
        "Generation, and CV Screening algorithms."
    )
    story.append(Paragraph(summary_text, normal_style))
    story.append(Spacer(1, 10))
    
    # Test Results Summary
    story.append(Paragraph("Test Execution Summary", h2_style))
    data = [
        ['Metric', 'Count'],
        ['Total Scenarios', str(passed + failed)],
        ['Passed', str(passed)],
        ['Failed', str(failed)]
    ]
    
    t = Table(data, colWidths=[200, 100])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    story.append(t)
    story.append(Spacer(1, 20))
    
    # Scenario Details
    story.append(Paragraph("Detailed Scenario Status", h2_style))
    if results:
        res_data = [['Test Scenario', 'Result']]
        for res in results:
            res_data.append([res[0], res[1]])
            
        t2 = Table(res_data, colWidths=[300, 100])
        t2.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        
        # Color code the results
        for i, row in enumerate(res_data):
            if i == 0:
                continue
            if row[1] == 'PASSED':
                t2.setStyle(TableStyle([('TEXTCOLOR', (1, i), (1, i), colors.green)]))
            else:
                t2.setStyle(TableStyle([('TEXTCOLOR', (1, i), (1, i), colors.red)]))
                
        story.append(t2)
    else:
        story.append(Paragraph("No parsed results available. Check raw output.", normal_style))
        
    story.append(Spacer(1, 20))
    
    # Raw Output Log
    story.append(Paragraph("Raw Execution Log", h2_style))
    log_style = ParagraphStyle('LogStyle', parent=styles['Code'], fontSize=8, leading=10)
    
    # Truncate output if it's too long
    if len(output) > 3000:
        display_output = output[:3000] + "\n...[OUTPUT TRUNCATED]..."
    else:
        display_output = output
        
    story.append(Preformatted(display_output, log_style))
    
    # Build PDF
    doc.build(story)
    print(f"Report successfully generated at: {os.path.abspath(pdf_filename)}")

if __name__ == "__main__":
    out, rc = run_tests_and_capture_output()
    p, f, res = parse_pytest_output(out)
    generate_pdf(out, rc, p, f, res)
