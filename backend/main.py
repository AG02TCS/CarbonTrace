import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi import FastAPI, HTTPException, UploadFile, File, Response, Depends, Form, Header, BackgroundTasks, status
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Dict, Any, Optional
from datetime import datetime
from models.schemas import (
    SteelCBAMPackage, ReadinessScorecard, RagQueryRequest, RagQueryResponse,
    TraceLog, ExtractedValue, HumanReviewRequest, HumanReviewLog, CostSummary
)

from sample_data.demo_packages import get_demo_packages
from agent.audit_graph import audit_agent, run_audit_workflow, resume_audit_with_review
from rag.cbam_steel_rag import SteelRegulatoryRAG, _UPLOADED_CHUNKS_BY_ORG
from reports.pdf_generator import AuditPDFGenerator
from tracing.langfuse_tracker import LangfuseTracker, observe
from tracing.pricing import get_pricing_table
from parsers.doc_parser import DocumentParser
from parsers.gemini_extractor import GeminiDocumentExtractor
from parsers.extraction_cache import extraction_cache
from verification.scorecard_cache import scorecard_cache

# Auth & Admin Routers
from routes.auth_routes import router as auth_router
from routes.admin_routes import router as admin_router
from auth.dependencies import get_current_user, require_role
from auth.store import UserRecord, create_user, get_user_by_email, users_db
from auth.security import hash_password
from models.auth_schemas import UserRole
import io
import time
import uuid
from database import (
    PackagesDbFacade, db_get_scorecard, db_save_scorecard, db_delete_scorecard,
    db_save_sbpa_workflow, db_get_sbpa_workflow,
)
from agent.sap_sbpa_client import SapSbpaClient, normalize_sbpa_action
from reports.email_notifier import EmailNotifier
from verification.input_guardrails import check_rate_limit, MAX_RAG_QUERY_CHARS
import config

_email_notifications: Dict[str, Dict[str, Any]] = {}


def _maybe_send_email_alert(
    package: SteelCBAMPackage,
    scorecard: ReadinessScorecard,
    reviewer_email: str,
    sbpa_workflow_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Send direct SMTP alert once per (package, reviewer_email) when score requires review."""
    cache_key = f"{package.package_id}:{reviewer_email.lower()}"
    if cache_key in _email_notifications and _email_notifications[cache_key].get("sent"):
        return _email_notifications[cache_key]
    res = EmailNotifier.send_review_alert(
        package=package,
        scorecard=scorecard,
        recipient_email=reviewer_email,
        sbpa_workflow_id=sbpa_workflow_id,
    )
    _email_notifications[cache_key] = res
    return res

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

app = FastAPI(
    title="CarbonTrace API - Pre-Audit Evidence Verification Platform",
    version="1.0.0",
    description="Pre-audit evidence verification and audit readiness platform for steel imports (Designed to Support CBAM Requirements)."
)

FIELD_LABELS_MAP = {
    "name": "Full Name",
    "email": "Email Address",
    "password": "Password",
    "organization_name": "Organization / Company Name",
    "org_name": "Organization / Company Name",
    "package_name": "Compliance Package Name",
    "supplier_name": "Supplier / Mill Name",
    "cn_code": "CN Customs Code",
    "secret_key": "Admin Secret Key",
    "comments": "Review Comments",
    "action": "Review Action",
}

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc: RequestValidationError):
    errors = []
    sanitized_errors = []
    for err in exc.errors():
        loc_parts = [str(loc) for loc in err.get("loc", []) if loc not in ("body", "query", "path")]
        raw_field = ".".join(loc_parts)
        field_label = FIELD_LABELS_MAP.get(raw_field.lower(), raw_field.replace("_", " ").title() if raw_field else "Field")
        
        err_type = str(err.get("type", ""))
        ctx = err.get("ctx", {}) or {}
        
        if "password" in raw_field.lower():
            if "too_short" in err_type or "min_length" in ctx:
                min_len = ctx.get("min_length", 6)
                msg = f"Password is too short (minimum {min_len} characters required for account security)."
            elif "too_long" in err_type:
                max_len = ctx.get("max_length", 100)
                msg = f"Password is too long (maximum {max_len} characters)."
            else:
                msg = str(err.get("msg", "Invalid password")).replace("Value error, ", "")
        elif "email" in raw_field.lower() and ("email" in err_type or "value_error" in err_type):
            msg = "Please enter a valid work email address (e.g. name@company.com)."
        elif "missing" in err_type:
            msg = f"{field_label} is required and cannot be left blank."
        elif "too_short" in err_type and ctx.get("min_length"):
            msg = f"{field_label} must be at least {ctx.get('min_length')} characters long."
        else:
            raw_msg = str(err.get("msg", "Invalid value")).replace("Value error, ", "")
            msg = f"{field_label}: {raw_msg}"
            
        errors.append(msg)
        sanitized_errors.append({
            "field": raw_field,
            "message": msg,
            "type": err_type
        })
        
    error_summary = " • ".join(errors) if errors else "Invalid request data. Please verify your inputs."
    return JSONResponse(
        status_code=422,
        content={"detail": error_summary, "errors": sanitized_errors}
    )

# Enable CORS for configured Next.js / Cloud Foundry frontend origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-SBPA-Secret"],
)

# Mount authentication and admin management routers
app.include_router(auth_router)
app.include_router(admin_router)

# Store packages with SQLite persistence backing (starts empty; user uploads custom compliance documents)
packages_db = PackagesDbFacade()

# Auto-seed initial default Admin account if no users exist
@app.on_event("startup")
def seed_default_admin():
    if not users_db:
        try:
            admin_email = "admin@gmail.com"
            if not get_user_by_email(admin_email):
                create_user(
                    name="System Admin",
                    email=admin_email,
                    password_hash=hash_password("admin123"),
                    role=UserRole.ADMIN,
                    org_name="CarbonTrace Global Admin Org"
                )
                print("Seeded default admin account: admin@gmail.com / admin123")
        except Exception as e:
            print(f"Error seeding default admin: {e}")

@app.get("/api/health")
def health_check():
    return {"status": "HEALTHY", "platform": "CarbonTrace Steel CBAM Verification", "version": "1.0.0"}

@app.get("/api/packages", response_model=List[Dict[str, Any]])
def list_packages(current_user: UserRecord = Depends(get_current_user)):
    """
    Lists available steel packages with organization-level data isolation.
    Compliance Officers see packages for their organization; Admins see all.
    """
    result = []
    for pkg_id, pkg in packages_db.items():
        # Enforce org data isolation for non-admin users
        pkg_org = getattr(pkg, "org_id", "org_default")
        if current_user.role != UserRole.ADMIN and pkg_org != current_user.org_id:
            continue

        docs_count = sum([
            pkg.has_supplier_declaration,
            pkg.has_mill_cert,
            pkg.has_invoice,
            pkg.has_bol,
            pkg.has_verifier_statement
        ])
        result.append({
            "package_id": pkg.package_id,
            "package_name": pkg.package_name,
            "supplier_name": pkg.supplier_name,
            "cn_code": pkg.cn_code,
            "org_id": pkg_org,
            "uploaded_by": getattr(pkg, "uploaded_by", None),
            "docs_present_count": docs_count,
            "declared_quantity": pkg.declared_quantity_mt.value if pkg.declared_quantity_mt else "N/A"
        })
    return result

@app.get("/api/packages/{package_id}", response_model=SteelCBAMPackage)
def get_package(
    package_id: str,
    current_user: UserRecord = Depends(get_current_user)
):
    if package_id not in packages_db:
        raise HTTPException(status_code=404, detail="Package not found")
    
    package = packages_db[package_id]
    pkg_org = getattr(package, "org_id", "org_default")
    
    # Enforce org data isolation
    if current_user.role != UserRole.ADMIN and pkg_org != current_user.org_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You do not have access to compliance packages outside your organization."
        )
    return package

def _to_extracted_value(
    raw_field: Any,
    filename: str,
    default_snippet: str,
    extraction_method: str,
) -> Optional[ExtractedValue]:
    """Safely convert a raw extractor dict into a validated ExtractedValue."""
    if not isinstance(raw_field, dict):
        return None
    val = raw_field.get("value")
    if val is None:
        return None
    val_str = str(val).strip()
    if not val_str or val_str.lower() in ("null", "none", "n/a"):
        return None
    try:
        page_num = int(raw_field.get("page_num") or 1)
    except (TypeError, ValueError):
        page_num = 1
    try:
        confidence = float(raw_field.get("confidence") if raw_field.get("confidence") is not None else 0.90)
    except (TypeError, ValueError):
        confidence = 0.90
    snippet = raw_field.get("snippet")
    snippet_str = str(snippet).strip() if snippet else default_snippet
    return ExtractedValue(
        value=val_str,
        doc_name=filename,
        page_num=page_num,
        snippet=snippet_str,
        confidence=confidence,
        extraction_method=extraction_method or "Gemini AI",
    )


@app.post("/api/packages/upload")
@observe(name="API-UploadPackage")
async def upload_package(
    files: List[UploadFile] = File(...),
    package_name: str = Form("Uploaded Steel Package"),
    supplier_name: str = Form("Imported Steel Works"),
    cn_code: str = Form("7207.11"),
    current_user: UserRecord = Depends(get_current_user)
):
    """
    Accepts real user-uploaded compliance documents (PDF, JPG/PNG, XLSX, CSV),
    extracts parameters using Gemini 1.5 Flash AI, scopes to current_user's org_id,
    and runs deterministic verification.
    """
    pkg_id = f"pkg_user_{int(time.time()*1000)}_{uuid.uuid4().hex[:6]}"
    
    extracted_docs: Dict[str, Dict[str, Any]] = {}
    pkg_data: Dict[str, Any] = {
        "package_id": pkg_id,
        "package_name": package_name,
        "supplier_name": supplier_name,
        "cn_code": cn_code,
        "org_id": current_user.org_id,
        "uploaded_by": current_user.user_id,
        "cn_description": f"Carbon Steel Product (CN Code {cn_code})",
        "heat_batch_ids": {}
    }

    for file in files:
        try:
            content = await file.read()
            parsed_pages = DocumentParser.parse_file(content, file.filename)
            file_type = file.content_type or "application/octet-stream"
            
            # Run Gemini AI Document Extractor
            ext = GeminiDocumentExtractor.extract_document_data(
                file_bytes=content,
                filename=file.filename,
                file_type=file_type,
                parsed_text_pages=parsed_pages
            )
            
            # Index parsed document pages into Simple RAG for real-time querying
            SteelRegulatoryRAG.index_uploaded_pages(
                org_id=current_user.org_id,
                package_id=pkg_id,
                filename=file.filename,
                pages=parsed_pages
            )
            
            doc_type = ext.get("doc_type", "supplier_declaration")
            extracted_docs[doc_type] = {
                "ext": ext,
                "filename": file.filename
            }

            # Map extracted flags and values
            if doc_type == "supplier_declaration":
                pkg_data["has_supplier_declaration"] = True
            elif doc_type == "commercial_invoice":
                pkg_data["has_invoice"] = True
            elif doc_type == "bill_of_lading":
                pkg_data["has_bol"] = True
            elif doc_type == "mill_cert":
                pkg_data["has_mill_cert"] = True
            elif doc_type == "verifier_statement":
                pkg_data["has_verifier_statement"] = True

            method = ext.get("extraction_method", "Gemini AI")

            # Quantity mapping
            ev_qty = _to_extracted_value(ext.get("quantity_mt"), file.filename, f"Extracted from {file.filename}", method)
            if ev_qty:
                if doc_type == "supplier_declaration":
                    pkg_data["declared_quantity_mt"] = ev_qty
                elif doc_type == "commercial_invoice":
                    pkg_data["invoice_quantity_mt"] = ev_qty
                elif doc_type == "bill_of_lading":
                    pkg_data["bol_quantity_mt"] = ev_qty
                elif doc_type == "mill_cert":
                    pkg_data["mill_cert_quantity_mt"] = ev_qty

            # Heat ID mapping
            ev_heat = _to_extracted_value(ext.get("heat_batch_id"), file.filename, f"Heat ID from {file.filename}", method)
            if ev_heat:
                pkg_data["heat_batch_ids"][doc_type] = ev_heat

            # Specific Emissions
            ev_em = _to_extracted_value(ext.get("specific_emissions"), file.filename, f"Emissions factor from {file.filename}", method)
            if ev_em:
                pkg_data["specific_emissions_tco2e_t"] = ev_em

            # Production Route
            ev_route = _to_extracted_value(ext.get("production_route"), file.filename, f"Production route from {file.filename}", method)
            if ev_route:
                pkg_data["production_route"] = ev_route

            # Verifier Accreditation ID
            ev_ver = _to_extracted_value(ext.get("verifier_accreditation_id"), file.filename, f"Verifier ID from {file.filename}", method)
            if ev_ver:
                pkg_data["verifier_accreditation_id"] = ev_ver

        except Exception as e:
            print(f"Error processing upload file {file.filename}: {e}")

    # Build Pydantic model
    new_package = SteelCBAMPackage(**pkg_data)
    packages_db[pkg_id] = new_package

    # Index package summary parameters into Simple RAG for real-time querying
    SteelRegulatoryRAG.index_package_summary(
        org_id=current_user.org_id,
        package=new_package
    )

    # Run deterministic verification agent immediately
    initial_state = {
        "package": new_package,
        "findings": [],
        "scorecard": None,
        "trace_logs": []
    }
    final_state = run_audit_workflow(initial_state)
    scorecard = final_state.get("scorecard")

    # Cache and persist the scorecard for subsequent reads (PDF, list)
    sbpa_workflow = None
    email_notification = None
    if scorecard:
        scorecard_cache.put(pkg_id, scorecard)
        db_save_scorecard(pkg_id, scorecard)
        if scorecard.readiness_status == "HUMAN_REVIEW_REQUIRED":
            if SapSbpaClient.is_configured():
                sbpa_workflow = SapSbpaClient.trigger_review_process(
                    package=new_package,
                    scorecard=scorecard,
                    reviewer_email=current_user.email,
                )
            email_notification = _maybe_send_email_alert(
                package=new_package,
                scorecard=scorecard,
                reviewer_email=current_user.email,
                sbpa_workflow_id=(sbpa_workflow or {}).get("workflow_instance_id"),
            )

    return {
        "message": "Package uploaded and verified successfully",
        "package_id": pkg_id,
        "package": new_package,
        "scorecard": scorecard,
        "sbpa_workflow": sbpa_workflow,
        "email_notification": email_notification,
    }

@app.get("/api/audit/scorecard/{package_id}", response_model=ReadinessScorecard)
def get_saved_scorecard(
    package_id: str,
    current_user: UserRecord = Depends(get_current_user)
):
    """Returns the persisted/cached scorecard without re-running the audit workflow."""
    if package_id not in packages_db:
        raise HTTPException(status_code=404, detail="Package not found")

    package = packages_db[package_id]
    pkg_org = getattr(package, "org_id", "org_default")
    if current_user.role != UserRole.ADMIN and pkg_org != current_user.org_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You do not have access to compliance packages outside your organization."
        )

    cached = scorecard_cache.get(package_id) or db_get_scorecard(package_id)
    if cached:
        return cached

    final_state = run_audit_workflow({
        "package": package,
        "findings": [],
        "scorecard": None,
        "trace_logs": []
    })
    scorecard: ReadinessScorecard = final_state["scorecard"]
    scorecard_cache.put(package_id, scorecard)
    db_save_scorecard(package_id, scorecard)
    return scorecard


@app.post("/api/audit/run/{package_id}", response_model=ReadinessScorecard)
@observe(name="API-RunAudit")
def run_audit(
    package_id: str,
    background_tasks: BackgroundTasks,
    current_user: UserRecord = Depends(get_current_user)
):
    """Executes the LangGraph Audit Workflow + Deterministic Verification Engine on the specified package."""
    if package_id not in packages_db:
        raise HTTPException(status_code=404, detail="Package not found")

    package = packages_db[package_id]
    pkg_org = getattr(package, "org_id", "org_default")
    if current_user.role != UserRole.ADMIN and pkg_org != current_user.org_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You do not have access to compliance packages outside your organization."
        )

    # Run LangGraph audit workflow
    t0 = time.time()
    initial_state = {
        "package": package,
        "findings": [],
        "scorecard": None,
        "trace_logs": []
    }
    
    final_state = run_audit_workflow(initial_state)
    t1 = time.time()

    scorecard: ReadinessScorecard = final_state["scorecard"]

    # Update scorecard cache and database
    scorecard_cache.put(package_id, scorecard)
    db_save_scorecard(package_id, scorecard)

    # Auto-trigger SBPA review workflow & email alert if human review is required and not yet reviewed
    if scorecard.readiness_status == "HUMAN_REVIEW_REQUIRED" and not package.is_human_reviewed:
        sbpa_wf = None
        if SapSbpaClient.is_configured():
            sbpa_wf = SapSbpaClient.trigger_review_process(
                package=package,
                scorecard=scorecard,
                reviewer_email=current_user.email,
            )
        _maybe_send_email_alert(
            package=package,
            scorecard=scorecard,
            reviewer_email=current_user.email,
            sbpa_workflow_id=(sbpa_wf or {}).get("workflow_instance_id"),
        )

    # Record trace in Langfuse tracker
    LangfuseTracker.log_event(
        event_type="LANGGRAPH_EXECUTION",
        tool_name="LangGraphAuditWorkflow",
        input_params={"package_id": package_id, "cn_code": package.cn_code},
        output_summary=f"Readiness Score: {scorecard.overall_score}/100 ({scorecard.readiness_status}). {len(scorecard.findings)} findings generated.",
        latency_ms=int((t1 - t0) * 1000),
        session_id=f"session-{package_id}"
    )
    background_tasks.add_task(LangfuseTracker.flush)

    return scorecard

def _apply_human_review(
    package_id: str,
    reviewer_id: str,
    reviewer_name: str,
    reviewer_email: str,
    role_str: str,
    action: str,
    comments: str,
    source: str = "ComplianceOfficerReview",
    background_tasks: Optional[BackgroundTasks] = None,
) -> Dict[str, Any]:
    """Shared helper to record a human review, re-verify the package, and update caches/DB."""
    package = packages_db[package_id]
    cached_sc = scorecard_cache.get(package_id)
    if cached_sc:
        active_triggers = cached_sc.human_review_triggers
    else:
        pre_state = run_audit_workflow({
            "package": package,
            "findings": [],
            "scorecard": None,
            "trace_logs": []
        })
        active_triggers = pre_state["scorecard"].human_review_triggers if pre_state.get("scorecard") else []

    review_log = HumanReviewLog(
        reviewer_id=reviewer_id,
        reviewer_name=reviewer_name,
        reviewer_email=reviewer_email,
        role=role_str,
        action=action,
        comments=comments,
        timestamp=datetime.utcnow().isoformat() + "Z",
        triggers=active_triggers
    )

    package.is_human_reviewed = True
    package.human_review_log = review_log.model_dump()
    packages_db[package_id] = package

    reverify_state = resume_audit_with_review(package, package.human_review_log)
    new_scorecard: ReadinessScorecard = reverify_state["scorecard"]
    scorecard_cache.put(package_id, new_scorecard)
    db_save_scorecard(package_id, new_scorecard)

    LangfuseTracker.log_event(
        event_type="GUARDRAIL_HUMAN_REVIEW",
        tool_name=source,
        input_params={"package_id": package_id, "action": action, "reviewer": reviewer_email},
        output_summary=f"HITL Review Logged. Action: {action}. New Status: {new_scorecard.readiness_status}",
        session_id=f"session-{package_id}"
    )
    if background_tasks is not None:
        background_tasks.add_task(LangfuseTracker.flush)
    else:
        LangfuseTracker.flush()

    return {
        "message": "Human review recorded and package re-verified successfully",
        "package_id": package_id,
        "package": package,
        "scorecard": new_scorecard,
        "human_review_log": review_log,
        "review_log": review_log.dict(),
        "updated_scorecard": new_scorecard.dict()
    }


@app.post("/api/packages/{package_id}/review", response_model=Dict[str, Any])
@observe(name="API-ReviewPackage")
def review_package(
    package_id: str,
    review_req: HumanReviewRequest,
    background_tasks: BackgroundTasks,
    current_user: UserRecord = Depends(get_current_user)
):
    """
    Authorized Compliance Officer / Admin acknowledgement & review endpoint for Guardrail 6.
    Logs reviewer, timestamp, action, comments, and triggers, and re-verifies package.
    """
    if package_id not in packages_db:
        raise HTTPException(status_code=404, detail="Package not found")

    package = packages_db[package_id]
    pkg_org = getattr(package, "org_id", "org_default")
    if current_user.role != UserRole.ADMIN and pkg_org != current_user.org_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You do not have access to compliance packages outside your organization."
        )

    role_str = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
    return _apply_human_review(
        package_id=package_id,
        reviewer_id=current_user.user_id,
        reviewer_name=current_user.name,
        reviewer_email=current_user.email,
        role_str=role_str,
        action=review_req.action,
        comments=review_req.comments,
        source="ComplianceOfficerReview",
        background_tasks=background_tasks,
    )


@app.post("/api/sbpa/callback", response_model=Dict[str, Any])
def sbpa_callback(
    payload: Dict[str, Any],
    background_tasks: BackgroundTasks,
    x_sbpa_secret: Optional[str] = Header(default=None),
):
    """
    Webhook callback for SAP Build Process Automation (Cloud Foundry / ngrok).
    Receives approval/rejection decision & comments and updates the package review status.
    """
    if config.SAP_SBPA_CALLBACK_SECRET and x_sbpa_secret != config.SAP_SBPA_CALLBACK_SECRET:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid SBPA callback secret")

    package_id = payload.get("package_id")
    if not package_id or package_id not in packages_db:
        raise HTTPException(status_code=404, detail="Package not found")

    raw_decision = payload.get("decision") or payload.get("action") or "APPROVE"
    action = normalize_sbpa_action(raw_decision)
    comments = str(payload.get("comments") or payload.get("review_comments") or f"Reviewed via SAP BTP ({raw_decision}).")
    reviewer_email = str(payload.get("reviewer_email") or "sbpa-approver@sap.btp")
    wf_id = str(payload.get("workflow_instance_id") or (db_get_sbpa_workflow(package_id) or {}).get("workflow_instance_id") or "sbpa-callback")

    db_save_sbpa_workflow(
        package_id=package_id,
        workflow_instance_id=wf_id,
        definition_id=config.SAP_SBPA_PROCESS_DEF_ID or "cbam_review",
        reviewer_email=reviewer_email,
        status="COMPLETED",
        decision=str(raw_decision),
        comments=comments,
    )

    return _apply_human_review(
        package_id=package_id,
        reviewer_id=f"sbpa-{wf_id[:8]}",
        reviewer_name=reviewer_email.split("@")[0],
        reviewer_email=reviewer_email,
        role_str="COMPLIANCE_OFFICER",
        action=action,
        comments=comments,
        source="SapSbpaCallback",
        background_tasks=background_tasks,
    )


@app.get("/api/sbpa/status/{package_id}", response_model=Dict[str, Any])
def get_sbpa_status(package_id: str, current_user: UserRecord = Depends(get_current_user)):
    """Return the linked SBPA workflow status, email assessment, and SMTP notification status."""
    if package_id not in packages_db:
        raise HTTPException(status_code=404, detail="Package not found")
    cache_key = f"{package_id}:{current_user.email.lower()}"
    return {
        "configured": SapSbpaClient.is_configured(),
        "smtp_configured": EmailNotifier.is_configured(),
        "workflow": db_get_sbpa_workflow(package_id),
        "email_assessment": SapSbpaClient.assess_reviewer_email(current_user.email),
        "email_notification": _email_notifications.get(cache_key),
    }


@app.post("/api/sbpa/sync/{package_id}", response_model=Dict[str, Any])
def sync_sbpa_status(package_id: str, background_tasks: BackgroundTasks, current_user: UserRecord = Depends(get_current_user)):
    """
    Poll SAP Build Process Automation for the workflow outcome (works on localhost without ngrok)
    and apply the My Inbox decision/comments if completed.
    """
    if package_id not in packages_db:
        raise HTTPException(status_code=404, detail="Package not found")
    if not SapSbpaClient.is_configured():
        raise HTTPException(status_code=400, detail="SAP Build Process Automation is not configured in .env")

    wf = db_get_sbpa_workflow(package_id)
    if not wf:
        package = packages_db[package_id]
        sc = scorecard_cache.get(package_id) or db_get_scorecard(package_id)
        if sc and sc.readiness_status == "HUMAN_REVIEW_REQUIRED":
            wf = SapSbpaClient.trigger_review_process(package, sc, current_user.email)
        if not wf:
            return {"status": "NOT_STARTED", "message": "No active SBPA workflow for this package."}

    outcome = SapSbpaClient.fetch_workflow_outcome(wf["workflow_instance_id"])
    if not outcome:
        return {"status": wf.get("status", "UNKNOWN"), "workflow": wf}

    if outcome["status"] == "COMPLETED":
        db_save_sbpa_workflow(
            package_id=package_id,
            workflow_instance_id=wf["workflow_instance_id"],
            definition_id=wf["definition_id"],
            reviewer_email=outcome.get("completed_by") or wf["reviewer_email"],
            status="COMPLETED",
            decision=outcome.get("decision"),
            comments=outcome.get("comments"),
        )
        result = _apply_human_review(
            package_id=package_id,
            reviewer_id=f"sbpa-{wf['workflow_instance_id'][:8]}",
            reviewer_name=(outcome.get("completed_by") or wf["reviewer_email"]).split("@")[0],
            reviewer_email=outcome.get("completed_by") or wf["reviewer_email"],
            role_str="COMPLIANCE_OFFICER",
            action=outcome["action"],
            comments=outcome["comments"],
            source="SapSbpaSync",
            background_tasks=background_tasks,
        )
        return {"status": "COMPLETED", "synced": True, **result}

    return {"status": outcome["status"], "synced": False, "workflow": wf}

@app.post("/api/packages/{package_id}/reset-review", response_model=Dict[str, Any])
@observe(name="API-ResetReview")
def reset_package_review(
    package_id: str,
    current_user: UserRecord = Depends(get_current_user)
):
    if package_id not in packages_db:
        raise HTTPException(status_code=404, detail="Package not found")

    package = packages_db[package_id]
    pkg_org = getattr(package, "org_id", "org_default")
    if current_user.role != UserRole.ADMIN and pkg_org != current_user.org_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You do not have access to compliance packages outside your organization."
        )

    package.is_human_reviewed = False
    package.human_review_log = None
    packages_db[package_id] = package

    # Invalidate cached scorecard and re-run
    scorecard_cache.invalidate(package_id)

    final_state = run_audit_workflow({
        "package": package,
        "findings": [],
        "scorecard": None,
        "trace_logs": []
    })

    # Cache and persist the new scorecard
    if final_state.get("scorecard"):
        scorecard_cache.put(package_id, final_state["scorecard"])
        db_save_scorecard(package_id, final_state["scorecard"])

    return {
        "message": "Package review status reset successfully",
        "package_id": package_id,
        "package": package,
        "scorecard": final_state["scorecard"]
    }

@app.delete("/api/packages/{package_id}")
@observe(name="API-DeletePackage")
def delete_package_endpoint(
    package_id: str,
    background_tasks: BackgroundTasks,
    current_user: UserRecord = Depends(get_current_user)
):
    """Permanently deletes a package, its stored documents, and its audit scorecard."""
    if package_id not in packages_db:
        raise HTTPException(status_code=404, detail="Package not found")

    package = packages_db[package_id]
    pkg_org = getattr(package, "org_id", "org_default")
    if current_user.role != UserRole.ADMIN and pkg_org != current_user.org_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You do not have access to compliance packages outside your organization."
        )

    # Invalidate memory and DB scorecard caches
    scorecard_cache.invalidate(package_id)
    db_delete_scorecard(package_id)

    # Delete package from SQLite and memory
    del packages_db[package_id]

    # Clean up uploaded RAG chunks and invalidate org query cache
    if pkg_org in _UPLOADED_CHUNKS_BY_ORG:
        _UPLOADED_CHUNKS_BY_ORG[pkg_org] = [
            c for c in _UPLOADED_CHUNKS_BY_ORG[pkg_org]
            if c.get("package_id") != package_id
        ]
    SteelRegulatoryRAG.invalidate_org_cache(pkg_org)

    LangfuseTracker.log_event(
        event_type="PACKAGE_DELETION",
        tool_name="PackageLifecycleManager",
        input_params={"package_id": package_id, "deleted_by": current_user.email},
        output_summary=f"Package {package_id} deleted by {current_user.email}",
        session_id=f"session-{package_id}"
    )
    background_tasks.add_task(LangfuseTracker.flush)

    return {
        "status": "SUCCESS",
        "message": f"Package '{package_id}' and all associated audit results have been deleted.",
        "package_id": package_id
    }

@app.post("/api/rag/query", response_model=RagQueryResponse)
@observe(name="API-RagQuery")
def query_regulatory_rag(
    request: RagQueryRequest,
    background_tasks: BackgroundTasks,
    current_user: UserRecord = Depends(get_current_user)
):
    """Answers user queries on CBAM steel regulations with grounded citations."""
    if len(request.query or "") > MAX_RAG_QUERY_CHARS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Query exceeds maximum allowed length of {MAX_RAG_QUERY_CHARS} characters.",
        )
    if not check_rate_limit(current_user.user_id, max_requests=20, window_seconds=60):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded (max 20 RAG queries per minute). Please wait briefly.",
        )
    t0 = time.time()
    res = SteelRegulatoryRAG.query(
        user_query=request.query,
        org_id=current_user.org_id,
        package_id=getattr(request, "package_id", None),
        packages_store=packages_db
    )
    t1 = time.time()

    LangfuseTracker.log_event(
        event_type="RAG_SEARCH",
        tool_name="SteelRegulatoryRAG",
        input_params={"query": request.query},
        output_summary=f"Found {len(res.citations)} regulatory citations.",
        latency_ms=int((t1 - t0) * 1000)
    )
    background_tasks.add_task(LangfuseTracker.flush)

    return res

@app.get("/api/reports/pdf/{package_id}")
@observe(name="API-GeneratePDFReport")
def generate_pdf_report(
    package_id: str,
    background_tasks: BackgroundTasks,
    current_user: UserRecord = Depends(get_current_user)
):
    """Generates a downloadable ReportLab PDF audit readiness report."""
    if package_id not in packages_db:
        raise HTTPException(status_code=404, detail="Package not found")

    package = packages_db[package_id]
    pkg_org = getattr(package, "org_id", "org_default")
    if current_user.role != UserRole.ADMIN and pkg_org != current_user.org_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You do not have access to compliance packages outside your organization."
        )

    # Use cached or database scorecard if available (avoids full audit re-run for PDF generation)
    scorecard = scorecard_cache.get(package_id) or db_get_scorecard(package_id)
    if scorecard is None:
        # Fallback: re-run audit if no cached scorecard
        initial_state = {
            "package": package,
            "findings": [],
            "scorecard": None,
            "trace_logs": []
        }
        final_state = run_audit_workflow(initial_state)
        scorecard = final_state["scorecard"]
        scorecard_cache.put(package_id, scorecard)

    pdf_bytes = AuditPDFGenerator.generate(scorecard)
    background_tasks.add_task(LangfuseTracker.flush)
    
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=CarbonTrace_PreAudit_Report_{package_id}.pdf"}
    )

@app.get("/api/tracing/logs", response_model=List[TraceLog])
def get_tracing_logs(current_user: UserRecord = Depends(get_current_user)):
    """Returns Langfuse trace logs for observability."""
    return LangfuseTracker.get_all_traces()

@app.get("/api/cost/summary")
def get_cost_summary(current_user: UserRecord = Depends(get_current_user)):
    """
    Returns comprehensive AI cost and token usage summary.
    Includes per-operation breakdown, per-model breakdown, cache performance,
    and recent generation logs for the Cost Intelligence dashboard.
    """
    summary = LangfuseTracker.get_cost_summary()

    # Enrich with cache statistics from both caches
    summary["extraction_cache"] = extraction_cache.stats()
    summary["scorecard_cache"] = scorecard_cache.stats()
    summary["pricing_table"] = get_pricing_table()

    return summary

@app.post("/api/cost/reset")
@app.delete("/api/cost/summary")
def reset_cost_summary(current_user: UserRecord = Depends(get_current_user)):
    """
    Resets all AI cost intelligence metrics and recent LLM generation logs,
    allowing the Cost Intelligence dashboard to start fresh.
    """
    LangfuseTracker.clear_cost_data()
    return {"status": "SUCCESS", "message": "Cost intelligence data reset successfully."}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=config.HOST,
        port=config.PORT,
        reload=(config.HOST == "127.0.0.1"),
    )
