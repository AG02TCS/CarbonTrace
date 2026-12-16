"""
email_notifier.py — Direct SMTP Automated Email Alerts for CarbonTrace.

Sends official CBAM exception alert emails to the logged-in Compliance Officer
when readiness_status == HUMAN_REVIEW_REQUIRED and their email is a valid,
non-hypothetical address. Uses Gmail SMTP (STARTTLS 587 or SSL 465).
"""

import html
import json
import logging
import smtplib
import ssl
import urllib.request
from email.message import EmailMessage
from typing import Any, Dict, Optional

import config
from agent.sap_sbpa_client import SapSbpaClient
from models.schemas import SteelCBAMPackage, ReadinessScorecard
from tracing.langfuse_tracker import LangfuseTracker

logger = logging.getLogger("EmailNotifier")


class EmailNotifier:
    """Sends official compliance review alerts via SMTP (zero BTP Mail dependency)."""

    @staticmethod
    def is_configured() -> bool:
        """Return True if Brevo HTTPS API or SMTP sender credentials are configured in .env."""
        return bool(
            (config.BREVO_API_KEY and config.SMTP_SENDER_EMAIL)
            or (config.SMTP_SENDER_EMAIL and config.SMTP_APP_PASSWORD)
        )

    @staticmethod
    def _send_via_brevo(
        recipient_email: str,
        subject: str,
        plain_body: str,
        html_body: str,
        ctx: ssl.SSLContext,
    ) -> Optional[str]:
        """Send email over HTTPS (port 443) via Brevo Transactional Email API. Returns messageId."""
        payload = json.dumps({
            "sender": {"name": "CarbonTrace CBAM", "email": config.SMTP_SENDER_EMAIL},
            "to": [{"email": recipient_email}],
            "subject": subject,
            "htmlContent": html_body,
            "textContent": plain_body,
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://api.brevo.com/v3/smtp/email",
            data=payload,
            headers={
                "api-key": config.BREVO_API_KEY,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, context=ctx, timeout=12) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            return body.get("messageId")

    @classmethod
    def send_review_alert(
        cls,
        package: SteelCBAMPackage,
        scorecard: ReadinessScorecard,
        recipient_email: str,
        sbpa_workflow_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Send an automated compliance alert email if recipient_email is valid & real.
        Never sends to hypothetical/demo addresses.
        """
        assessment = SapSbpaClient.assess_reviewer_email(recipient_email)
        if assessment.get("is_hypothetical"):
            return {
                "sent": False,
                "reason": assessment.get("reason", "HYPOTHETICAL_EMAIL"),
                "recipient": recipient_email,
                "notice": assessment.get("notice"),
            }

        if not cls.is_configured():
            return {
                "sent": False,
                "reason": "SMTP_NOT_CONFIGURED",
                "recipient": recipient_email,
                "notice": "SMTP_SENDER_EMAIL / SMTP_APP_PASSWORD not configured in .env.",
            }

        non_pass = [f for f in scorecard.findings if f.severity != "PASS"]
        findings_lines = [
            f"• [{f.severity}] {f.title}: {getattr(f, 'explanation', '')}"
            for f in non_pass
        ] or [f"• {t}" for t in scorecard.human_review_triggers] or ["• Manual compliance review required."]

        subject = (
            f"[CarbonTrace CBAM] Action Required: {package.package_name} "
            f"(Readiness Score: {scorecard.overall_score}/100)"
        )

        plain_body = (
            f"CBAM Pre-Audit Exception Alert\n"
            f"==============================\n\n"
            f"A compliance package requires your review before regulatory submission:\n\n"
            f"Package ID:       {package.package_id}\n"
            f"Package Name:     {package.package_name}\n"
            f"Supplier / Mill:  {package.supplier_name}\n"
            f"CN Code:          {package.cn_code}\n"
            f"Readiness Score:  {scorecard.overall_score}/100 ({scorecard.readiness_status})\n"
            f"SBPA Workflow ID: {sbpa_workflow_id or 'N/A'}\n\n"
            f"Detected Findings:\n" + "\n".join(findings_lines) + "\n\n"
            f"Please review and sign off in CarbonTrace or SAP My Inbox.\n"
        )

        findings_html = "".join(f"<li style='margin-bottom:6px;'>{html.escape(line[2:])}</li>" for line in findings_lines)
        html_body = f"""
        <div style="font-family:Segoe UI,Arial,sans-serif;max-width:640px;margin:0 auto;border:1px solid #e2e8f0;border-radius:12px;overflow:hidden;">
          <div style="background:#0f172a;color:#ffffff;padding:18px 24px;">
            <h2 style="margin:0;font-size:18px;">CarbonTrace EU CBAM — Compliance Review Required</h2>
            <p style="margin:4px 0 0;font-size:12px;color:#94a3b8;">Pre-Audit Evidence Verification Alert</p>
          </div>
          <div style="padding:20px 24px;color:#1e293b;font-size:14px;line-height:1.5;">
            <p>Dear Compliance Officer,</p>
            <p>The following steel import package scored <strong>{scorecard.overall_score}/100</strong>
               (<span style="color:#b91c1c;font-weight:700;">{html.escape(scorecard.readiness_status)}</span>)
               and requires your review prior to CBAM filing:</p>
            <table style="width:100%;border-collapse:collapse;margin:14px 0;font-size:13px;">
              <tr><td style="padding:6px 0;color:#64748b;">Package ID</td><td style="font-weight:600;">{html.escape(package.package_id)}</td></tr>
              <tr><td style="padding:6px 0;color:#64748b;">Package Name</td><td style="font-weight:600;">{html.escape(package.package_name)}</td></tr>
              <tr><td style="padding:6px 0;color:#64748b;">Supplier / Mill</td><td style="font-weight:600;">{html.escape(package.supplier_name)}</td></tr>
              <tr><td style="padding:6px 0;color:#64748b;">CN Code</td><td style="font-weight:600;">{html.escape(package.cn_code)}</td></tr>
              <tr><td style="padding:6px 0;color:#64748b;">SBPA Workflow</td><td style="font-weight:600;">{html.escape(sbpa_workflow_id or 'N/A')}</td></tr>
            </table>
            <p style="font-weight:700;margin-bottom:6px;">Detected Findings:</p>
            <ul style="padding-left:18px;margin-top:4px;color:#334155;">{findings_html}</ul>
            <p style="margin-top:16px;">Please log into <strong>CarbonTrace</strong> or <strong>SAP My Inbox</strong> to record your review decision.</p>
          </div>
        </div>
        """

        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = config.SMTP_SENDER_EMAIL
        msg["To"] = recipient_email
        msg.set_content(plain_body)
        msg.add_alternative(html_body, subtype="html")

        ctx = ssl.create_default_context()
        if not config.SSL_VERIFY:
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE

        try:
            if config.BREVO_API_KEY and config.SMTP_SENDER_EMAIL:
                msg_id = cls._send_via_brevo(recipient_email, subject, plain_body, html_body, ctx)
                LangfuseTracker.log_event(
                    event_type="EMAIL_NOTIFICATION_SENT",
                    tool_name="EmailNotifier (Brevo HTTPS)",
                    input_params={"package_id": package.package_id, "recipient": recipient_email, "message_id": msg_id},
                    output_summary=f"Sent automated CBAM alert email to {recipient_email} via Brevo.",
                    session_id=f"session-{package.package_id}",
                )
                return {"sent": True, "reason": "SENT_BREVO", "recipient": recipient_email, "message_id": msg_id}

            if config.SMTP_PORT == 465:
                with smtplib.SMTP_SSL(config.SMTP_HOST, 465, context=ctx, timeout=12) as server:
                    server.login(config.SMTP_SENDER_EMAIL, config.SMTP_APP_PASSWORD)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=12) as server:
                    server.ehlo()
                    server.starttls(context=ctx)
                    server.ehlo()
                    server.login(config.SMTP_SENDER_EMAIL, config.SMTP_APP_PASSWORD)
                    server.send_message(msg)

            LangfuseTracker.log_event(
                event_type="EMAIL_NOTIFICATION_SENT",
                tool_name="EmailNotifier",
                input_params={"package_id": package.package_id, "recipient": recipient_email},
                output_summary=f"Sent automated CBAM alert email to {recipient_email}.",
                session_id=f"session-{package.package_id}",
            )
            return {"sent": True, "reason": "SENT", "recipient": recipient_email}
        except Exception as e:
            logger.warning(f"Failed to send SMTP alert to {recipient_email}: {e}")
            return {
                "sent": False,
                "reason": "SMTP_ERROR",
                "recipient": recipient_email,
                "notice": f"Email dispatch failed: {str(e)}",
            }
