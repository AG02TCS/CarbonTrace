"use client";

import React, { useState } from "react";
import { useAuth } from "../context/AuthContext";
import { Shield, X } from "./Icons";

import { parseApiError } from "../utils/errorUtils";

interface AuthModalProps {
  isOpen: boolean;
  onClose: () => void;
  defaultTab?: "login" | "register";
}

export default function AuthModal({ isOpen, onClose, defaultTab = "login" }: AuthModalProps) {
  const { login, register } = useAuth();
  const [activeTab, setActiveTab] = useState<"login" | "register">(defaultTab);

  // Form states
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [orgName, setOrgName] = useState("");

  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg("");

    if (activeTab === "register") {
      if (!name.trim() || !orgName.trim() || !email.trim() || !password) {
        setErrorMsg("Please fill in all required fields.");
        return;
      }
      if (password.length < 6) {
        setErrorMsg("Password must be at least 6 characters long.");
        return;
      }
    }

    setLoading(true);

    try {
      if (activeTab === "login") {
        await login(email, password);
      } else {
        await register(name.trim(), email.trim(), password, orgName.trim());
      }
      onClose();
    } catch (err: any) {
      setErrorMsg(parseApiError(err, "Authentication failed. Please try again."));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 backdrop-blur-sm p-4 animate-in fade-in duration-200">
      <div className="bg-white border border-slate-200 rounded-3xl max-w-md w-full p-8 shadow-2xl relative overflow-hidden text-slate-900">
        {/* Header close button */}
        <button
          onClick={onClose}
          className="absolute top-5 right-5 text-slate-400 hover:text-slate-700 p-2 rounded-full hover:bg-slate-100 transition-all cursor-pointer"
        >
          <X className="w-5 h-5" />
        </button>

        {/* Modal Header */}
        <div className="flex items-center space-x-3 mb-6">
          <div className="p-3 bg-gradient-to-tr from-blue-600 to-indigo-600 text-white rounded-2xl shadow-md shadow-blue-500/20">
            <Shield className="w-6 h-6 text-white" />
          </div>
          <div>
            <h2 className="text-lg font-black text-slate-900 tracking-tight">
              CarbonTrace Access
            </h2>
            <p className="text-xs font-medium text-slate-500">
              CBAM Audit Readiness & Evidence Verification Platform
            </p>
          </div>
        </div>

        {/* Tabs */}
        <div className="flex bg-slate-100 p-1 rounded-2xl mb-5 border border-slate-200">
          <button
            type="button"
            onClick={() => { setActiveTab("login"); setErrorMsg(""); }}
            className={`flex-1 py-2 rounded-xl text-xs font-black transition-all cursor-pointer ${
              activeTab === "login"
                ? "bg-white text-slate-900 shadow-xs border border-slate-200/80"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => { setActiveTab("register"); setErrorMsg(""); }}
            className={`flex-1 py-2 rounded-xl text-xs font-black transition-all cursor-pointer ${
              activeTab === "register"
                ? "bg-white text-slate-900 shadow-xs border border-slate-200/80"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Register Account
          </button>
        </div>

        {/* Error Alert */}
        {errorMsg && (
          <div className="mb-4 bg-rose-50/90 border border-rose-200/90 text-rose-800 p-3.5 rounded-2xl text-xs font-semibold shadow-xs">
            <div className="flex items-start gap-2.5">
              <span className="text-base leading-none mt-0.5">⚠️</span>
              <div className="flex-1 space-y-1">
                <p className="font-extrabold text-rose-900 text-xs">Action Required</p>
                {errorMsg.includes(" • ") ? (
                  <ul className="list-disc list-inside space-y-1 text-[11px] font-medium text-rose-800">
                    {errorMsg.split(" • ").map((msg, i) => (
                      <li key={i} className="leading-snug">{msg}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-[11px] font-medium leading-relaxed text-rose-800">{errorMsg}</p>
                )}
              </div>
            </div>
          </div>
        )}

        {/* Form */}
        <form onSubmit={handleSubmit} className="space-y-3.5">
          {activeTab === "register" && (
            <>
              <div>
                <label className="block text-[10px] font-black text-slate-600 mb-1 uppercase tracking-wider">
                  Full Name
                </label>
                <input
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Eleanor Vance"
                  className="w-full bg-slate-50 border border-slate-200 rounded-2xl px-4 py-2 text-sm font-medium text-slate-900 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:bg-white shadow-inner"
                />
              </div>

              <div>
                <label className="block text-[10px] font-black text-slate-600 mb-1 uppercase tracking-wider">
                  Organization / Company Name
                </label>
                <input
                  type="text"
                  required
                  value={orgName}
                  onChange={(e) => setOrgName(e.target.value)}
                  placeholder="e.g. Apex Steel Imports Ltd"
                  className="w-full bg-slate-50 border border-slate-200 rounded-2xl px-4 py-2 text-sm font-medium text-slate-900 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:bg-white shadow-inner"
                />
              </div>
            </>
          )}

          <div>
            <label className="block text-[10px] font-black text-slate-600 mb-1 uppercase tracking-wider">
              Work Email Address
            </label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@company.com"
              className="w-full bg-slate-50 border border-slate-200 rounded-2xl px-4 py-2 text-sm font-medium text-slate-900 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:bg-white shadow-inner"
            />
          </div>

          <div>
            <div className="flex justify-between items-center mb-1">
              <label className="block text-[10px] font-black text-slate-600 uppercase tracking-wider">
                Password
              </label>
              {activeTab === "register" && (
                <span className="text-[10px] font-semibold text-slate-500">
                  Min. 6 characters
                </span>
              )}
            </div>
            <input
              type="password"
              required
              minLength={activeTab === "register" ? 6 : undefined}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full bg-slate-50 border border-slate-200 rounded-2xl px-4 py-2 text-sm font-medium text-slate-900 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:bg-white shadow-inner"
            />
          </div>

          {activeTab === "register" && (
            <p className="text-[11px] font-normal text-slate-500 leading-normal pt-0.5">
              ℹ️ New accounts are registered with role <span className="font-bold text-blue-700">Compliance Officer</span> for evidence verification & audit scoring.
            </p>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full bg-gradient-to-r from-blue-600 via-indigo-600 to-blue-500 hover:from-blue-700 hover:to-indigo-700 text-white font-extrabold py-2.5 rounded-2xl text-xs shadow-md shadow-blue-500/20 transition-all hover:scale-[1.02] active:scale-[0.98] disabled:opacity-50 cursor-pointer mt-1"
          >
            {loading ? (
              <div className="flex items-center justify-center space-x-2">
                <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
                <span>Processing...</span>
              </div>
            ) : activeTab === "login" ? (
              "Sign In to Platform"
            ) : (
              "Create Account & Sign In"
            )}
          </button>
        </form>
      </div>
    </div>
  );
}
