"use client";

import React, { useState } from "react";
import { 
  Sparkles, 
  ShieldCheck, 
  AlertTriangle, 
  HelpCircle, 
  ArrowRight, 
  FileText, 
  CheckCircle2, 
  UserCheck, 
  Compass,
  Link,
  ChevronDown,
  ChevronUp
} from "./Icons";

interface EvidenceProvenance {
  evidence_id?: string;
  doc_name: string;
  page_num: number;
  extracted_value: string;
  source_text: string;
  extraction_method: string;
}

interface RootCause {
  finding_id: string;
  issue_summary: string;
  likely_root_cause: string;
  is_hypothesis: boolean;
  hypothesis_strength: "LOW" | "MEDIUM" | "HIGH";
  hypothesis_rationale: string;
  evidence_ids: string[];
}

interface BusinessImpact {
  area: string;
  business_and_audit_implications: string;
}

interface RemediationAction {
  priority: number;
  action_title: string;
  action_details: string;
  target_party: string;
  urgency: string;
  related_evidence_ids: string[];
}

interface InvestigationReport {
  report_id: string;
  created_at: string;
  package_id: string;
  executive_audit_narrative: string;
  root_causes: RootCause[];
  business_and_audit_impacts: BusinessImpact[];
  remediation_actions: RemediationAction[];
  referenced_evidence_ids: string[];
  hypothesis_disclaimer: string;
  routed_to_role: string;
  review_status: string;
}

interface InvestigationDossierProps {
  scorecard: any;
  onOpenReviewModal?: () => void;
}

export default function InvestigationDossier({ scorecard, onOpenReviewModal }: InvestigationDossierProps) {
  const [expandedEvidenceId, setExpandedEvidenceId] = useState<string | null>(null);

  if (!scorecard) {
    return (
      <div className="bg-white border border-slate-200/90 rounded-3xl p-8 text-center shadow-xs">
        <p className="text-sm font-bold text-slate-600">Run an audit to generate Root Cause & Insights.</p>
      </div>
    );
  }

  const investigation: InvestigationReport | undefined = scorecard.investigation_report;
  const evidenceStore: Record<string, EvidenceProvenance> = scorecard.evidence_store || {};

  if (!investigation) {
    return (
      <div className="bg-white border border-slate-200/90 rounded-3xl p-8 text-center shadow-xs">
        <Compass className="w-8 h-8 text-blue-500 mx-auto mb-2 animate-spin" />
        <h4 className="text-sm font-black text-slate-900">Root Cause Analysis In Progress</h4>
        <p className="text-xs text-slate-500 mt-1">Diagnostic Agent is analyzing audit findings...</p>
      </div>
    );
  }

  const isCleanPackage = investigation.root_causes.length === 0;

  return (
    <div className="space-y-6 pb-12">
      
      {/* ── Header Card ──────────────────────────────────────────────────────── */}
      <div className="bg-gradient-to-br from-slate-900 via-indigo-950 to-slate-900 border border-slate-800 rounded-3xl p-6 text-white shadow-xl relative overflow-hidden">
        <div className="absolute -right-8 -bottom-8 w-64 h-64 bg-indigo-500/10 rounded-full blur-3xl pointer-events-none" />
        
        <div className="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-slate-800">
          <div>
            <div className="flex items-center gap-2 mb-1.5">
              <span className="px-3 py-1 rounded-full text-xs font-black bg-indigo-500/20 text-indigo-300 border border-indigo-500/30 flex items-center gap-1.5 shadow-xs">
                <Compass className="w-3.5 h-3.5 text-indigo-400" />
                <span>CBAM Diagnostic Agent</span>
              </span>
              <span className="px-3 py-1 rounded-full text-xs font-black bg-amber-500/20 text-amber-300 border border-amber-500/30 flex items-center gap-1.5 shadow-xs">
                <UserCheck className="w-3.5 h-3.5 text-amber-400" />
                <span>Routed to {investigation.routed_to_role}</span>
              </span>
            </div>
            <h2 className="text-xl font-black text-white tracking-tight">
              Root Cause & Insights Analysis
            </h2>
            <p className="text-xs text-slate-300 mt-0.5 max-w-2xl leading-relaxed">
              Synthesizes post-deterministic findings, correlates verified evidence records without generating raw text, and generates actionable hypotheses for compliance officer decision-making.
            </p>
          </div>

          {onOpenReviewModal && (
            <button
              onClick={onOpenReviewModal}
              className="px-4 py-2.5 bg-blue-600 hover:bg-blue-500 text-white rounded-2xl text-xs font-black transition-all shadow-lg shadow-blue-600/30 flex items-center gap-2 cursor-pointer self-start md:self-center shrink-0"
            >
              <span>Compliance Review Action</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          )}
        </div>

        {/* Executive Audit Narrative */}
        <div className="mt-4 pt-2">
          <h4 className="text-[11px] font-black uppercase tracking-wider text-indigo-300 mb-1">
            Executive Audit Narrative
          </h4>
          <p className="text-sm text-slate-100 font-medium leading-relaxed bg-white/5 border border-white/10 rounded-2xl p-4">
            {investigation.executive_audit_narrative}
          </p>
        </div>

        {/* Disclaimer note */}
        <div className="mt-3 flex items-start gap-2 text-[11px] text-slate-400">
          <HelpCircle className="w-4 h-4 text-slate-400 shrink-0 mt-0.5" />
          <p className="leading-snug">{investigation.hypothesis_disclaimer}</p>
        </div>
      </div>

      {/* ── Case 1: Compliant Package Hero ───────────────────────────────────── */}
      {isCleanPackage ? (
        <div className="bg-emerald-50/60 border border-emerald-200 rounded-3xl p-6 text-center shadow-xs">
          <CheckCircle2 className="w-10 h-10 text-emerald-600 mx-auto mb-2" />
          <h3 className="text-base font-black text-emerald-950">
            Clean Package with No Critical Discrepancies
          </h3>
          <p className="text-xs text-emerald-800 mt-1 max-w-xl mx-auto leading-relaxed">
            All deterministic cross-document reconciliation checks, heat/batch custody links, and required document sets have successfully passed. Evidence is ready for formal declaration archiving.
          </p>
          {investigation.remediation_actions.length > 0 && (
            <div className="mt-4 max-w-md mx-auto text-left bg-white/80 border border-emerald-200 rounded-2xl p-4 shadow-xs">
              <span className="text-[10px] font-black uppercase tracking-wider text-emerald-700 block mb-1">
                Standard Next Step
              </span>
              <p className="text-xs font-bold text-slate-900">{investigation.remediation_actions[0].action_title}</p>
              <p className="text-xs text-slate-600 mt-0.5">{investigation.remediation_actions[0].action_details}</p>
            </div>
          )}
        </div>
      ) : (
        <>
          {/* ── Root-Cause Hypotheses & Evidence Hydration ────────────────────── */}
          <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xl shadow-slate-900/5">
            <div className="flex items-center justify-between pb-4 border-b border-slate-200 mb-5">
              <div>
                <h3 className="text-base font-black text-slate-900 flex items-center gap-2">
                  <Sparkles className="w-5 h-5 text-indigo-600" />
                  <span>Root-Cause Hypotheses & Verified Evidence Connections</span>
                </h3>
                <p className="text-xs text-slate-600 font-medium mt-0.5">
                  Assumptions strictly flagged as <span className="font-bold text-indigo-700">[HYPOTHESIS]</span> with evidence IDs resolved against the deterministic store.
                </p>
              </div>
              <span className="px-3 py-1 rounded-full text-xs font-black bg-indigo-50 text-indigo-700 border border-indigo-200 shadow-xs">
                {investigation.root_causes.length} Active Hypotheses
              </span>
            </div>

            <div className="space-y-4">
              {investigation.root_causes.map((rc, idx) => {
                const strengthStyles = {
                  HIGH: "bg-rose-50 text-rose-700 border-rose-200",
                  MEDIUM: "bg-amber-50 text-amber-700 border-amber-200",
                  LOW: "bg-blue-50 text-blue-700 border-blue-200"
                }[rc.hypothesis_strength] || "bg-slate-50 text-slate-700 border-slate-200";

                return (
                  <div key={idx} className="border border-slate-200 rounded-2xl p-5 bg-slate-50/40 hover:bg-white transition-all shadow-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                      <div className="flex items-center gap-2">
                        <span className="px-2.5 py-0.5 rounded-md text-[11px] font-mono font-bold bg-slate-200 text-slate-800">
                          {rc.finding_id}
                        </span>
                        <h4 className="text-sm font-bold text-slate-900">{rc.issue_summary}</h4>
                      </div>
                      <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-black border uppercase tracking-wider ${strengthStyles}`}>
                        Strength: {rc.hypothesis_strength}
                      </span>
                    </div>

                    <div className="bg-indigo-50/70 border border-indigo-200/80 rounded-xl p-3.5 mb-3">
                      <div className="flex items-start gap-2">
                        <span className="px-2 py-0.5 bg-indigo-600 text-white rounded text-[10px] font-black uppercase tracking-wider shrink-0 mt-0.5">
                          Hypothesis
                        </span>
                        <p className="text-xs font-bold text-indigo-950 leading-relaxed">
                          {rc.likely_root_cause.replace("[HYPOTHESIS]", "").trim()}
                        </p>
                      </div>
                      <p className="text-xs text-slate-600 mt-2 font-medium">
                        <span className="font-bold text-slate-700">Rationale:</span> {rc.hypothesis_rationale}
                      </p>
                    </div>

                    {/* Deterministic Evidence IDs Hydration Panel */}
                    <div>
                      <span className="text-[11px] font-black uppercase tracking-wider text-slate-500 block mb-1.5 flex items-center gap-1.5">
                        <Link className="w-3.5 h-3.5 text-blue-600" />
                        <span>Connected Deterministic Evidence IDs (Zero Hallucination Store)</span>
                      </span>

                      <div className="flex flex-wrap gap-2">
                        {rc.evidence_ids.map((eid) => {
                          const prov = evidenceStore[eid];
                          const isExpanded = expandedEvidenceId === eid;

                          return (
                            <div key={eid} className="border border-slate-300 rounded-xl bg-white overflow-hidden shadow-2xs">
                              <button
                                onClick={() => setExpandedEvidenceId(isExpanded ? null : eid)}
                                className="px-3 py-1.5 text-xs font-bold text-slate-800 flex items-center gap-2 hover:bg-slate-50 cursor-pointer"
                              >
                                <span className="font-mono text-blue-700 font-bold">[{eid}]</span>
                                <span>{prov ? `${prov.doc_name} (P.${prov.page_num})` : "Verified Evidence Record"}</span>
                                {isExpanded ? <ChevronUp className="w-3.5 h-3.5 text-slate-500" /> : <ChevronDown className="w-3.5 h-3.5 text-slate-500" />}
                              </button>

                              {isExpanded && prov && (
                                <div className="p-3 bg-slate-50 border-t border-slate-200 text-xs">
                                  <div className="flex items-center justify-between mb-1">
                                    <span className="font-bold text-slate-700">Extracted Value:</span>
                                    <span className="font-mono font-bold text-slate-900 bg-white px-2 py-0.5 rounded border border-slate-200">
                                      {prov.extracted_value}
                                    </span>
                                  </div>
                                  <p className="text-[11px] text-slate-600 font-mono bg-white p-2 rounded border border-slate-200 mt-1 leading-relaxed">
                                    "{prov.source_text}"
                                  </p>
                                  <span className="text-[10px] text-slate-400 block mt-1">
                                    Method: {prov.extraction_method}
                                  </span>
                                </div>
                              )}
                            </div>
                          );
                        })}
                      </div>
                    </div>

                  </div>
                );
              })}
            </div>
          </div>

          {/* ── Potential Business and Audit Implications ────────────────────── */}
          {investigation.business_and_audit_impacts.length > 0 && (
            <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xl shadow-slate-900/5">
              <div className="pb-4 border-b border-slate-200 mb-4">
                <h3 className="text-base font-black text-slate-900 flex items-center gap-2">
                  <AlertTriangle className="w-5 h-5 text-amber-600" />
                  <span>Potential Business and Audit Implications</span>
                </h3>
                <p className="text-xs text-slate-600 font-medium mt-0.5">
                  Textual operational impact assessments (Risk scores and status remain strictly owned by Deterministic Verification Engine).
                </p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {investigation.business_and_audit_impacts.map((imp, idx) => (
                  <div key={idx} className="border border-slate-200 rounded-2xl p-4 bg-slate-50/50">
                    <h4 className="text-xs font-black uppercase tracking-wider text-slate-800 mb-1">
                      {imp.area}
                    </h4>
                    <p className="text-xs text-slate-700 font-medium leading-relaxed">
                      {imp.business_and_audit_implications}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* ── Suggested Remediation Actions ────────────────────────────────── */}
          {investigation.remediation_actions.length > 0 && (
            <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xl shadow-slate-900/5">
              <div className="pb-4 border-b border-slate-200 mb-4">
                <h3 className="text-base font-black text-slate-900 flex items-center gap-2">
                  <ShieldCheck className="w-5 h-5 text-emerald-600" />
                  <span>Suggested Remediation & Action Items</span>
                </h3>
                <p className="text-xs text-slate-600 font-medium mt-0.5">
                  Prioritized guidance for Compliance Officers and supply chain counterparties.
                </p>
              </div>

              <div className="space-y-3">
                {investigation.remediation_actions.map((rem, idx) => (
                  <div key={idx} className="border border-slate-200 rounded-2xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-slate-50/30 hover:bg-white transition-all">
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <span className="w-5 h-5 rounded-full bg-blue-600 text-white text-[10px] font-black flex items-center justify-center">
                          {rem.priority}
                        </span>
                        <h4 className="text-xs font-bold text-slate-900">{rem.action_title}</h4>
                      </div>
                      <p className="text-xs text-slate-600 pl-7 leading-relaxed">{rem.action_details}</p>
                    </div>

                    <div className="flex items-center gap-2 shrink-0 pl-7 sm:pl-0">
                      <span className="px-2.5 py-1 rounded-lg text-[11px] font-bold bg-slate-100 text-slate-700 border border-slate-200">
                        {rem.target_party}
                      </span>
                      <span className="px-2.5 py-1 rounded-lg text-[11px] font-bold bg-blue-50 text-blue-700 border border-blue-200">
                        {rem.urgency}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}

    </div>
  );
}
