import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import pytest
from sample_data.demo_packages import get_demo_packages
from agent.audit_graph import audit_agent, run_audit_workflow
from agent.investigation_agent import CBAMInvestigationAgent
from reports.pdf_generator import AuditPDFGenerator
from models.schemas import FindingSeverity

def test_investigation_agent_compliant_package_clean_narrative():
    """Test that a compliant package produces a clean narrative with no material findings."""
    pkgs = get_demo_packages()
    pkg_a = pkgs["pkg_steel_a"]

    initial_state = {
        "package": pkg_a,
        "findings": [],
        "scorecard": None,
        "investigation_report": None,
        "trace_logs": []
    }

    final_state = run_audit_workflow(initial_state)
    scorecard = final_state.get("scorecard")
    inv_report = final_state.get("investigation_report")

    # 1. Deterministic score must NOT be modified by the agent
    assert scorecard is not None
    assert scorecard.overall_score >= 90
    assert scorecard.readiness_status == "AUDIT_READY"

    # 2. Investigation Report must exist and contain clean narrative
    assert inv_report is not None
    assert "Clean narrative with no material findings requiring investigation." in inv_report.executive_audit_narrative
    assert len(inv_report.root_causes) == 0
    assert inv_report.routed_to_role == "Authorized Compliance Officer"
    assert inv_report.review_status == "PENDING_OFFICER_DECISION"
    assert "HYPOTHESIS NOTICE" in inv_report.hypothesis_disclaimer

def test_investigation_agent_discrepancy_package_hypotheses_and_evidence_ids():
    """Test that discrepancy package produces [HYPOTHESIS] root causes referencing deterministic evidence IDs only."""
    pkgs = get_demo_packages()
    pkg_b = pkgs["pkg_steel_b"]

    initial_state = {
        "package": pkg_b,
        "findings": [],
        "scorecard": None,
        "investigation_report": None,
        "trace_logs": []
    }

    final_state = run_audit_workflow(initial_state)
    scorecard = final_state.get("scorecard")
    inv_report = final_state.get("investigation_report")

    assert scorecard is not None
    assert inv_report is not None
    assert scorecard.investigation_report is not None
    assert len(scorecard.evidence_store) > 0

    # 1. Non-mutation guardrail: deterministic scores and status remain intact
    assert scorecard.overall_score < 60
    assert scorecard.readiness_status == "HUMAN_REVIEW_REQUIRED"

    # 2. Root causes must be labeled [HYPOTHESIS] with valid hypothesis_strength
    assert len(inv_report.root_causes) > 0
    for rc in inv_report.root_causes:
        assert rc.is_hypothesis is True
        assert rc.likely_root_cause.startswith("[HYPOTHESIS]")
        assert rc.hypothesis_strength in ["LOW", "MEDIUM", "HIGH"]
        # Zero Evidence Generation guardrail: must reference deterministic evidence store IDs ONLY
        for eid in rc.evidence_ids:
            assert eid in scorecard.evidence_store, f"Evidence ID {eid} must exist in deterministic evidence store"

    # 3. Textual Business & Audit Impact (no agent-generated severity ratings)
    assert len(inv_report.business_and_audit_impacts) > 0
    for imp in inv_report.business_and_audit_impacts:
        assert isinstance(imp.area, str) and len(imp.area) > 0
        assert isinstance(imp.business_and_audit_implications, str) and len(imp.business_and_audit_implications) > 0

    # 4. Remediation actions
    assert len(inv_report.remediation_actions) > 0
    for rem in inv_report.remediation_actions:
        assert rem.priority >= 1
        assert rem.target_party in ["Supplier / Mill", "Freight Forwarder", "Accredited Verifier", "Internal Compliance Officer"]

    # 5. Routing to Compliance Officer
    assert inv_report.routed_to_role == "Authorized Compliance Officer"
    assert inv_report.review_status == "PENDING_OFFICER_DECISION"

def test_investigation_agent_requires_deterministic_verification():
    """Verify that calling investigation agent directly without deterministic verification fails guardrail."""
    pkgs = get_demo_packages()
    pkg = pkgs["pkg_steel_a"]

    with pytest.raises(ValueError, match="Deterministic verification must be completed"):
        CBAMInvestigationAgent.run(pkg, None)

def test_pdf_generation_with_investigation_dossier():
    """Verify that PDF generation renders the investigation dossier with hydrated evidence store records."""
    pkgs = get_demo_packages()
    pkg_b = pkgs["pkg_steel_b"]

    initial_state = {
        "package": pkg_b,
        "findings": [],
        "scorecard": None,
        "investigation_report": None,
        "trace_logs": []
    }
    final_state = run_audit_workflow(initial_state)
    scorecard = final_state["scorecard"]

    pdf_bytes = AuditPDFGenerator.generate(scorecard)
    assert len(pdf_bytes) > 1000
    assert pdf_bytes.startswith(b"%PDF")
