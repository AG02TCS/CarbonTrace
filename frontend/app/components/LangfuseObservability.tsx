"use client";

import React, { useState, useEffect } from "react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from "recharts";
import { Activity, RefreshCw, Trash2 } from "./Icons";
import { useAuth } from "../context/AuthContext";

interface TraceLog {
  trace_id: string;
  timestamp: string;
  event_type: string;
  tool_name?: string;
  input_params?: Record<string, any>;
  output_summary?: string;
  latency_ms: number;
  status: string;
}

interface CostSummary {
  total_llm_calls: number;
  total_input_tokens: number;
  total_output_tokens: number;
  total_tokens: number;
  estimated_total_cost_usd: number;
  cache_hits?: number;
  cache_misses?: number;
  cache_hit_rate_pct?: number;
  by_operation: Record<string, any>;
  by_model: Record<string, any>;
  extraction_cache?: Record<string, any>;
  scorecard_cache?: Record<string, any>;
  generations?: any[];
}

const BACKEND_URL = process.env.NEXT_PUBLIC_BACKEND_URL || "http://127.0.0.1:8000";

export default function LangfuseObservability() {
  const { authFetch, isAuthenticated } = useAuth();
  const [traces, setTraces] = useState<TraceLog[]>([]);
  const [costData, setCostData] = useState<CostSummary | null>(null);
  const [loading, setLoading] = useState(false);
  const [costLoading, setCostLoading] = useState(false);
  const [isResetting, setIsResetting] = useState(false);
  const [showResetConfirm, setShowResetConfirm] = useState(false);

  const fetchTraces = async (silent = false) => {
    if (!isAuthenticated) {
      setTraces([]);
      return;
    }
    if (!silent) setLoading(true);
    try {
      const res = await authFetch(`${BACKEND_URL}/api/tracing/logs`);
      if (!res.ok) {
        if (!silent) setTraces([]);
        return;
      }
      const data = await res.json();
      setTraces(Array.isArray(data) ? data : []);
    } catch (err) {
      console.error("Failed to fetch trace logs:", err);
      if (!silent) setTraces([]);
    } finally {
      if (!silent) setLoading(false);
    }
  };

  const fetchCostData = async (silent = false) => {
    if (!isAuthenticated) {
      setCostData(null);
      return;
    }
    if (!silent) setCostLoading(true);
    try {
      const res = await authFetch(`${BACKEND_URL}/api/cost/summary`);
      if (!res.ok) {
        if (!silent) setCostData(null);
        return;
      }
      const data = await res.json();
      setCostData(data);
    } catch (err) {
      console.error("Failed to fetch cost summary:", err);
      if (!silent) setCostData(null);
    } finally {
      if (!silent) setCostLoading(false);
    }
  };

  useEffect(() => {
    fetchTraces();
    fetchCostData();
    if (!isAuthenticated) return;
    const interval = setInterval(() => {
      fetchTraces(true);
      fetchCostData(true);
    }, 4000);
    return () => clearInterval(interval);
  }, [isAuthenticated]);

  const refreshAll = () => {
    fetchTraces();
    fetchCostData();
  };

  const handleResetCost = async () => {
    if (!isAuthenticated) return;
    setIsResetting(true);
    try {
      const res = await authFetch(`${BACKEND_URL}/api/cost/reset`, {
        method: "POST",
      });
      if (res.ok) {
        setShowResetConfirm(false);
        await fetchCostData();
      }
    } catch (err) {
      console.error("Failed to reset cost data:", err);
    } finally {
      setIsResetting(false);
    }
  };

  const formatCost = (cost: number) => {
    if (cost === 0) return "$0.00";
    if (cost < 0.01) return `$${cost.toFixed(6)}`;
    return `$${cost.toFixed(4)}`;
  };

  const formatTokens = (tokens: number) => {
    if (tokens >= 1_000_000) return `${(tokens / 1_000_000).toFixed(2)}M`;
    if (tokens >= 1_000) return `${(tokens / 1_000).toFixed(1)}K`;
    return tokens.toString();
  };

  return (
    <div className="space-y-6">

      {/* ── Cost Intelligence Dashboard ─────────────────────────────── */}
      <div className="bg-gradient-to-br from-slate-900 via-slate-800 to-slate-900 rounded-3xl p-6 shadow-2xl text-white">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-white/10 mb-5">
          <div>
            <h3 className="text-lg font-black flex items-center gap-2.5">
              <span className="text-2xl">💰</span>
              <span>Cost Intelligence Dashboard</span>
            </h3>
            <p className="text-xs text-slate-400 font-medium mt-0.5">
              Real-time Gemini API token usage and cost estimation.
            </p>
          </div>
          <div className="flex items-center gap-2 self-start sm:self-center">
            {showResetConfirm ? (
              <div className="flex items-center gap-1.5 bg-rose-500/20 border border-rose-500/40 rounded-xl px-2.5 py-1 text-xs">
                <span className="text-rose-200 font-bold">Start fresh?</span>
                <button
                  onClick={handleResetCost}
                  disabled={isResetting}
                  className="px-2 py-0.5 bg-rose-600 hover:bg-rose-700 text-white font-black rounded-lg transition-all cursor-pointer shadow-xs text-[11px] disabled:opacity-50"
                >
                  {isResetting ? "Resetting..." : "Yes, Reset"}
                </button>
                <button
                  onClick={() => setShowResetConfirm(false)}
                  disabled={isResetting}
                  className="px-1.5 py-0.5 text-slate-400 hover:text-white font-medium transition-all cursor-pointer text-[11px]"
                >
                  Cancel
                </button>
              </div>
            ) : (
              <button
                onClick={() => setShowResetConfirm(true)}
                disabled={costLoading || isResetting}
                className="flex items-center gap-1.5 px-3 py-1.5 bg-rose-500/10 hover:bg-rose-500/20 border border-rose-500/30 text-rose-300 hover:text-rose-200 text-xs font-bold rounded-xl transition-all cursor-pointer shadow-xs active:scale-95 disabled:opacity-50"
                title="Reset cost dashboard metrics and start fresh"
              >
                <Trash2 className="w-3.5 h-3.5 text-rose-400" />
                <span>Reset Dashboard</span>
              </button>
            )}

            <button
              onClick={refreshAll}
              disabled={costLoading || isResetting}
              className="p-2 bg-white/10 hover:bg-white/20 border border-white/20 rounded-xl text-white transition-all cursor-pointer shadow-xs"
              title="Refresh Cost Data"
            >
              <RefreshCw className={`w-4 h-4 ${costLoading ? "animate-spin text-blue-400" : ""}`} />
            </button>
          </div>
        </div>

        {costData ? (
          <>
            {/* KPI Cards Row */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mb-5">
              {/* Total LLM Calls */}
              <div className="bg-white/5 border border-white/10 rounded-2xl p-4 backdrop-blur-sm">
                <div className="text-xs text-slate-400 font-bold uppercase tracking-wider mb-1">Gemini API Calls</div>
                <div className="text-2xl font-black text-white">{costData.total_llm_calls}</div>
                <div className="text-[10px] text-slate-500 mt-1">Total API requests executed</div>
              </div>

              {/* Total Tokens */}
              <div className="bg-white/5 border border-white/10 rounded-2xl p-4 backdrop-blur-sm">
                <div className="text-xs text-slate-400 font-bold uppercase tracking-wider mb-1">Total Tokens</div>
                <div className="text-2xl font-black text-blue-400">{formatTokens(costData.total_tokens)}</div>
                <div className="text-[10px] text-slate-500 mt-1">
                  {formatTokens(costData.total_input_tokens)} in / {formatTokens(costData.total_output_tokens)} out
                </div>
              </div>

              {/* Estimated Cost */}
              <div className="bg-white/5 border border-white/10 rounded-2xl p-4 backdrop-blur-sm">
                <div className="text-xs text-slate-400 font-bold uppercase tracking-wider mb-1">Est. Cost (USD)</div>
                <div className="text-2xl font-black text-emerald-400">{formatCost(costData.estimated_total_cost_usd)}</div>
                <div className="text-[10px] text-slate-500 mt-1">Based on published Gemini pricing</div>
              </div>
            </div>

            {/* Per-Operation Breakdown + Recharts Bar Chart */}
            <div className="bg-white/5 border border-white/10 rounded-2xl p-4 backdrop-blur-sm">
              <div className="flex items-center justify-between mb-3">
                <div className="text-xs text-slate-400 font-bold uppercase tracking-wider">By Operation</div>
                {typeof costData.cache_hit_rate_pct === "number" && (
                  <span className="px-2.5 py-0.5 rounded-full text-[10px] font-black bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                    Cache Hit Rate: {costData.cache_hit_rate_pct.toFixed(0)}%
                  </span>
                )}
              </div>
              {Object.keys(costData.by_operation).length === 0 ? (
                <div className="text-xs text-slate-500 italic">No operations recorded yet.</div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 items-center">
                  <div className="h-36 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        data={Object.entries(costData.by_operation).map(([op, data]: [string, any]) => ({
                          name: op === "document_extraction" ? "Extraction" : op === "rag_synthesis" ? "RAG" : op === "investigation_synthesis" ? "Investigation" : op,
                          tokens: data.total_tokens || 0,
                          calls: data.calls || 0,
                        }))}
                        margin={{ top: 4, right: 12, left: 0, bottom: 4 }}
                      >
                        <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#94a3b8" }} />
                        <YAxis tick={{ fontSize: 10, fill: "#64748b" }} />
                        <Tooltip
                          formatter={(val: any) => [formatTokens(Number(val)), "Tokens"]}
                          contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", borderRadius: 10, fontSize: 12, color: "#f8fafc" }}
                        />
                        <Bar dataKey="tokens" radius={[6, 6, 0, 0]} barSize={28}>
                          {Object.keys(costData.by_operation).map((_, idx) => (
                            <Cell key={idx} fill={["#38bdf8", "#10b981", "#a78bfa", "#f59e0b"][idx % 4]} />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                  <div className="space-y-2">
                    {Object.entries(costData.by_operation).map(([op, data]: [string, any]) => (
                      <div key={op} className="flex items-center justify-between text-xs bg-white/5 px-3 py-2 rounded-xl border border-white/5">
                        <span className="text-slate-300 font-semibold">
                          {op === "document_extraction" ? "📄 Extraction" : op === "rag_synthesis" ? "🔍 RAG" : op === "investigation_synthesis" ? "🔎 Investigation" : op}
                        </span>
                        <div className="text-right">
                          <span className="text-white font-bold">{data.calls} calls</span>
                          <span className="text-slate-400 ml-2">{formatTokens(data.total_tokens)} tokens</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Recent Generations Log */}
            {costData.generations && costData.generations.length > 0 && (
              <div className="mt-5">
                <div className="text-xs text-slate-400 font-bold uppercase tracking-wider mb-3">Recent LLM Generations</div>
                <div className="overflow-x-auto rounded-xl border border-white/10">
                  <table className="w-full text-left border-collapse text-xs">
                    <thead>
                      <tr className="border-b border-white/10 text-[10px] font-black uppercase tracking-wider text-slate-500 bg-white/5">
                        <th className="py-2.5 px-3">Time</th>
                        <th className="py-2.5 px-3">Model</th>
                        <th className="py-2.5 px-3">Operation</th>
                        <th className="py-2.5 px-3 text-right">Input</th>
                        <th className="py-2.5 px-3 text-right">Output</th>
                        <th className="py-2.5 px-3 text-right">Cost</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/5 font-mono">
                      {costData.generations.slice(-20).reverse().map((gen: any, i: number) => (
                        <tr key={gen.generation_id || i} className="hover:bg-white/5 transition-colors">
                          <td className="py-2 px-3 text-slate-400 font-sans">{gen.timestamp}</td>
                          <td className="py-2 px-3 text-blue-400 font-bold">{gen.model}</td>
                          <td className="py-2 px-3 text-slate-300">
                            {gen.operation === "document_extraction" ? "📄 Extraction" : gen.operation === "rag_synthesis" ? "🔍 RAG" : gen.operation === "investigation_synthesis" ? "🔎 Investigation" : gen.operation}
                          </td>
                          <td className="py-2 px-3 text-right text-slate-300">{formatTokens(gen.input_tokens)}</td>
                          <td className="py-2 px-3 text-right text-slate-300">{formatTokens(gen.output_tokens)}</td>
                          <td className="py-2 px-3 text-right text-emerald-400 font-bold">{formatCost(gen.cost_usd)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </>
        ) : (
          <div className="text-center py-8 text-slate-500 text-xs font-medium italic bg-white/5 rounded-2xl border border-white/10">
            {costLoading ? "Loading cost intelligence data..." : "No cost data available. Upload documents or query the RAG assistant to generate API usage."}
          </div>
        )}
      </div>

      {/* ── Existing Trace Logs ────────────────────────────────────── */}
      <div className="bg-white border border-slate-200/90 rounded-3xl p-5 shadow-xl shadow-slate-900/5">
        
        {/* Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-200 mb-4">
          <div>
            <h3 className="text-lg font-black text-slate-900 flex items-center gap-2.5">
              <Activity className="w-5 h-5 text-emerald-600" />
              <span>Audit Observability & Verifier Trace Logs</span>
            </h3>
            <p className="text-xs text-slate-600 font-medium mt-0.5">
              Immutable execution trace logs recording tool parameters, agent state transitions, and audit trails.
            </p>
          </div>

          <button
            onClick={refreshAll}
            disabled={loading}
            className="p-2 bg-slate-50 hover:bg-slate-100 border border-slate-200 rounded-xl text-slate-700 transition-all cursor-pointer shadow-xs self-start sm:self-center"
            title="Refresh Trace Logs"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin text-blue-600" : ""}`} />
          </button>
        </div>

        {/* Trace Log Table */}
        {traces.length === 0 ? (
          <div className="text-center py-10 text-slate-500 text-xs font-medium italic bg-slate-50 rounded-2xl border border-slate-200">
            No agent traces logged yet. Upload or run pre-audit verification to generate audit trace events.
          </div>
        ) : (
          <div className="overflow-x-auto rounded-2xl border border-slate-200 shadow-xs">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-[11px] font-black uppercase tracking-wider text-slate-600 bg-slate-50">
                  <th className="py-3 px-4">Trace ID</th>
                  <th className="py-3 px-4">Timestamp</th>
                  <th className="py-3 px-4">Event / Tool</th>
                  <th className="py-3 px-4">Input Context</th>
                  <th className="py-3 px-4">Output Summary</th>
                  <th className="py-3 px-4 text-right">Latency</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white font-mono text-xs">
                {traces.map((t) => (
                  <tr key={t.trace_id} className="hover:bg-slate-50/60 transition-colors">
                    <td className="py-3 px-4 font-bold text-blue-700">{t.trace_id}</td>
                    <td className="py-3 px-4 text-slate-600 font-normal font-sans">{t.timestamp}</td>
                    <td className="py-3 px-4 font-bold text-slate-900">{t.tool_name || t.event_type}</td>
                    <td className="py-3 px-4 text-slate-600 max-w-xs truncate">
                      {JSON.stringify(t.input_params || {})}
                    </td>
                    <td className="py-3 px-4 text-slate-800 max-w-sm truncate font-sans">{t.output_summary}</td>
                    <td className="py-3 px-4 text-right font-black text-emerald-700">{t.latency_ms} ms</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

      </div>

    </div>
  );
}
