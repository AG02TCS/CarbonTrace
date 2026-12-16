"use client";

import React from "react";
import { Cpu, CheckCircle2, Clock } from "./Icons";

interface AgentStep {
  step: string;
  tool: string;
  message: string;
  latency_ms?: number;
  status: string;
}

interface AgentGraphVisualizerProps {
  logs: AgentStep[];
  isAuditing: boolean;
}

export default function AgentGraphVisualizer({ logs, isAuditing }: AgentGraphVisualizerProps) {
  const stepsDef = [
    { key: "Ingest Document Package", name: "1. Ingest Package", tool: "IngestNode" },
    { key: "Quantity Reconciliation", name: "2. Quantity Balance", tool: "QuantityReconciliationTool" },
    { key: "Evidence Chain Verification", name: "3. Heat ID Trace", tool: "HeatBatchEvidenceChainTool" },
    { key: "Missing Document Detection", name: "4. Bundle Check", tool: "MissingDocumentDetector" },
    { key: "Audit Readiness Scoring", name: "5. Score & Synthesize", tool: "AuditReadinessScorer" },
    { key: "CBAM Investigation & Root-Cause Synthesis", name: "6. Root-Cause AI", tool: "CBAMInvestigationAgent" }
  ];

  return (
    <div className="bg-white border border-slate-200/90 rounded-3xl p-5 shadow-xl shadow-slate-900/5">
      
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-200 mb-4">
        <div>
          <h3 className="text-lg font-black text-slate-900 flex items-center gap-2.5">
            <Cpu className="w-5 h-5 text-blue-600 animate-pulse" />
            <span>LangGraph Audit Workflow + Diagnostic Agent</span>
          </h3>
          <p className="text-xs text-slate-600 font-medium mt-0.5">
            Deterministic cross-document reconciliation, batch custody validation, pre-audit readiness scoring, and AI root-cause insights.
          </p>
        </div>

        <div className="flex items-center space-x-2 self-start sm:self-center">
          {isAuditing ? (
            <span className="px-3 py-1 rounded-full text-xs font-black bg-blue-50 text-blue-800 border border-blue-200 flex items-center gap-2 animate-pulse shadow-xs">
              <div className="w-2 h-2 rounded-full bg-blue-600" />
              <span>Executing Verification & Diagnostic Nodes...</span>
            </span>
          ) : (
            <span className="px-3 py-1 rounded-full text-xs font-black bg-emerald-50 text-emerald-800 border border-emerald-200 flex items-center gap-2 shadow-xs">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
              <span>Audit State & Root-Cause Insights Compiled</span>
            </span>
          )}
        </div>
      </div>

      {/* Step Workflow Nodes */}
      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3.5">
        {stepsDef.map((sd, i) => {
          const logMatch = logs.find((l) => l.step === sd.key);
          const isDone = !!logMatch;

          return (
            <div
              key={sd.key}
              className={`p-4 rounded-2xl border transition-all shadow-xs ${
                isDone
                  ? "bg-blue-50/40 border-blue-200 shadow-sm"
                  : "bg-slate-50/60 border-slate-200/80 text-slate-400"
              }`}
            >
              <div className="flex items-center justify-between mb-2">
                <span className="text-[10px] font-black uppercase tracking-wider text-slate-500">
                  Node 0{i + 1}
                </span>
                {isDone ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                ) : (
                  <Clock className="w-4 h-4 text-slate-400" />
                )}
              </div>

              <h4 className="text-xs font-bold text-slate-900 mb-1 leading-snug">{sd.name}</h4>
              <span className="text-[11px] font-mono font-bold text-blue-700 block mb-2">{sd.tool}</span>

              {logMatch && (
                <div className="pt-2 border-t border-slate-200">
                  <p className="text-xs text-slate-700 font-medium leading-relaxed">
                    {logMatch.message}
                  </p>
                  {logMatch.latency_ms !== undefined && (
                    <span className="text-[11px] text-slate-500 font-mono block mt-1">
                      Latency: {logMatch.latency_ms} ms
                    </span>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>

    </div>
  );
}
