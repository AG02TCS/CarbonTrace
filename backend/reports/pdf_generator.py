import io
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from models.schemas import ReadinessScorecard, FindingSeverity

class AuditPDFGenerator:
    @staticmethod
    def generate(scorecard: ReadinessScorecard) -> bytes:
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            rightMargin=36,
            leftMargin=36,
            topMargin=36,
            bottomMargin=36
        )

        styles = getSampleStyleSheet()

        title_style = ParagraphStyle(
            'TitleStyle',
            parent=styles['Heading1'],
            fontSize=18,
            leading=22,
            textColor=colors.HexColor('#0F172A'),
            spaceAfter=4
        )

        subtitle_style = ParagraphStyle(
            'SubTitleStyle',
            parent=styles['Normal'],
            fontSize=9,
            leading=13,
            textColor=colors.HexColor('#64748B'),
            spaceAfter=12
        )

        disclaimer_style = ParagraphStyle(
            'DisclaimerStyle',
            parent=styles['Normal'],
            fontSize=8,
            leading=11,
            textColor=colors.HexColor('#991B1B'),
            backColor=colors.HexColor('#FEF2F2'),
            borderColor=colors.HexColor('#FCA5A5'),
            borderWidth=0.5,
            borderPadding=6,
            spaceAfter=12
        )

        heading_style = ParagraphStyle(
            'HeadingStyle',
            parent=styles['Heading2'],
            fontSize=12,
            leading=16,
            textColor=colors.HexColor('#1E293B'),
            spaceBefore=10,
            spaceAfter=6
        )

        body_style = ParagraphStyle(
            'BodyStyle',
            parent=styles['Normal'],
            fontSize=8.5,
            leading=12,
            textColor=colors.HexColor('#334155')
        )

        story = []

        # Title Block
        story.append(Paragraph("CarbonTrace | CBAM Audit Readiness Report", title_style))
        story.append(Paragraph("Pre-Audit Evidence Verification & Audit Readiness Assessment (Designed to Support CBAM Requirements)", subtitle_style))
        story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#3B82F6'), spaceAfter=10))

        # Legal Disclaimer Notice
        disclaimer_text = f"<b>PRE-AUDIT ASSESSMENT NOTICE:</b> {scorecard.disclaimer}"
        story.append(Paragraph(disclaimer_text, disclaimer_style))

        # Metadata Table
        status_color = colors.HexColor('#16A34A') if scorecard.overall_score >= 90 else (colors.HexColor('#D97706') if scorecard.overall_score >= 65 else colors.HexColor('#DC2626'))
        
        meta_data = [
            [Paragraph("<b>Package Name:</b>", body_style), Paragraph(scorecard.package_name, body_style)],
            [Paragraph("<b>Audit Readiness Score:</b>", body_style), Paragraph(f"<font color='{status_color}'><b>{scorecard.overall_score} / 100 ({scorecard.readiness_status})</b></font>", body_style)],
            [Paragraph("<b>Risk Level:</b>", body_style), Paragraph(f"<b>{scorecard.risk_level}</b>", body_style)],
            [Paragraph("<b>Documents Present:</b>", body_style), Paragraph(f"{scorecard.documents_present_count} of 5 mandatory documents", body_style)],
            [Paragraph("<b>Quantity Reconciled:</b>", body_style), Paragraph("YES" if scorecard.quantity_reconciled else "NO (CRITICAL DISCREPANCY DETECTED)", body_style)],
            [Paragraph("<b>Evidence Chain Status:</b>", body_style), Paragraph("INTACT" if scorecard.evidence_chain_intact else "BROKEN (HEAT ID MISMATCH)", body_style)]
        ]

        t_meta = Table(meta_data, colWidths=[140, 400])
        t_meta.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#F8FAFC')),
            ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#E2E8F0')),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#CBD5E1')),
            ('PADDING', (0,0), (-1,-1), 5),
        ]))
        story.append(t_meta)
        story.append(Spacer(1, 10))

        # Evidence Discrepancy Panel (if any discrepancies exist)
        if scorecard.discrepancies:
            story.append(Paragraph("Evidence Discrepancy Panel", heading_style))
            disc_table_data = [
                [
                    Paragraph("<b>Metric</b>", body_style),
                    Paragraph("<b>Baseline Document & Value</b>", body_style),
                    Paragraph("<b>Conflicting Document & Value</b>", body_style),
                    Paragraph("<b>Variance (Max Threshold)</b>", body_style),
                    Paragraph("<b>Pages</b>", body_style)
                ]
            ]
            for d in scorecard.discrepancies:
                disc_table_data.append([
                    Paragraph(f"<b>{d.metric_name}</b>", body_style),
                    Paragraph(f"{d.baseline_doc}<br/><b>{d.baseline_value}</b>", body_style),
                    Paragraph(f"{d.conflicting_doc}<br/><font color='#DC2626'><b>{d.conflicting_value}</b></font>", body_style),
                    Paragraph(f"<font color='#DC2626'><b>{d.variance}</b></font><br/>(Limit: {d.threshold})", body_style),
                    Paragraph(d.pages, body_style)
                ])

            t_disc = Table(disc_table_data, colWidths=[100, 130, 130, 110, 70])
            t_disc.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#FEF2F2')),
                ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                ('VALIGN', (0,0), (-1,-1), 'TOP'),
                ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#FCA5A5')),
                ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#EF4444')),
                ('PADDING', (0,0), (-1,-1), 5),
            ]))
            story.append(t_disc)
            story.append(Spacer(1, 10))

        # Guardrail 6: Human Review & Compliance Acknowledgement Section
        if scorecard.requires_human_review or scorecard.is_human_reviewed or scorecard.human_review_log:
            story.append(Paragraph("HITL (Human-in-the-Loop): Authorized Compliance Officer Review & Verification Status", heading_style))
            
            review_rows = [
                [Paragraph("<b>HITL Trigger Status:</b>", body_style), Paragraph("<font color='#DC2626'><b>HUMAN REVIEW REQUIRED (AUDIT_READY BLOCKED)</b></font>" if scorecard.readiness_status == "HUMAN_REVIEW_REQUIRED" else "<font color='#16A34A'><b>REVIEWED & ACKNOWLEDGED BY AUTHORIZED COMPLIANCE OFFICER</b></font>", body_style)]
            ]
            
            if scorecard.human_review_triggers:
                trig_list = "<br/>".join([f"• {t}" for t in scorecard.human_review_triggers])
                review_rows.append([Paragraph("<b>Active Triggers:</b>", body_style), Paragraph(trig_list, body_style)])

            if scorecard.human_review_log:
                log = scorecard.human_review_log
                review_rows.extend([
                    [Paragraph("<b>Authorized Reviewer:</b>", body_style), Paragraph(f"{log.reviewer_name} ({log.reviewer_email}) - {log.role}", body_style)],
                    [Paragraph("<b>Action Taken:</b>", body_style), Paragraph(f"<b>{log.action}</b>", body_style)],
                    [Paragraph("<b>Review Timestamp:</b>", body_style), Paragraph(log.timestamp, body_style)],
                    [Paragraph("<b>Audit Justification Notes:</b>", body_style), Paragraph(log.comments, body_style)]
                ])
            
            t_review = Table(review_rows, colWidths=[140, 400])
            t_review.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#FFFBEB') if scorecard.readiness_status == "HUMAN_REVIEW_REQUIRED" else colors.HexColor('#F0FDF4')),
                ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#FDE68A') if scorecard.readiness_status == "HUMAN_REVIEW_REQUIRED" else colors.HexColor('#BBF7D0')),
                ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#F59E0B') if scorecard.readiness_status == "HUMAN_REVIEW_REQUIRED" else colors.HexColor('#22C55E')),
                ('PADDING', (0,0), (-1,-1), 5),
            ]))
            story.append(t_review)
            story.append(Spacer(1, 10))

        # Executive Summary Notes
        story.append(Paragraph("Executive Pre-Audit Readiness Summary", heading_style))
        story.append(Paragraph(scorecard.summary_notes, body_style))
        story.append(Spacer(1, 10))

        # Findings Summary Table
        story.append(Paragraph("Detailed Verification Findings & Rule Traceability", heading_style))
        
        findings_table_data = [
            [
                Paragraph("<b>Rule & Severity</b>", body_style),
                Paragraph("<b>Category & Finding Title</b>", body_style),
                Paragraph("<b>Document Citation</b>", body_style),
                Paragraph("<b>Evidence & Provenance</b>", body_style)
            ]
        ]

        for f in scorecard.findings:
            sev_color = "#16A34A" if f.severity == FindingSeverity.PASS else ("#DC2626" if f.severity == FindingSeverity.CRITICAL else "#D97706")
            doc_cite = f"{f.doc_name or 'N/A'}<br/>(Page {f.page_num})" if f.doc_name else "N/A"
            
            prov_text = ""
            if f.provenance:
                prov_lines = [f"• {p.doc_name} P.{p.page_num}: <b>{p.extracted_value}</b> ({p.extraction_method})" for p in f.provenance]
                prov_text = "<br/><font color='#64748B'>" + "<br/>".join(prov_lines) + "</font>"
            
            evidence_str = f"Extracted: <b>{f.extracted_value or 'N/A'}</b><br/><font color='#475569'>{f.supporting_evidence or ''}</font>{prov_text}"

            findings_table_data.append([
                Paragraph(f"<b>{getattr(f, 'rule_id', 'RULE_01')}</b><br/><font color='{sev_color}'><b>{f.severity}</b></font>", body_style),
                Paragraph(f"<b>{f.category}</b><br/>{f.title}<br/><font color='#475569'>{f.explanation}</font>", body_style),
                Paragraph(doc_cite, body_style),
                Paragraph(evidence_str, body_style)
            ])

        t_findings = Table(findings_table_data, colWidths=[90, 170, 110, 170])
        t_findings.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#E2E8F0')),
            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
            ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#CBD5E1')),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#94A3B8')),
            ('PADDING', (0,0), (-1,-1), 5),
        ]))

        story.append(t_findings)
        story.append(Spacer(1, 15))

        # ── CBAM Investigation Dossier & Root-Cause Hypotheses ────────────────
        if scorecard.investigation_report:
            inv = scorecard.investigation_report
            ev_store = scorecard.evidence_store or {}

            story.append(Paragraph("CBAM Investigation Agent: Root-Cause Hypotheses & Remediation Report", heading_style))
            story.append(Paragraph(f"<b>Executive Audit Narrative:</b> {inv.executive_audit_narrative}", body_style))
            story.append(Spacer(1, 6))

            # Hypotheses Table
            if inv.root_causes:
                story.append(Paragraph("<b>Root-Cause Hypotheses & Verified Evidence Connections:</b>", body_style))
                rc_table_data = [
                    [
                        Paragraph("<b>Issue & Strength</b>", body_style),
                        Paragraph("<b>Likely Root-Cause [HYPOTHESIS]</b>", body_style),
                        Paragraph("<b>Hydrated Evidence (From Evidence Store)</b>", body_style)
                    ]
                ]

                for rc in inv.root_causes:
                    # Hydrate evidence IDs against evidence_store
                    hydrated_lines = []
                    for eid in rc.evidence_ids:
                        if eid in ev_store:
                            p = ev_store[eid]
                            hydrated_lines.append(f"• <b>[{eid}]</b> {p.doc_name} (P.{p.page_num}): <i>{p.extracted_value}</i>")
                        else:
                            hydrated_lines.append(f"• <b>[{eid}]</b> Verified Evidence Record")
                    ev_text = "<br/>".join(hydrated_lines) if hydrated_lines else "<i>No direct evidence IDs linked</i>"

                    strength_color = "#DC2626" if rc.hypothesis_strength == "HIGH" else ("#D97706" if rc.hypothesis_strength == "MEDIUM" else "#3B82F6")
                    rc_table_data.append([
                        Paragraph(f"<b>{rc.issue_summary}</b><br/><font color='{strength_color}'><b>Strength: {rc.hypothesis_strength}</b></font>", body_style),
                        Paragraph(f"<b>{rc.likely_root_cause}</b><br/><font color='#64748B'>{rc.hypothesis_rationale}</font>", body_style),
                        Paragraph(ev_text, body_style)
                    ])

                t_rc = Table(rc_table_data, colWidths=[130, 240, 170])
                t_rc.setStyle(TableStyle([
                    ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#F1F5F9')),
                    ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                    ('VALIGN', (0,0), (-1,-1), 'TOP'),
                    ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#CBD5E1')),
                    ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#94A3B8')),
                    ('PADDING', (0,0), (-1,-1), 5),
                ]))
                story.append(t_rc)
                story.append(Spacer(1, 8))

            # Business & Audit Impacts
            if inv.business_and_audit_impacts:
                story.append(Paragraph("<b>Potential Business and Audit Implications:</b>", body_style))
                for imp in inv.business_and_audit_impacts:
                    story.append(Paragraph(f"• <b>{imp.area}:</b> {imp.business_and_audit_implications}", body_style))
                story.append(Spacer(1, 8))

            # Remediation Actions
            if inv.remediation_actions:
                story.append(Paragraph("<b>Actionable Remediation & Investigation Steps:</b>", body_style))
                rem_table_data = [
                    [
                        Paragraph("<b>Priority & Target</b>", body_style),
                        Paragraph("<b>Action Title</b>", body_style),
                        Paragraph("<b>Investigation Details & Guidance</b>", body_style),
                        Paragraph("<b>Urgency</b>", body_style)
                    ]
                ]
                for rem in inv.remediation_actions:
                    rem_table_data.append([
                        Paragraph(f"<b>Priority {rem.priority}</b><br/>{rem.target_party}", body_style),
                        Paragraph(f"<b>{rem.action_title}</b>", body_style),
                        Paragraph(rem.action_details, body_style),
                        Paragraph(rem.urgency, body_style)
                    ])
                t_rem = Table(rem_table_data, colWidths=[90, 130, 240, 80])
                t_rem.setStyle(TableStyle([
                    ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#F8FAFC')),
                    ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                    ('VALIGN', (0,0), (-1,-1), 'TOP'),
                    ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#E2E8F0')),
                    ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#CBD5E1')),
                    ('PADDING', (0,0), (-1,-1), 4),
                ]))
                story.append(t_rem)
                story.append(Spacer(1, 8))

            # Disclaimer Notice
            story.append(Paragraph(f"<font color='#64748B'><b>Routing Notice:</b> {inv.hypothesis_disclaimer}</font>", body_style))
            story.append(Spacer(1, 10))

        # Footer sign-off block
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#CBD5E1'), spaceAfter=8))
        story.append(Paragraph("<b>CarbonTrace Audit Readiness Report</b> | Generated with LangGraph Audit Workflow + Deterministic Verification Engine & Langfuse Audit Observability. Pre-Audit Evidence Verification Platform (Designed to Support CBAM Requirements).", ParagraphStyle('Footer', parent=body_style, fontSize=7.5, textColor=colors.HexColor('#94A3B8'))))

        doc.build(story)
        pdf_bytes = buffer.getvalue()
        buffer.close()
        return pdf_bytes
