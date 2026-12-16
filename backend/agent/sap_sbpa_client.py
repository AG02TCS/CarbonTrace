"""
sap_sbpa_client.py — SAP Build Process Automation (SBPA) REST Client.

Triggers CBAM exception approval workflows in SAP BTP when an audit requires
human review, and supports both:
  1. Push callback via POST /api/sbpa/callback (for Cloud Foundry / ngrok)
  2. REST polling sync via GET /workflow/rest/v1/... (for localhost without ngrok)
"""

import base64
import json
import logging
import re
import ssl
import time
import urllib.request
from typing import Any, Dict, Optional

import config
from models.schemas import SteelCBAMPackage, ReadinessScorecard
from database import db_save_sbpa_workflow, db_get_sbpa_workflow
from tracing.langfuse_tracker import LangfuseTracker

logger = logging.getLogger("SapSbpaClient")

_DEMO_EMAILS = {"admin@gmail.com", "aritra@gmail.com"}
_HYPOTHETICAL_DOMAINS = {"example.com", "example.org", "example.net", "test.com", "demo.com", "fake.com", "invalid", "localhost"}
_HYPOTHETICAL_PREFIXES = ("test@", "demo@", "fake@", "dummy@", "sample@", "noreply@", "user@", "admin@")
_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


def _ssl_context() -> ssl.SSLContext:
    """Create SSL context resilient to Windows corporate CRL offline checks."""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def normalize_sbpa_action(raw_decision: Optional[str]) -> str:
    """Map SBPA form button/decision text to CarbonTrace HumanReviewLog action."""
    if not raw_decision:
        return "ACKNOWLEDGE_AND_OVERRIDE"
    val = str(raw_decision).strip().upper()
    if "REJECT" in val:
        return "REJECT_PACKAGE"
    if "CLARIF" in val or "REQUEST" in val:
        return "REQUEST_SUPPLIER_CLARIFICATION"
    return "ACKNOWLEDGE_AND_OVERRIDE"


class SapSbpaClient:
    """Client for SAP Build Process Automation Workflow REST API."""

    _cached_token: Optional[str] = None
    _token_expires_at: float = 0.0

    @staticmethod
    def assess_reviewer_email(email: Optional[str]) -> Dict[str, Any]:
        """
        Check whether the logged-in user's email is a real deliverable address
        or a hypothetical/demo account that cannot receive automated SBPA emails.
        """
        clean = (email or "").strip().lower()
        if not clean or not _EMAIL_RE.match(clean):
            return {
                "email": email or "",
                "is_hypothetical": True,
                "reason": "INVALID_FORMAT",
                "notice": "Your account email format is invalid and cannot receive automated emails. Please register/sign in with a real email ID to receive automated alerts when the readiness score is low.",
            }

        domain = clean.split("@", 1)[1]
        if clean in _DEMO_EMAILS or domain in _HYPOTHETICAL_DOMAINS or clean.startswith(_HYPOTHETICAL_PREFIXES):
            return {
                "email": email,
                "is_hypothetical": True,
                "reason": "DEMO_OR_HYPOTHETICAL_EMAIL",
                "notice": f"The logged-in email ({email}) is a hypothetical/demo address and is not valid for real email delivery. Please register or sign in with a real email ID to receive automated SAP Build Process Automation email alerts when the readiness score is low.",
            }

        return {
            "email": email,
            "is_hypothetical": False,
            "reason": "VALID",
            "notice": None,
        }

    @classmethod
    def is_configured(cls) -> bool:
        """Return True if all required SBPA environment variables are set."""
        return bool(
            config.SAP_SBPA_URL
            and config.SAP_SBPA_UAA_URL
            and config.SAP_SBPA_CLIENT_ID
            and config.SAP_SBPA_CLIENT_SECRET
            and config.SAP_SBPA_PROCESS_DEF_ID
        )

    @classmethod
    def _get_access_token(cls) -> Optional[str]:
        """Fetch and cache an OAuth2 bearer token from SBPA XSUAA."""
        if cls._cached_token and time.time() < cls._token_expires_at:
            return cls._cached_token

        try:
            credentials = f"{config.SAP_SBPA_CLIENT_ID}:{config.SAP_SBPA_CLIENT_SECRET}".encode("utf-8")
            basic_auth = base64.b64encode(credentials).decode("ascii")
            req = urllib.request.Request(
                f"{config.SAP_SBPA_UAA_URL}/oauth/token",
                data=b"grant_type=client_credentials",
                headers={
                    "Authorization": f"Basic {basic_auth}",
                    "Content-Type": "application/x-www-form-urlencoded",
                },
            )
            with urllib.request.urlopen(req, context=_ssl_context(), timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                token = data.get("access_token")
                expires_in = int(data.get("expires_in", 3600))
                if token:
                    cls._cached_token = token
                    cls._token_expires_at = time.time() + max(60, expires_in - 60)
                    return token
        except Exception as e:
            logger.warning(f"SAP SBPA OAuth token fetch failed: {e}")
        return None

    @classmethod
    def _api_request(cls, method: str, path: str, payload: Optional[Dict[str, Any]] = None) -> Optional[Any]:
        """Execute an authenticated JSON request against the SBPA Workflow REST API."""
        token = cls._get_access_token()
        if not token:
            return None

        url = f"{config.SAP_SBPA_URL}{path}"
        data_bytes = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {"Authorization": f"Bearer {token}"}
        if payload is not None:
            headers["Content-Type"] = "application/json"

        req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method)
        with urllib.request.urlopen(req, context=_ssl_context(), timeout=15) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw.strip() else {}

    @classmethod
    def trigger_review_process(
        cls,
        package: SteelCBAMPackage,
        scorecard: ReadinessScorecard,
        reviewer_email: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Start an SBPA workflow instance when a package requires human review.
        Skips if an active RUNNING instance already exists for this package.
        """
        if not cls.is_configured():
            return None

        existing = db_get_sbpa_workflow(package.package_id)
        if existing and existing.get("status") == "RUNNING":
            return existing

        non_pass = [f for f in scorecard.findings if f.severity != "PASS"]
        findings_summary = "; ".join(
            f"[{f.severity}] {f.title}: {getattr(f, 'explanation', '')}" for f in non_pass
        ) or "; ".join(scorecard.human_review_triggers) or "Audit review required."

        context_payload = {
            "package_id": package.package_id,
            "package_name": package.package_name,
            "supplier_name": package.supplier_name,
            "cn_code": package.cn_code,
            "overall_score": scorecard.overall_score,
            "findings_summary": findings_summary[:2000],
            "reviewer_email": reviewer_email,
        }

        t0 = time.time()
        try:
            resp = cls._api_request(
                "POST",
                "/workflow/rest/v1/workflow-instances",
                {
                    "definitionId": config.SAP_SBPA_PROCESS_DEF_ID,
                    "context": context_payload,
                },
            )
            wf_id = (resp or {}).get("id")
            if not wf_id:
                return None

            record = db_save_sbpa_workflow(
                package_id=package.package_id,
                workflow_instance_id=wf_id,
                definition_id=config.SAP_SBPA_PROCESS_DEF_ID,
                reviewer_email=reviewer_email,
                status=(resp or {}).get("status", "RUNNING"),
            )
            LangfuseTracker.log_event(
                event_type="SAP_SBPA_TRIGGER",
                tool_name="SapSbpaClient",
                input_params={
                    "package_id": package.package_id,
                    "workflow_instance_id": wf_id,
                    "reviewer_email": reviewer_email,
                },
                output_summary=f"Triggered SBPA review workflow {wf_id} for {reviewer_email}.",
                latency_ms=int((time.time() - t0) * 1000),
                session_id=f"session-{package.package_id}",
            )
            return record
        except Exception as e:
            logger.warning(f"Failed to trigger SBPA workflow for {package.package_id}: {e}")
            return None

    @classmethod
    def fetch_workflow_outcome(cls, workflow_instance_id: str) -> Optional[Dict[str, Any]]:
        """
        Query SBPA REST API for workflow status, context, and completed task decision/comments.
        """
        if not cls.is_configured():
            return None

        try:
            wf_info = cls._api_request("GET", f"/workflow/rest/v1/workflow-instances/{workflow_instance_id}")
            if not wf_info:
                return None

            status = wf_info.get("status", "UNKNOWN")
            decision: Optional[str] = None
            comments: str = ""
            completed_by: Optional[str] = None

            if status == "COMPLETED":
                # Check task-instances for form decision & processor
                try:
                    tasks = cls._api_request(
                        "GET",
                        f"/workflow/rest/v1/task-instances?workflowInstanceId={workflow_instance_id}",
                    )
                    if isinstance(tasks, list) and tasks:
                        last_task = tasks[-1]
                        decision = last_task.get("decision") or decision
                        completed_by = last_task.get("processor") or completed_by
                except Exception:
                    pass

                # Check workflow context for form output fields (comments / decision)
                try:
                    ctx = cls._api_request(
                        "GET",
                        f"/workflow/rest/v1/workflow-instances/{workflow_instance_id}/context",
                    )
                    if isinstance(ctx, dict):
                        # SBPA nests form outputs under form key or top-level keys
                        for val in ctx.values():
                            if isinstance(val, dict):
                                decision = decision or val.get("decision") or val.get("action")
                                comments = comments or val.get("review_comments") or val.get("reviewComments") or val.get("comments") or ""
                        comments = comments or ctx.get("review_comments") or ctx.get("comments") or ""
                        decision = decision or ctx.get("decision")
                except Exception:
                    pass

            return {
                "workflow_instance_id": workflow_instance_id,
                "status": status,
                "decision": decision,
                "action": normalize_sbpa_action(decision) if status == "COMPLETED" else None,
                "comments": comments or f"Reviewed via SAP Build Process Automation ({decision or 'Approved'}).",
                "completed_by": completed_by,
            }
        except Exception as e:
            logger.warning(f"Failed to fetch SBPA workflow {workflow_instance_id}: {e}")
            return None
