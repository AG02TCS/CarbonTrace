from typing import TypedDict, List, Dict, Any, Optional
from langgraph.graph import StateGraph, END
from models.schemas import SteelCBAMPackage, AuditFinding, ReadinessScorecard, CBAMInvestigationReport
from verification.steel_engine import (
    QuantityReconciliationTool,
    HeatBatchEvidenceChainTool,
    MissingDocumentDetector,
    AuditReadinessScorer
)
from agent.investigation_agent import CBAMInvestigationAgent
from tracing.langfuse_tracker import observe
import time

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

def build_audit_graph():
    workflow = StateGraph(AuditState)
    workflow.add_node("ingest", ingest_node)
    workflow.add_node("quantity_check", quantity_check_node)
    workflow.add_node("evidence_chain", evidence_chain_node)
    workflow.add_node("missing_doc_check", missing_doc_node)
    workflow.add_node("scorecard", scorecard_node)
    workflow.add_node("investigation", investigation_node)

    workflow.set_entry_point("ingest")
    workflow.add_edge("ingest", "quantity_check")
    workflow.add_edge("quantity_check", "evidence_chain")
    workflow.add_edge("evidence_chain", "missing_doc_check")
    workflow.add_edge("missing_doc_check", "scorecard")
    workflow.add_edge("scorecard", "investigation")
    workflow.add_edge("investigation", END)

    return workflow.compile()

# Global compiled agent
audit_agent = build_audit_graph()

@observe(name="LangGraphAuditAgent", as_type="agent")
def run_audit_workflow(initial_state: AuditState) -> AuditState:
    """Invokes the LangGraph audit agent within a Langfuse agent-typed observation context."""
    if "investigation_report" not in initial_state:
        initial_state["investigation_report"] = None
    return audit_agent.invoke(initial_state)
