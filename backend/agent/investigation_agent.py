import os
import json
import time
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
import config
from models.schemas import (
    SteelCBAMPackage, AuditFinding, ReadinessScorecard, FindingSeverity,
    CBAMInvestigationReport, InvestigationRootCause, InvestigationImpact,
    InvestigationRemediation, EvidenceProvenance
)
from tracing.langfuse_tracker import LangfuseTracker, observe

logger = logging.getLogger("CBAMInvestigationAgent")

try:
    import google.generativeai as genai
    if config.GEMINI_API_KEY and config.GEMINI_API_KEY != "your_gemini_api_key_here":
        genai.configure(api_key=config.GEMINI_API_KEY)
        HAS_GEMINI = True
    else:
        HAS_GEMINI = False
except Exception:
    HAS_GEMINI = False

class CBAMInvestigationAgent:
    """
    CBAM Investigation Agent:
    - Runs strictly AFTER deterministic verification completes.
    - NEVER calculates, reconciles, scores, validates compliance, or overrides deterministic rules.
    - References evidence strictly by deterministic evidence IDs (e.g. EVID-QTY-BASE-01, EVID-PKG-DECL-QTY).
    - Labels all assumptions as [HYPOTHESIS] with a hypothesis_strength (LOW, MEDIUM, HIGH).
    - Textually explains potential business and audit implications (without generating severity scores).
    - Emits a clean narrative with no material findings requiring investigation for compliant packages.
    - Routes all outputs to Authorized Compliance Officers for human review and final decision.
    """

    @staticmethod
    @observe(name="CBAMInvestigationAgent", as_type="agent")
    def run(package: SteelCBAMPackage, scorecard: ReadinessScorecard) -> CBAMInvestigationReport:
        if scorecard is None:
            raise ValueError("Deterministic verification must be completed before activating the Investigation Agent.")

        findings = scorecard.findings or []
        evidence_store = scorecard.evidence_store or {}
        non_pass_findings = [f for f in findings if f.severity != FindingSeverity.PASS]

        timestamp_str = datetime.now(timezone.utc).isoformat()
        report_id = f"RPT-INV-{package.package_id}-{int(time.time())}"

        # ── Case 1: Clean Compliant Package (No material findings) ────────────
        if len(non_pass_findings) == 0:
            return CBAMInvestigationReport(
                report_id=report_id,
                created_at=timestamp_str,
                package_id=package.package_id,
                executive_audit_narrative="Clean narrative with no material findings requiring investigation. Package displays complete cross-document quantity alignment, continuous heat/batch custody, and valid verifier authorization.",
                root_causes=[],
                business_and_audit_impacts=[
                    InvestigationImpact(
                        area="Customs & Import Clearance Operations",
                        business_and_audit_implications="Documentary package presents complete evidence chains, minimizing the likelihood of customs inspection holds or documentary queries during EU port entry."
                    ),
                    InvestigationImpact(
                        area="Quarterly CBAM Audit & Verification",
                        business_and_audit_implications="Cross-document reconciliation and verifier accreditation identifiers are consistent, supporting straightforward validation by accredited verification bodies."
                    )
                ],
                remediation_actions=[
                    InvestigationRemediation(
                        priority=1,
                        action_title="Archive Compliance Package for Declaration Filing",
                        action_details="Store verified evidence bundle in compliance archive for the quarterly CBAM Transitional Registry declaration.",
                        target_party="Internal Compliance Officer",
                        urgency="Next Quarterly Cycle",
                        related_evidence_ids=list(evidence_store.keys())[:3]
                    )
                ],
                referenced_evidence_ids=list(evidence_store.keys())[:5],
                routed_to_role="Authorized Compliance Officer",
                review_status="PENDING_OFFICER_DECISION"
            )

        # ── Case 2: Packages with Findings requiring Investigation ─────────────
        if HAS_GEMINI and config.GEMINI_API_KEY and config.GEMINI_API_KEY != "your_gemini_api_key_here":
            ai_report = CBAMInvestigationAgent._run_gemini_synthesis(
                package=package,
                scorecard=scorecard,
                non_pass_findings=non_pass_findings,
                evidence_store=evidence_store,
                report_id=report_id,
                timestamp_str=timestamp_str
            )
            if ai_report is not None:
                return ai_report

        # ── Case 3: High-Fidelity Deterministic Fallback Synthesis ────────────
        return CBAMInvestigationAgent._run_deterministic_fallback(
            package=package,
            scorecard=scorecard,
            non_pass_findings=non_pass_findings,
            evidence_store=evidence_store,
            report_id=report_id,
            timestamp_str=timestamp_str
        )

    @staticmethod
    def _format_evidence_store_catalog(evidence_store: Dict[str, EvidenceProvenance]) -> str:
        lines = []
        for ev_id, prov in evidence_store.items():
            lines.append(f"- ID: {ev_id} | Document: {prov.doc_name} (Page {prov.page_num}) | Extracted Value: {prov.extracted_value}")
        return "\n".join(lines)

    @staticmethod
    def _run_gemini_synthesis(
        package: SteelCBAMPackage,
        scorecard: ReadinessScorecard,
        non_pass_findings: List[AuditFinding],
        evidence_store: Dict[str, EvidenceProvenance],
        report_id: str,
        timestamp_str: str
    ) -> Optional[CBAMInvestigationReport]:
        evidence_catalog = CBAMInvestigationAgent._format_evidence_store_catalog(evidence_store)
        valid_evidence_ids = list(evidence_store.keys())

        findings_summary = []
        for f in non_pass_findings:
            f_ev_ids = [p.evidence_id for p in f.provenance if p.evidence_id]
            findings_summary.append(
                f"Finding [{f.id}] ({f.category}): {f.title} - Explanation: {f.explanation} (Associated Evidence IDs: {f_ev_ids})"
            )
        findings_text = "\n".join(findings_summary)

        prompt = f"""
You are the CBAM Investigation Agent for CarbonTrace, an evidence verification platform for steel imports (CN {package.cn_code}).
You are analyzing deterministic audit findings for Compliance Package '{package.package_name}' (Supplier: {package.supplier_name}).

Deterministic Verification State (Read-only, do not modify or calculate):
- Overall Deterministic Readiness Score: {scorecard.overall_score}/100 ({scorecard.readiness_status})
- Deterministic Findings Count: {len(non_pass_findings)} issues identified

Available Deterministic Evidence Store (You MUST reference IDs from this list ONLY; NEVER generate or invent quotes):
{evidence_catalog}

Deterministic Findings Identified by Engine:
{findings_text}

STRICT GUARDRAILS:
1. You must NEVER calculate numbers, score readiness, assess compliance pass/fail, or create severity grades (e.g. CRITICAL/HIGH/MEDIUM/LOW).
2. You must NEVER generate raw quotes or fabricated evidence. Reference ONLY valid evidence IDs from the Available Evidence Store: {valid_evidence_ids}.
3. Every root-cause analysis is an unproven assumption and MUST be explicitly prefixed with '[HYPOTHESIS]' in both the title and text.
4. Assign a hypothesis_strength of 'LOW', 'MEDIUM', or 'HIGH' to each root cause.
5. In 'business_and_audit_impacts', provide clear textual explanations of potential operational/audit implications (NO severity ratings).
6. Provide concrete, prioritized remediation and investigation actions with target parties (e.g. 'Supplier / Mill', 'Freight Forwarder', 'Accredited Verifier', 'Internal Compliance Officer').
7. The executive audit narrative must be concise, professional, and ready for an Authorized Compliance Officer.

Return a JSON object conforming EXACTLY to this schema:
{{
  "executive_audit_narrative": "Concise 2-4 sentence narrative explaining what the deterministic audit identified and key investigation priorities.",
  "root_causes": [
    {{
      "finding_id": "Exact Finding ID from above",
      "issue_summary": "Brief summary of the deterministic issue",
      "likely_root_cause": "[HYPOTHESIS] Specific likely operational or documentation cause",
      "hypothesis_strength": "HIGH | MEDIUM | LOW",
      "hypothesis_rationale": "Reasoning based on observed evidence IDs",
      "evidence_ids": ["EVID-ID-1", "EVID-ID-2"]
    }}
  ],
  "business_and_audit_impacts": [
    {{
      "area": "Customs Clearance & Port Entry | Verification Audit Exposure | Supplier Data Integrity",
      "business_and_audit_implications": "Detailed textual explanation of potential delays, requests for information, or filing friction."
    }}
  ],
  "remediation_actions": [
    {{
      "priority": 1,
      "action_title": "Specific action title",
      "action_details": "Detailed step-by-step guidance for compliance staff",
      "target_party": "Supplier / Mill | Freight Forwarder | Accredited Verifier | Internal Compliance Officer",
      "urgency": "Immediate | Prior to Filing | Next Quarterly Cycle",
      "related_evidence_ids": ["EVID-ID-1"]
    }}
  ]
}}
"""
        try:
            res = None
            model_name = "gemini-3.5-flash"
            last_err: Optional[Exception] = None
            t0 = time.time()
            for candidate_model in ["gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-flash-lite-latest"]:
                try:
                    model = genai.GenerativeModel(candidate_model)
                    t0 = time.time()
                    res = model.generate_content(
                        prompt,
                        generation_config={"response_mime_type": "application/json"}
                    )
                    if res and res.text:
                        model_name = candidate_model
                        break
                except Exception as candidate_err:
                    last_err = candidate_err
                    continue
            if not res or not res.text:
                raise last_err or RuntimeError("All Gemini models failed for investigation synthesis")
            t1 = time.time()

            if res and res.text:
                parsed = json.loads(res.text)

                # ── Token tracking ──────────────────────────────────────────
                input_tokens = 0
                output_tokens = 0
                try:
                    usage = getattr(res, "usage_metadata", None)
                    if usage:
                        input_tokens = getattr(usage, "prompt_token_count", 0) or 0
                        output_tokens = getattr(usage, "candidates_token_count", 0) or 0
                except Exception:
                    pass

                LangfuseTracker.log_llm_generation(
                    model=model_name,
                    operation="investigation_synthesis",
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    cache_status="MISS",
                    metadata={
                        "package_id": package.package_id,
                        "findings_count": len(non_pass_findings),
                        "latency_ms": int((t1 - t0) * 1000)
                    }
                )

                # Hydrate Pydantic objects & sanitize evidence_ids
                root_causes: List[InvestigationRootCause] = []
                for rc in parsed.get("root_causes", []):
                    # Filter only valid evidence IDs
                    sanitized_ev_ids = [eid for eid in rc.get("evidence_ids", []) if eid in evidence_store]
                    if not sanitized_ev_ids and valid_evidence_ids:
                        sanitized_ev_ids = valid_evidence_ids[:2]
                    
                    cause_text = rc.get("likely_root_cause", "")
                    if not cause_text.startswith("[HYPOTHESIS]"):
                        cause_text = f"[HYPOTHESIS] {cause_text}"

                    strength = str(rc.get("hypothesis_strength", "MEDIUM")).upper()
                    if strength not in ["LOW", "MEDIUM", "HIGH"]:
                        strength = "MEDIUM"

                    root_causes.append(InvestigationRootCause(
                        finding_id=rc.get("finding_id", "FINDING_GENERAL"),
                        issue_summary=rc.get("issue_summary", "Audit Finding"),
                        likely_root_cause=cause_text,
                        is_hypothesis=True,
                        hypothesis_strength=strength,
                        hypothesis_rationale=rc.get("hypothesis_rationale", "Derived from deterministic evidence correlation."),
                        evidence_ids=sanitized_ev_ids
                    ))

                impacts: List[InvestigationImpact] = []
                for imp in parsed.get("business_and_audit_impacts", []):
                    impacts.append(InvestigationImpact(
                        area=imp.get("area", "Business & Audit Operations"),
                        business_and_audit_implications=imp.get("business_and_audit_implications", "Potential audit and verification friction.")
                    ))

                remediations: List[InvestigationRemediation] = []
                for idx, rem in enumerate(parsed.get("remediation_actions", [])):
                    rem_ev_ids = [eid for eid in rem.get("related_evidence_ids", []) if eid in evidence_store]
                    remediations.append(InvestigationRemediation(
                        priority=rem.get("priority", idx + 1),
                        action_title=rem.get("action_title", f"Remediation Action {idx + 1}"),
                        action_details=rem.get("action_details", "Follow up with counterparties."),
                        target_party=rem.get("target_party", "Internal Compliance Officer"),
                        urgency=rem.get("urgency", "Prior to Filing"),
                        related_evidence_ids=rem_ev_ids
                    ))

                all_referenced_eids = list(dict.fromkeys([
                    eid for rc in root_causes for eid in rc.evidence_ids
                ] + [
                    eid for rem in remediations for eid in rem.related_evidence_ids
                ]))

                return CBAMInvestigationReport(
                    report_id=report_id,
                    created_at=timestamp_str,
                    package_id=package.package_id,
                    executive_audit_narrative=parsed.get("executive_audit_narrative", "Investigation report compiled for compliance review."),
                    root_causes=root_causes,
                    business_and_audit_impacts=impacts,
                    remediation_actions=remediations,
                    referenced_evidence_ids=all_referenced_eids,
                    routed_to_role="Authorized Compliance Officer",
                    review_status="PENDING_OFFICER_DECISION"
                )
        except Exception as e:
            logger.warning(f"Gemini investigation synthesis failed: {e}. Falling back to deterministic synthesis.")
            return None

    @staticmethod
    def _run_deterministic_fallback(
        package: SteelCBAMPackage,
        scorecard: ReadinessScorecard,
        non_pass_findings: List[AuditFinding],
        evidence_store: Dict[str, EvidenceProvenance],
        report_id: str,
        timestamp_str: str
    ) -> CBAMInvestigationReport:
        root_causes: List[InvestigationRootCause] = []
        impacts: List[InvestigationImpact] = []
        remediations: List[InvestigationRemediation] = []
        referenced_ids: List[str] = []

        # 1. Inspect Quantity Findings
        qty_findings = [f for f in non_pass_findings if f.category == "Quantity Reconciliation"]
        if qty_findings:
            qty_ev_ids = [p.evidence_id for f in qty_findings for p in f.provenance if p.evidence_id]
            referenced_ids.extend(qty_ev_ids)
            root_causes.append(InvestigationRootCause(
                finding_id=qty_findings[0].id,
                issue_summary=qty_findings[0].title,
                likely_root_cause="[HYPOTHESIS] Quantity discrepancy between commercial invoice and bill of lading likely stems from draft survey adjustment, moisture loss during ocean transit, or a clerical invoicing unit conversion error.",
                is_hypothesis=True,
                hypothesis_strength="HIGH",
                hypothesis_rationale="Inconsistent net metric tonnage recorded across commercial invoice vs. shipping bill.",
                evidence_ids=qty_ev_ids
            ))
            impacts.append(InvestigationImpact(
                area="Customs Clearance & Import Reconciliation",
                business_and_audit_implications="Inconsistent net mass between customs declaration and transport documentation may trigger manual border inspections, documentary requests for information (RFI), and declaration delays."
            ))
            remediations.append(InvestigationRemediation(
                priority=1,
                action_title="Request Weight Reconciliation Statement from Freight Forwarder",
                action_details="Request the ocean carrier / freight forwarder to provide the official port outturn weight certificate or draft survey report to reconcile net mass against commercial invoice.",
                target_party="Freight Forwarder",
                urgency="Immediate",
                related_evidence_ids=qty_ev_ids
            ))

        # 2. Inspect Evidence Chain / Heat ID Findings
        chain_findings = [f for f in non_pass_findings if f.category == "Evidence Chain"]
        if chain_findings:
            chain_ev_ids = [p.evidence_id for f in chain_findings for p in f.provenance if p.evidence_id]
            referenced_ids.extend(chain_ev_ids)
            root_causes.append(InvestigationRootCause(
                finding_id=chain_findings[0].id,
                issue_summary=chain_findings[0].title,
                likely_root_cause="[HYPOTHESIS] Heat/Batch ID mismatch between mill certificate and supplier declaration indicates either a split-bundle shipment from multiple casting batches or a clerical transposition error during declaration generation.",
                is_hypothesis=True,
                hypothesis_strength="HIGH",
                hypothesis_rationale="Traceability link severed across submission documents where differing heat batch identifiers are recorded.",
                evidence_ids=chain_ev_ids
            ))
            impacts.append(InvestigationImpact(
                area="Audit & Product Traceability Integrity",
                business_and_audit_implications="Broken batch traceability impairs the verifiability of declared specific embedded emissions back to the originating production installation and furnace heat run."
            ))
            remediations.append(InvestigationRemediation(
                priority=2,
                action_title="Request Corrected Mill Certificate or Revised Supplier Declaration",
                action_details="Contact supplier quality control to verify the correct heat lot corresponding to the imported steel coils and obtain a matching Mill Test Certificate (EN 10204 3.1).",
                target_party="Supplier / Mill",
                urgency="Prior to Filing",
                related_evidence_ids=chain_ev_ids
            ))

        # 3. Inspect Missing Document Findings
        doc_findings = [f for f in non_pass_findings if f.category == "Document Completeness"]
        if doc_findings:
            for df in doc_findings:
                root_causes.append(InvestigationRootCause(
                    finding_id=df.id,
                    issue_summary=df.title,
                    likely_root_cause=f"[HYPOTHESIS] {df.title} is missing due to pending issuance by third-party certifiers or omission in initial supplier upload bundle.",
                    is_hypothesis=True,
                    hypothesis_strength="MEDIUM",
                    hypothesis_rationale="Required document stream is incomplete according to mandatory 5-document bundle specification.",
                    evidence_ids=[k for k in evidence_store.keys() if "PKG" in k][:2]
                ))
            impacts.append(InvestigationImpact(
                area="CBAM Formal Compliance Completeness",
                business_and_audit_implications="Incomplete compliance documentation packages prevent full audit readiness status and necessitate compliance officer review prior to quarterly submission."
            ))
            remediations.append(InvestigationRemediation(
                priority=len(remediations) + 1,
                action_title="Obtain Outstanding Mandatory Compliance Documents",
                action_details="Request missing documentation from the supplier or verifier before final submission window closes.",
                target_party="Supplier / Mill",
                urgency="Prior to Filing",
                related_evidence_ids=[]
            ))

        executive_narrative = (
            f"Deterministic verification identified {len(non_pass_findings)} material finding(s) across "
            f"{package.package_name}. Investigation Agent correlated verified evidence records to establish "
            f"root-cause hypotheses and operational remediation paths for Compliance Officer review."
        )

        return CBAMInvestigationReport(
            report_id=report_id,
            created_at=timestamp_str,
            package_id=package.package_id,
            executive_audit_narrative=executive_narrative,
            root_causes=root_causes,
            business_and_audit_impacts=impacts,
            remediation_actions=remediations,
            referenced_evidence_ids=list(dict.fromkeys(referenced_ids)),
            routed_to_role="Authorized Compliance Officer",
            review_status="PENDING_OFFICER_DECISION"
        )
