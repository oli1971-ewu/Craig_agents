"""
Craig Agents — FastAPI Backend
================================
Wraps all recruitment agent modules into REST endpoints.
"""

import os
import sys
import json
import asyncio
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional

from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Request, Header
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import shutil

# Ensure agent packages are importable
ROOT_DIR = os.path.dirname(__file__)
AGENT_DIR = os.path.join(ROOT_DIR, "recruitement_agent")
HR_AGENT_DIR = os.path.join(ROOT_DIR, "hr_agent")
sys.path.insert(0, ROOT_DIR)
sys.path.insert(0, AGENT_DIR)
sys.path.insert(0, HR_AGENT_DIR)

# Load env early
from dotenv import load_dotenv
env_path = Path(__file__).parent / ".env"
load_dotenv(env_path)

# Import agent modules
from Inclusive_Job_Descriptor import generate_inclusive_jd
from Sourcing_and_talent_mapping import generate_sourcing_and_talent_map
from boolean_string_recommendation import run_role_refinement
from interview_question import generate_interview_guide
from cv_screening import screen_and_rank_parallel
from Outreach_message import generate_outreach_for_candidates
from nell_greeter import nell_greet
from market_insights import generate_market_insights
from task_triage import triage_tasks
from offer_handover import generate_offer_handover

from hr_agent.greeter import finn_greet
from hr_agent.document_checker import check_document_gaps
from hr_agent.rag_answer import answer_hr_question
from hr_agent.template_generator import generate_hr_template
from hr_agent.onboarding_pack import build_onboarding_pack
from hr_agent.policy_assistant import draft_or_redline_policy, rewrite_smart_goals
from hr_agent.privacy_policy_agent import generate_privacy_policy, privacy_impact_assessment
from hr_agent.culture_initiatives import generate_culture_initiative, generate_evp_aligned_communication
from hr_agent.pinecone_ingest import ingest_folder
from hr_agent.ld_assistant import generate_ld_outline
from hr_agent.performance_manager import generate_okrs, generate_review_structure, generate_development_plan
from hr_agent.finn_chat import handle_finn_message
from nell_chat import handle_nell_message
from shared.kb_rag import pinecone_configured
from shared.document_parser import parse_uploads, SUPPORTED_EXTENSIONS
from shared.accessibility import accessibility_check
from shared.session_store import (
    create_session,
    get_history,
    get_session,
    append_kb_context,
    update_file_inventory,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
SERVICE_SECRET = os.getenv("AGENT_SERVICE_SECRET") or os.getenv("SERVICE_SECRET", "")


def _verify_service_token(x_service_token: Optional[str] = Header(None)) -> None:
    """Optional auth for calls from people-orbit-ai-backend."""
    if SERVICE_SECRET and x_service_token != SERVICE_SECRET:
        raise HTTPException(status_code=401, detail="Invalid service token")

# ─── App Setup ───────────────────────────────────────────────
app = FastAPI(title="Craig Agents API", version="1.0.0")


# ─── Request / Response Models ───────────────────────────────

class JDRequest(BaseModel):
    role: str
    location: str = ""
    seniority: str = ""
    department: str = ""
    responsibilities: str = ""
    requirements: str = ""
    nice_to_have: str = ""
    brand_tone: str = ""
    kb_context: str = ""


class SourcingRequest(BaseModel):
    role: str
    location: str = ""
    seniority: str = ""
    department: str = ""


class BooleanRequest(BaseModel):
    role_text: str


class InterviewRequest(BaseModel):
    jd_data: Dict[str, Any]


class CVScreenRequest(BaseModel):
    refined_role: Dict[str, Any]
    sourcing_map: Dict[str, Any]
    cv_folder: Optional[str] = None


class OutreachRequest(BaseModel):
    candidates: List[Dict[str, Any]]


class FullPipelineRequest(BaseModel):
    role: str
    location: str = ""
    seniority: str = ""
    department: str = ""
    responsibilities: str = ""
    requirements: str = ""
    nice_to_have: str = ""
    brand_tone: str = ""
    kb_context: str = ""
    run_cv_screening: bool = False
    run_interview_guide: bool = True


class MarketInsightsRequest(BaseModel):
    role: str
    location: str
    seniority: str = ""
    kb_context: str = ""


class TaskTriageRequest(BaseModel):
    open_items: List[Dict[str, Any]]
    agent: str = "nell"
    context: str = ""


class OfferHandoverRequest(BaseModel):
    role: str
    candidate: str
    start_date: str
    location: str = ""
    kb_context: str = ""


class HRQuestionRequest(BaseModel):
    query: str
    kb_context: str = ""
    jurisdiction: str = "AU"
    namespace: Optional[str] = None
    conversation_history: Optional[List[Dict[str, Any]]] = None


class DocumentCheckRequest(BaseModel):
    file_inventory: List[Dict[str, Any]]
    jurisdiction: str = "AU"


class HRTemplateRequest(BaseModel):
    category: str
    jurisdiction: str = "AU"
    org_size: str = "SME"
    confirmed: bool = False
    extra_requirements: str = ""


class OnboardingPackRequest(BaseModel):
    role: str
    start_date: str
    manager: str = ""
    location: str = ""
    equipment_needs: str = ""
    kb_context: str = ""


class PolicyRedlineRequest(BaseModel):
    existing_policy: str
    desired_changes: str
    jurisdiction: str = "AU"
    confirmed: bool = True


class SmartGoalsRequest(BaseModel):
    goals: str
    role_level: str = "individual contributor"
    review_period: str = "annual"


class PrivacyPolicyRequest(BaseModel):
    topic: str = ""
    jurisdiction: str = "AU"
    org_size: str = "SME"
    existing_policy: str = ""
    kb_context: str = ""


class PrivacyImpactRequest(BaseModel):
    processing_activity: str
    jurisdiction: str = "AU"
    kb_context: str = ""


class CultureInitiativeRequest(BaseModel):
    initiative_type: str = "engagement"
    company_values: str = ""
    evp: str = ""
    objectives: str = ""
    kb_context: str = ""


class EVPCommunicationRequest(BaseModel):
    topic: str
    audience: str = "all staff"
    tone: str = "professional"
    kb_context: str = ""


class KBIngestRequest(BaseModel):
    folder: Optional[str] = None
    namespace: str = "finn"
    agent: str = "finn"


class AccessibilityCheckRequest(BaseModel):
    text: str


class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    kb_context: str = ""
    user_id: Optional[str] = None
    jurisdiction: str = "AU"


class LDOutlineRequest(BaseModel):
    audience: str
    objectives: str
    time_budget: str = "90 minutes"
    kb_context: str = ""


class OKRsRequest(BaseModel):
    objectives: str
    role_level: str = "individual contributor"
    review_period: str = "quarter"
    kb_context: str = ""


class ReviewStructureRequest(BaseModel):
    role: str
    review_type: str = "performance_review"
    period: str = "annual"
    kb_context: str = ""


class DevelopmentPlanRequest(BaseModel):
    role: str
    current_skills: str = ""
    career_goals: str = ""
    timeframe: str = "6 months"
    kb_context: str = ""


UPLOAD_DIR = os.path.join(ROOT_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


# ─── Routes ──────────────────────────────────────────────────

@app.get("/")
async def root():
    """API root endpoint."""
    return {
        "message": "Craig Agents API is running.",
        "health": "/api/health",
        "docs": "/docs",
    }


@app.get("/api")
async def api_root():
    """Redirect /api to docs."""
    return JSONResponse({"message": "Craig Agents API", "health": "/api/health", "docs": "/docs"})


@app.get("/api/health")
async def health():
    """Health check."""
    api_key = os.getenv("GEMINI_API_KEY", "")
    cv_dir = os.path.join(os.path.dirname(__file__), "CVs")
    return {
        "status": "ok",
        "brand": "PeopleOrbitAI",
        "agents": {"nell": "recruitment", "finn": "hr"},
        "api_key_set": bool(api_key and len(api_key) > 5),
        "pinecone_configured": pinecone_configured(),
        "cv_folder_exists": os.path.isdir(cv_dir),
        "cv_count": len([
            f for f in os.listdir(cv_dir)
            if f.lower().endswith(('.pdf', '.txt'))
        ]) if os.path.isdir(cv_dir) else 0,
    }


@app.post("/api/chat/nell", dependencies=[])
async def chat_nell(
    req: ChatRequest,
    x_service_token: Optional[str] = Header(None),
):
    if SERVICE_SECRET:
        _verify_service_token(x_service_token)
    """Nell conversational agent with memory and tool routing."""
    try:
        return await handle_nell_message(
            req.message,
            session_id=req.session_id,
            kb_context=req.kb_context,
            user_id=req.user_id,
        )
    except Exception as e:
        logger.exception("Nell chat failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/chat/finn")
async def chat_finn(
    req: ChatRequest,
    x_service_token: Optional[str] = Header(None),
):
    """Finn conversational agent with memory and tool routing."""
    if SERVICE_SECRET:
        _verify_service_token(x_service_token)
    try:
        return await handle_finn_message(
            req.message,
            session_id=req.session_id,
            kb_context=req.kb_context,
            user_id=req.user_id,
            jurisdiction=req.jurisdiction,
        )
    except Exception as e:
        logger.exception("Finn chat failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/chat")
async def chat_unified(req: ChatRequest, agent: str = "nell"):
    """Unified chat — pass ?agent=nell or ?agent=finn"""
    if agent == "finn":
        return await chat_finn(req)
    return await chat_nell(req)


@app.get("/api/session/{session_id}")
async def get_session_history(session_id: str):
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return {
        "status": "ok",
        "session": session,
        "messages": get_history(session_id, limit=50),
    }


@app.post("/api/session/new")
async def new_session(agent: str = "nell", user_id: Optional[str] = None):
    if agent not in ("nell", "finn"):
        raise HTTPException(status_code=400, detail="agent must be nell or finn")
    sid = create_session(agent, user_id)
    greet = finn_greet() if agent == "finn" else nell_greet()
    from shared.session_store import append_message
    append_message(sid, "assistant", greet.get("greeting", ""))
    return {"status": "ok", "session_id": sid, "greeting": greet}


@app.post("/api/upload")
async def upload_documents(
    files: List[UploadFile] = File(...),
    session_id: Optional[str] = Form(None),
    agent: str = Form("nell"),
    ingest_pinecone: bool = Form(False),
):
    """Upload PDF/DOCX/XLSX — parse, attach to session KB, optional Pinecone ingest."""
    saved_paths = []
    session_dir = os.path.join(UPLOAD_DIR, session_id or "anonymous")
    os.makedirs(session_dir, exist_ok=True)

    for f in files:
        ext = os.path.splitext(f.filename or "")[1].lower()
        if ext not in SUPPORTED_EXTENSIONS:
            continue
        dest = os.path.join(session_dir, f.filename)
        with open(dest, "wb") as out:
            shutil.copyfileobj(f.file, out)
        saved_paths.append(dest)

    if not saved_paths:
        raise HTTPException(status_code=400, detail="No supported files uploaded")

    parsed = parse_uploads(saved_paths)
    if session_id:
        append_kb_context(session_id, parsed.get("combined_context", ""))
        update_file_inventory(session_id, parsed.get("files", []))

    pinecone_result = None
    if ingest_pinecone:
        pinecone_result = ingest_folder(
            session_dir,
            namespace=f"{agent}-{session_id or 'default'}",
            agent=agent,
        )

    return {
        "status": "ok",
        "parse": parsed,
        "session_id": session_id,
        "pinecone": pinecone_result,
    }


@app.post("/api/accessibility-check")
async def check_accessibility(req: AccessibilityCheckRequest):
    """Check text for inclusive language, readability, and bias indicators."""
    try:
        return accessibility_check(req.text)
    except Exception as e:
        logger.exception("Accessibility check failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/hr/ld-outline")
async def hr_ld_outline(req: LDOutlineRequest):
    try:
        return generate_ld_outline(
            req.audience, req.objectives,
            time_budget=req.time_budget, kb_context=req.kb_context,
        )
    except Exception as e:
        logger.exception("L&D outline failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/hr/okrs")
async def hr_okrs(req: OKRsRequest):
    try:
        return generate_okrs(
            req.objectives,
            role_level=req.role_level,
            review_period=req.review_period,
            kb_context=req.kb_context,
        )
    except Exception as e:
        logger.exception("OKR generation failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/hr/review-structure")
async def hr_review_structure(req: ReviewStructureRequest):
    try:
        return generate_review_structure(
            req.role,
            review_type=req.review_type,
            period=req.period,
            kb_context=req.kb_context,
        )
    except Exception as e:
        logger.exception("Review structure generation failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/hr/development-plan")
async def hr_development_plan(req: DevelopmentPlanRequest):
    try:
        return generate_development_plan(
            req.role,
            current_skills=req.current_skills,
            career_goals=req.career_goals,
            timeframe=req.timeframe,
            kb_context=req.kb_context,
        )
    except Exception as e:
        logger.exception("Development plan generation failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/nell/greet")
async def greet_nell():
    """Nell first-run greeting and document intake checklist."""
    return nell_greet()


@app.get("/api/finn/greet")
async def greet_finn():
    """Finn first-run greeting and document intake checklist."""
    return finn_greet()


@app.post("/api/market-insights")
async def market_insights(req: MarketInsightsRequest):
    try:
        return generate_market_insights(
            req.role, req.location, seniority=req.seniority, kb_context=req.kb_context
        )
    except Exception as e:
        logger.exception("Market insights failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/task-triage")
async def task_triage(req: TaskTriageRequest):
    try:
        agent = req.agent if req.agent in ("nell", "finn") else "nell"
        return triage_tasks(req.open_items, agent=agent, context=req.context)
    except Exception as e:
        logger.exception("Task triage failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/offer-handover")
async def offer_handover(req: OfferHandoverRequest):
    try:
        return generate_offer_handover(
            req.role, req.candidate, req.start_date,
            location=req.location, kb_context=req.kb_context,
        )
    except Exception as e:
        logger.exception("Offer handover failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/hr/answer")
async def hr_answer(req: HRQuestionRequest):
    try:
        return answer_hr_question(
            req.query,
            kb_context=req.kb_context,
            namespace=req.namespace,
            jurisdiction=req.jurisdiction,
            conversation_history=req.conversation_history,
        )
    except Exception as e:
        logger.exception("HR answer failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/hr/document-check")
async def hr_document_check(req: DocumentCheckRequest):
    try:
        return check_document_gaps(req.file_inventory, jurisdiction=req.jurisdiction)
    except Exception as e:
        logger.exception("Document check failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/hr/template")
async def hr_template(req: HRTemplateRequest):
    try:
        return generate_hr_template(
            req.category,
            jurisdiction=req.jurisdiction,
            org_size=req.org_size,
            confirmed=req.confirmed,
            extra_requirements=req.extra_requirements,
        )
    except Exception as e:
        logger.exception("HR template failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/hr/onboarding-pack")
async def hr_onboarding_pack(req: OnboardingPackRequest):
    try:
        return build_onboarding_pack(
            req.role, req.start_date,
            manager=req.manager, location=req.location,
            equipment_needs=req.equipment_needs, kb_context=req.kb_context,
        )
    except Exception as e:
        logger.exception("Onboarding pack failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/hr/policy-redline")
async def hr_policy_redline(req: PolicyRedlineRequest):
    try:
        return draft_or_redline_policy(
            req.existing_policy, req.desired_changes,
            jurisdiction=req.jurisdiction, confirmed=req.confirmed,
        )
    except Exception as e:
        logger.exception("Policy redline failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/hr/smart-goals")
async def hr_smart_goals(req: SmartGoalsRequest):
    try:
        return rewrite_smart_goals(
            req.goals, role_level=req.role_level, review_period=req.review_period
        )
    except Exception as e:
        logger.exception("SMART goals failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/hr/privacy-policy")
async def hr_privacy_policy(req: PrivacyPolicyRequest):
    try:
        return generate_privacy_policy(
            req.topic, jurisdiction=req.jurisdiction,
            org_size=req.org_size, existing_policy=req.existing_policy,
            kb_context=req.kb_context,
        )
    except Exception as e:
        logger.exception("Privacy policy failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/hr/privacy-impact-assessment")
async def hr_privacy_impact(req: PrivacyImpactRequest):
    try:
        return privacy_impact_assessment(
            req.processing_activity, jurisdiction=req.jurisdiction,
            kb_context=req.kb_context,
        )
    except Exception as e:
        logger.exception("Privacy impact assessment failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/hr/culture-initiative")
async def hr_culture_initiative(req: CultureInitiativeRequest):
    try:
        return generate_culture_initiative(
            req.initiative_type, company_values=req.company_values,
            evp=req.evp, objectives=req.objectives, kb_context=req.kb_context,
        )
    except Exception as e:
        logger.exception("Culture initiative failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/hr/evp-communication")
async def hr_evp_communication(req: EVPCommunicationRequest):
    try:
        return generate_evp_aligned_communication(
            req.topic, audience=req.audience, tone=req.tone, kb_context=req.kb_context,
        )
    except Exception as e:
        logger.exception("EVP communication failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/kb/ingest")
async def kb_ingest(req: KBIngestRequest):
    try:
        folder = req.folder
        if not folder:
            folder = os.path.join(HR_AGENT_DIR, "Docs")
        return ingest_folder(folder, namespace=req.namespace, agent=req.agent)
    except Exception as e:
        logger.exception("KB ingest failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/jd")
async def generate_jd(req: JDRequest):
    """Generate an inclusive job description."""
    try:
        input_data = req.model_dump()
        result = generate_inclusive_jd(input_data)
        return result
    except Exception as e:
        logger.exception("JD generation failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/sourcing")
async def generate_sourcing(req: SourcingRequest):
    """Generate sourcing & talent map."""
    try:
        input_data = req.model_dump()
        result = generate_sourcing_and_talent_map(input_data)
        return result
    except Exception as e:
        logger.exception("Sourcing generation failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/boolean")
async def generate_boolean(req: BooleanRequest):
    """Generate role refinement + boolean search strings."""
    try:
        result = run_role_refinement(req.role_text)
        return result.model_dump()
    except Exception as e:
        logger.exception("Boolean generation failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/interview")
async def generate_interview(req: InterviewRequest):
    """Generate interview guide & scorecards."""
    try:
        result = generate_interview_guide(req.jd_data)
        return result
    except Exception as e:
        logger.exception("Interview guide generation failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/cv-screen")
async def screen_cvs(req: CVScreenRequest):
    """Screen CVs against a refined role."""
    try:
        cv_folder = req.cv_folder
        if not cv_folder:
            cv_folder = os.path.join(os.path.dirname(__file__), "CVs")

        results = await screen_and_rank_parallel(
            req.refined_role,
            req.sourcing_map,
            cv_folder
        )
        return {"status": "ok", "ranked_candidates": results}
    except Exception as e:
        logger.exception("CV screening failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/outreach")
async def generate_outreach(req: OutreachRequest):
    """Generate outreach messages for candidates."""
    try:
        result_json = generate_outreach_for_candidates(req.candidates)
        return json.loads(result_json)
    except Exception as e:
        logger.exception("Outreach generation failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/pipeline")
async def run_full_pipeline(req: FullPipelineRequest):
    """Run the full recruitment pipeline."""
    try:
        steps_completed = []
        result = {}

        # Step 1: JD Generation
        jd_input = {
            "role": req.role,
            "location": req.location,
            "seniority": req.seniority,
            "department": req.department,
            "responsibilities": req.responsibilities,
            "requirements": req.requirements,
            "nice_to_have": req.nice_to_have,
            "brand_tone": req.brand_tone,
            "kb_context": req.kb_context,
        }
        jd_result = generate_inclusive_jd(jd_input)
        result["jd"] = jd_result
        steps_completed.append("jd_generation")

        if jd_result.get("status") != "ok":
            return {"status": "partial", "steps_completed": steps_completed, "data": result, "error": "JD generation returned non-ok status"}

        jd = jd_result.get("job_description", {})

        # Step 2: Sourcing Map
        sourcing_input = {
            "role": jd.get("job_title") or req.role,
            "location": jd.get("job_location") or req.location,
            "seniority": req.seniority,
            "department": req.department,
        }
        sourcing_map = generate_sourcing_and_talent_map(sourcing_input)
        result["sourcing_map"] = sourcing_map
        steps_completed.append("sourcing_map")

        # Step 3: Boolean / Role Refinement
        from orchestrator import build_role_text
        role_text = build_role_text(jd_result, sourcing_map)
        refinement_output = run_role_refinement(role_text)
        refinement_dict = refinement_output.model_dump()
        result["role_refinement"] = refinement_dict
        steps_completed.append("role_refinement")

        # Step 4: Interview Guide (optional)
        if req.run_interview_guide:
            interview_result = generate_interview_guide(jd)
            result["interview_guide"] = interview_result
            steps_completed.append("interview_guide")

        # Step 5: CV Screening (optional)
        if req.run_cv_screening:
            cv_folder = os.path.join(os.path.dirname(__file__), "CVs")
            refined_role = refinement_dict.get("refined_role", {})
            if os.path.isdir(cv_folder):
                ranked = await screen_and_rank_parallel(refined_role, sourcing_map, cv_folder)
                result["cv_screening"] = ranked
                steps_completed.append("cv_screening")

                # Step 6: Outreach for top candidates
                if ranked:
                    top_profiles = []
                    for c in ranked[:5]:
                        profile = c.get("profile", {})
                        if profile:
                            top_profiles.append(profile)
                    if top_profiles:
                        try:
                            outreach_json = generate_outreach_for_candidates(top_profiles)
                            result["outreach"] = json.loads(outreach_json)
                            steps_completed.append("outreach")
                        except Exception as oe:
                            logger.warning("Outreach generation failed: %s", oe)

        result["status"] = "ok"
        result["steps_completed"] = steps_completed
        return result

    except Exception as e:
        logger.exception("Pipeline failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.exception_handler(404)
async def not_found_handler(request: Request, exc: HTTPException):
    """Friendly hint when a URL does not exist."""
    if request.url.path.startswith("/api/"):
        return JSONResponse(
            status_code=404,
            content={
                "detail": "Not Found",
                "path": request.url.path,
                "hint": "API routes are specific paths, e.g. POST /api/chat/nell, GET /api/health. API docs at /docs.",
                "health": "/api/health",
                "docs": "/docs",
            },
        )
    return JSONResponse(status_code=404, content={"detail": "Not Found", "path": request.url.path})


# ─── Run ─────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    print("\n  PeopleOrbitAI agents — API running at:\n  → http://127.0.0.1:8000/\n  → http://127.0.0.1:8000/docs\n")
