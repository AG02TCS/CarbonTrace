'use client';

import React from 'react';
import { motion } from 'motion/react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts';
import { AlertTriangle, ShieldCheck } from './Icons';
import { Badge, Card } from './ui/primitives';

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

  const parseNum = (s: string) => {
    const n = parseFloat(String(s).replace(/[^0-9.\-]/g, ''));
    return Number.isFinite(n) ? n : 0;
  };

  const chartData = [
    {
      name: discrepancies[0].baseline_doc.split('(')[0].trim(),
      value: parseNum(discrepancies[0].baseline_value),
      isBaseline: true,
    },
    ...discrepancies.map((d) => ({
      name: d.conflicting_doc.split('(')[0].trim(),
      value: parseNum(d.conflicting_value),
      isBaseline: false,
    })),
  ];

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, delay: 0.05, ease: 'easeOut' }}
    >
    <Card className="border-rose-200/90 p-5">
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
          <Badge variant="warning" className="text-[11px]">Human Review</Badge>
          <Badge variant="danger" className="text-[11px] font-mono">RULE_QTY_RECON_01</Badge>
        </div>
      </div>

      {/* Visual Comparison Bar Chart */}
      <div className="mb-4 p-3.5 bg-slate-50/80 border border-slate-200/80 rounded-2xl">
        <div className="flex items-center justify-between mb-2">
          <span className="text-[11px] font-black uppercase tracking-wider text-slate-600">
            Cross-Document Weight Comparison (MT)
          </span>
          <span className="text-[11px] font-semibold text-slate-500">
            Green = Baseline • Rose = Variance &gt; 0.10 MT
          </span>
        </div>
        <div className="h-36 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData} layout="vertical" margin={{ top: 4, right: 24, left: 12, bottom: 4 }}>
              <XAxis type="number" tick={{ fontSize: 11, fill: '#64748b' }} />
              <YAxis type="category" dataKey="name" width={140} tick={{ fontSize: 11, fontWeight: 700, fill: '#334155' }} />
              <Tooltip
                formatter={(val: any) => [`${val} MT`, 'Reported Mass']}
                contentStyle={{ borderRadius: 12, borderColor: '#e2e8f0', fontSize: 12 }}
              />
              <Bar dataKey="value" radius={[0, 8, 8, 0]} barSize={20}>
                {chartData.map((entry, idx) => (
                  <Cell key={idx} fill={entry.isBaseline ? '#10b981' : '#f43f5e'} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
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
    </Card>
    </motion.div>
  );
};
