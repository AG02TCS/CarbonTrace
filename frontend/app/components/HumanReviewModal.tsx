"use client";

import React, { useState } from "react";
import { AlertTriangle, ShieldCheck, X, UserCheck, CheckCircle2, Clock } from "./Icons";
import { useAuth } from "../context/AuthContext";
import { parseApiError } from "../utils/errorUtils";

export interface HumanReviewLog {
  reviewer_id: string;
  reviewer_name: string;
  reviewer_email: string;
  role: string;
  action: string;
  comments: string;
  timestamp: string;
  triggers: string[];
}

interface HumanReviewModalProps {
  isOpen: boolean;
  onClose: () => void;
  packageId: string;
  packageName: string;
  triggers: string[];
  existingLog?: HumanReviewLog | null;
  onReviewSubmitted: (updatedData: any) => void;
}

const BACKEND_URL = process.env.NEXT_PUBLIC_BACKEND_URL || "http://127.0.0.1:8000";

export default function HumanReviewModal({
  isOpen,
  onClose,
  packageId,
  packageName,
  triggers,
  existingLog,
  onReviewSubmitted,
}: HumanReviewModalProps) {
  const { authFetch, user } = useAuth();

  const [action, setAction] = useState<string>("ACKNOWLEDGE_AND_OVERRIDE");
  const [comments, setComments] = useState<string>("");
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleSubmitReview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!comments.trim()) {
      setErrorMessage("Compliance justification / comments are mandatory for review.");
      return;
    }

    setIsSubmitting(true);
    setErrorMessage(null);

    try {
      const res = await authFetch(`${BACKEND_URL}/api/packages/${packageId}/review`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action,
          comments: comments.trim(),
        }),
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: "Failed to submit review." }));
        throw new Error(parseApiError(err, "Failed to submit review."));
      }

      const data = await res.json();
      onReviewSubmitted(data);
      onClose();
    } catch (err: any) {
      setErrorMessage(parseApiError(err, "An error occurred while submitting compliance review."));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm overflow-y-auto">
      <div className="relative w-full max-w-2xl bg-white border border-slate-200 rounded-3xl shadow-2xl shadow-slate-950/20 overflow-hidden my-8 animate-in fade-in zoom-in-95 duration-200">

        {/* Modal Header */}
        <div className="bg-gradient-to-r from-amber-500/10 via-rose-500/10 to-indigo-500/10 border-b border-slate-200 p-6 flex items-center justify-between">
          <div className="flex items-center gap-3.5">
            <div className="p-3 bg-amber-500 text-white rounded-2xl shadow-md shadow-amber-500/20">
              <ShieldCheck className="w-6 h-6" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="px-2.5 py-0.5 rounded-full text-[10px] font-black uppercase tracking-wider bg-amber-100 text-amber-900 border border-amber-300">
                  Guardrail 6 Active
                </span>
                <span className="text-xs font-mono font-bold text-slate-500">
                  {packageId}
                </span>
              </div>
              <h3 className="text-lg font-black text-slate-900 tracking-tight mt-0.5">
                Authorized Compliance Officer Human Review & Acknowledgement
              </h3>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 text-slate-400 hover:text-slate-700 hover:bg-slate-100 rounded-xl transition-all cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Modal Body */}
        <div className="p-6 space-y-5 max-h-[75vh] overflow-y-auto">

          {/* Package Info Card */}
          <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200/80 text-xs">
            <span className="text-slate-500 font-bold uppercase tracking-wider text-[10px]">Target Package</span>
            <p className="text-sm font-black text-slate-900 mt-0.5">{packageName}</p>
          </div>

          {/* Guardrail 6 Trigger Alerts */}
          <div className="space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-black uppercase tracking-wider text-rose-700 flex items-center gap-1.5">
                <AlertTriangle className="w-4 h-4 text-rose-600" />
                Active Triggers Blocking AUDIT_READY ({triggers.length})
              </span>
              <span className="text-[11px] text-slate-500 font-semibold">
                Requires mandatory officer review
              </span>
            </div>

            <div className="space-y-2">
              {triggers.length > 0 ? (
                triggers.map((trig, idx) => (
                  <div
                    key={idx}
                    className="p-3 bg-rose-50/70 border border-rose-200/90 rounded-xl flex items-start gap-2.5 text-xs text-rose-900 font-semibold shadow-xs"
                  >
                    <span className="mt-0.5 inline-flex items-center justify-center w-4 h-4 rounded-full bg-rose-200 text-rose-800 text-[10px] font-black flex-shrink-0">
                      {idx + 1}
                    </span>
                    <span className="leading-relaxed">{trig}</span>
                  </div>
                ))
              ) : (
                <div className="p-3 bg-slate-50 border border-slate-200 rounded-xl text-xs text-slate-600">
                  No automated triggers active. You can still document proactive compliance verification notes.
                </div>
              )}
            </div>
          </div>

          {/* Previous Review History (if exists) */}
          {existingLog && (
            <div className="p-4 rounded-2xl bg-indigo-50/60 border border-indigo-200/80 space-y-2 text-xs">
              <div className="flex items-center justify-between border-b border-indigo-200/60 pb-2">
                <span className="font-black text-indigo-950 uppercase tracking-wider text-[10px] flex items-center gap-1.5">
                  <UserCheck className="w-4 h-4 text-indigo-600" />
                  Existing Review On File
                </span>
                <span className="px-2 py-0.5 rounded-md text-[10px] font-black bg-indigo-100 text-indigo-800 border border-indigo-300">
                  {existingLog.action}
                </span>
              </div>
              <div className="grid grid-cols-2 gap-2 text-slate-700 font-medium">
                <div><strong>Reviewer:</strong> {existingLog.reviewer_name} ({existingLog.role})</div>
                <div><strong>Timestamp:</strong> {new Date(existingLog.timestamp).toLocaleString()}</div>
              </div>
              <div className="text-slate-800 font-semibold bg-white/70 p-2.5 rounded-lg border border-indigo-100">
                "{existingLog.comments}"
              </div>
            </div>
          )}

          {/* Submission Form */}
          <form onSubmit={handleSubmitReview} className="space-y-4 pt-2">

            {/* Action Selector */}
            <div>
              <label className="block text-xs font-black text-slate-900 uppercase tracking-wider mb-2">
                Authorized Compliance Officer Action
              </label>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">

                <button
                  type="button"
                  onClick={() => setAction("ACKNOWLEDGE_AND_OVERRIDE")}
                  className={`p-3 rounded-2xl border text-left transition-all cursor-pointer flex flex-col justify-between ${action === "ACKNOWLEDGE_AND_OVERRIDE"
                      ? "bg-emerald-50 border-emerald-500 ring-2 ring-emerald-500/20 shadow-sm"
                      : "bg-white border-slate-200 hover:border-slate-300"
                    }`}
                >
                  <div className="flex items-center justify-between mb-1.5">
                    <span className="text-xs font-black text-emerald-900">Acknowledge & Override</span>
                    {action === "ACKNOWLEDGE_AND_OVERRIDE" && <CheckCircle2 className="w-4 h-4 text-emerald-600" />}
                  </div>
                  <span className="text-[11px] text-slate-600 font-medium leading-tight">
                    Confirm evidence validation and unblock AUDIT_READY upon re-verification.
                  </span>
                </button>

                <button
                  type="button"
                  onClick={() => setAction("REQUEST_SUPPLIER_CLARIFICATION")}
                  className={`p-3 rounded-2xl border text-left transition-all cursor-pointer flex flex-col justify-between ${action === "REQUEST_SUPPLIER_CLARIFICATION"
                      ? "bg-amber-50 border-amber-500 ring-2 ring-amber-500/20 shadow-sm"
                      : "bg-white border-slate-200 hover:border-slate-300"
                    }`}
                >
                  <div className="flex items-center justify-between mb-1.5">
                    <span className="text-xs font-black text-amber-900">Request Clarification</span>
                    {action === "REQUEST_SUPPLIER_CLARIFICATION" && <CheckCircle2 className="w-4 h-4 text-amber-600" />}
                  </div>
                  <span className="text-[11px] text-slate-600 font-medium leading-tight">
                    Flag discrepancy back to steel supplier for amended records.
                  </span>
                </button>

                <button
                  type="button"
                  onClick={() => setAction("REJECT_PACKAGE")}
                  className={`p-3 rounded-2xl border text-left transition-all cursor-pointer flex flex-col justify-between ${action === "REJECT_PACKAGE"
                      ? "bg-rose-50 border-rose-500 ring-2 ring-rose-500/20 shadow-sm"
                      : "bg-white border-slate-200 hover:border-slate-300"
                    }`}
                >
                  <div className="flex items-center justify-between mb-1.5">
                    <span className="text-xs font-black text-rose-900">Reject Package</span>
                    {action === "REJECT_PACKAGE" && <CheckCircle2 className="w-4 h-4 text-rose-600" />}
                  </div>
                  <span className="text-[11px] text-slate-600 font-medium leading-tight">
                    Deem package non-compliant and prohibit EU CBAM submission.
                  </span>
                </button>

              </div>
            </div>

            {/* Comments / Justification Textarea */}
            <div>
              <label className="block text-xs font-black text-slate-900 uppercase tracking-wider mb-1.5">
                Authorized Compliance Officer Notes & Audit Justification <span className="text-rose-500">*</span>
              </label>
              <textarea
                value={comments}
                onChange={(e) => setComments(e.target.value)}
                placeholder="Provide detailed compliance notes, manual cross-checks performed (e.g. verified paper bill of lading, customs declaration stamp), or justification for override..."
                rows={4}
                className="w-full text-xs font-medium p-3.5 rounded-2xl border border-slate-300 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-600 text-slate-900 placeholder:text-slate-400 bg-white"
                required
              />
            </div>

            {/* Officer Identity Banner */}
            <div className="p-3 bg-slate-100 rounded-xl border border-slate-200 flex items-center justify-between text-xs text-slate-600">
              <div className="flex items-center gap-2">
                <UserCheck className="w-4 h-4 text-slate-700" />
                <span>
                  Signing as: <strong>{user?.name || "Authorized Compliance Officer"}</strong> ({user?.email || "officer@domain.com"})
                </span>
              </div>
              <span className="px-2 py-0.5 bg-slate-200 text-slate-800 rounded font-mono font-bold text-[10px]">
                {user?.role || "Authorized Compliance Officer"}
              </span>
            </div>

            {/* Error Message */}
            {errorMessage && (
              <div className="p-3.5 bg-rose-50/90 border border-rose-200/90 text-rose-800 text-xs font-semibold rounded-2xl shadow-xs">
                <div className="flex items-start gap-2.5">
                  <AlertTriangle className="w-4 h-4 text-rose-600 flex-shrink-0 mt-0.5" />
                  <div className="flex-1 space-y-1">
                    <p className="font-extrabold text-rose-900 text-xs">Action Required</p>
                    {errorMessage.includes(" • ") ? (
                      <ul className="list-disc list-inside space-y-1 text-[11px] font-medium text-rose-800">
                        {errorMessage.split(" • ").map((msg, i) => (
                          <li key={i} className="leading-snug">{msg}</li>
                        ))}
                      </ul>
                    ) : (
                      <p className="text-[11px] font-medium leading-relaxed text-rose-800">{errorMessage}</p>
                    )}
                  </div>
                </div>
              </div>
            )}

            {/* Modal Actions */}
            <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-200">
              <button
                type="button"
                onClick={onClose}
                className="px-5 py-2.5 rounded-xl border border-slate-300 text-slate-700 text-xs font-bold hover:bg-slate-50 transition-all cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={isSubmitting}
                className="px-6 py-2.5 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white text-xs font-extrabold shadow-md shadow-blue-500/20 transition-all disabled:opacity-50 cursor-pointer flex items-center gap-2"
              >
                {isSubmitting ? (
                  <>
                    <div className="w-3.5 h-3.5 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                    <span>Re-verifying Package...</span>
                  </>
                ) : (
                  <>
                    <ShieldCheck className="w-4 h-4" />
                    <span>Submit & Re-verify Package</span>
                  </>
                )}
              </button>
            </div>

          </form>

        </div>

      </div>
    </div>
  );
}
