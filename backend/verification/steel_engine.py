from typing import List, Dict, Tuple, Optional
from models.schemas import (
    SteelCBAMPackage, AuditFinding, ReadinessScorecard, FindingSeverity,
    EvidenceProvenance, EvidenceDiscrepancy, HumanReviewLog
)
from tracing.langfuse_tracker import observe

class QuantityReconciliationTool:
    @staticmethod
    def get_discrepancies(package: SteelCBAMPackage) -> List[EvidenceDiscrepancy]:
        discrepancies = []
        quantities: Dict[str, Tuple[str, int, float, str]] = {}

        if package.declared_quantity_mt:
            try:
                val = float(package.declared_quantity_mt.value.replace("MT", "").strip())
                quantities["Supplier Declaration"] = (
                    package.declared_quantity_mt.doc_name,
                    package.declared_quantity_mt.page_num,
                    val,
                    package.declared_quantity_mt.snippet
                )
            except ValueError:
                pass

        if package.invoice_quantity_mt:
            try:
                val = float(package.invoice_quantity_mt.value.replace("MT", "").strip())
                quantities["Commercial Invoice"] = (
                    package.invoice_quantity_mt.doc_name,
                    package.invoice_quantity_mt.page_num,
                    val,
                    package.invoice_quantity_mt.snippet
                )
            except ValueError:
                pass

        if package.bol_quantity_mt:
            try:
                val = float(package.bol_quantity_mt.value.replace("MT", "").strip())
                quantities["Bill of Lading"] = (
                    package.bol_quantity_mt.doc_name,
                    package.bol_quantity_mt.page_num,
                    val,
                    package.bol_quantity_mt.snippet
                )
            except ValueError:
                pass

        if package.mill_cert_quantity_mt:
            try:
                val = float(package.mill_cert_quantity_mt.value.replace("MT", "").strip())
                quantities["Mill Test Certificate"] = (
                    package.mill_cert_quantity_mt.doc_name,
                    package.mill_cert_quantity_mt.page_num,
                    val,
                    package.mill_cert_quantity_mt.snippet
                )
            except ValueError:
                pass

        if len(quantities) < 2:
            return discrepancies

        baseline_doc, (b_docname, b_page, b_val, b_snippet) = list(quantities.items())[0]

        for doc_type, (docname, page, val, snippet) in quantities.items():
            if abs(val - b_val) > 0.1:
                delta = abs(val - b_val)
                discrepancies.append(EvidenceDiscrepancy(
                    metric_name="Declared Net Quantity (MT)",
                    baseline_value=f"{b_val} MT",
                    baseline_doc=f"{baseline_doc} ({b_docname})",
                    conflicting_value=f"{val} MT",
                    conflicting_doc=f"{doc_type} ({docname})",
                    variance=f"{delta:.2f} MT",
                    threshold="0.10 MT (CarbonTrace-Defined Verification Threshold)",
                    pages=f"Page {b_page} vs Page {page}"
                ))

        return discrepancies

    @staticmethod
    @observe(name="QuantityReconciliationTool", as_type="span")
    def run(package: SteelCBAMPackage) -> List[AuditFinding]:
        findings = []
        quantities: Dict[str, Tuple[str, int, float, str]] = {}

        if package.declared_quantity_mt:
            try:
                val = float(package.declared_quantity_mt.value.replace("MT", "").strip())
                quantities["Supplier Declaration"] = (
                    package.declared_quantity_mt.doc_name,
                    package.declared_quantity_mt.page_num,
                    val,
                    package.declared_quantity_mt.snippet
                )
            except ValueError:
                pass

        if package.invoice_quantity_mt:
            try:
                val = float(package.invoice_quantity_mt.value.replace("MT", "").strip())
                quantities["Commercial Invoice"] = (
                    package.invoice_quantity_mt.doc_name,
                    package.invoice_quantity_mt.page_num,
                    val,
                    package.invoice_quantity_mt.snippet
                )
            except ValueError:
                pass

        if package.bol_quantity_mt:
            try:
                val = float(package.bol_quantity_mt.value.replace("MT", "").strip())
                quantities["Bill of Lading"] = (
                    package.bol_quantity_mt.doc_name,
                    package.bol_quantity_mt.page_num,
                    val,
                    package.bol_quantity_mt.snippet
                )
            except ValueError:
                pass

        if package.mill_cert_quantity_mt:
            try:
                val = float(package.mill_cert_quantity_mt.value.replace("MT", "").strip())
                quantities["Mill Test Certificate"] = (
                    package.mill_cert_quantity_mt.doc_name,
                    package.mill_cert_quantity_mt.page_num,
                    val,
                    package.mill_cert_quantity_mt.snippet
                )
            except ValueError:
                pass

        if len(quantities) < 2:
            return findings

        baseline_doc, (b_docname, b_page, b_val, b_snippet) = list(quantities.items())[0]
        has_mismatch = False

        prov_counter = 1
        for doc_type, (docname, page, val, snippet) in quantities.items():
            if abs(val - b_val) > 0.1:  # Discrepancy > 0.1 MT
                has_mismatch = True
                delta = abs(val - b_val)
                prov_list = [
                    EvidenceProvenance(
                        evidence_id=f"EVID-QTY-BASE-{prov_counter:02d}",
                        doc_name=b_docname,
                        page_num=b_page,
                        extracted_value=f"{b_val} MT",
                        source_text=b_snippet,
                        extraction_method="Deterministic Rule Extractor"
                    ),
                    EvidenceProvenance(
                        evidence_id=f"EVID-QTY-CONF-{prov_counter:02d}",
                        doc_name=docname,
                        page_num=page,
                        extracted_value=f"{val} MT",
                        source_text=snippet,
                        extraction_method="Deterministic Rule Extractor"
                    )
                ]
                prov_counter += 1
                findings.append(AuditFinding(
                    id=f"QUANTITY_MISMATCH_{doc_type.upper().replace(' ', '_')}",
                    title=f"Quantity Discrepancy: {doc_type} vs {baseline_doc}",
                    rule_id="RULE_QTY_RECON_01",
                    severity=FindingSeverity.CRITICAL,
                    category="Quantity Reconciliation",
                    explanation=f"Net weight mismatch detected! {doc_type} states {val} MT, whereas {baseline_doc} states {b_val} MT (Variance: {delta:.2f} MT, CarbonTrace-Defined Verification Threshold: 0.10 MT).",
                    provenance=prov_list,
                    doc_name=docname,
                    page_num=page,
                    extracted_value=f"{val} MT",
                    supporting_evidence=snippet,
                    confidence=0.98
                ))

        if not has_mismatch:
            prov_list = [
                EvidenceProvenance(
                    evidence_id=f"EVID-QTY-MATCH-{idx+1:02d}",
                    doc_name=docname,
                    page_num=page,
                    extracted_value=f"{val} MT",
                    source_text=snippet,
                    extraction_method="Deterministic Rule Extractor"
                ) for idx, (doc_type, (docname, page, val, snippet)) in enumerate(quantities.items())
            ]
            findings.append(AuditFinding(
                id="QUANTITY_MATCH_PASS",
                title="Cross-Document Quantity Reconciliation Passed",
                rule_id="RULE_QTY_RECON_01",
                severity=FindingSeverity.PASS,
                category="Quantity Reconciliation",
                explanation=f"Net quantity of {b_val} MT is perfectly reconciled across all {len(quantities)} compliance documents.",
                provenance=prov_list,
                doc_name=b_docname,
                page_num=b_page,
                extracted_value=f"{b_val} MT",
                supporting_evidence=b_snippet,
                confidence=0.99
            ))

        return findings

class HeatBatchEvidenceChainTool:
    @staticmethod
    @observe(name="HeatBatchEvidenceChainTool", as_type="span")
    def run(package: SteelCBAMPackage) -> List[AuditFinding]:
        findings = []
        heat_map = package.heat_batch_ids

        if not heat_map:
            findings.append(AuditFinding(
                id="CHAIN_NO_HEAT_IDS",
                title="Missing Heat/Batch Identifiers Across Package",
                rule_id="RULE_HEAT_CHAIN_02",
                severity=FindingSeverity.HIGH,
                category="Evidence Chain",
                explanation="No Heat or Batch identification numbers could be traced across submission documents.",
                confidence=0.95
            ))
            return findings

        baseline_heat = None
        baseline_info = None

        for doc_key, ext_val in heat_map.items():
            if baseline_heat is None:
                baseline_heat = ext_val.value
                baseline_info = (doc_key, ext_val)
                break

        has_broken_link = False
        heat_prov_counter = 1

        for doc_key, ext_val in heat_map.items():
            if ext_val.value != baseline_heat:
                has_broken_link = True
                prov = [
                    EvidenceProvenance(
                        evidence_id=f"EVID-HEAT-BASE-{heat_prov_counter:02d}",
                        doc_name=baseline_info[1].doc_name,
                        page_num=baseline_info[1].page_num,
                        extracted_value=baseline_info[1].value,
                        source_text=baseline_info[1].snippet,
                        extraction_method="Deterministic Heat Trace Engine"
                    ),
                    EvidenceProvenance(
                        evidence_id=f"EVID-HEAT-CONF-{heat_prov_counter:02d}",
                        doc_name=ext_val.doc_name,
                        page_num=ext_val.page_num,
                        extracted_value=ext_val.value,
                        source_text=ext_val.snippet,
                        extraction_method="Deterministic Heat Trace Engine"
                    )
                ]
                heat_prov_counter += 1
                findings.append(AuditFinding(
                    id=f"CHAIN_BROKEN_{doc_key.upper()}",
                    title=f"Broken Traceability Link: Heat ID Mismatch in {doc_key.replace('_', ' ').title()}",
                    rule_id="RULE_HEAT_CHAIN_02",
                    severity=FindingSeverity.CRITICAL,
                    category="Evidence Chain",
                    explanation=f"Document lists Heat ID '{ext_val.value}', which conflicts with baseline Heat ID '{baseline_heat}' found in {baseline_info[0].replace('_', ' ').title()}.",
                    provenance=prov,
                    doc_name=ext_val.doc_name,
                    page_num=ext_val.page_num,
                    extracted_value=ext_val.value,
                    supporting_evidence=ext_val.snippet,
                    confidence=0.97
                ))

        if not has_broken_link and len(heat_map) >= 3:
            prov = [
                EvidenceProvenance(
                    evidence_id=f"EVID-HEAT-MATCH-{idx+1:02d}",
                    doc_name=ev.doc_name,
                    page_num=ev.page_num,
                    extracted_value=ev.value,
                    source_text=ev.snippet,
                    extraction_method="Deterministic Heat Trace Engine"
                ) for idx, ev in enumerate(heat_map.values())
            ]
            findings.append(AuditFinding(
                id="CHAIN_INTACT_PASS",
                title="Unbroken Traceability Chain (Heat/Batch ID Validated)",
                rule_id="RULE_HEAT_CHAIN_02",
                severity=FindingSeverity.PASS,
                category="Evidence Chain",
                explanation=f"Heat/Batch ID '{baseline_heat}' is consistently cited across all {len(heat_map)} compliance documents.",
                provenance=prov,
                doc_name=baseline_info[1].doc_name,
                page_num=baseline_info[1].page_num,
                extracted_value=baseline_heat,
                supporting_evidence=baseline_info[1].snippet,
                confidence=0.99
            ))

        return findings

class MissingDocumentDetector:
    @staticmethod
    @observe(name="MissingDocumentDetector", as_type="span")
    def run(package: SteelCBAMPackage) -> List[AuditFinding]:
        findings = []
        required_docs = [
            ("has_supplier_declaration", "Supplier CBAM Declaration", "Mandatory under Regulation (EU) 2023/956 & Implementing Regulation (EU) 2025/2547 (Emissions Calculation Methodology)."),
            ("has_mill_cert", "Mill Test Certificate (MTC)", "Required for steel heat grade & chemical composition verification."),
            ("has_invoice", "Commercial Invoice", "Required for financial reconciliation & customs transaction value."),
            ("has_bol", "Bill of Lading / Transport Document", "Required for port of entry & custody transfer timing."),
            ("has_verifier_statement", "Accredited Verifier Statement", "Mandatory under Implementing Regulation (EU) 2025/2546 (Verification Principles) for independent installation verification.")
        ]

        missing_count = 0
        for attr, doc_title, rule_note in required_docs:
            is_present = getattr(package, attr, False)
            if not is_present:
                missing_count += 1
                findings.append(AuditFinding(
                    id=f"MISSING_DOC_{attr.upper()}",
                    title=f"Missing Mandatory Document: {doc_title}",
                    rule_id="RULE_DOC_BUNDLE_03",
                    severity=FindingSeverity.HIGH if attr != "has_verifier_statement" else FindingSeverity.CRITICAL,
                    category="Document Completeness",
                    explanation=f"The package is missing the {doc_title}. {rule_note}",
                    confidence=1.0
                ))

        if missing_count == 0:
            findings.append(AuditFinding(
                id="DOCS_COMPLETE_PASS",
                title="Mandatory Document Bundle Complete",
                rule_id="RULE_DOC_BUNDLE_03",
                severity=FindingSeverity.PASS,
                category="Document Completeness",
                explanation="All 5 required CBAM steel compliance documents are present in the audit package.",
                confidence=1.0
            ))

        return findings

class AuditReadinessScorer:
    @staticmethod
    @observe(name="AuditReadinessScorer", as_type="span")
    def calculate(package: SteelCBAMPackage, findings: List[AuditFinding]) -> ReadinessScorecard:
        starting_score = 100
        score_deductions = 0

        for f in findings:
            if f.severity == FindingSeverity.CRITICAL:
                score_deductions += 25
            elif f.severity == FindingSeverity.HIGH:
                score_deductions += 15
            elif f.severity == FindingSeverity.MEDIUM:
                score_deductions += 10
            elif f.severity == FindingSeverity.LOW:
                score_deductions += 5

        final_score = max(0, starting_score - score_deductions)

        # ── Guardrail 6: Human Review Trigger Evaluation ──────────────────
        triggers: List[str] = []

        # 1. Extraction Confidence < 70%
        checked_extracted_vals = [
            ("Supplier Declared Quantity", package.declared_quantity_mt),
            ("Commercial Invoice Quantity", package.invoice_quantity_mt),
            ("Bill of Lading Quantity", package.bol_quantity_mt),
            ("Mill Certificate Quantity", package.mill_cert_quantity_mt),
            ("Verifier Accreditation ID", package.verifier_accreditation_id),
            ("Specific Embedded Emissions", package.specific_emissions_tco2e_t),
            ("Production Route", package.production_route),
        ]
        for key, ev in package.heat_batch_ids.items():
            checked_extracted_vals.append((f"Heat/Batch ID ({key})", ev))

        for label, ev in checked_extracted_vals:
            if ev is not None and getattr(ev, "confidence", 1.0) < 0.70:
                triggers.append(f"Low Extraction Confidence on {label} ({ev.confidence*100:.0f}% < 70% threshold)")

        for f in findings:
            if getattr(f, "confidence", 1.0) < 0.70:
                triggers.append(f"Low Confidence on Finding '{f.title}' ({f.confidence*100:.0f}% < 70% threshold)")

        # 2. Critical Quantity Mismatch
        crit_qty_findings = [f for f in findings if f.severity == FindingSeverity.CRITICAL and f.category == "Quantity Reconciliation"]
        if crit_qty_findings:
            triggers.append(f"Critical Quantity Mismatch ({len(crit_qty_findings)} discrepancy finding(s) detected)")

        # 3. Missing Verifier Statement
        if not package.has_verifier_statement:
            triggers.append("Missing Mandatory Document: Accredited Verifier Statement (AVR)")

        # 4. Missing Verifier ID
        if package.verifier_accreditation_id is None or not getattr(package.verifier_accreditation_id, "value", "").strip():
            triggers.append("Missing Verifier Accreditation ID / Identifier")

        # 5. Broken Heat/Batch Chain
        crit_chain_findings = [f for f in findings if f.severity == FindingSeverity.CRITICAL and f.category == "Evidence Chain"]
        if crit_chain_findings:
            triggers.append(f"Broken Heat/Batch Traceability Chain ({len(crit_chain_findings)} broken link(s) detected)")

        # 6. Missing Mandatory Documents
        missing_docs = []
        if not package.has_supplier_declaration:
            missing_docs.append("Supplier Declaration")
        if not package.has_mill_cert:
            missing_docs.append("Mill Test Certificate (MTC)")
        if not package.has_invoice:
            missing_docs.append("Commercial Invoice")
        if not package.has_bol:
            missing_docs.append("Bill of Lading")
        for md in missing_docs:
            triggers.append(f"Missing Mandatory Document: {md}")

        # 7. Any Critical Finding is detected
        for f in findings:
            if f.severity == FindingSeverity.CRITICAL:
                crit_desc = f"Critical Audit Finding: {f.title}"
                if crit_desc not in triggers:
                    triggers.append(crit_desc)

        # Deduplicate triggers while preserving order
        unique_triggers = list(dict.fromkeys(triggers))
        requires_human_review = len(unique_triggers) > 0

        # Evaluate Human Review State
        is_human_reviewed = package.is_human_reviewed
        human_review_log = None
        if package.human_review_log:
            if isinstance(package.human_review_log, dict):
                human_review_log = HumanReviewLog(**package.human_review_log)
            elif isinstance(package.human_review_log, HumanReviewLog):
                human_review_log = package.human_review_log

        if requires_human_review:
            if is_human_reviewed and human_review_log:
                if human_review_log.action == "ACKNOWLEDGE_AND_OVERRIDE":
                    # Successfully overridden and acknowledged by Authorized Compliance Officer
                    if final_score >= 90:
                        risk_level = "LOW"
                        status = "AUDIT_READY"
                        notes = f"Authorized Compliance Officer {human_review_log.reviewer_name} reviewed and acknowledged findings. Status unlocked to AUDIT_READY. Justification: {human_review_log.comments}"
                    elif final_score >= 65:
                        risk_level = "MEDIUM"
                        status = "CONDITIONAL_PASS"
                        notes = f"Authorized Compliance Officer {human_review_log.reviewer_name} reviewed findings. Conditional pass: {human_review_log.comments}"
                    elif final_score >= 40:
                        risk_level = "HIGH"
                        status = "AUDIT_RISK"
                        notes = f"Authorized Compliance Officer {human_review_log.reviewer_name} reviewed package with noted audit exposure: {human_review_log.comments}"
                    else:
                        risk_level = "CRITICAL"
                        status = "REJECTED"
                        notes = f"Critical non-compliance remains. {human_review_log.comments}"
                elif human_review_log.action == "REJECT_PACKAGE":
                    risk_level = "CRITICAL"
                    status = "REJECTED"
                    notes = f"Package rejected by Authorized Compliance Officer {human_review_log.reviewer_name}. Reason: {human_review_log.comments}"
                elif human_review_log.action == "REQUEST_SUPPLIER_CLARIFICATION":
                    risk_level = "HIGH"
                    status = "HUMAN_REVIEW_REQUIRED"
                    notes = f"Clarification requested from supplier by Authorized Compliance Officer {human_review_log.reviewer_name}. Pending supplier reply: {human_review_log.comments}"
                else:
                    status = "HUMAN_REVIEW_REQUIRED"
                    notes = f"Human review required due to {len(unique_triggers)} trigger(s). AUDIT_READY status blocked."
            else:
                # Strictly block AUDIT_READY and set status to HUMAN_REVIEW_REQUIRED
                status = "HUMAN_REVIEW_REQUIRED"
                if final_score < 40:
                    risk_level = "CRITICAL"
                elif final_score < 65:
                    risk_level = "HIGH"
                else:
                    risk_level = "MEDIUM"
                notes = (
                    f"GUARDRAIL 6 TRIGGERED: Status automatically set to HUMAN_REVIEW_REQUIRED. "
                    f"AUDIT_READY status is BLOCKED due to {len(unique_triggers)} active trigger(s). "
                    f"Requires Authorized Compliance Officer review and acknowledgement before submission."
                )
        else:
            if final_score >= 90:
                risk_level = "LOW"
                status = "AUDIT_READY"
                notes = "Package displays full document completeness, quantity reconciliation, and unbroken evidence chain."
            elif final_score >= 65:
                risk_level = "MEDIUM"
                status = "CONDITIONAL_PASS"
                notes = "Minor issues or missing documents detected. Clarification or missing verifier statement required before submission."
            elif final_score >= 40:
                risk_level = "HIGH"
                status = "AUDIT_RISK"
                notes = "Significant discrepancies in quantities or evidence chains. Submission presents high audit exposure."
            else:
                risk_level = "CRITICAL"
                status = "REJECTED"
                notes = "Critical findings detected (e.g. quantity mismatches and broken heat ID chain). Do not submit to EU Portal."

        docs_present = sum([
            package.has_supplier_declaration,
            package.has_mill_cert,
            package.has_invoice,
            package.has_bol,
            package.has_verifier_statement
        ])

        q_reconciled = not any(f.severity == FindingSeverity.CRITICAL and f.category == "Quantity Reconciliation" for f in findings)
        chain_intact = not any(f.severity == FindingSeverity.CRITICAL and f.category == "Evidence Chain" for f in findings)
        verifier_ok = package.has_verifier_statement and package.verifier_accreditation_id is not None
        discrepancies = QuantityReconciliationTool.get_discrepancies(package)

        # ── Deterministic Evidence Store Assembly ─────────────────────────
        evidence_store: Dict[str, EvidenceProvenance] = {}
        
        # 1. Collect all finding provenances
        for f in findings:
            for p in f.provenance:
                if p.evidence_id:
                    evidence_store[p.evidence_id] = p

        # 2. Index package-level extracted values into evidence store
        if package.declared_quantity_mt:
            ev_id = "EVID-PKG-DECL-QTY"
            evidence_store[ev_id] = EvidenceProvenance(
                evidence_id=ev_id,
                doc_name=package.declared_quantity_mt.doc_name,
                page_num=package.declared_quantity_mt.page_num,
                extracted_value=package.declared_quantity_mt.value,
                source_text=package.declared_quantity_mt.snippet,
                extraction_method=package.declared_quantity_mt.extraction_method
            )
        if package.invoice_quantity_mt:
            ev_id = "EVID-PKG-INV-QTY"
            evidence_store[ev_id] = EvidenceProvenance(
                evidence_id=ev_id,
                doc_name=package.invoice_quantity_mt.doc_name,
                page_num=package.invoice_quantity_mt.page_num,
                extracted_value=package.invoice_quantity_mt.value,
                source_text=package.invoice_quantity_mt.snippet,
                extraction_method=package.invoice_quantity_mt.extraction_method
            )
        if package.bol_quantity_mt:
            ev_id = "EVID-PKG-BOL-QTY"
            evidence_store[ev_id] = EvidenceProvenance(
                evidence_id=ev_id,
                doc_name=package.bol_quantity_mt.doc_name,
                page_num=package.bol_quantity_mt.page_num,
                extracted_value=package.bol_quantity_mt.value,
                source_text=package.bol_quantity_mt.snippet,
                extraction_method=package.bol_quantity_mt.extraction_method
            )
        if package.mill_cert_quantity_mt:
            ev_id = "EVID-PKG-MILL-QTY"
            evidence_store[ev_id] = EvidenceProvenance(
                evidence_id=ev_id,
                doc_name=package.mill_cert_quantity_mt.doc_name,
                page_num=package.mill_cert_quantity_mt.page_num,
                extracted_value=package.mill_cert_quantity_mt.value,
                source_text=package.mill_cert_quantity_mt.snippet,
                extraction_method=package.mill_cert_quantity_mt.extraction_method
            )
        if package.verifier_accreditation_id:
            ev_id = "EVID-PKG-VER-ID"
            evidence_store[ev_id] = EvidenceProvenance(
                evidence_id=ev_id,
                doc_name=package.verifier_accreditation_id.doc_name,
                page_num=package.verifier_accreditation_id.page_num,
                extracted_value=package.verifier_accreditation_id.value,
                source_text=package.verifier_accreditation_id.snippet,
                extraction_method=package.verifier_accreditation_id.extraction_method
            )
        if package.specific_emissions_tco2e_t:
            ev_id = "EVID-PKG-EMISSIONS"
            evidence_store[ev_id] = EvidenceProvenance(
                evidence_id=ev_id,
                doc_name=package.specific_emissions_tco2e_t.doc_name,
                page_num=package.specific_emissions_tco2e_t.page_num,
                extracted_value=package.specific_emissions_tco2e_t.value,
                source_text=package.specific_emissions_tco2e_t.snippet,
                extraction_method=package.specific_emissions_tco2e_t.extraction_method
            )
        if package.production_route:
            ev_id = "EVID-PKG-ROUTE"
            evidence_store[ev_id] = EvidenceProvenance(
                evidence_id=ev_id,
                doc_name=package.production_route.doc_name,
                page_num=package.production_route.page_num,
                extracted_value=package.production_route.value,
                source_text=package.production_route.snippet,
                extraction_method=package.production_route.extraction_method
            )
        for doc_key, ev in package.heat_batch_ids.items():
            ev_id = f"EVID-PKG-HEAT-{doc_key.upper().replace(' ', '_')}"
            evidence_store[ev_id] = EvidenceProvenance(
                evidence_id=ev_id,
                doc_name=ev.doc_name,
                page_num=ev.page_num,
                extracted_value=ev.value,
                source_text=ev.snippet,
                extraction_method=ev.extraction_method
            )

        return ReadinessScorecard(
            package_id=package.package_id,
            package_name=package.package_name,
            overall_score=final_score,
            risk_level=risk_level,
            readiness_status=status,
            documents_present_count=docs_present,
            documents_total_count=5,
            quantity_reconciled=q_reconciled,
            evidence_chain_intact=chain_intact,
            verifier_approved=verifier_ok,
            findings=findings,
            discrepancies=discrepancies,
            evidence_store=evidence_store,
            summary_notes=notes,
            requires_human_review=requires_human_review,
            human_review_triggers=unique_triggers,
            is_human_reviewed=is_human_reviewed,
            human_review_log=human_review_log
        )
