import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from sample_data.demo_packages import get_demo_packages
from verification.steel_engine import QuantityReconciliationTool, HeatBatchEvidenceChainTool, MissingDocumentDetector, AuditReadinessScorer
from agent.audit_graph import audit_agent
from rag.cbam_steel_rag import SteelRegulatoryRAG
from reports.pdf_generator import AuditPDFGenerator

def test_package_a_pass():
    pkgs = get_demo_packages()
    pkg_a = pkgs["pkg_steel_a"]
    
    q_findings = QuantityReconciliationTool.run(pkg_a)
    assert any(f.severity == "PASS" for f in q_findings)
    assert all(hasattr(f, "rule_id") for f in q_findings)

    c_findings = HeatBatchEvidenceChainTool.run(pkg_a)
    assert any(f.severity == "PASS" for f in c_findings)

    m_findings = MissingDocumentDetector.run(pkg_a)
    assert any(f.severity == "PASS" for f in m_findings)

    scorecard = AuditReadinessScorer.calculate(pkg_a, q_findings + c_findings + m_findings)
    assert scorecard.overall_score >= 90
    assert scorecard.readiness_status == "AUDIT_READY"
    assert "LEGAL DISCLAIMER" in scorecard.disclaimer

def test_package_b_fail_with_provenance_and_discrepancy():
    pkgs = get_demo_packages()
    pkg_b = pkgs["pkg_steel_b"]

    q_findings = QuantityReconciliationTool.run(pkg_b)
    crit_q = [f for f in q_findings if f.severity == "CRITICAL" and f.category == "Quantity Reconciliation"]
    assert len(crit_q) > 0
    assert crit_q[0].rule_id == "RULE_QTY_RECON_01"
    assert len(crit_q[0].provenance) >= 2

    c_findings = HeatBatchEvidenceChainTool.run(pkg_b)
    crit_c = [f for f in c_findings if f.severity == "CRITICAL" and f.category == "Evidence Chain"]
    assert len(crit_c) > 0
    assert crit_c[0].rule_id == "RULE_HEAT_CHAIN_02"

    scorecard = AuditReadinessScorer.calculate(pkg_b, q_findings + c_findings)
    assert scorecard.overall_score < 60
    assert scorecard.requires_human_review is True
    assert scorecard.readiness_status == "HUMAN_REVIEW_REQUIRED"
    assert len(scorecard.human_review_triggers) >= 2
    assert len(scorecard.discrepancies) > 0
    assert scorecard.discrepancies[0].metric_name == "Declared Net Quantity (MT)"

def test_guardrail_6_low_confidence_trigger():
    pkgs = get_demo_packages()
    pkg = pkgs["pkg_steel_a"].copy(deep=True)
    # Lower confidence below 0.70
    pkg.declared_quantity_mt.confidence = 0.65
    
    scorecard = AuditReadinessScorer.calculate(pkg, [])
    assert scorecard.requires_human_review is True
    assert scorecard.readiness_status == "HUMAN_REVIEW_REQUIRED"
    assert any("Low Extraction Confidence" in t for t in scorecard.human_review_triggers)

def test_guardrail_6_missing_verifier_and_docs_trigger():
    pkgs = get_demo_packages()
    pkg_c = pkgs["pkg_steel_c"]
    
    scorecard = AuditReadinessScorer.calculate(pkg_c, [])
    assert scorecard.requires_human_review is True
    assert scorecard.readiness_status == "HUMAN_REVIEW_REQUIRED"
    assert any("Accredited Verifier Statement" in t for t in scorecard.human_review_triggers)
    assert any("Verifier Accreditation ID" in t for t in scorecard.human_review_triggers)

def test_guardrail_6_compliance_review_acknowledgement_and_reverification():
    pkgs = get_demo_packages()
    pkg = pkgs["pkg_steel_a"].copy(deep=True)
    pkg.declared_quantity_mt.confidence = 0.60  # Triggers review
    
    # Pre-review check
    sc_before = AuditReadinessScorer.calculate(pkg, [])
    assert sc_before.readiness_status == "HUMAN_REVIEW_REQUIRED"
    
    # Compliance Officer acknowledges and overrides
    pkg.is_human_reviewed = True
    pkg.human_review_log = {
        "reviewer_id": "usr_compliance_1",
        "reviewer_name": "Senior Compliance Officer",
        "reviewer_email": "compliance@acme.com",
        "role": "Compliance Officer",
        "action": "ACKNOWLEDGE_AND_OVERRIDE",
        "comments": "Verified paper documents against customs declaration stamp. Confidence manually validated.",
        "timestamp": "2026-09-20T10:00:00Z",
        "triggers": sc_before.human_review_triggers
    }
    
    # Re-verification calculation
    sc_after = AuditReadinessScorer.calculate(pkg, [])
    assert sc_after.is_human_reviewed is True
    assert sc_after.readiness_status == "AUDIT_READY"
    assert sc_after.human_review_log.action == "ACKNOWLEDGE_AND_OVERRIDE"

def test_guardrail_6_compliance_rejection():
    pkgs = get_demo_packages()
    pkg = pkgs["pkg_steel_b"].copy(deep=True)
    
    pkg.is_human_reviewed = True
    pkg.human_review_log = {
        "reviewer_id": "usr_compliance_1",
        "reviewer_name": "Senior Compliance Officer",
        "reviewer_email": "compliance@acme.com",
        "role": "Compliance Officer",
        "action": "REJECT_PACKAGE",
        "comments": "Heat mismatch cannot be explained. Shipment failed audit.",
        "timestamp": "2026-09-20T10:00:00Z",
        "triggers": []
    }
    
    q_findings = QuantityReconciliationTool.run(pkg)
    c_findings = HeatBatchEvidenceChainTool.run(pkg)
    sc = AuditReadinessScorer.calculate(pkg, q_findings + c_findings)
    assert sc.readiness_status == "REJECTED"

def test_langgraph_agent_invocation():
    pkgs = get_demo_packages()
    pkg_a = pkgs["pkg_steel_a"]

    initial_state = {
        "package": pkg_a,
        "findings": [],
        "scorecard": None,
        "trace_logs": []
    }
    final_state = audit_agent.invoke(
        initial_state,
        config={"configurable": {"thread_id": "test_pkg_a"}},
    )
    assert final_state["scorecard"] is not None
    assert final_state["scorecard"].overall_score >= 90
    assert final_state["scorecard"].readiness_status == "AUDIT_READY"

def test_rag_query():
    res = SteelRegulatoryRAG.query("What are the document rules under Article 3 for steel?")
    assert len(res.citations) > 0
    assert "Article" in res.citations[0].article
    assert "Source Evidence Paths" in res.answer or "CBAM Regulatory Evidence Guidance" in res.answer

def test_pdf_generation():
    pkgs = get_demo_packages()
    pkg_b = pkgs["pkg_steel_b"]
    
    q_findings = QuantityReconciliationTool.run(pkg_b)
    scorecard = AuditReadinessScorer.calculate(pkg_b, q_findings)
    
    pdf_bytes = AuditPDFGenerator.generate(scorecard)
    assert len(pdf_bytes) > 500
    assert pdf_bytes.startswith(b"%PDF")


def test_langgraph_hitl_interrupt_and_resume():
    from agent.audit_graph import run_audit_workflow, resume_audit_with_review

    pkgs = get_demo_packages()
    pkg_b = pkgs["pkg_steel_b"].model_copy(deep=True)
    paused_state = run_audit_workflow({
        "package": pkg_b,
        "findings": [],
        "scorecard": None,
        "investigation_report": None,
        "trace_logs": [],
    })
    assert "__interrupt__" in paused_state
    assert paused_state["scorecard"].readiness_status == "HUMAN_REVIEW_REQUIRED"

    resumed_state = resume_audit_with_review(
        pkg_b,
        {
            "reviewer_id": "usr_officer",
            "reviewer_name": "Compliance Officer",
            "reviewer_email": "officer@steel.com",
            "role": "Compliance Officer",
            "action": "REJECT_PACKAGE",
            "comments": "Rejected at LangGraph checkpoint.",
            "timestamp": "2026-12-28T07:00:00Z",
            "triggers": paused_state["scorecard"].human_review_triggers,
        },
    )
    assert resumed_state["scorecard"].readiness_status == "REJECTED"
    assert any("Resumed from checkpoint" in log.get("message", "") for log in resumed_state["trace_logs"])
