"use client";

import React from "react";
import { Link, CheckCircle2, AlertTriangle, FileText } from "./Icons";

interface ExtractedValue {
  value: string;
  doc_name: string;
  page_num: number;
  snippet: string;
  confidence: number;
}

interface SteelCBAMPackage {
  package_id: string;
  package_name: string;
  heat_batch_ids: Record<string, ExtractedValue>;
  has_supplier_declaration: boolean;
  has_mill_cert: boolean;
  has_invoice: boolean;
  has_bol: boolean;
  has_verifier_statement: boolean;
}

interface EvidenceChainExplorerProps {
  packageData: SteelCBAMPackage | null;
}

export default function EvidenceChainExplorer({ packageData }: EvidenceChainExplorerProps) {
  if (!packageData) return null;

  const heatMap = packageData.heat_batch_ids || {};

  // Define the 5 mandatory nodes
  const nodes = [
    { key: "supplier_declaration", title: "Supplier Declaration", isPresent: packageData.has_supplier_declaration },
    { key: "commercial_invoice", title: "Commercial Invoice", isPresent: packageData.has_invoice },
    { key: "bill_of_lading", title: "Bill of Lading", isPresent: packageData.has_bol },
    { key: "mill_cert", title: "Mill Test Certificate", isPresent: packageData.has_mill_cert },
    { key: "verifier_statement", title: "Verifier Statement", isPresent: packageData.has_verifier_statement }
  ];

  // Baseline Heat ID
  let baselineHeat: string | null = null;
  for (const n of nodes) {
    if (heatMap[n.key]) {
      baselineHeat = heatMap[n.key].value;
      break;
    }
  }

  return (
    <div className="bg-white border border-slate-200/90 rounded-3xl p-5 shadow-xl shadow-slate-900/5">
      
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-200 mb-4">
        <div>
          <h3 className="text-lg font-black text-slate-900 flex items-center gap-2.5">
            <Link className="w-5 h-5 text-indigo-600" />
            <span>Heat/Batch ID Evidence Chain & Custody Map</span>
          </h3>
          <p className="text-xs text-slate-600 font-medium mt-0.5">
            Traces physical production Heat numbers across the multi-document submission chain.
          </p>
        </div>
        
        {baselineHeat && (
          <div className="px-3.5 py-1.5 bg-slate-50 border border-slate-200 rounded-xl text-xs font-mono font-bold text-slate-700 flex items-center gap-2 self-start sm:self-center shadow-xs">
            <span>Target Heat ID:</span>
            <span className="text-emerald-700 font-black text-sm">{baselineHeat}</span>
          </div>
        )}
      </div>

      {/* Visual Chain Nodes */}
      <div className="grid grid-cols-1 md:grid-cols-5 gap-3.5 relative">
        {nodes.map((n, idx) => {
          const item = heatMap[n.key];
          const isMissing = !n.isPresent;
          const isMismatch = item && baselineHeat && item.value !== baselineHeat;
          const isMatch = item && baselineHeat && item.value === baselineHeat;

          let cardBg = "bg-slate-50/80 border-slate-200/80 text-slate-900";
          let badgeColor = "bg-slate-100 text-slate-700 border-slate-200";
          let StatusIcon = FileText;

          if (isMatch) {
            cardBg = "bg-emerald-50/70 border-emerald-200 text-emerald-950";
            badgeColor = "bg-emerald-100 text-emerald-900 border-emerald-300 font-black";
            StatusIcon = CheckCircle2;
          } else if (isMismatch) {
            cardBg = "bg-rose-50/70 border-rose-200 text-rose-950";
            badgeColor = "bg-rose-100 text-rose-900 border-rose-300 font-black";
            StatusIcon = AlertTriangle;
          } else if (isMissing) {
            cardBg = "bg-amber-50/70 border-amber-200 text-amber-950";
            badgeColor = "bg-amber-100 text-amber-900 border-amber-300 font-bold";
            StatusIcon = AlertTriangle;
          }

          return (
            <div key={n.key} className="flex flex-col relative group">
              
              {/* Node Box */}
              <div className={`p-4 rounded-2xl border ${cardBg} flex flex-col justify-between h-full transition-all shadow-xs hover:shadow-md`}>
                
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-[10px] font-black uppercase tracking-wider text-slate-500">
                      Step 0{idx + 1}
                    </span>
                    <StatusIcon className="w-4.5 h-4.5" />
                  </div>

                  <h4 className="text-xs font-bold text-slate-900 mb-2 leading-snug">
                    {n.title}
                  </h4>
                </div>

                {/* Heat ID Value Pill */}
                <div className="mt-3 pt-2.5 border-t border-slate-200/80">
                  {isMissing ? (
                    <span className="text-xs font-bold text-amber-800 block text-center">
                      Document Missing
                    </span>
                  ) : item ? (
                    <div>
                      <span className={`px-2.5 py-1 rounded-lg text-xs font-mono border block text-center ${badgeColor}`}>
                        {item.value}
                      </span>
                      <span className="text-[11px] text-slate-500 block mt-1.5 text-center font-medium">
                        Page {item.page_num}
                      </span>
                    </div>
                  ) : (
                    <span className="text-xs text-slate-400 italic block text-center">
                      No Heat ID Found
                    </span>
                  )}
                </div>

              </div>

            </div>
          );
        })}
      </div>

    </div>
  );
}
