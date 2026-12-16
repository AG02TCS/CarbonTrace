'use client';

import React from 'react';
import { AlertTriangle, ShieldCheck } from './Icons';

export interface EvidenceDiscrepancy {
  metric_name: string;
  baseline_value: string;
  baseline_doc: string;
  conflicting_value: string;
  conflicting_doc: string;
  variance: string;
  threshold: string;
  pages: string;
}

interface EvidencePanelProps {
  discrepancies?: EvidenceDiscrepancy[];
}

export const EvidencePanel: React.FC<EvidencePanelProps> = ({ discrepancies }) => {
  if (!discrepancies || discrepancies.length === 0) {
    return (
      <div className="bg-emerald-50/90 border border-emerald-200/90 rounded-2xl p-5 shadow-sm">
        <div className="flex items-center gap-4">
          <div className="p-2.5 rounded-xl bg-emerald-100 text-emerald-700 border border-emerald-300 shadow-xs">
            <ShieldCheck className="w-5 h-5" />
          </div>
          <div>
            <h4 className="text-sm font-black text-emerald-950">Cross-Document Evidence Fully Reconciled</h4>
            <p className="text-xs text-slate-700 mt-0.5 font-medium">
              All declared MT weights across Supplier Declaration, Commercial Invoice, Bill of Lading, and Mill Test Certificate match within CarbonTrace-Defined Verification Thresholds.
            </p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="bg-white border border-rose-200/90 rounded-2xl p-5 shadow-xl shadow-slate-900/5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4 border-b border-rose-100 pb-3">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-xl bg-rose-50 text-rose-600 border border-rose-200 shadow-xs">
            <AlertTriangle className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-base font-black text-slate-900">Cross-Document Evidence Discrepancy Matrix</h3>
            <p className="text-xs text-slate-600 font-medium">
              Deterministic rule detection: Cross-document weight discrepancies exceeding CarbonTrace-Defined Verification Thresholds (0.10 MT limit).
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className="self-start sm:self-center px-3 py-1 text-[11px] font-black rounded-full bg-amber-100 text-amber-900 border border-amber-300 shadow-xs">
            Guardrail 6 Trigger
          </span>
          <span className="self-start sm:self-center px-3 py-1 text-[11px] font-mono font-black rounded-full bg-rose-50 text-rose-800 border border-rose-200 shadow-xs">
            RULE_QTY_RECON_01
          </span>
        </div>
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-200 shadow-xs">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase tracking-wider font-extrabold text-[11px]">
              <th className="py-3 px-4">Metric</th>
              <th className="py-3 px-4">Baseline Document & Value</th>
              <th className="py-3 px-4">Conflicting Evidence</th>
              <th className="py-3 px-4">Variance (Limit)</th>
              <th className="py-3 px-4">Pages</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 bg-white">
            {discrepancies.map((d, idx) => (
              <tr key={idx} className="hover:bg-rose-50/40 transition-colors">
                <td className="py-3.5 px-4 font-bold text-slate-900">
                  {d.metric_name}
                </td>
                <td className="py-3.5 px-4">
                  <div className="text-slate-700 font-bold text-xs">{d.baseline_doc}</div>
                  <div className="text-emerald-700 font-mono font-black text-sm mt-0.5">{d.baseline_value}</div>
                </td>
                <td className="py-3.5 px-4">
                  <div className="text-slate-700 font-bold text-xs">{d.conflicting_doc}</div>
                  <div className="text-rose-600 font-mono font-black text-sm mt-0.5">{d.conflicting_value}</div>
                </td>
                <td className="py-3.5 px-4">
                  <span className="inline-flex items-center px-2.5 py-0.5 rounded-lg text-xs font-mono font-black bg-rose-100 text-rose-800 border border-rose-200">
                    +{d.variance}
                  </span>
                  <div className="text-[11px] text-slate-500 font-medium mt-1">Max threshold: {d.threshold}</div>
                </td>
                <td className="py-3.5 px-4 text-slate-700 font-mono font-semibold">
                  {d.pages}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
