"""
=============================================================================
CarbonTrace CBT-ERU  — Comprehensive Test Suite
=============================================================================
Covers ALL 15 test domains:
  1.  Unit Testing
  2.  Integration Testing
  3.  API Testing
  4.  End-to-End Testing
  5.  Regression Testing
  6.  RBAC / Security Testing
  7.  Performance Testing
  8.  AI Extraction Testing
  9.  GraphRAG Testing
  10. Guardrail Testing
  11. Human-in-the-Loop Testing
  12. PDF Report Testing
  13. Cost Monitoring Testing
  14. Observability Testing
  15. User Acceptance Testing
=============================================================================
"""

import sys
import os
import time
import concurrent.futures

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest
from fastapi.testclient import TestClient

from main import app, packages_db
from auth.store import users_db, orgs_db
from models.schemas import (
    SteelCBAMPackage, ExtractedValue, FindingSeverity,
    CBAMInvestigationReport, ReadinessScorecard, AuditFinding, EvidenceProvenance
)
from models.auth_schemas import UserRole
from sample_data.demo_packages import get_demo_packages
from verification.steel_engine import (
    QuantityReconciliationTool, HeatBatchEvidenceChainTool,
    MissingDocumentDetector, AuditReadinessScorer
)
from agent.audit_graph import audit_agent, run_audit_workflow
from agent.investigation_agent import CBAMInvestigationAgent
from parsers.doc_parser import DocumentParser
from parsers.gemini_extractor import GeminiDocumentExtractor
from parsers.extraction_cache import ExtractionCache
from verification.scorecard_cache import ScorecardCache
from tracing.langfuse_tracker import LangfuseTracker
from tracing.pricing import estimate_cost, get_pricing_table, GEMINI_PRICING
from rag.cbam_steel_rag import SteelRegulatoryRAG
from reports.pdf_generator import AuditPDFGenerator

client = TestClient(app)

# ── Shared fixtures ────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def reset_all_dbs():
    """Full isolation: reset users, orgs, and packages before each test."""
    users_db.clear()
    orgs_db.clear()
    packages_db.clear()
    LangfuseTracker.clear_cost_data()
    yield
    users_db.clear()
    orgs_db.clear()
    packages_db.clear()


def _register(name="Officer", email="officer@test.com",
               password="Password123!", org="TestOrg"):
    """Helper: register user, return (token, user_id, headers)."""
    res = client.post("/api/auth/register", json={
        "name": name, "email": email,
        "password": password, "organization_name": org
    }).json()
    token = res["access_token"]
    user_id = res["user"]["user_id"]
    return token, user_id, {"Authorization": f"Bearer {token}"}


def _upload_pkg(headers, pkg_name="TestPkg", supplier="TestSupplier",
                cn_code="7207.11", files=None):
    """Helper: upload a minimal package, return response JSON."""
    if files is None:
        files = [
            ("files", ("decl.csv",
                        b"Supplier Declaration\nQuantity: 1200 MT\nHeat ID: HEAT-101\nRoute: BF-BOF",
                        "text/csv")),
            ("files", ("invoice.csv",
                        b"Commercial Invoice\nQuantity Net: 1200 MT\nHeat Batch: HEAT-101",
                        "text/csv")),
        ]
    return client.post(
        "/api/packages/upload",
        data={"package_name": pkg_name, "supplier_name": supplier, "cn_code": cn_code},
        files=files,
        headers=headers,
    ).json()


# =============================================================================
# 1. UNIT TESTS
# =============================================================================

class TestUnit:

    def test_extracted_value_model_construction(self):
        """Unit: ExtractedValue Pydantic model builds correctly."""
        ev = ExtractedValue(
            value="1250.0 MT", doc_name="supplier_decl.pdf", page_num=2,
            snippet="Net Weight: 1250.0 MT", confidence=0.97,
            extraction_method="Gemini 2.0 Flash"
        )
        assert ev.value == "1250.0 MT"
        assert ev.confidence == 0.97
        assert ev.page_num == 2

    def test_quantity_reconciliation_tool_pass(self):
        """Unit: QuantityReconciliationTool returns PASS for aligned quantities."""
        pkgs = get_demo_packages()
        findings = QuantityReconciliationTool.run(pkgs["pkg_steel_a"])
        assert any(f.severity == "PASS" for f in findings)
        assert all(hasattr(f, "rule_id") for f in findings)

    def test_quantity_reconciliation_tool_critical_discrepancy(self):
        """Unit: QuantityReconciliationTool returns CRITICAL when quantities differ."""
        pkgs = get_demo_packages()
        crits = [f for f in QuantityReconciliationTool.run(pkgs["pkg_steel_b"])
                 if f.severity == "CRITICAL" and f.category == "Quantity Reconciliation"]
        assert len(crits) > 0
        assert crits[0].rule_id == "RULE_QTY_RECON_01"
        assert len(crits[0].provenance) >= 2

    def test_heat_batch_evidence_chain_tool_pass(self):
        """Unit: HeatBatchEvidenceChainTool returns PASS for matched Heat IDs."""
        pkgs = get_demo_packages()
        findings = HeatBatchEvidenceChainTool.run(pkgs["pkg_steel_a"])
        assert any(f.severity == "PASS" for f in findings)

    def test_heat_batch_evidence_chain_tool_critical_mismatch(self):
        """Unit: HeatBatchEvidenceChainTool returns CRITICAL for Heat ID mismatch."""
        pkgs = get_demo_packages()
        crits = [f for f in HeatBatchEvidenceChainTool.run(pkgs["pkg_steel_b"])
                 if f.severity == "CRITICAL" and f.category == "Evidence Chain"]
        assert len(crits) > 0
        assert crits[0].rule_id == "RULE_HEAT_CHAIN_02"

    def test_missing_document_detector_pass(self):
        """Unit: MissingDocumentDetector returns PASS for complete 5-doc bundle."""
        pkgs = get_demo_packages()
        findings = MissingDocumentDetector.run(pkgs["pkg_steel_a"])
        assert any(f.severity == "PASS" for f in findings)

    def test_audit_readiness_scorer_produces_valid_scorecard(self):
        """Unit: AuditReadinessScorer.calculate returns a ReadinessScorecard."""
        pkgs = get_demo_packages()
        findings = QuantityReconciliationTool.run(pkgs["pkg_steel_a"])
        scorecard = AuditReadinessScorer.calculate(pkgs["pkg_steel_a"], findings)
        assert isinstance(scorecard, ReadinessScorecard)
        assert 0 <= scorecard.overall_score <= 100
        assert scorecard.readiness_status in [
            "AUDIT_READY", "CONDITIONAL_PASS", "HUMAN_REVIEW_REQUIRED",
            "AUDIT_RISK", "REJECTED"
        ]

    def test_scorecard_contains_legal_disclaimer(self):
        """Unit: Every scorecard includes LEGAL DISCLAIMER text."""
        pkgs = get_demo_packages()
        scorecard = AuditReadinessScorer.calculate(pkgs["pkg_steel_a"], [])
        assert "LEGAL DISCLAIMER" in scorecard.disclaimer

    def test_extraction_cache_miss_then_hit(self):
        """Unit: ExtractionCache returns None on miss, cached data on hit."""
        cache = ExtractionCache(max_size=5, ttl_seconds=60)
        content = b"sample pdf bytes"
        filename = "test.pdf"
        assert cache.get(content, filename) is None
        cache.put(content, filename, {"doc_type": "commercial_invoice"})
        assert cache.get(content, filename)["doc_type"] == "commercial_invoice"

    def test_extraction_cache_lru_eviction(self):
        """Unit: ExtractionCache evicts LRU entry when capacity exceeded."""
        cache = ExtractionCache(max_size=2, ttl_seconds=60)
        cache.put(b"a", "a.pdf", {"id": 1})
        cache.put(b"b", "b.pdf", {"id": 2})
        cache.get(b"a", "a.pdf")  # Refresh 'a' — 'b' is now LRU
        cache.put(b"c", "c.pdf", {"id": 3})  # Evicts 'b'
        assert cache.get(b"b", "b.pdf") is None
        assert cache.get(b"a", "a.pdf") is not None

    def test_extraction_cache_ttl_expiry(self):
        """Unit: ExtractionCache expires entries after TTL elapses."""
        cache = ExtractionCache(max_size=5, ttl_seconds=1)
        cache.put(b"x", "x.pdf", {"doc_type": "temp"})
        assert cache.get(b"x", "x.pdf") is not None
        time.sleep(1.5)
        assert cache.get(b"x", "x.pdf") is None

    def test_extraction_cache_sha256_keying(self):
        """Unit: ExtractionCache uses SHA-256 — different content = different keys."""
        cache = ExtractionCache(max_size=5, ttl_seconds=60)
        cache.put(b"content_a", "f.pdf", {"id": "a"})
        cache.put(b"content_b", "f.pdf", {"id": "b"})
        assert cache.get(b"content_a", "f.pdf")["id"] == "a"
        assert cache.get(b"content_b", "f.pdf")["id"] == "b"

    def test_scorecard_cache_miss_hit_invalidate(self):
        """Unit: ScorecardCache handles miss, hit, and invalidation correctly."""
        sc = ScorecardCache()
        assert sc.get("pkg_x") is None
        sc.put("pkg_x", {"score": 95})
        assert sc.get("pkg_x") is not None
        sc.invalidate("pkg_x")
        assert sc.get("pkg_x") is None

    def test_pricing_known_model(self):
        """Unit: estimate_cost returns correct USD cost for a known model."""
        result = estimate_cost("gemini-2.0-flash", input_tokens=1_000, output_tokens=500)
        assert result["model"] == "gemini-2.0-flash"
        assert result["total_cost_usd"] > 0
        assert result["pricing_source"] == "configured"

    def test_pricing_zero_tokens(self):
        """Unit: Zero tokens produces zero cost (cache-hit scenario)."""
        result = estimate_cost("gemini-2.0-flash", input_tokens=0, output_tokens=0)
        assert result["total_cost_usd"] == 0.0

    def test_pricing_unknown_model_fallback(self):
        """Unit: Unknown model falls back to default pricing config."""
        result = estimate_cost("gemini-999.0-ultra", input_tokens=500, output_tokens=200)
        assert result["pricing_source"] == "default_fallback"
        assert result["total_cost_usd"] > 0


# =============================================================================
# 2. INTEGRATION TESTS
# =============================================================================

class TestIntegration:

    def test_full_deterministic_pipeline_pkg_a(self):
        """Integration: Complete deterministic pipeline for compliant Package A."""
        pkgs = get_demo_packages()
        pkg_a = pkgs["pkg_steel_a"]
        q = QuantityReconciliationTool.run(pkg_a)
        c = HeatBatchEvidenceChainTool.run(pkg_a)
        m = MissingDocumentDetector.run(pkg_a)
        sc = AuditReadinessScorer.calculate(pkg_a, q + c + m)
        assert sc.overall_score >= 90
        assert sc.readiness_status == "AUDIT_READY"
        assert sc.quantity_reconciled is True
        assert sc.evidence_chain_intact is True

    def test_full_deterministic_pipeline_pkg_b_fails(self):
        """Integration: Discrepant Package B produces HUMAN_REVIEW_REQUIRED."""
        pkgs = get_demo_packages()
        pkg_b = pkgs["pkg_steel_b"]
        q = QuantityReconciliationTool.run(pkg_b)
        c = HeatBatchEvidenceChainTool.run(pkg_b)
        sc = AuditReadinessScorer.calculate(pkg_b, q + c)
        assert sc.overall_score < 60
        assert sc.readiness_status == "HUMAN_REVIEW_REQUIRED"
        assert sc.requires_human_review is True
        assert len(sc.discrepancies) > 0

    def test_langgraph_then_investigation_integration(self):
        """Integration: LangGraph audit + Investigation Agent sequential flow."""
        pkgs = get_demo_packages()
        state = run_audit_workflow({
            "package": pkgs["pkg_steel_b"],
            "findings": [], "scorecard": None,
            "investigation_report": None, "trace_logs": []
        })
        sc = state["scorecard"]
        inv = state["investigation_report"]
        assert sc is not None
        assert inv is not None
        assert sc.investigation_report is not None
        assert sc.overall_score < 60  # Scores not modified

    def test_investigation_report_attached_to_scorecard(self):
        """Integration: investigation_report object is attached to scorecard."""
        pkgs = get_demo_packages()
        state = run_audit_workflow({
            "package": pkgs["pkg_steel_b"],
            "findings": [], "scorecard": None,
            "investigation_report": None, "trace_logs": []
        })
        assert isinstance(state["scorecard"].investigation_report, CBAMInvestigationReport)

    def test_pdf_generation_after_langgraph_run(self):
        """Integration: PDF generates successfully after a LangGraph run."""
        pkgs = get_demo_packages()
        state = run_audit_workflow({
            "package": pkgs["pkg_steel_b"],
            "findings": [], "scorecard": None,
            "investigation_report": None, "trace_logs": []
        })
        pdf_bytes = AuditPDFGenerator.generate(state["scorecard"])
        assert pdf_bytes.startswith(b"%PDF")
        assert len(pdf_bytes) > 1000

    def test_scorecard_cache_populated_after_upload(self):
        """Integration: Scorecard cache is populated after package upload via API."""
        _, _, headers = _register(email="cache@test.com")
        res = _upload_pkg(headers)
        pkg_id = res["package_id"]
        from verification.scorecard_cache import scorecard_cache
        assert scorecard_cache.get(pkg_id) is not None


# =============================================================================
# 3. API TESTS
# =============================================================================

class TestAPI:

    def test_health_endpoint(self):
        """API: GET /api/health returns HEALTHY status."""
        res = client.get("/api/health")
        assert res.status_code == 200
        assert res.json()["status"] == "HEALTHY"
        assert "CarbonTrace" in res.json()["platform"]

    def test_packages_list_requires_auth(self):
        """API: GET /api/packages returns 401 without auth token."""
        assert client.get("/api/packages").status_code == 401

    def test_packages_list_authenticated(self):
        """API: GET /api/packages returns 200 list with valid token."""
        _, _, headers = _register(email="list@test.com")
        res = client.get("/api/packages", headers=headers)
        assert res.status_code == 200
        assert isinstance(res.json(), list)

    def test_upload_package_endpoint(self):
        """API: POST /api/packages/upload creates package and returns scorecard."""
        _, _, headers = _register(email="upload@test.com")
        res = _upload_pkg(headers, pkg_name="API Test Package")
        assert "package_id" in res
        assert res["package"]["supplier_name"] == "TestSupplier"
        assert res["scorecard"]["package_id"] == res["package_id"]

    def test_audit_run_endpoint(self):
        """API: POST /api/audit/run/{id} runs verification and returns scorecard."""
        _, _, headers = _register(email="auditrun@test.com")
        pkg_id = _upload_pkg(headers)["package_id"]
        res = client.post(f"/api/audit/run/{pkg_id}", headers=headers)
        assert res.status_code == 200
        data = res.json()
        assert "overall_score" in data
        assert "readiness_status" in data

    def test_audit_run_unknown_package_404(self):
        """API: POST /api/audit/run/NONEXISTENT returns 404."""
        _, _, headers = _register(email="notfound@test.com")
        assert client.post("/api/audit/run/pkg_NONEXISTENT_999", headers=headers).status_code == 404

    def test_rag_query_endpoint(self):
        """API: POST /api/rag/query returns answer and citations."""
        _, _, headers = _register(email="rag@test.com")
        res = client.post("/api/rag/query",
                          json={"query": "What documents are required under CBAM for steel imports?"},
                          headers=headers)
        assert res.status_code == 200
        data = res.json()
        assert "answer" in data
        assert len(data["citations"]) > 0

    def test_rag_query_requires_auth(self):
        """API: POST /api/rag/query returns 401 without token."""
        assert client.post("/api/rag/query", json={"query": "test"}).status_code == 401

    def test_pdf_report_endpoint(self):
        """API: GET /api/reports/pdf/{id} returns valid PDF bytes."""
        _, _, headers = _register(email="pdf@test.com")
        pkg_id = _upload_pkg(headers)["package_id"]
        res = client.get(f"/api/reports/pdf/{pkg_id}", headers=headers)
        assert res.status_code == 200
        assert res.headers["content-type"] == "application/pdf"
        assert res.content[:4] == b"%PDF"

    def test_pdf_report_404_for_unknown_package(self):
        """API: GET /api/reports/pdf/UNKNOWN returns 404."""
        _, _, headers = _register(email="pdf404@test.com")
        assert client.get("/api/reports/pdf/pkg_MISSING", headers=headers).status_code == 404

    def test_cost_summary_endpoint(self):
        """API: GET /api/cost/summary returns full cost dashboard data."""
        _, _, headers = _register(email="cost@test.com")
        res = client.get("/api/cost/summary", headers=headers)
        assert res.status_code == 200
        data = res.json()
        for key in ["total_llm_calls", "total_tokens", "estimated_total_cost_usd",
                    "cache_hit_rate_pct", "by_operation", "by_model",
                    "extraction_cache", "scorecard_cache", "pricing_table"]:
            assert key in data, f"Missing key: {key}"

    def test_tracing_logs_endpoint(self):
        """API: GET /api/tracing/logs returns a list."""
        _, _, headers = _register(email="trace@test.com")
        res = client.get("/api/tracing/logs", headers=headers)
        assert res.status_code == 200
        assert isinstance(res.json(), list)

    def test_review_endpoint_workflow(self):
        """API: POST /api/packages/{id}/review accepts compliance officer review."""
        _, _, headers = _register(email="reviewapi@test.com")
        upload = _upload_pkg(headers, files=[
            ("files", ("decl.csv",
                        b"Supplier Declaration\nQuantity: 1000 MT\nHeat ID: HEAT-X1\nRoute: EAF",
                        "text/csv"))
        ])
        pkg_id = upload["package_id"]
        res = client.post(f"/api/packages/{pkg_id}/review",
                          json={"action": "ACKNOWLEDGE_AND_OVERRIDE",
                                "comments": "Paper docs manually cross-checked."},
                          headers=headers)
        assert res.status_code == 200
        data = res.json()
        assert data["scorecard"]["is_human_reviewed"] is True
        assert data["human_review_log"]["action"] == "ACKNOWLEDGE_AND_OVERRIDE"

    def test_reset_review_endpoint(self):
        """API: POST /api/packages/{id}/reset-review removes review flag."""
        _, _, headers = _register(email="reset@test.com")
        pkg_id = _upload_pkg(headers)["package_id"]
        client.post(f"/api/packages/{pkg_id}/review",
                    json={"action": "ACKNOWLEDGE_AND_OVERRIDE", "comments": "Reviewed."},
                    headers=headers)
        res = client.post(f"/api/packages/{pkg_id}/reset-review", headers=headers)
        assert res.status_code == 200
        assert res.json()["scorecard"]["is_human_reviewed"] is False


# =============================================================================
# 4. END-TO-END TESTS
# =============================================================================

class TestEndToEnd:

    def test_e2e_compliant_package_full_journey(self):
        """E2E: Register -> Upload -> Audit -> RAG -> PDF — full compliant journey."""
        _, _, headers = _register(email="e2e_compliant@test.com", org="E2E Corp")
        upload = _upload_pkg(headers, pkg_name="E2E Package", supplier="E2E Steelworks")
        pkg_id = upload["package_id"]
        assert pkg_id in packages_db

        audit_res = client.post(f"/api/audit/run/{pkg_id}", headers=headers)
        assert audit_res.status_code == 200

        pdf_res = client.get(f"/api/reports/pdf/{pkg_id}", headers=headers)
        assert pdf_res.status_code == 200
        assert pdf_res.content[:4] == b"%PDF"

        rag_res = client.post("/api/rag/query",
                              json={"query": "Article 7 CBAM embedded emissions"},
                              headers=headers)
        assert rag_res.status_code == 200
        assert len(rag_res.json()["citations"]) > 0

    def test_e2e_non_compliant_review_cycle(self):
        """E2E: Upload incomplete docs -> HUMAN_REVIEW -> Officer approves -> status changes."""
        _, _, headers = _register(email="e2e_review@test.com", org="Review Corp")
        upload = _upload_pkg(headers, files=[
            ("files", ("decl.csv",
                        b"Supplier Declaration\nQuantity: 1000 MT\nHeat ID: HEAT-001\nRoute: EAF",
                        "text/csv"))
        ])
        pkg_id = upload["package_id"]
        assert upload["scorecard"]["requires_human_review"] is True

        review_res = client.post(f"/api/packages/{pkg_id}/review",
                                 json={"action": "ACKNOWLEDGE_AND_OVERRIDE",
                                       "comments": "Physical document verified."},
                                 headers=headers)
        assert review_res.status_code == 200
        assert review_res.json()["scorecard"]["is_human_reviewed"] is True

    def test_e2e_investigation_dossier_in_audit_state(self):
        """E2E: Discrepant package audit produces complete investigation dossier."""
        pkgs = get_demo_packages()
        state = run_audit_workflow({
            "package": pkgs["pkg_steel_b"],
            "findings": [], "scorecard": None,
            "investigation_report": None, "trace_logs": []
        })
        inv = state["investigation_report"]
        assert inv is not None
        assert inv.routed_to_role == "Authorized Compliance Officer"
        assert inv.review_status == "PENDING_OFFICER_DECISION"
        assert "HYPOTHESIS NOTICE" in inv.hypothesis_disclaimer


# =============================================================================
# 5. REGRESSION TESTS
# =============================================================================

class TestRegression:

    def test_regression_scorecard_score_not_modified_by_investigation_agent(self):
        """Regression: Investigation Agent must never modify the deterministic score."""
        pkgs = get_demo_packages()
        pkg_b = pkgs["pkg_steel_b"]
        q = QuantityReconciliationTool.run(pkg_b)
        c = HeatBatchEvidenceChainTool.run(pkg_b)
        standalone_score = AuditReadinessScorer.calculate(pkg_b, q + c).overall_score
        standalone_status = AuditReadinessScorer.calculate(pkg_b, q + c).readiness_status

        state = run_audit_workflow({
            "package": pkg_b, "findings": [],
            "scorecard": None, "investigation_report": None, "trace_logs": []
        })
        assert state["scorecard"].overall_score == standalone_score
        assert state["scorecard"].readiness_status == standalone_status

    def test_regression_legal_disclaimer_always_present(self):
        """Regression: Legal disclaimer present in every scorecard."""
        pkgs = get_demo_packages()
        for pkg_key in ["pkg_steel_a", "pkg_steel_b"]:
            sc = AuditReadinessScorer.calculate(pkgs[pkg_key], [])
            assert "LEGAL DISCLAIMER" in sc.disclaimer

    def test_regression_hypothesis_label_enforced(self):
        """Regression: Every root cause starts with [HYPOTHESIS]."""
        pkgs = get_demo_packages()
        state = run_audit_workflow({
            "package": pkgs["pkg_steel_b"], "findings": [],
            "scorecard": None, "investigation_report": None, "trace_logs": []
        })
        for rc in state["investigation_report"].root_causes:
            assert rc.likely_root_cause.startswith("[HYPOTHESIS]"), (
                f"Root cause missing label: {rc.likely_root_cause[:60]}"
            )

    def test_regression_evidence_ids_only_from_deterministic_store(self):
        """Regression: Zero Evidence Generation — investigation only references deterministic IDs."""
        pkgs = get_demo_packages()
        state = run_audit_workflow({
            "package": pkgs["pkg_steel_b"], "findings": [],
            "scorecard": None, "investigation_report": None, "trace_logs": []
        })
        sc = state["scorecard"]
        inv = state["investigation_report"]
        store_keys = set(sc.evidence_store.keys())
        for rc in inv.root_causes:
            for eid in rc.evidence_ids:
                assert eid in store_keys, f"Fabricated evidence ID: {eid}"

    def test_regression_clean_narrative_for_compliant_packages(self):
        """Regression: Compliant packages must produce clean narrative."""
        pkgs = get_demo_packages()
        state = run_audit_workflow({
            "package": pkgs["pkg_steel_a"], "findings": [],
            "scorecard": None, "investigation_report": None, "trace_logs": []
        })
        inv = state["investigation_report"]
        assert "Clean narrative with no material findings requiring investigation." in inv.executive_audit_narrative
        assert len(inv.root_causes) == 0

    def test_regression_no_severity_ratings_in_impacts(self):
        """Regression: Impact descriptions must NOT contain severity rating labels."""
        pkgs = get_demo_packages()
        state = run_audit_workflow({
            "package": pkgs["pkg_steel_b"], "findings": [],
            "scorecard": None, "investigation_report": None, "trace_logs": []
        })
        forbidden = {"HIGH RISK", "MEDIUM RISK", "LOW RISK", "SEVERITY: CRITICAL"}
        for imp in state["investigation_report"].business_and_audit_impacts:
            for kw in forbidden:
                assert kw not in imp.business_and_audit_implications.upper(), (
                    f"Forbidden keyword '{kw}' found in impact text"
                )


# =============================================================================
# 6. RBAC / SECURITY TESTS
# =============================================================================

class TestRBACAndSecurity:

    def test_unauthenticated_access_denied(self):
        """Security: All protected endpoints return 401 without a token."""
        for method, url in [("GET", "/api/packages"), ("POST", "/api/rag/query"),
                             ("GET", "/api/tracing/logs"), ("GET", "/api/cost/summary")]:
            res = client.request(method, url)
            assert res.status_code == 401, f"Expected 401 on {method} {url}"

    def test_compliance_officer_cannot_access_admin_endpoints(self):
        """Security: Compliance Officer role blocked from Admin-only routes."""
        _, _, headers = _register(email="officer_rbac@test.com")
        res = client.get("/api/admin/users", headers=headers)
        assert res.status_code == 403
        assert "Access forbidden" in res.json()["detail"]

    def test_admin_bootstrap_and_role_promotion(self):
        """Security: Admin can promote users to Admin role."""
        admin = client.post("/api/auth/bootstrap-admin", json={
            "secret_key": "carbontrace_admin_bootstrap_secret_2026",
            "name": "Root Admin", "email": "rootadmin@test.com",
            "password": "AdminPass123!", "organization_name": "Root Org"
        }).json()
        admin_hdrs = {"Authorization": f"Bearer {admin['access_token']}"}

        officer = client.post("/api/auth/register", json={
            "name": "Alice", "email": "alice@promote.com",
            "password": "Password123!", "organization_name": "Alice Org"
        }).json()
        alice_id = officer["user"]["user_id"]

        promo = client.put(f"/api/admin/users/{alice_id}/role",
                           json={"user_id": alice_id, "new_role": "Admin"},
                           headers=admin_hdrs)
        assert promo.status_code == 200
        assert promo.json()["role"] == "Admin"

    def test_org_data_isolation_cross_org_forbidden(self):
        """Security: Org A user cannot read Org B packages."""
        _, _, hdrs_a = _register(email="orgA@test.com", org="OrgA")
        _, _, hdrs_b = _register(email="orgB@test.com", org="OrgB")
        pkg_id = _upload_pkg(hdrs_a)["package_id"]
        assert client.get(f"/api/packages/{pkg_id}", headers=hdrs_b).status_code == 403
        pkgs_b = client.get("/api/packages", headers=hdrs_b).json()
        assert not any(p["package_id"] == pkg_id for p in pkgs_b)

    def test_admin_sees_all_orgs_packages(self):
        """Security: Admin role can view packages from all organizations."""
        _, _, hdrs_a = _register(email="orgX@test.com", org="OrgX")
        pkg_id = _upload_pkg(hdrs_a)["package_id"]
        admin = client.post("/api/auth/bootstrap-admin", json={
            "secret_key": "carbontrace_admin_bootstrap_secret_2026",
            "name": "Admin2", "email": "admin2@ct.com",
            "password": "AdminPass123!", "organization_name": "Admin Org"
        }).json()
        admin_hdrs = {"Authorization": f"Bearer {admin['access_token']}"}
        all_pkgs = client.get("/api/packages", headers=admin_hdrs).json()
        assert any(p["package_id"] == pkg_id for p in all_pkgs)

    def test_jwt_blacklist_after_logout(self):
        """Security: Token is invalidated after logout."""
        _, _, headers = _register(email="logout@test.com")
        assert client.get("/api/auth/me", headers=headers).status_code == 200
        client.post("/api/auth/logout", headers=headers)
        assert client.get("/api/auth/me", headers=headers).status_code == 401

    def test_cross_org_audit_run_forbidden(self):
        """Security: Cannot run audit on a package from a different org."""
        _, _, hdrs_a = _register(email="orgAaudit@test.com", org="OrgAudit1")
        _, _, hdrs_b = _register(email="orgBaudit@test.com", org="OrgAudit2")
        pkg_id = _upload_pkg(hdrs_a)["package_id"]
        assert client.post(f"/api/audit/run/{pkg_id}", headers=hdrs_b).status_code == 403

    def test_cross_org_pdf_report_forbidden(self):
        """Security: Cannot download PDF for a package from a different org."""
        _, _, hdrs_a = _register(email="pdforgA@test.com", org="PdfOrgA")
        _, _, hdrs_b = _register(email="pdforgB@test.com", org="PdfOrgB")
        pkg_id = _upload_pkg(hdrs_a)["package_id"]
        assert client.get(f"/api/reports/pdf/{pkg_id}", headers=hdrs_b).status_code == 403


# =============================================================================
# 7. PERFORMANCE TESTS
# =============================================================================

class TestPerformance:

    def test_deterministic_verification_under_2s(self):
        """Performance: Full deterministic pipeline completes in < 2 seconds."""
        pkgs = get_demo_packages()
        pkg_a = pkgs["pkg_steel_a"]
        t0 = time.time()
        q = QuantityReconciliationTool.run(pkg_a)
        c = HeatBatchEvidenceChainTool.run(pkg_a)
        m = MissingDocumentDetector.run(pkg_a)
        AuditReadinessScorer.calculate(pkg_a, q + c + m)
        elapsed = time.time() - t0
        assert elapsed < 2.0, f"Pipeline too slow: {elapsed:.2f}s"

    def test_rag_query_under_3s(self):
        """Performance: RAG query completes in < 3 seconds."""
        t0 = time.time()
        SteelRegulatoryRAG.query("What is the CBAM transitional period?")
        elapsed = time.time() - t0
        assert elapsed < 3.0, f"RAG query too slow: {elapsed:.2f}s"

    def test_pdf_generation_under_5s(self):
        """Performance: PDF generation for discrepant package < 5 seconds."""
        pkgs = get_demo_packages()
        findings = QuantityReconciliationTool.run(pkgs["pkg_steel_b"])
        sc = AuditReadinessScorer.calculate(pkgs["pkg_steel_b"], findings)
        t0 = time.time()
        AuditPDFGenerator.generate(sc)
        elapsed = time.time() - t0
        assert elapsed < 5.0, f"PDF too slow: {elapsed:.2f}s"

    def test_cache_hit_sub_5ms(self):
        """Performance: Cache hit lookup completes in < 5ms."""
        cache = ExtractionCache(max_size=10, ttl_seconds=60)
        content = b"performance test bytes"
        cache.put(content, "perf.pdf", {"doc_type": "commercial_invoice"})
        t0 = time.time()
        cache.get(content, "perf.pdf")
        elapsed_ms = (time.time() - t0) * 1000
        assert elapsed_ms < 5.0, f"Cache hit too slow: {elapsed_ms:.2f}ms"

    def test_concurrent_cache_writes_no_race_condition(self):
        """Performance: Concurrent cache writes from 10 threads produce no corruption."""
        cache = ExtractionCache(max_size=50, ttl_seconds=60)
        errors = []

        def put_and_get(i):
            try:
                content = f"content_{i}".encode()
                fname = f"file_{i}.pdf"
                cache.put(content, fname, {"id": i})
                result = cache.get(content, fname)
                if result is None or result["id"] != i:
                    errors.append(f"Thread {i}: expected {i}, got {result}")
            except Exception as e:
                errors.append(str(e))

        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
            pool.map(put_and_get, range(20))

        assert len(errors) == 0, f"Race condition errors: {errors}"

    def test_scorecard_cache_hit_rate_tracking(self):
        """Performance: ScorecardCache correctly tracks hit rate."""
        sc = ScorecardCache()
        sc.get("miss_1")
        sc.put("hit_1", {"score": 90})
        sc.get("hit_1")
        sc.get("hit_1")
        stats = sc.stats()
        assert stats["hits"] == 2
        assert stats["misses"] == 1
        assert stats["hit_rate_pct"] == round(2 / 3 * 100, 2)


# =============================================================================
# 8. AI EXTRACTION TESTS
# =============================================================================

class TestAIExtraction:

    def test_document_parser_csv(self):
        """Extraction: DocumentParser correctly parses CSV content."""
        content = b"header1,header2,Quantity\nval1,val2,500.0 MT"
        pages = DocumentParser.parse_file(content, "invoice.csv")
        assert len(pages) == 1
        assert "500.0 MT" in pages[0]["text"]

    def test_document_parser_image_passthrough(self):
        """Extraction: DocumentParser handles image content without crashing."""
        img_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00"
        pages = DocumentParser.parse_file(img_bytes, "label.png")
        assert len(pages) >= 1
        assert pages[0]["doc_name"] == "label.png"

    def test_regex_fallback_commercial_invoice(self):
        """Extraction: Regex fallback correctly extracts commercial invoice fields."""
        text = """
        COMMERCIAL INVOICE
        Invoice No: INV-2026-991
        Quantity Net Weight: 1,450.5 MT
        Heat No: HEAT-99421-Z
        Production Route: EAF
        Specific Emissions: 1.65 tCO2e/t
        Verifier ID: EU-ACC-VER-99824
        """
        res = GeminiDocumentExtractor._regex_fallback_extraction(text, "Commercial_Invoice.pdf")
        assert res["doc_type"] == "commercial_invoice"
        assert "1450.5" in res["quantity_mt"]["value"]
        assert res["heat_batch_id"]["value"] == "HEAT-99421-Z"
        assert res["production_route"]["value"] == "EAF"

    def test_regex_fallback_supplier_declaration(self):
        """Extraction: Regex fallback classifies supplier declarations correctly."""
        text = "SUPPLIER DECLARATION\nQuantity: 800.0 MT\nHeat ID: HEAT-ABCDE"
        res = GeminiDocumentExtractor._regex_fallback_extraction(text, "supplier_declaration.csv")
        assert res["doc_type"] == "supplier_declaration"
        assert "800.0" in res["quantity_mt"]["value"]

    def test_extraction_result_required_fields(self):
        """Extraction: Every extraction result includes doc_type and quantity_mt."""
        text = "COMMERCIAL INVOICE\nNet Weight: 1200.0 MT"
        res = GeminiDocumentExtractor._regex_fallback_extraction(text, "invoice.csv")
        assert "doc_type" in res
        assert "quantity_mt" in res
        assert "value" in res["quantity_mt"]
        assert "confidence" in res["quantity_mt"]

    def test_extraction_cache_prevents_duplicate_calls(self):
        """Extraction: Identical bytes return cached result on second lookup."""
        cache = ExtractionCache(max_size=10, ttl_seconds=60)
        content = b"SUPPLIER DECLARATION\nQuantity: 750 MT\nHeat ID: HEAT-XYZ"
        fake = {"doc_type": "supplier_declaration", "quantity_mt": {"value": "750 MT", "confidence": 0.95}}
        cache.put(content, "decl.csv", fake)
        cached = cache.get(content, "decl.csv")
        assert cached is not None
        assert cached["doc_type"] == "supplier_declaration"
        assert cache.stats()["hits"] >= 1

    def test_upload_maps_quantity_to_package(self):
        """Extraction: Upload endpoint maps extracted quantity into SteelCBAMPackage."""
        _, _, headers = _register(email="ext_qty@test.com")
        csv_content = b"Supplier Declaration\nQuantity: 1200 MT\nHeat ID: HEAT-555\nRoute: BF-BOF"
        res = client.post(
            "/api/packages/upload",
            data={"package_name": "ExtTest", "supplier_name": "SteelCo", "cn_code": "7207.11"},
            files=[("files", ("decl.csv", csv_content, "text/csv"))],
            headers=headers
        ).json()
        pkg = packages_db[res["package_id"]]
        assert pkg.declared_quantity_mt is not None
        assert pkg.declared_quantity_mt.value  # non-empty


# =============================================================================
# 9. GraphRAG TESTS
# =============================================================================

class TestGraphRAG:

    def test_rag_returns_regulatory_citations(self):
        """GraphRAG: Query returns citations with Article references."""
        res = SteelRegulatoryRAG.query("What are the document requirements under CBAM?")
        assert len(res.citations) > 0
        assert any("Article" in c.article for c in res.citations)

    def test_rag_answer_contains_evidence_paths(self):
        """GraphRAG: Answer body includes source evidence paths or guidance."""
        res = SteelRegulatoryRAG.query("What is the embedded emissions requirement?")
        assert "Source Evidence Paths" in res.answer or "CBAM Regulatory Evidence Guidance" in res.answer

    def test_rag_governance_metadata_returned(self):
        """Simple RAG: Query response includes 5-dimension Glassbox governance metadata."""
        res = SteelRegulatoryRAG.query("Steel CBAM embedded emissions reporting")
        assert res.governance_metadata is not None
        assert "groundedness_score_pct" in res.governance_metadata
        assert "what_was_found" in res.governance_metadata
        assert "what_supports_it" in res.governance_metadata
        assert "what_is_missing" in res.governance_metadata
        assert "accountability" in res.governance_metadata

    def test_rag_exact_evidence_sources_returned(self):
        """Simple RAG: Query response includes exact evidence sources."""
        res = SteelRegulatoryRAG.query("Verifier accreditation under CBAM Article 8")
        assert len(res.citations) > 0
        assert "exact_evidence_sources" in res.governance_metadata
        assert len(res.governance_metadata["exact_evidence_sources"]) > 0

    def test_rag_citation_relevance_scores_in_range(self):
        """Simple RAG: Each citation has a relevance_score in [0.0, 1.0]."""
        res = SteelRegulatoryRAG.query("CBAM transitional period obligations")
        for c in res.citations:
            assert 0.0 <= c.relevance_score <= 1.0

    def test_rag_api_endpoint_returns_governance(self):
        """Simple RAG: /api/rag/query endpoint returns structured citations and governance metadata."""
        _, _, headers = _register(email="rag2@test.com")
        res = client.post("/api/rag/query",
                          json={"query": "CBAM Regulation (EU) 2023/956 scope"},
                          headers=headers)
        assert res.status_code == 200
        data = res.json()
        assert "citations" in data
        assert len(data["citations"]) > 0
        assert "governance_metadata" in data
        assert "groundedness_score_pct" in data["governance_metadata"]


# =============================================================================
# 10. GUARDRAIL TESTS
# =============================================================================

class TestGuardrails:

    def test_guardrail_low_confidence_triggers_human_review(self):
        """Guardrail 6a: Low extraction confidence (< 0.70) triggers HUMAN_REVIEW_REQUIRED."""
        pkgs = get_demo_packages()
        pkg = pkgs["pkg_steel_a"].model_copy(deep=True)
        pkg.declared_quantity_mt.confidence = 0.65
        sc = AuditReadinessScorer.calculate(pkg, [])
        assert sc.requires_human_review is True
        assert sc.readiness_status == "HUMAN_REVIEW_REQUIRED"
        assert any("Low Extraction Confidence" in t for t in sc.human_review_triggers)

    def test_guardrail_missing_verifier_triggers_review(self):
        """Guardrail 6b: Missing verifier statement triggers HUMAN_REVIEW_REQUIRED."""
        pkgs = get_demo_packages()
        sc = AuditReadinessScorer.calculate(pkgs["pkg_steel_c"], [])
        assert sc.requires_human_review is True
        assert any("Accredited Verifier Statement" in t or "Verifier Accreditation" in t
                   for t in sc.human_review_triggers)

    def test_guardrail_quantity_critical_triggers_review(self):
        """Guardrail: CRITICAL quantity discrepancy triggers human review."""
        pkgs = get_demo_packages()
        q = QuantityReconciliationTool.run(pkgs["pkg_steel_b"])
        sc = AuditReadinessScorer.calculate(pkgs["pkg_steel_b"], q)
        assert sc.requires_human_review is True

    def test_guardrail_investigation_blocked_without_scorecard(self):
        """Guardrail: Investigation Agent raises ValueError without deterministic scorecard."""
        pkgs = get_demo_packages()
        with pytest.raises(ValueError, match="Deterministic verification must be completed"):
            CBAMInvestigationAgent.run(pkgs["pkg_steel_a"], None)

    def test_guardrail_zero_evidence_generation(self):
        """Guardrail: Investigation Agent never generates evidence IDs not in the store."""
        pkgs = get_demo_packages()
        state = run_audit_workflow({
            "package": pkgs["pkg_steel_b"], "findings": [],
            "scorecard": None, "investigation_report": None, "trace_logs": []
        })
        sc = state["scorecard"]
        inv = state["investigation_report"]
        valid_ids = set(sc.evidence_store.keys())
        for rc in inv.root_causes:
            for eid in rc.evidence_ids:
                assert eid in valid_ids, f"Fabricated evidence ID: {eid}"

    def test_guardrail_no_severity_fields_in_impacts(self):
        """Guardrail: Investigation impacts have no severity/risk_level fields."""
        pkgs = get_demo_packages()
        state = run_audit_workflow({
            "package": pkgs["pkg_steel_b"], "findings": [],
            "scorecard": None, "investigation_report": None, "trace_logs": []
        })
        for imp in state["investigation_report"].business_and_audit_impacts:
            assert not hasattr(imp, "severity")
            assert not hasattr(imp, "risk_level")

    def test_guardrail_hypothesis_strength_valid_only(self):
        """Guardrail: hypothesis_strength must be LOW, MEDIUM, or HIGH only."""
        pkgs = get_demo_packages()
        state = run_audit_workflow({
            "package": pkgs["pkg_steel_b"], "findings": [],
            "scorecard": None, "investigation_report": None, "trace_logs": []
        })
        for rc in state["investigation_report"].root_causes:
            assert rc.hypothesis_strength in ["LOW", "MEDIUM", "HIGH"]

    def test_guardrail_routing_to_compliance_officer(self):
        """Guardrail: All investigation reports route to Authorized Compliance Officer."""
        pkgs = get_demo_packages()
        for pkg_key in ["pkg_steel_a", "pkg_steel_b"]:
            state = run_audit_workflow({
                "package": pkgs[pkg_key], "findings": [],
                "scorecard": None, "investigation_report": None, "trace_logs": []
            })
            assert state["investigation_report"].routed_to_role == "Authorized Compliance Officer"


# =============================================================================
# 11. HUMAN-IN-THE-LOOP TESTS
# =============================================================================

class TestHumanInTheLoop:

    def test_hitl_acknowledge_promotes_to_audit_ready(self):
        """HITL: ACKNOWLEDGE_AND_OVERRIDE flips low-confidence package to AUDIT_READY."""
        pkgs = get_demo_packages()
        pkg = pkgs["pkg_steel_a"].model_copy(deep=True)
        pkg.declared_quantity_mt.confidence = 0.60

        sc_before = AuditReadinessScorer.calculate(pkg, [])
        assert sc_before.readiness_status == "HUMAN_REVIEW_REQUIRED"

        pkg.is_human_reviewed = True
        pkg.human_review_log = {
            "reviewer_id": "usr_c1", "reviewer_name": "Senior CO",
            "reviewer_email": "co@acme.com", "role": "Compliance Officer",
            "action": "ACKNOWLEDGE_AND_OVERRIDE",
            "comments": "Physically validated.", "timestamp": "2026-09-21T10:00:00Z",
            "triggers": sc_before.human_review_triggers
        }

        sc_after = AuditReadinessScorer.calculate(pkg, [])
        assert sc_after.is_human_reviewed is True
        assert sc_after.readiness_status == "AUDIT_READY"
        assert sc_after.human_review_log.action == "ACKNOWLEDGE_AND_OVERRIDE"

    def test_hitl_rejection_produces_rejected_status(self):
        """HITL: REJECT_PACKAGE results in REJECTED status."""
        pkgs = get_demo_packages()
        pkg = pkgs["pkg_steel_b"].model_copy(deep=True)
        pkg.is_human_reviewed = True
        pkg.human_review_log = {
            "reviewer_id": "usr_c2", "reviewer_name": "Senior CO",
            "reviewer_email": "co2@acme.com", "role": "Compliance Officer",
            "action": "REJECT_PACKAGE",
            "comments": "Heat batch mismatch unexplained.", "timestamp": "2026-09-21T10:00:00Z",
            "triggers": []
        }
        q = QuantityReconciliationTool.run(pkg)
        c = HeatBatchEvidenceChainTool.run(pkg)
        sc = AuditReadinessScorer.calculate(pkg, q + c)
        assert sc.readiness_status == "REJECTED"

    def test_hitl_review_api_records_reviewer_email(self):
        """HITL: Review API stores reviewer email and action in human_review_log."""
        _, _, headers = _register(email="hitl@test.com")
        files = [("files", ("decl.csv",
                             b"Supplier Declaration\nQuantity: 1000 MT\nRoute: EAF",
                             "text/csv"))]
        pkg_id = _upload_pkg(headers, files=files)["package_id"]
        res = client.post(f"/api/packages/{pkg_id}/review",
                          json={"action": "ACKNOWLEDGE_AND_OVERRIDE",
                                "comments": "Manually verified."},
                          headers=headers)
        assert res.status_code == 200
        log = res.json()["human_review_log"]
        assert log["action"] == "ACKNOWLEDGE_AND_OVERRIDE"
        assert log["reviewer_email"] == "hitl@test.com"

    def test_hitl_reset_review_clears_flag(self):
        """HITL: Reset-review API clears is_human_reviewed flag."""
        _, _, headers = _register(email="resetHITL@test.com")
        pkg_id = _upload_pkg(headers)["package_id"]
        client.post(f"/api/packages/{pkg_id}/review",
                    json={"action": "ACKNOWLEDGE_AND_OVERRIDE", "comments": "ok"},
                    headers=headers)
        res = client.post(f"/api/packages/{pkg_id}/reset-review", headers=headers)
        assert res.status_code == 200
        assert res.json()["scorecard"]["is_human_reviewed"] is False

    def test_hitl_investigation_review_status_pending(self):
        """HITL: Freshly generated investigation report has PENDING_OFFICER_DECISION status."""
        pkgs = get_demo_packages()
        state = run_audit_workflow({
            "package": pkgs["pkg_steel_b"], "findings": [],
            "scorecard": None, "investigation_report": None, "trace_logs": []
        })
        assert state["investigation_report"].review_status == "PENDING_OFFICER_DECISION"


# =============================================================================
# 12. PDF REPORT TESTS
# =============================================================================

class TestPDFReports:

    def test_pdf_generation_compliant_package(self):
        """PDF: Compliant package generates valid PDF binary."""
        pkgs = get_demo_packages()
        q = QuantityReconciliationTool.run(pkgs["pkg_steel_a"])
        sc = AuditReadinessScorer.calculate(pkgs["pkg_steel_a"], q)
        pdf = AuditPDFGenerator.generate(sc)
        assert pdf.startswith(b"%PDF")
        assert len(pdf) > 500

    def test_pdf_generation_discrepant_package(self):
        """PDF: Discrepant package generates valid PDF binary."""
        pkgs = get_demo_packages()
        q = QuantityReconciliationTool.run(pkgs["pkg_steel_b"])
        sc = AuditReadinessScorer.calculate(pkgs["pkg_steel_b"], q)
        pdf = AuditPDFGenerator.generate(sc)
        assert pdf.startswith(b"%PDF")
        assert len(pdf) > 1000

    def test_pdf_with_investigation_dossier(self):
        """PDF: Discrepant package PDF is larger due to investigation dossier inclusion."""
        pkgs = get_demo_packages()
        state = run_audit_workflow({
            "package": pkgs["pkg_steel_b"], "findings": [],
            "scorecard": None, "investigation_report": None, "trace_logs": []
        })
        pdf = AuditPDFGenerator.generate(state["scorecard"])
        assert pdf.startswith(b"%PDF")
        assert len(pdf) > 2000

    def test_pdf_api_returns_application_pdf_content_type(self):
        """PDF: API endpoint returns correct content-type: application/pdf."""
        _, _, headers = _register(email="pdfctype@test.com")
        pkg_id = _upload_pkg(headers)["package_id"]
        res = client.get(f"/api/reports/pdf/{pkg_id}", headers=headers)
        assert res.status_code == 200
        assert res.headers["content-type"] == "application/pdf"

    def test_pdf_api_filename_includes_package_id(self):
        """PDF: Content-Disposition header contains package_id in filename."""
        _, _, headers = _register(email="pdffilename@test.com")
        pkg_id = _upload_pkg(headers)["package_id"]
        res = client.get(f"/api/reports/pdf/{pkg_id}", headers=headers)
        assert pkg_id in res.headers.get("content-disposition", "")

    def test_pdf_generation_stable_size(self):
        """PDF: Two consecutive PDF generations have similar file sizes (within 200 bytes)."""
        pkgs = get_demo_packages()
        q = QuantityReconciliationTool.run(pkgs["pkg_steel_a"])
        sc = AuditReadinessScorer.calculate(pkgs["pkg_steel_a"], q)
        pdf1 = AuditPDFGenerator.generate(sc)
        pdf2 = AuditPDFGenerator.generate(sc)
        assert abs(len(pdf1) - len(pdf2)) < 200


# =============================================================================
# 13. COST MONITORING TESTS
# =============================================================================

class TestCostMonitoring:

    def test_cost_tracker_accumulates_multiple_calls(self):
        """Cost: Multiple LLM calls accumulate correctly."""
        LangfuseTracker.log_llm_generation(
            model="gemini-2.0-flash", operation="document_extraction",
            input_tokens=500, output_tokens=200, cache_status="MISS"
        )
        LangfuseTracker.log_llm_generation(
            model="gemini-2.0-flash", operation="rag_synthesis",
            input_tokens=1000, output_tokens=400, cache_status="MISS"
        )
        summary = LangfuseTracker.get_cost_summary()
        assert summary["total_llm_calls"] == 2
        assert summary["total_input_tokens"] == 1500
        assert summary["total_output_tokens"] == 600
        assert summary["estimated_total_cost_usd"] > 0

    def test_cache_hit_zero_cost(self):
        """Cost: Cache hit contributes zero tokens and zero cost."""
        LangfuseTracker.log_llm_generation(
            model="gemini-2.0-flash", operation="document_extraction",
            input_tokens=0, output_tokens=0, cache_status="HIT"
        )
        summary = LangfuseTracker.get_cost_summary()
        assert summary["total_tokens"] == 0
        assert summary["estimated_total_cost_usd"] == 0.0
        assert summary["cache_hits"] >= 1

    def test_cost_summary_per_operation_breakdown(self):
        """Cost: Per-operation breakdown includes all logged operations."""
        LangfuseTracker.log_llm_generation(
            model="gemini-2.0-flash", operation="document_extraction",
            input_tokens=300, output_tokens=100, cache_status="MISS"
        )
        LangfuseTracker.log_llm_generation(
            model="gemini-1.5-flash", operation="investigation_synthesis",
            input_tokens=800, output_tokens=350, cache_status="MISS"
        )
        summary = LangfuseTracker.get_cost_summary()
        assert "document_extraction" in summary["by_operation"]
        assert "investigation_synthesis" in summary["by_operation"]

    def test_cost_summary_per_model_breakdown(self):
        """Cost: Per-model breakdown tracks different model versions."""
        LangfuseTracker.log_llm_generation(
            model="gemini-2.0-flash", operation="doc_extract",
            input_tokens=200, output_tokens=100, cache_status="MISS"
        )
        LangfuseTracker.log_llm_generation(
            model="gemini-1.5-flash", operation="rag_synthesis",
            input_tokens=300, output_tokens=150, cache_status="MISS"
        )
        summary = LangfuseTracker.get_cost_summary()
        assert "gemini-2.0-flash" in summary["by_model"]
        assert "gemini-1.5-flash" in summary["by_model"]

    def test_pricing_table_required_models(self):
        """Cost: Pricing table includes both Gemini models and default fallback."""
        table = get_pricing_table()
        assert "gemini-2.0-flash" in table
        assert "gemini-1.5-flash" in table
        assert "_default" in table
        assert table["gemini-2.0-flash"]["input_per_1m"] == 0.10

    def test_cost_api_includes_cache_stats(self):
        """Cost: /api/cost/summary includes extraction_cache and scorecard_cache."""
        _, _, headers = _register(email="costcache@test.com")
        res = client.get("/api/cost/summary", headers=headers)
        assert res.status_code == 200
        data = res.json()
        assert "extraction_cache" in data
        assert "scorecard_cache" in data
        assert "hits" in data["extraction_cache"]
        assert "hit_rate_pct" in data["scorecard_cache"]

    def test_cost_api_requires_auth(self):
        """Cost: /api/cost/summary requires authentication."""
        assert client.get("/api/cost/summary").status_code == 401


# =============================================================================
# 14. OBSERVABILITY TESTS
# =============================================================================

class TestObservability:

    def test_langfuse_event_logging(self):
        """Observability: log_event creates a trace log entry."""
        LangfuseTracker.log_event(
            event_type="TEST_EVENT", tool_name="TestTool",
            input_params={"key": "value"}, output_summary="Test output",
            latency_ms=42
        )
        logs = LangfuseTracker.get_all_traces()
        assert any(log.event_type == "TEST_EVENT" for log in logs)

    def test_langfuse_llm_generation_logged(self):
        """Observability: LLM generation call is logged in cost summary."""
        LangfuseTracker.log_llm_generation(
            model="gemini-2.0-flash", operation="rag_synthesis",
            input_tokens=400, output_tokens=150, cache_status="MISS",
            metadata={"package_id": "test_pkg", "findings_count": 2}
        )
        summary = LangfuseTracker.get_cost_summary()
        assert summary["total_llm_calls"] >= 1
        assert "rag_synthesis" in summary["by_operation"]

    def test_tracing_logs_endpoint_returns_list(self):
        """Observability: /api/tracing/logs returns list of trace objects."""
        _, _, headers = _register(email="obs@test.com")
        res = client.get("/api/tracing/logs", headers=headers)
        assert res.status_code == 200
        assert isinstance(res.json(), list)

    def test_audit_run_generates_trace_steps(self):
        """Observability: LangGraph workflow generates trace_logs for each node."""
        pkgs = get_demo_packages()
        state = run_audit_workflow({
            "package": pkgs["pkg_steel_a"], "findings": [],
            "scorecard": None, "investigation_report": None, "trace_logs": []
        })
        trace_logs = state["trace_logs"]
        assert len(trace_logs) >= 5
        step_names = [t["step"] for t in trace_logs]
        assert any("Ingest" in s or "Document Package" in s for s in step_names)
        assert any("Audit Readiness Scoring" in s for s in step_names)
        assert any("Investigation" in s for s in step_names)

    def test_trace_log_includes_latency_ms(self):
        """Observability: Trace logs include numeric latency_ms for each node."""
        pkgs = get_demo_packages()
        state = run_audit_workflow({
            "package": pkgs["pkg_steel_a"], "findings": [],
            "scorecard": None, "investigation_report": None, "trace_logs": []
        })
        for log in state["trace_logs"]:
            if "latency_ms" in log:
                assert isinstance(log["latency_ms"], int)
                assert log["latency_ms"] >= 0

    def test_cost_summary_clears_correctly(self):
        """Observability: clear_cost_data() resets all tracking metrics."""
        LangfuseTracker.log_llm_generation(
            model="gemini-2.0-flash", operation="test_op",
            input_tokens=500, output_tokens=200, cache_status="MISS"
        )
        LangfuseTracker.clear_cost_data()
        summary = LangfuseTracker.get_cost_summary()
        assert summary["total_llm_calls"] == 0
        assert summary["estimated_total_cost_usd"] == 0.0

    def test_cost_reset_api_endpoint(self):
        """Observability: POST /api/cost/reset resets metrics via API."""
        from tests.test_comprehensive_suite import _register
        _, _, headers = _register(email="cost_reset@test.com")
        LangfuseTracker.log_llm_generation(
            model="gemini-2.0-flash", operation="test_op",
            input_tokens=1000, output_tokens=300, cache_status="MISS"
        )
        res = client.post("/api/cost/reset", headers=headers)
        assert res.status_code == 200
        assert res.json()["status"] == "SUCCESS"
        summary_res = client.get("/api/cost/summary", headers=headers)
        assert summary_res.status_code == 200
        assert summary_res.json()["total_llm_calls"] == 0
        assert summary_res.json()["estimated_total_cost_usd"] == 0.0


# =============================================================================
# 15. USER ACCEPTANCE TESTS
# =============================================================================

class TestUserAcceptance:

    def test_uat_compliance_officer_registers_and_runs_audit(self):
        """UAT Story 1: Compliance officer registers, uploads docs, gets audit report."""
        reg_res = client.post("/api/auth/register", json={
            "name": "Maria Santos",
            "email": "maria.santos@steelimporters.eu",
            "password": "SecurePass123!",
            "organization_name": "EU Steel Importers GmbH"
        })
        assert reg_res.status_code == 201
        assert reg_res.json()["user"]["role"] == "Compliance Officer"
        headers = {"Authorization": f"Bearer {reg_res.json()['access_token']}"}

        files = [
            ("files", ("supplier_decl.csv",
                        b"Supplier Declaration\nQuantity: 2500 MT\nHeat ID: HEAT-2026-EU\nRoute: BF-BOF",
                        "text/csv")),
            ("files", ("invoice.csv",
                        b"Commercial Invoice\nNet Weight: 2500 MT\nHeat Batch: HEAT-2026-EU",
                        "text/csv")),
        ]
        upload = client.post(
            "/api/packages/upload",
            data={"package_name": "Q3-2026 Hot-Rolled Coil", "supplier_name": "Mittal Steel Romania", "cn_code": "7208.10"},
            files=files, headers=headers
        ).json()
        assert "package_id" in upload

        rag_res = client.post("/api/rag/query",
                              json={"query": "Quantity reconciliation threshold under CBAM?"},
                              headers=headers)
        assert rag_res.status_code == 200
        assert len(rag_res.json()["citations"]) > 0

        pdf_res = client.get(f"/api/reports/pdf/{upload['package_id']}", headers=headers)
        assert pdf_res.status_code == 200
        assert pdf_res.content[:4] == b"%PDF"

    def test_uat_investigation_agent_assists_compliance_review(self):
        """UAT Story 2: Investigation agent provides actionable hypotheses for discrepant packages."""
        pkgs = get_demo_packages()
        state = run_audit_workflow({
            "package": pkgs["pkg_steel_b"], "findings": [],
            "scorecard": None, "investigation_report": None, "trace_logs": []
        })
        inv = state["investigation_report"]
        sc = state["scorecard"]

        assert inv is not None
        assert len(inv.root_causes) > 0
        assert len(inv.remediation_actions) > 0

        for rem in inv.remediation_actions:
            assert rem.target_party in [
                "Supplier / Mill", "Freight Forwarder",
                "Accredited Verifier", "Internal Compliance Officer"
            ]
            assert rem.urgency in ["Immediate", "Prior to Filing", "Next Quarterly Cycle"]

        # Deterministic scores remain unchanged
        assert sc.overall_score < 60
        assert sc.readiness_status == "HUMAN_REVIEW_REQUIRED"

    def test_uat_admin_manages_users_and_sees_all_packages(self):
        """UAT Story 3: Admin manages users and can see all organizational packages."""
        admin_res = client.post("/api/auth/bootstrap-admin", json={
            "secret_key": "carbontrace_admin_bootstrap_secret_2026",
            "name": "Platform Admin", "email": "platform@carbontrace.eu",
            "password": "AdminPass123!", "organization_name": "CarbonTrace Admin"
        })
        assert admin_res.status_code == 201
        admin_hdrs = {"Authorization": f"Bearer {admin_res.json()['access_token']}"}

        _, _, officer_hdrs = _register(email="steelco@example.com", org="SteelCo GmbH")
        pkg_id = _upload_pkg(officer_hdrs, supplier="SteelCo GmbH")["package_id"]

        all_pkgs = client.get("/api/packages", headers=admin_hdrs).json()
        assert any(p["package_id"] == pkg_id for p in all_pkgs)

        users = client.get("/api/admin/users", headers=admin_hdrs).json()
        assert len(users) >= 2

    def test_uat_cost_intelligence_dashboard(self):
        """UAT Story 4: Admin views cost intelligence dashboard after audit runs."""
        _, _, headers = _register(email="costdash@test.com")
        _upload_pkg(headers)

        res = client.get("/api/cost/summary", headers=headers)
        assert res.status_code == 200
        data = res.json()
        assert data["total_llm_calls"] >= 0
        assert "pricing_table" in data
        assert "by_operation" in data

    def test_uat_multi_org_data_privacy(self):
        """UAT Story 5: Multiple orgs operate with zero cross-org data leakage."""
        _, _, hdrs_a = _register(email="companyA@test.com", org="Company A")
        _, _, hdrs_b = _register(email="companyB@test.com", org="Company B")

        pkg_a = _upload_pkg(hdrs_a, pkg_name="Company A Package")["package_id"]
        pkg_b = _upload_pkg(hdrs_b, pkg_name="Company B Package")["package_id"]

        pkgs_a = client.get("/api/packages", headers=hdrs_a).json()
        assert all(p["package_id"] != pkg_b for p in pkgs_a)

        pkgs_b = client.get("/api/packages", headers=hdrs_b).json()
        assert all(p["package_id"] != pkg_a for p in pkgs_b)

        assert client.get(f"/api/packages/{pkg_a}", headers=hdrs_b).status_code == 403
        assert client.get(f"/api/packages/{pkg_b}", headers=hdrs_a).status_code == 403
