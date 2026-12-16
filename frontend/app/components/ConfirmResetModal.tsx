"use client";

import React, { useEffect, useState } from "react";
import { RefreshCw, Trash2, Upload, X, AlertTriangle, ArrowRight } from "./Icons";

interface ConfirmResetModalProps {
  isOpen: boolean;
  onClose: () => void;
  onResetViewOnly: () => void;
  onDeleteAndReset: () => Promise<void>;
  packageName?: string;
  hasPackage: boolean;
}

export default function ConfirmResetModal({
  isOpen,
  onClose,
  onResetViewOnly,
  onDeleteAndReset,
  packageName,
  hasPackage,
}: ConfirmResetModalProps) {
  const [isDeleting, setIsDeleting] = useState<boolean>(false);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && isOpen && !isDeleting) {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose, isDeleting]);

  if (!isOpen) return null;

  const handleDelete = async () => {
    setIsDeleting(true);
    try {
      await onDeleteAndReset();
    } finally {
      setIsDeleting(false);
      onClose();
    }
  };

  const handleClearView = () => {
    onResetViewOnly();
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4 animate-in fade-in duration-200">
      <div 
        className="bg-white border border-slate-200 rounded-3xl max-w-lg w-full p-6 sm:p-7 shadow-2xl relative overflow-hidden text-slate-900 animate-in zoom-in-95 duration-150"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Close Button */}
        <button
          onClick={onClose}
          disabled={isDeleting}
          className="absolute top-5 right-5 text-slate-400 hover:text-slate-700 p-2 rounded-full hover:bg-slate-100 transition-all cursor-pointer disabled:opacity-50"
          title="Cancel"
        >
          <X className="w-5 h-5" />
        </button>

        {/* Modal Header */}
        <div className="flex items-start space-x-3.5 mb-6">
          <div className="p-3 bg-gradient-to-tr from-blue-600 to-indigo-600 text-white rounded-2xl shadow-md shadow-blue-500/25 flex-shrink-0">
            <RefreshCw className="w-6 h-6 text-white" />
          </div>
          <div className="pr-6">
            <h2 className="text-xl font-black text-slate-900 tracking-tight">
              Reset & New Document Upload
            </h2>
            <p className="text-xs font-medium text-slate-500 mt-1 leading-relaxed">
              Clear your current audit workspace and start fresh with a new set of steel compliance documents.
            </p>
          </div>
        </div>

        {/* Current Active Context */}
        {hasPackage && (
          <div className="mb-5 p-3.5 bg-slate-50 border border-slate-200/90 rounded-2xl flex items-center justify-between text-xs">
            <div>
              <span className="text-[10px] font-black uppercase tracking-wider text-slate-500 block">Active Shipment Bundle</span>
              <span className="font-bold text-slate-900 text-sm truncate max-w-[320px] block mt-0.5">
                {packageName || "Selected Compliance Package"}
              </span>
            </div>
            <span className="px-2.5 py-1 bg-blue-100 text-blue-800 font-extrabold text-[10px] rounded-lg">
              Loaded
            </span>
          </div>
        )}

        {/* Action Options */}
        <div className="space-y-3 mb-6">
          {/* Option 1: Clear View & Immediately Open Upload Modal (Optimal Flow) */}
          <button
            onClick={handleClearView}
            disabled={isDeleting}
            className="w-full text-left p-4 rounded-2xl border-2 border-blue-600 bg-blue-50/70 hover:bg-blue-100/80 transition-all flex items-center justify-between group cursor-pointer shadow-xs"
          >
            <div className="flex items-start gap-3">
              <div className="p-2 bg-blue-600 text-white rounded-xl mt-0.5">
                <Upload className="w-4 h-4" />
              </div>
              <div>
                <span className="text-sm font-black text-blue-950 block">
                  Clear Audit Results & Upload New Documents
                </span>
                <span className="text-xs text-blue-700/90 font-medium block mt-0.5 leading-relaxed">
                  Clears current findings, gauge, and logs from view, and immediately opens the document upload screen.
                </span>
              </div>
            </div>
            <ArrowRight className="w-5 h-5 text-blue-600 group-hover:translate-x-1 transition-transform shrink-0 ml-2" />
          </button>

          {/* Option 2: Delete from Database & Start Over (Clean Reset) */}
          {hasPackage && (
            <button
              onClick={handleDelete}
              disabled={isDeleting}
              className="w-full text-left p-4 rounded-2xl border border-rose-200 bg-rose-50/50 hover:bg-rose-100/70 transition-all flex items-center justify-between group cursor-pointer"
            >
              <div className="flex items-start gap-3">
                <div className="p-2 bg-rose-600 text-white rounded-xl mt-0.5">
                  <Trash2 className="w-4 h-4" />
                </div>
                <div>
                  <span className="text-sm font-black text-rose-950 block">
                    Permanently Delete Package & Reset
                  </span>
                  <span className="text-xs text-rose-700 font-medium block mt-0.5 leading-relaxed">
                    Removes this package and its scorecards from the SQLite database, then starts fresh.
                  </span>
                </div>
              </div>
              {isDeleting ? (
                <div className="w-4 h-4 border-2 border-rose-600 border-t-transparent rounded-full animate-spin shrink-0 ml-2" />
              ) : (
                <ArrowRight className="w-5 h-5 text-rose-600 group-hover:translate-x-1 transition-transform shrink-0 ml-2" />
              )}
            </button>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-100">
          <button
            onClick={onClose}
            disabled={isDeleting}
            className="px-5 py-2.5 rounded-xl border border-slate-200 text-xs font-bold text-slate-600 hover:bg-slate-50 transition-colors cursor-pointer"
          >
            Cancel
          </button>
        </div>
      </div>
    </div>
  );
}
