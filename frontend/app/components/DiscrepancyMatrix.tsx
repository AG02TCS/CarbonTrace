"use client";

import React, { useState } from "react";
import { AlertTriangle, CheckCircle2, FileText, ExternalLink, X, Copy } from "./Icons";

interface EvidenceProvenance {
  doc_name: string;
  page_num: number;
  extracted_value: string;
  source_text: string;
  extraction_method: string;
}

interface AuditFinding {
  id: string;
  title: string;
  rule_id?: string;
  severity: string;
  category: string;
  explanation: string;
  provenance?: EvidenceProvenance[];
  doc_name?: string;
  page_num?: number;
  extracted_value?: string;
  supporting_evidence?: string;
  confidence: number;
}

interface DiscrepancyMatrixProps {
  findings: AuditFinding[];
}

export default function DiscrepancyMatrix({ findings }: DiscrepancyMatrixProps) {
  const [activeTab, setActiveTab] = useState<string>("ALL");
  const [selectedFinding, setSelectedFinding] = useState<AuditFinding | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const filteredFindings = findings.filter((f) => {
    if (activeTab === "ALL") return true;
    return f.severity === activeTab;
  });

  const getSeverityBadge = (severity: string) => {
    switch (severity) {
      case "CRITICAL":
        return (
          <span className="px-2.5 py-0.5 rounded-full text-[10px] font-black bg-rose-50 text-rose-700 border border-rose-200 flex items-center space-x-1.5 w-fit shadow-xs">
            <AlertTriangle className="w-3.5 h-3.5 text-rose-600" />
            <span>CRITICAL</span>
          </span>
        );
      case "HIGH":
        return (
          <span className="px-2.5 py-0.5 rounded-full text-[10px] font-black bg-amber-50 text-amber-700 border border-amber-200 flex items-center space-x-1.5 w-fit shadow-xs">
            <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
            <span>HIGH</span>
          </span>
        );
      case "MEDIUM":
        return (
          <span className="px-2.5 py-0.5 rounded-full text-[10px] font-black bg-yellow-50 text-yellow-700 border border-yellow-200 flex items-center space-x-1.5 w-fit shadow-xs">
            <AlertTriangle className="w-3.5 h-3.5 text-yellow-600" />
            <span>MEDIUM</span>
          </span>
        );
      case "PASS":
        return (
          <span className="px-2.5 py-0.5 rounded-full text-[10px] font-black bg-emerald-50 text-emerald-700 border border-emerald-200 flex items-center space-x-1.5 w-fit shadow-xs">
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
            <span>PASS</span>
          </span>
        );
      default:
        return (
          <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-slate-100 text-slate-700 border border-slate-200">
            {severity}
          </span>
        );
    }
  };

  const handleCopySnippet = (text: string, id: string) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  return (
    <div className="bg-white border border-slate-200/90 rounded-3xl p-5 shadow-xl shadow-slate-900/5">
      
      {/* Header & Tabs */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-200">
        <div>
          <h3 className="text-lg font-black text-slate-900 flex items-center gap-2.5">
            <span>Audit Findings & Rule Traceability Matrix</span>
            <span className="px-2.5 py-0.5 rounded-full text-xs font-black bg-blue-50 text-blue-800 border border-blue-200">
              {findings.length} Findings
            </span>
          </h3>
          <p className="text-xs text-slate-600 font-medium mt-0.5">
            Every finding is traceable to its CarbonTrace-defined verification rule ID and source document evidence provenance.
          </p>
        </div>

        {/* Filter Tabs */}
        <div className="flex items-center space-x-1 bg-slate-50 p-1 rounded-2xl border border-slate-200">
          {["ALL", "CRITICAL", "HIGH", "PASS"].map((tab) => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`px-3 py-1 rounded-xl text-xs font-bold transition-all cursor-pointer ${
                activeTab === tab
                  ? "bg-white text-slate-900 shadow-xs border border-slate-200"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              {tab}
            </button>
          ))}
        </div>
      </div>

      {/* Findings Table */}
      <div className="overflow-x-auto mt-4 rounded-2xl border border-slate-200 shadow-xs">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="border-b border-slate-200 text-[11px] font-black uppercase tracking-wider text-slate-600 bg-slate-50">
              <th className="py-3 px-4">Rule & Severity</th>
              <th className="py-3 px-4">Category & Finding Details</th>
              <th className="py-3 px-4">Document Citation</th>
              <th className="py-3 px-4">Extracted Evidence</th>
              <th className="py-3 px-4 text-right">Inspect</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 bg-white text-xs">
            {filteredFindings.map((f) => (
              <tr key={f.id} className="hover:bg-slate-50/60 transition-colors group">
                
                {/* Rule & Severity */}
                <td className="py-3.5 px-4 font-semibold whitespace-nowrap">
                  <div className="flex flex-col gap-1.5">
                    <span className="text-[11px] font-mono font-black text-blue-800 bg-blue-50 border border-blue-200 px-2 py-0.5 rounded w-fit">
                      {f.rule_id || "RULE_VERIFY_01"}
                    </span>
                    {getSeverityBadge(f.severity)}
                    {(f.severity === "CRITICAL" || f.confidence < 0.70) && (
                      <span className="px-2 py-0.5 rounded-full text-[9px] font-black uppercase tracking-wider bg-rose-100 text-rose-900 border border-rose-300 w-fit">
                        Guardrail 6 Trigger
                      </span>
                    )}
                  </div>
                </td>

                {/* Title & Explanation */}
                <td className="py-3.5 px-4 max-w-sm">
                  <span className="text-[10px] font-black text-slate-500 uppercase tracking-wider block">
                    {f.category}
                  </span>
                  <p className="font-bold text-slate-900 text-xs group-hover:text-blue-600 transition-colors mt-0.5">
                    {f.title}
                  </p>
                  <p className="text-slate-600 text-xs mt-1 leading-snug font-normal">
                    {f.explanation}
                  </p>
                </td>

                {/* Citation */}
                <td className="py-3.5 px-4 whitespace-nowrap">
                  {f.doc_name ? (
                    <div className="flex flex-col gap-0.5">
                      <span className="font-bold text-slate-800 text-xs flex items-center gap-1.5">
                        <FileText className="w-3.5 h-3.5 text-blue-600" />
                        {f.doc_name}
                      </span>
                      <span className="text-[11px] text-slate-500 font-medium ml-5">
                        Page {f.page_num || 1} • Conf: {(f.confidence * 100).toFixed(0)}%
                      </span>
                    </div>
                  ) : (
                    <span className="text-slate-400 italic text-xs">N/A (Missing Doc)</span>
                  )}
                </td>

                {/* Evidence snippet */}
                <td className="py-3.5 px-4 max-w-xs">
                  {f.extracted_value && (
                    <span className="px-2 py-0.5 bg-emerald-50 border border-emerald-200 rounded text-emerald-800 font-mono text-[11px] font-bold block mb-1 w-fit">
                      {f.extracted_value}
                    </span>
                  )}
                  {f.supporting_evidence && (
                    <p className="text-slate-700 text-xs font-mono line-clamp-2 bg-slate-50 p-2 rounded-lg border border-slate-200">
                      "{f.supporting_evidence}"
                    </p>
                  )}
                </td>

                {/* Inspect Button */}
                <td className="py-3.5 px-4 text-right whitespace-nowrap">
                  <button
                    onClick={() => setSelectedFinding(f)}
                    className="p-2 bg-slate-50 hover:bg-blue-50 hover:border-blue-300 border border-slate-200 rounded-xl text-slate-700 transition-all cursor-pointer shadow-xs"
                    title="View Evidence Details"
                  >
                    <ExternalLink className="w-3.5 h-3.5 text-slate-700" />
                  </button>
                </td>

              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Side-by-side Evidence Inspector Modal */}
      {selectedFinding && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white border border-slate-200 rounded-3xl max-w-2xl w-full p-6 shadow-2xl relative text-slate-900">
            
            <button
              onClick={() => setSelectedFinding(null)}
              className="absolute top-5 right-5 text-slate-400 hover:text-slate-700 p-1.5 rounded-xl bg-slate-100 hover:bg-slate-200 cursor-pointer transition-colors"
            >
              <X className="w-5 h-5" />
            </button>

            <div className="flex items-center space-x-2.5 mb-3">
              <span className="px-3 py-1 rounded-lg bg-blue-50 text-blue-800 font-mono font-bold text-xs border border-blue-200">
                {selectedFinding.rule_id || "RULE_VERIFY_01"}
              </span>
              {getSeverityBadge(selectedFinding.severity)}
              <span className="text-xs font-bold uppercase text-slate-500">
                Category: {selectedFinding.category}
              </span>
            </div>

            <h3 className="text-lg font-black text-slate-900 mb-2">
              {selectedFinding.title}
            </h3>

            <p className="text-xs text-slate-700 mb-4 bg-slate-50 p-3.5 rounded-2xl border border-slate-200 leading-relaxed font-normal">
              {selectedFinding.explanation}
            </p>

            {/* Document Citation Details */}
            <div className="space-y-3">
              <h4 className="text-[11px] font-black uppercase text-slate-500 tracking-wider">
                Document Citation & Evidence Provenance
              </h4>

              <div className="bg-slate-50 p-4 rounded-2xl border border-slate-200 font-mono text-xs space-y-3">
                <div className="flex items-center justify-between pb-2 border-b border-slate-200 text-slate-800 font-bold">
                  <span className="flex items-center gap-2 text-blue-700 text-xs">
                    <FileText className="w-4 h-4" />
                    {selectedFinding.doc_name || "Document Not Present"}
                  </span>
                  <span>Page {selectedFinding.page_num || 1}</span>
                </div>

                {selectedFinding.provenance && selectedFinding.provenance.length > 0 && (
                  <div className="space-y-2">
                    <span className="text-slate-500 text-[10px] uppercase font-bold block">
                      Multi-Source Provenance Chain:
                    </span>
                    {selectedFinding.provenance.map((p, pIdx) => (
                      <div key={pIdx} className="p-2.5 bg-white rounded-xl border border-slate-200 text-xs space-y-1">
                        <div className="flex justify-between text-slate-700 font-semibold text-[11px]">
                          <span>{p.doc_name} (Page {p.page_num})</span>
                          <span className="text-blue-600">{p.extraction_method}</span>
                        </div>
                        <div className="text-emerald-700 font-bold">Extracted: {p.extracted_value}</div>
                        <div className="text-slate-600 italic font-sans text-[11px]">"{p.source_text}"</div>
                      </div>
                    ))}
                  </div>
                )}

                <div className="space-y-2 pt-2 border-t border-slate-200">
                  <div>
                    <span className="text-slate-500 text-[10px] uppercase font-bold block">
                      Target Extracted Value:
                    </span>
                    <span className="text-emerald-700 font-black text-sm">
                      {selectedFinding.extracted_value || "N/A"}
                    </span>
                  </div>

                  <div>
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-slate-500 text-[10px] uppercase font-bold">
                        Source Verbatim Text Snippet:
                      </span>
                      {selectedFinding.supporting_evidence && (
                        <button
                          onClick={() => handleCopySnippet(selectedFinding.supporting_evidence || "", selectedFinding.id)}
                          className="text-[11px] text-blue-600 hover:underline flex items-center gap-1 cursor-pointer font-semibold"
                        >
                          {copiedId === selectedFinding.id ? (
                            <><CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" /> Copied!</>
                          ) : (
                            <><Copy className="w-3.5 h-3.5" /> Copy Snippet</>
                          )}
                        </button>
                      )}
                    </div>
                    <p className="p-3 bg-white rounded-xl text-slate-800 border border-slate-200 leading-relaxed text-xs font-sans">
                      {selectedFinding.supporting_evidence || "No text snippet available."}
                    </p>
                  </div>
                </div>

              </div>
            </div>

            <div className="mt-5 flex justify-end">
              <button
                onClick={() => setSelectedFinding(null)}
                className="px-5 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl text-xs font-bold cursor-pointer border border-slate-200"
              >
                Close Inspector
              </button>
            </div>

          </div>
        </div>
      )}

    </div>
  );
}
