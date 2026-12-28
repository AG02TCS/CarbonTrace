from typing import TypedDict, List, Dict, Any, Optional
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import interrupt, Command
from models.schemas import SteelCBAMPackage, AuditFinding, ReadinessScorecard, CBAMInvestigationReport, FindingSeverity
from verification.steel_engine import (
    QuantityReconciliationTool,
    HeatBatchEvidenceChainTool,
    MissingDocumentDetector,
    AuditReadinessScorer
)
from agent.investigation_agent import CBAMInvestigationAgent
from tracing.langfuse_tracker import observe
import time
import uuid
from datetime import datetime, timezone

class AuditState(TypedDict):
    package: SteelCBAMPackage
    findings: List[AuditFinding]
    scorecard: Optional[ReadinessScorecard]
    investigation_report: Optional[CBAMInvestigationReport]
    trace_logs: List[Dict[str, Any]]

@observe(name="GraphNode-IngestDocumentPackage", as_type="span")
def ingest_node(state: AuditState) -> AuditState:
    package = state["package"]
    logs = state.get("trace_logs", [])
    logs.append({
        "step": "Ingest Document Package",
        "tool": "IngestNode",
        "message": f"Successfully ingested package '{package.package_name}' for CN Code {package.cn_code}",
        "status": "SUCCESS"
    })
    return {
        "package": package,
        "findings": [],
        "scorecard": None,
        "investigation_report": None,
        "trace_logs": logs
    }

@observe(name="GraphNode-QuantityReconciliation", as_type="span")
def quantity_check_node(state: AuditState) -> AuditState:
    package = state["package"]
    findings = state["findings"]
    logs = state["trace_logs"]

    t0 = time.time()
    q_findings = QuantityReconciliationTool.run(package)
    t1 = time.time()

    findings.extend(q_findings)
    logs.append({
        "step": "Quantity Reconciliation",
        "tool": "QuantityReconciliationTool",
        "message": f"Evaluated cross-document quantities. Generated {len(q_findings)} findings.",
        "latency_ms": int((t1 - t0) * 1000),
        "status": "SUCCESS"
    })
    return {
        "package": package,
        "findings": findings,
        "scorecard": None,
        "investigation_report": None,
        "trace_logs": logs
    }

@observe(name="GraphNode-EvidenceChainVerification", as_type="span")
def evidence_chain_node(state: AuditState) -> AuditState:
    package = state["package"]
    findings = state["findings"]
    logs = state["trace_logs"]

    t0 = time.time()
    c_findings = HeatBatchEvidenceChainTool.run(package)
    t1 = time.time()

    findings.extend(c_findings)
    logs.append({
        "step": "Evidence Chain Verification",
        "tool": "HeatBatchEvidenceChainTool",
        "message": f"Traced Heat/Batch IDs across submission bundle. Generated {len(c_findings)} findings.",
        "latency_ms": int((t1 - t0) * 1000),
        "status": "SUCCESS"
    })
    return {
        "package": package,
        "findings": findings,
        "scorecard": None,
        "investigation_report": None,
        "trace_logs": logs
    }

@observe(name="GraphNode-MissingDocumentDetection", as_type="span")
def missing_doc_node(state: AuditState) -> AuditState:
    package = state["package"]
    findings = state["findings"]
    logs = state["trace_logs"]

    t0 = time.time()
    m_findings = MissingDocumentDetector.run(package)
    t1 = time.time()

    findings.extend(m_findings)
    logs.append({
        "step": "Missing Document Detection",
        "tool": "MissingDocumentDetector",
        "message": f"Validated 5-document compliance bundle completeness. Generated {len(m_findings)} findings.",
        "latency_ms": int((t1 - t0) * 1000),
        "status": "SUCCESS"
    })
    return {
        "package": package,
        "findings": findings,
        "scorecard": None,
        "investigation_report": None,
        "trace_logs": logs
    }

@observe(name="GraphNode-AuditReadinessScoring", as_type="span")
def scorecard_node(state: AuditState) -> AuditState:
    package = state["package"]
    findings = state["findings"]
    logs = state["trace_logs"]

    t0 = time.time()
    scorecard = AuditReadinessScorer.calculate(package, findings)
    t1 = time.time()

    logs.append({
        "step": "Audit Readiness Scoring",
        "tool": "AuditReadinessScorer",
        "message": f"Calculated Audit Readiness Score: {scorecard.overall_score}/100 ({scorecard.readiness_status})",
        "latency_ms": int((t1 - t0) * 1000),
        "status": "SUCCESS"
    })
    return {
        "package": package,
        "findings": findings,
        "scorecard": scorecard,
        "investigation_report": None,
        "trace_logs": logs
    }

@observe(name="GraphNode-CBAMInvestigation", as_type="span")
def investigation_node(state: AuditState) -> AuditState:
    """
    CBAM Investigation Node:
    - Runs strictly AFTER deterministic scorecard is calculated.
    - Synthesizes root-cause hypotheses, business/audit impacts, and remediation plans.
    - Never calculates or alters deterministic scores.
    """
    package = state["package"]
    findings = state["findings"]
    scorecard = state["scorecard"]
    logs = state["trace_logs"]

    t0 = time.time()
    investigation_report = CBAMInvestigationAgent.run(package, scorecard)
    t1 = time.time()

    # Attach investigation report to the scorecard
    if scorecard:
        scorecard.investigation_report = investigation_report

    logs.append({
        "step": "CBAM Investigation & Root-Cause Synthesis",
        "tool": "CBAMInvestigationAgent",
        "message": f"Generated investigation dossier with {len(investigation_report.root_causes)} root-cause hypothesis(es). Routed to Compliance Officer.",
        "latency_ms": int((t1 - t0) * 1000),
        "status": "SUCCESS"
    })

    return {
        "package": package,
        "findings": findings,
        "scorecard": scorecard,
        "investigation_report": investigation_report,
        "trace_logs": logs
    }

@observe(name="GraphNode-CleanAuditFastPath", as_type="span")
def clean_summary_node(state: AuditState) -> AuditState:
    """Fast deterministic path for clean AUDIT_READY packages (skips LLM investigation)."""
    package = state["package"]
    findings = state["findings"]
    scorecard = state["scorecard"]
    logs = state["trace_logs"]

    t0 = time.time()
    clean_report = CBAMInvestigationReport(
        report_id=f"INV-{uuid.uuid4().hex[:8].upper()}",
        package_id=package.package_id,
        created_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        executive_audit_narrative=(
            "Clean narrative with no material findings requiring investigation. "
            "All mandatory documents, quantity tolerances, and Heat/Batch traceability checks passed."
        ),
        root_causes=[],
        business_and_audit_impacts=[],
        remediation_plan=[],
        evidence_citations_used=[],
        confidence_notes="Deterministic pre-audit checks passed cleanly; AI root-cause investigation skipped.",
        routed_to_role="Authorized Compliance Officer",
        review_status="PENDING_OFFICER_DECISION",
    )
    if scorecard:
        scorecard.investigation_report = clean_report

    logs.append({
        "step": "CBAM Investigation & Root-Cause Synthesis",
        "tool": "CleanFastPath",
        "message": "Skipped AI investigation: clean AUDIT_READY package.",
        "latency_ms": int((time.time() - t0) * 1000),
        "status": "SUCCESS",
    })
    return {
        "package": package,
        "findings": findings,
        "scorecard": scorecard,
        "investigation_report": clean_report,
        "trace_logs": logs,
    }


@observe(name="GraphNode-HumanReviewGate", as_type="span")
def human_review_gate_node(state: AuditState) -> AuditState:
    """
    Durable HITL checkpoint node:
    Pauses via LangGraph interrupt() when HUMAN_REVIEW_REQUIRED and not yet reviewed,
    then resumes cleanly with the officer's decision without re-running AI investigation.
    """
    package = state["package"]
    findings = state["findings"]
    scorecard = state["scorecard"]
    investigation_report = state.get("investigation_report")
    logs = state["trace_logs"]

    if scorecard and scorecard.readiness_status == "HUMAN_REVIEW_REQUIRED" and not package.is_human_reviewed:
        review_decision = interrupt({
            "package_id": package.package_id,
            "readiness_status": scorecard.readiness_status,
            "triggers": scorecard.human_review_triggers,
        })
        if isinstance(review_decision, dict):
            t0 = time.time()
            package.is_human_reviewed = True
            package.human_review_log = review_decision
            scorecard = AuditReadinessScorer.calculate(package, findings)
            if investigation_report is not None:
                scorecard.investigation_report = investigation_report
            logs.append({
                "step": "Human Review Checkpoint Resumed",
                "tool": "LangGraphInterruptGate",
                "message": f"Resumed from checkpoint with action '{review_decision.get('action')}'. Status: {scorecard.readiness_status}.",
                "latency_ms": int((time.time() - t0) * 1000),
                "status": "SUCCESS",
            })

    return {
        "package": package,
        "findings": findings,
        "scorecard": scorecard,
        "investigation_report": investigation_report,
        "trace_logs": logs,
    }


def route_after_scorecard(state: AuditState) -> str:
    """LangGraph conditional router: skip AI investigation for clean AUDIT_READY packages."""
    scorecard = state.get("scorecard")
    findings = state.get("findings") or []
    has_issues = any(f.severity != FindingSeverity.PASS for f in findings)
    if scorecard and scorecard.readiness_status == "AUDIT_READY" and not has_issues:
        return "clean_fast_path"
    return "investigation"


_CHECKPOINTER = MemorySaver()
_ACTIVE_THREAD_BY_PKG: Dict[str, str] = {}


def build_audit_graph():
    workflow = StateGraph(AuditState)
    workflow.add_node("ingest", ingest_node)
    workflow.add_node("quantity_check", quantity_check_node)
    workflow.add_node("evidence_chain", evidence_chain_node)
    workflow.add_node("missing_doc_check", missing_doc_node)
    workflow.add_node("scorecard", scorecard_node)
    workflow.add_node("clean_fast_path", clean_summary_node)
    workflow.add_node("investigation", investigation_node)
    workflow.add_node("human_review_gate", human_review_gate_node)

    workflow.set_entry_point("ingest")
    workflow.add_edge("ingest", "quantity_check")
    workflow.add_edge("quantity_check", "evidence_chain")
    workflow.add_edge("evidence_chain", "missing_doc_check")
    workflow.add_edge("missing_doc_check", "scorecard")
    workflow.add_conditional_edges(
        "scorecard",
        route_after_scorecard,
        {
            "clean_fast_path": "clean_fast_path",
            "investigation": "investigation",
        },
    )
    workflow.add_edge("clean_fast_path", END)
    workflow.add_edge("investigation", "human_review_gate")
    workflow.add_edge("human_review_gate", END)

    return workflow.compile(checkpointer=_CHECKPOINTER)


# Global compiled agent
audit_agent = build_audit_graph()


@observe(name="LangGraphAuditAgent", as_type="agent")
def run_audit_workflow(initial_state: AuditState) -> AuditState:
    """Invokes the LangGraph audit agent with per-run checkpointing."""
    if "investigation_report" not in initial_state:
        initial_state["investigation_report"] = None
    pkg_id = initial_state["package"].package_id
    thread_id = f"{pkg_id}:{uuid.uuid4().hex[:8]}"
    _ACTIVE_THREAD_BY_PKG[pkg_id] = thread_id
    return audit_agent.invoke(
        initial_state,
        config={"configurable": {"thread_id": thread_id}},
    )


@observe(name="LangGraphAuditResume", as_type="agent")
def resume_audit_with_review(package: SteelCBAMPackage, review_log_dict: Dict[str, Any]) -> AuditState:
    """
    Resumes a paused LangGraph HITL checkpoint via Command(resume=...) if present;
    falls back cleanly to a fresh workflow run if no checkpoint is in memory.
    """
    thread_id = _ACTIVE_THREAD_BY_PKG.get(package.package_id)
    if thread_id:
        cfg = {"configurable": {"thread_id": thread_id}}
        snapshot = audit_agent.get_state(cfg)
        if snapshot and snapshot.next:
            return audit_agent.invoke(Command(resume=review_log_dict), config=cfg)

    return run_audit_workflow({
        "package": package,
        "findings": [],
        "scorecard": None,
        "investigation_report": None,
        "trace_logs": [],
    })
