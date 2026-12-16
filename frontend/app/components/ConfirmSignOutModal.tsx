"use client";

import React, { useEffect } from "react";
import { LogOut, X, Shield, UserCheck } from "./Icons";
import { useAuth } from "../context/AuthContext";

interface ConfirmSignOutModalProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: () => void;
}

export default function ConfirmSignOutModal({
  isOpen,
  onClose,
  onConfirm,
}: ConfirmSignOutModalProps) {
  const { user } = useAuth();

  // Handle escape key to dismiss modal safely
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && isOpen) {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 backdrop-blur-sm p-4 animate-in fade-in duration-200">
      <div 
        className="bg-white border border-slate-200 rounded-3xl max-w-md w-full p-6 shadow-2xl relative overflow-hidden text-slate-900 animate-in zoom-in-95 duration-150"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Close Button */}
        <button
          onClick={onClose}
          className="absolute top-5 right-5 text-slate-400 hover:text-slate-700 p-2 rounded-full hover:bg-slate-100 transition-all cursor-pointer"
          title="Cancel"
        >
          <X className="w-5 h-5" />
        </button>

        {/* Modal Header */}
        <div className="flex items-start space-x-3.5 mb-5">
          <div className="p-3 bg-gradient-to-tr from-rose-500 to-amber-500 text-white rounded-2xl shadow-md shadow-rose-500/20 flex-shrink-0">
            <LogOut className="w-6 h-6 text-white" />
          </div>
          <div className="pr-6">
            <h2 className="text-lg font-black text-slate-900 tracking-tight">
              Confirm Sign Out
            </h2>
            <p className="text-xs font-medium text-slate-500 mt-0.5 leading-relaxed">
              Are you sure you want to end your current session?
            </p>
          </div>
        </div>

        {/* User Session Identity Card */}
        {user && (
          <div className="mb-5 p-3.5 bg-slate-50 border border-slate-200/90 rounded-2xl">
            <div className="flex items-center justify-between mb-1.5">
              <div className="flex items-center gap-2">
                <UserCheck className="w-4 h-4 text-slate-600" />
                <span className="text-xs font-extrabold text-slate-900">
                  {user.name}
                </span>
              </div>
              <span
                className={`text-[9px] font-black uppercase px-2 py-0.5 rounded-full border ${
                  user.role === "Admin"
                    ? "bg-purple-50 text-purple-700 border-purple-200"
                    : "bg-blue-50 text-blue-700 border-blue-200"
                }`}
              >
                {user.role}
              </span>
            </div>
            <div className="text-[11px] text-slate-500 font-medium space-y-0.5">
              <p>Email: <span className="font-semibold text-slate-700">{user.email}</span></p>
              {user.org_name && (
                <p>Organization: <span className="font-semibold text-slate-700">{user.org_name}</span></p>
              )}
            </div>
          </div>
        )}

        {/* Informational Warning */}
        <p className="text-xs text-slate-600 font-normal leading-relaxed mb-6">
          You will be logged out of CarbonTrace. You will need to sign back in with your work email and password to manage compliance packages or run audits.
        </p>

        {/* Action Buttons */}
        <div className="flex items-center justify-end gap-2.5">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2.5 rounded-2xl border border-slate-200 text-slate-700 hover:bg-slate-100 text-xs font-bold transition-all cursor-pointer shadow-xs"
          >
            Stay Signed In
          </button>
          <button
            type="button"
            onClick={() => {
              onConfirm();
              onClose();
            }}
            className="px-5 py-2.5 rounded-2xl bg-gradient-to-r from-rose-600 to-red-600 hover:from-rose-700 hover:to-red-700 text-white text-xs font-extrabold shadow-md shadow-rose-600/20 transition-all hover:scale-[1.02] active:scale-[0.98] cursor-pointer flex items-center gap-1.5"
          >
            <LogOut className="w-3.5 h-3.5" />
            <span>Yes, Sign Out</span>
          </button>
        </div>
      </div>
    </div>
  );
}
