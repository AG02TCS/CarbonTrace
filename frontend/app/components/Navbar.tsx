"use client";

import React, { useState, useRef, useEffect } from "react";
import { Shield, Play, Download, Sparkles, Upload, RefreshCw, Trash2, ChevronDown } from "./Icons";
import { useAuth } from "../context/AuthContext";
import ConfirmSignOutModal from "./ConfirmSignOutModal";

interface NavbarProps {
  selectedPkgId: string;
  onSelectPkg: (id: string) => void;
  onDeletePkg?: (id: string) => void;
  onRunAudit: () => void;
  isAuditing: boolean;
  onDownloadPdf: () => void;
  onOpenUploadModal: () => void;
  onOpenResetModal: () => void;
  onOpenAuthModal: () => void;
  onOpenAdminModal: () => void;
  packageOptions?: Array<{ package_id: string; package_name: string; supplier_name: string }>;
}

export default function Navbar({
  selectedPkgId,
  onSelectPkg,
  onDeletePkg,
  onRunAudit,
  isAuditing,
  onDownloadPdf,
  onOpenUploadModal,
  onOpenResetModal,
  onOpenAuthModal,
  onOpenAdminModal,
  packageOptions = []
}: NavbarProps) {
  const { user, isAuthenticated, logout } = useAuth();
  const [isSignOutModalOpen, setIsSignOutModalOpen] = useState<boolean>(false);
  const [isPkgMenuOpen, setIsPkgMenuOpen] = useState<boolean>(false);
  const pkgMenuRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (pkgMenuRef.current && !pkgMenuRef.current.contains(e.target as Node)) {
        setIsPkgMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const selectedPkg = packageOptions.find((p) => p.package_id === selectedPkgId);

  return (
    <>
      <header className="flex-none z-40 bg-white/85 backdrop-blur-xl border-b border-slate-200/90 shadow-xs">
        <div className="max-w-7xl 2xl:max-w-[1600px] w-full mx-auto px-4 sm:px-6 lg:px-8 h-14 flex items-center justify-between gap-3">

          {/* Brand */}
          <div className="flex items-center gap-2.5 flex-shrink-0">
            <div className="h-8 w-8 rounded-xl bg-gradient-to-tr from-blue-600 via-indigo-600 to-cyan-500 flex items-center justify-center shadow-md shadow-blue-500/20">
              <Shield className="h-4 w-4 text-white" />
            </div>
            <div className="flex items-center gap-2">
              <span className="font-black text-lg tracking-tight text-slate-900">
                CarbonTrace
              </span>
              <span className="hidden sm:inline px-2.5 py-0.5 text-[10px] font-black bg-blue-50 border border-blue-200 text-blue-700 rounded-full uppercase tracking-wider">
                CBAM Audit Readiness
              </span>
            </div>
          </div>

          {/* Controls */}
          <div className="flex items-center gap-2 flex-1 justify-end min-w-0">

            {/* Package Selector Dropdown with Delete */}
            <div ref={pkgMenuRef} className="relative min-w-0">
              <button
                type="button"
                onClick={() => setIsPkgMenuOpen((prev) => !prev)}
                className="flex items-center gap-1.5 bg-slate-50 hover:bg-slate-100/80 px-2.5 py-1.5 rounded-xl border border-slate-200 min-w-0 shadow-xs transition-colors cursor-pointer"
                title="Select or delete compliance package"
              >
                <Sparkles className="w-3 h-3 text-amber-500 flex-shrink-0" />
                <span className="text-slate-900 text-xs font-bold max-w-[160px] truncate">
                  {selectedPkg
                    ? `${selectedPkg.package_name} · ${selectedPkg.supplier_name}`
                    : "-- No Packages --"}
                </span>
                <ChevronDown className="w-3.5 h-3.5 text-slate-500 flex-shrink-0" />
              </button>

              {isPkgMenuOpen && (
                <div className="absolute right-0 mt-1.5 w-72 bg-white border border-slate-200 rounded-2xl shadow-xl py-1.5 z-50 max-h-72 overflow-y-auto">
                  {packageOptions.length === 0 ? (
                    <div className="px-3 py-2 text-xs text-slate-400 italic">No packages uploaded yet</div>
                  ) : (
                    packageOptions.map((pkg) => {
                      const isSelected = pkg.package_id === selectedPkgId;
                      return (
                        <div
                          key={pkg.package_id}
                          onClick={() => {
                            onSelectPkg(pkg.package_id);
                            setIsPkgMenuOpen(false);
                          }}
                          className={`flex items-center justify-between gap-2 px-3 py-2 text-xs cursor-pointer transition-colors ${
                            isSelected ? "bg-blue-50 text-blue-900 font-bold" : "text-slate-700 hover:bg-slate-50 font-medium"
                          }`}
                        >
                          <span className="truncate">
                            {pkg.package_name} · {pkg.supplier_name}
                          </span>
                          {onDeletePkg && (
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                onDeletePkg(pkg.package_id);
                                if (packageOptions.length <= 1) setIsPkgMenuOpen(false);
                              }}
                              className="p-1 text-slate-400 hover:text-rose-600 hover:bg-rose-50 rounded-lg transition-colors flex-shrink-0 cursor-pointer"
                              title={`Delete ${pkg.package_name}`}
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          )}
                        </div>
                      );
                    })
                  )}
                </div>
              )}
            </div>

            {/* Upload */}
            <button
              onClick={onOpenUploadModal}
              className="h-8 px-3 flex items-center gap-1.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl text-xs font-black shadow-sm shadow-emerald-600/20 transition-all hover:scale-105 active:scale-95 cursor-pointer flex-shrink-0"
              title="Upload compliance documents"
            >
              <Upload className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">Upload</span>
            </button>

            {/* Run Audit */}
            <button
              onClick={onRunAudit}
              disabled={isAuditing}
              className="h-8 px-3.5 flex items-center gap-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-xl text-xs font-black shadow-sm shadow-blue-600/25 transition-all hover:scale-105 active:scale-95 disabled:opacity-50 cursor-pointer flex-shrink-0"
            >
              {isAuditing ? (
                <>
                  <div className="w-3 h-3 border-2 border-white border-t-transparent rounded-full animate-spin" />
                  <span className="hidden sm:inline">Auditing…</span>
                </>
              ) : (
                <>
                  <Play className="w-3.5 h-3.5 fill-white" />
                  <span className="hidden sm:inline">Run Audit</span>
                </>
              )}
            </button>

            {/* PDF Download */}
            <button
              onClick={onDownloadPdf}
              className="h-8 px-3 flex items-center gap-1.5 bg-white hover:bg-slate-50 text-slate-700 border border-slate-200/90 rounded-xl text-xs font-bold transition-all cursor-pointer flex-shrink-0 shadow-xs"
              title="Download PDF report"
            >
              <Download className="w-3.5 h-3.5 text-blue-600" />
              <span className="hidden md:inline">PDF</span>
            </button>

            {/* Reset / Clear Audit */}
            <button
              onClick={onOpenResetModal}
              className="h-8 px-2.5 sm:px-3 flex items-center gap-1.5 bg-slate-100 hover:bg-slate-200/90 text-slate-700 hover:text-slate-900 border border-slate-200 rounded-xl text-xs font-bold transition-all hover:scale-105 active:scale-95 cursor-pointer flex-shrink-0 shadow-xs"
              title="Clear audit results and start new document upload"
            >
              <RefreshCw className="w-3.5 h-3.5 text-slate-600" />
              <span className="hidden lg:inline">Reset</span>
            </button>

            {/* Divider */}
            <div className="h-5 w-px bg-slate-200 flex-shrink-0" />

            {/* User info */}
            {isAuthenticated && user && (
              <div className="hidden sm:flex items-center gap-1.5 flex-shrink-0">
                <span
                  className={`text-[9px] font-black uppercase px-2 py-0.5 rounded-full border ${
                    user.role === "Admin"
                      ? "bg-purple-50 text-purple-700 border-purple-200"
                      : "bg-blue-50 text-blue-700 border-blue-200"
                  }`}
                >
                  {user.role}
                </span>
                <span className="text-xs font-bold text-slate-700 max-w-[90px] truncate">{user.name}</span>
              </div>
            )}

            {/* Admin Console (Admin only) */}
            {isAuthenticated && user?.role === "Admin" && (
              <button
                onClick={onOpenAdminModal}
                className="h-8 px-3 flex items-center gap-1 bg-purple-600 hover:bg-purple-700 text-white rounded-xl text-xs font-black shadow-xs transition-all hover:scale-105 cursor-pointer flex-shrink-0"
              >
                <Shield className="w-3.5 h-3.5" />
                <span className="hidden md:inline">Admin</span>
              </button>
            )}

            {/* Auth Button */}
            {isAuthenticated ? (
              <button
                onClick={() => setIsSignOutModalOpen(true)}
                className="h-8 px-3 flex items-center bg-white hover:bg-rose-50 hover:text-rose-700 hover:border-rose-200 text-slate-700 border border-slate-200 rounded-xl text-xs font-bold transition-all cursor-pointer flex-shrink-0 shadow-xs"
              >
                Sign Out
              </button>
            ) : (
              <button
                onClick={onOpenAuthModal}
                className="h-8 px-3.5 flex items-center bg-slate-900 hover:bg-slate-800 text-white rounded-xl text-xs font-black shadow-sm transition-all hover:scale-105 cursor-pointer flex-shrink-0"
              >
                Sign In
              </button>
            )}
          </div>
        </div>
      </header>

      {/* Confirmation Modal */}
      <ConfirmSignOutModal
        isOpen={isSignOutModalOpen}
        onClose={() => setIsSignOutModalOpen(false)}
        onConfirm={logout}
      />
    </>
  );
}
