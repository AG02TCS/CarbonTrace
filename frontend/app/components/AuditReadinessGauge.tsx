"use client";

import React from "react";
import { motion } from "motion/react";
import { RadialBarChart, RadialBar, PolarAngleAxis, ResponsiveContainer } from "recharts";
import { ShieldCheck, AlertTriangle, FileText, Scale, Link, UserCheck, AlertCircle, Sparkles, RefreshCw } from "./Icons";
import { Card } from "./ui/primitives";

export interface HumanReviewLogData {
  reviewer_id: string;
  reviewer_name: string;
  reviewer_email: string;
  role: string;
  action: string;
  comments: string;
  timestamp: string;
  triggers: string[];
}

export interface ReadinessScorecard {
  package_id: string;
  package_name: string;
  overall_score: number;
  risk_level: string;
  readiness_status: string;
  documents_present_count: number;
  documents_total_count: number;
  quantity_reconciled: boolean;
  evidence_chain_intact: boolean;
  verifier_approved: boolean;
  summary_notes: string;
  // Guardrail 6 Fields
  requires_human_review?: boolean;
  human_review_triggers?: string[];
  is_human_reviewed?: boolean;
  human_review_log?: HumanReviewLogData | null;
}

interface AuditReadinessGaugeProps {
  scorecard: ReadinessScorecard | null;
  cnCode: string;
  supplierName: string;
  onOpenReviewModal?: () => void;
  onResetAudit?: () => void;
}

export default function AuditReadinessGauge({
  scorecard,
  cnCode,
  supplierName,
  onOpenReviewModal,
  onResetAudit
}: AuditReadinessGaugeProps) {
  if (!scorecard) return null;

  const score = scorecard.overall_score;
  const isHumanReviewRequired = scorecard.readiness_status === "HUMAN_REVIEW_REQUIRED" || !!scorecard.requires_human_review;
  const isReviewed = !!scorecard.is_human_reviewed && !!scorecard.human_review_log;

  // Score status colors
  let ringHex = "#10b981";
  let textColor = "text-emerald-700";
  let badgeBg = "bg-emerald-50 text-emerald-800 border-emerald-200/90 shadow-xs";
  let StatusIcon = ShieldCheck;

  if (scorecard.readiness_status === "HUMAN_REVIEW_REQUIRED") {
    ringHex = "#f59e0b";
    textColor = "text-amber-700";
    badgeBg = "bg-amber-100 text-amber-950 border-amber-300 shadow-sm font-black";
    StatusIcon = AlertTriangle;
  } else if (score < 65 && score >= 40) {
    ringHex = "#f59e0b";
    textColor = "text-amber-700";
    badgeBg = "bg-amber-50 text-amber-800 border-amber-200/90 shadow-xs";
    StatusIcon = AlertTriangle;
  } else if (score < 40 || scorecard.readiness_status === "REJECTED") {
    ringHex = "#f43f5e";
    textColor = "text-rose-700";
    badgeBg = "bg-rose-50 text-rose-800 border-rose-200/90 shadow-xs";
    StatusIcon = AlertTriangle;
  }

  const gaugeData = [{ name: "Readiness", value: score, fill: ringHex }];

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, ease: "easeOut" }}
    >
    <Card className="p-5 space-y-4">
      
      {/* ── Main Gauge & Details Grid ── */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-center">
        
        {/* Left Column: Recharts Radial Score Gauge */}
        <div className="lg:col-span-4 flex flex-col items-center justify-center p-4 bg-gradient-to-b from-slate-50 to-slate-100/70 rounded-2xl border border-slate-200/80 shadow-xs">
          <div className="relative w-40 h-40 flex items-center justify-center">
            <ResponsiveContainer width="100%" height="100%">
              <RadialBarChart
                cx="50%"
                cy="50%"
                innerRadius="74%"
                outerRadius="96%"
                barSize={14}
                data={gaugeData}
                startAngle={225}
                endAngle={-45}
              >
                <PolarAngleAxis type="number" domain={[0, 100]} angleAxisId={0} tick={false} />
                <RadialBar
                  background={{ fill: "#e2e8f0" }}
                  dataKey="value"
                  cornerRadius={10}
                  isAnimationActive={true}
                />
              </RadialBarChart>
            </ResponsiveContainer>
            <div className="absolute flex flex-col items-center justify-center text-center px-2">
              <span className={`text-4xl font-black tracking-tight ${textColor}`}>
                {score}
              </span>
              <span className="text-[10px] uppercase font-extrabold text-slate-500 tracking-wider mt-0.5">
                Readiness Score
              </span>
            </div>
          </div>

          {/* Status Badge */}
          <div className={`mt-3.5 px-4 py-1.5 rounded-full border text-xs font-black flex items-center space-x-2 ${badgeBg}`}>
            <StatusIcon className="w-4 h-4" />
            <span>{scorecard.readiness_status.replace(/_/g, " ")}</span>
          </div>

          <p className="mt-3 text-xs text-slate-600 font-semibold">
            Audit Exposure:{" "}
            <strong className={scorecard.risk_level === "LOW" ? "text-emerald-700 font-black" : scorecard.risk_level === "MEDIUM" ? "text-amber-700 font-black" : "text-rose-700 font-black"}>
              {scorecard.risk_level} RISK
            </strong>
          </p>

          {/* Review Action Trigger Button */}
          {onOpenReviewModal && (
            <button
              onClick={onOpenReviewModal}
              className={`mt-3 w-full py-2 px-3 rounded-xl text-xs font-black transition-all cursor-pointer flex items-center justify-center gap-1.5 shadow-sm ${
                scorecard.readiness_status === "HUMAN_REVIEW_REQUIRED"
                  ? "bg-amber-600 hover:bg-amber-700 text-white shadow-amber-600/20"
                  : "bg-slate-800 hover:bg-slate-900 text-white"
              }`}
            >
              <UserCheck className="w-4 h-4" />
              <span>{isReviewed ? "Update Authorized Review" : "Authorized Compliance Officer Review"}</span>
            </button>
          )}
        </div>

        {/* Right Column: Key Details & 4 Verification Pillars */}
        <div className="lg:col-span-8 flex flex-col justify-between space-y-3.5">
          
          <div>
            <div className="flex flex-wrap items-center justify-between gap-3 mb-2">
              <div className="flex flex-wrap items-center gap-2.5">
                <span className="px-3 py-1 rounded-lg bg-blue-50 border border-blue-200 text-blue-800 text-xs font-black shadow-xs">
                  CN Code: {cnCode}
                </span>
                <span className="text-xs text-slate-600 font-medium">
                  Supplier: <strong className="text-slate-900 font-bold">{supplierName}</strong>
                </span>
                {scorecard.readiness_status === "HUMAN_REVIEW_REQUIRED" && (
                  <span className="px-2.5 py-0.5 rounded-full bg-rose-100 border border-rose-300 text-rose-800 text-[10px] font-black uppercase tracking-wider animate-pulse">
                    AUDIT_READY Blocked
                  </span>
                )}
              </div>
              {onResetAudit && (
                <button
                  onClick={onResetAudit}
                  className="px-3 py-1.5 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 hover:text-slate-900 text-xs font-bold transition-all shadow-xs flex items-center gap-1.5 cursor-pointer hover:border-slate-300"
                  title="Clear current audit results and start new document upload"
                >
                  <RefreshCw className="w-3.5 h-3.5 text-slate-500" />
                  <span>Clear & New Upload</span>
                </button>
              )}
            </div>
            <h2 className="text-xl font-black text-slate-900 tracking-tight">
              {scorecard.package_name}
            </h2>
            <p className="text-xs text-slate-700 mt-1.5 leading-relaxed bg-slate-50/80 p-3.5 rounded-xl border border-slate-200/80 font-medium">
              {scorecard.summary_notes}
            </p>
          </div>

          {/* 4 Pillars Grid */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-1">
            
            {/* Pillar 1: Mandatory Docs */}
            <div className="bg-slate-50/80 hover:bg-white p-3.5 rounded-2xl border border-slate-200/80 flex flex-col justify-between hover:shadow-md transition-all shadow-xs">
              <div className="flex items-center justify-between text-slate-500 mb-1.5">
                <FileText className="w-4.5 h-4.5 text-blue-600" />
                <span className="text-[10px] font-black uppercase text-slate-500 tracking-wider">Bundle</span>
              </div>
              <span className="text-sm font-black text-slate-900">
                {scorecard.documents_present_count} / {scorecard.documents_total_count} Docs
              </span>
              <span className="text-[11px] text-slate-500 font-semibold mt-1">
                {scorecard.documents_present_count === 5 ? "100% Complete" : "Missing Docs"}
              </span>
            </div>

            {/* Pillar 2: Quantity Reconciliation */}
            <div className="bg-slate-50/80 hover:bg-white p-3.5 rounded-2xl border border-slate-200/80 flex flex-col justify-between hover:shadow-md transition-all shadow-xs">
              <div className="flex items-center justify-between text-slate-500 mb-1.5">
                <Scale className="w-4.5 h-4.5 text-emerald-600" />
                <span className="text-[10px] font-black uppercase text-slate-500 tracking-wider">Quantities</span>
              </div>
              <span className={`text-sm font-black ${scorecard.quantity_reconciled ? "text-emerald-700" : "text-rose-700"}`}>
                {scorecard.quantity_reconciled ? "RECONCILED" : "MISMATCH"}
              </span>
              <span className="text-[11px] text-slate-500 font-semibold mt-1">
                {scorecard.quantity_reconciled ? "0.0 MT Variance" : "Variance Flagged"}
              </span>
            </div>

            {/* Pillar 3: Heat ID Chain */}
            <div className="bg-slate-50/80 hover:bg-white p-3.5 rounded-2xl border border-slate-200/80 flex flex-col justify-between hover:shadow-md transition-all shadow-xs">
              <div className="flex items-center justify-between text-slate-500 mb-1.5">
                <Link className="w-4.5 h-4.5 text-indigo-600" />
                <span className="text-[10px] font-black uppercase text-slate-500 tracking-wider">Custody Chain</span>
              </div>
              <span className={`text-sm font-black ${scorecard.evidence_chain_intact ? "text-emerald-700" : "text-rose-700"}`}>
                {scorecard.evidence_chain_intact ? "INTACT" : "BROKEN LINK"}
              </span>
              <span className="text-[11px] text-slate-500 font-semibold mt-1">
                {scorecard.evidence_chain_intact ? "Heat ID Valid" : "Batch ID Conflict"}
              </span>
            </div>

            {/* Pillar 4: Verifier Accreditation */}
            <div className="bg-slate-50/80 hover:bg-white p-3.5 rounded-2xl border border-slate-200/80 flex flex-col justify-between hover:shadow-md transition-all shadow-xs">
              <div className="flex items-center justify-between text-slate-500 mb-1.5">
                <ShieldCheck className="w-4.5 h-4.5 text-purple-600" />
                <span className="text-[10px] font-black uppercase text-slate-500 tracking-wider">Verifier</span>
              </div>
              <span className={`text-sm font-black ${scorecard.verifier_approved ? "text-emerald-700" : "text-amber-700"}`}>
                {scorecard.verifier_approved ? "VERIFIED" : "MISSING"}
              </span>
              <span className="text-[11px] text-slate-500 font-semibold mt-1">
                {scorecard.verifier_approved ? "Accredited Body" : "No AVR Statement"}
              </span>
            </div>

          </div>

        </div>

      </div>

      {/* ── Guardrail 6 Alert Banner (When Human Review is Required) ── */}
      {scorecard.readiness_status === "HUMAN_REVIEW_REQUIRED" && (
        <div className="p-4 bg-gradient-to-r from-amber-50 via-rose-50 to-amber-50 border border-amber-300/90 rounded-2xl shadow-sm">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
            <div className="flex items-start gap-3">
              <div className="p-2 bg-amber-500 text-white rounded-xl shadow-xs mt-0.5">
                <AlertTriangle className="w-5 h-5" />
              </div>
              <div>
                <h4 className="text-xs font-black uppercase tracking-wider text-amber-950 flex items-center gap-2">
                  <span>Human Review Required: Officer Sign-Off Needed</span>
                  <span className="px-2 py-0.5 rounded-md bg-rose-100 text-rose-800 text-[10px] font-black border border-rose-300">
                    AUDIT_READY BLOCKED
                  </span>
                </h4>
                <p className="text-xs text-slate-700 mt-1 font-medium leading-relaxed">
                  Automatic audit-ready status is blocked. This package contains critical discrepancies or missing verification statements. An Authorized Compliance Officer must review evidence citations and acknowledge/override before submission.
                </p>

                {/* Trigger Pills */}
                {scorecard.human_review_triggers && scorecard.human_review_triggers.length > 0 && (
                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                    {scorecard.human_review_triggers.map((t, idx) => (
                      <span
                        key={idx}
                        className="inline-flex items-center px-2.5 py-1 rounded-lg text-[11px] font-bold bg-white/90 text-rose-900 border border-rose-200/80 shadow-2xs"
                      >
                        <AlertCircle className="w-3.5 h-3.5 text-rose-600 mr-1.5 flex-shrink-0" />
                        {t}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>

            {onOpenReviewModal && (
              <button
                onClick={onOpenReviewModal}
                className="self-start md:self-center px-4 py-2.5 bg-gradient-to-r from-amber-600 to-rose-600 hover:from-amber-700 hover:to-rose-700 text-white text-xs font-black rounded-xl shadow-md shadow-amber-600/20 transition-all hover:scale-105 whitespace-nowrap cursor-pointer flex items-center gap-1.5"
              >
                <UserCheck className="w-4 h-4" />
                <span>Review & Acknowledge</span>
              </button>
            )}
          </div>
        </div>
      )}

      {/* ── Compliance Officer Acknowledgement Card (When Review is on file) ── */}
      {isReviewed && scorecard.human_review_log && (
        <div className="p-4 bg-emerald-50/70 border border-emerald-200/90 rounded-2xl shadow-xs">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-emerald-200/70 pb-2.5">
            <div className="flex items-center gap-2">
              <div className="p-1.5 rounded-lg bg-emerald-100 text-emerald-700">
                <ShieldCheck className="w-4 h-4" />
              </div>
              <span className="text-xs font-black uppercase tracking-wider text-emerald-950">
                Authorized Compliance Officer Acknowledgement Logged
              </span>
            </div>
            <span className="px-2.5 py-0.5 rounded-full text-[10px] font-black bg-emerald-100 text-emerald-900 border border-emerald-300">
              {scorecard.human_review_log.action}
            </span>
          </div>
          <div className="mt-2.5 grid grid-cols-1 sm:grid-cols-3 gap-2 text-xs text-slate-700 font-medium">
            <div>
              <span className="text-[10px] text-slate-500 uppercase font-bold block">Reviewer</span>
              <strong className="text-slate-900">{scorecard.human_review_log.reviewer_name}</strong> ({scorecard.human_review_log.role})
            </div>
            <div>
              <span className="text-[10px] text-slate-500 uppercase font-bold block">Timestamp</span>
              <span className="font-mono text-[11px]">{new Date(scorecard.human_review_log.timestamp).toLocaleString()}</span>
            </div>
            <div className="sm:col-span-1">
              <span className="text-[10px] text-slate-500 uppercase font-bold block">Justification</span>
              <span className="text-slate-800 font-semibold italic truncate block">"{scorecard.human_review_log.comments}"</span>
            </div>
          </div>
        </div>
      )}

      <div className="text-[11px] text-slate-500 font-medium pt-1">
        * CarbonTrace-Defined Verification Thresholds/Benchmarks for pre-audit evidence verification (Designed to Support CBAM Requirements).
      </div>

    </Card>
    </motion.div>
  );
}
