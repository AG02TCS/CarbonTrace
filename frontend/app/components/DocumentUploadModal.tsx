"use client";

import React, { useState, useRef } from "react";
import { Upload, FileText, AlertTriangle, X, Sparkles, Image as ImageIcon, Table } from "./Icons";
import { useAuth } from "../context/AuthContext";
import { parseApiError } from "../utils/errorUtils";

interface DocumentUploadModalProps {
  isOpen: boolean;
  onClose: () => void;
  onUploadSuccess: (newPackageId: string) => void;
}

export default function DocumentUploadModal({
  isOpen,
  onClose,
  onUploadSuccess,
}: DocumentUploadModalProps) {
  const { authFetch } = useAuth();
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [packageName, setPackageName] = useState("Custom Import Package");
  const [supplierName, setSupplierName] = useState("Global Steel Exporters Ltd.");
  const [cnCode, setCnCode] = useState("7207.11");
  const [isUploading, setIsUploading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  if (!isOpen) return null;

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) {
      const filesArray = Array.from(e.target.files);
      setSelectedFiles((prev) => [...prev, ...filesArray]);
    }
  };

  const removeFile = (index: number) => {
    setSelectedFiles((prev) => prev.filter((_, i) => i !== index));
  };

  const getFileBadge = (name: string) => {
    const fn = name.toLowerCase();
    if (fn.endsWith(".pdf")) return <span className="bg-red-50 text-red-700 border border-red-200 px-2 py-0.5 rounded-lg text-[10px] font-black flex items-center gap-1"><FileText className="w-3 h-3 text-red-600" /> PDF</span>;
    if (fn.endsWith(".png") || fn.endsWith(".jpg") || fn.endsWith(".jpeg")) return <span className="bg-purple-50 text-purple-700 border border-purple-200 px-2 py-0.5 rounded-lg text-[10px] font-black flex items-center gap-1"><ImageIcon className="w-3 h-3 text-purple-600" /> IMAGE</span>;
    if (fn.endsWith(".csv") || fn.endsWith(".xlsx") || fn.endsWith(".xls")) return <span className="bg-emerald-50 text-emerald-700 border border-emerald-200 px-2 py-0.5 rounded-lg text-[10px] font-black flex items-center gap-1"><Table className="w-3 h-3 text-emerald-600" /> SPREADSHEET</span>;
    return <span className="bg-slate-100 text-slate-700 px-2 py-0.5 rounded-lg text-[10px] font-bold">FILE</span>;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (selectedFiles.length === 0) {
      setErrorMsg("Please select at least one compliance document file (PDF, Image, Excel, or CSV).");
      return;
    }

    setIsUploading(true);
    setErrorMsg(null);

    const formData = new FormData();
    formData.append("package_name", packageName);
    formData.append("supplier_name", supplierName);
    formData.append("cn_code", cnCode);

    selectedFiles.forEach((file) => {
      formData.append("files", file);
    });

    try {
      const backendUrl = process.env.NEXT_PUBLIC_BACKEND_URL || "http://127.0.0.1:8000";
      const res = await authFetch(`${backendUrl}/api/packages/upload`, {
        method: "POST",
        body: formData,
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => null);
        throw new Error(parseApiError(errData, `Upload failed with status ${res.status}`));
      }

      const data = await res.json();
      setIsUploading(false);
      onUploadSuccess(data.package_id);
      onClose();
    } catch (err: any) {
      setIsUploading(false);
      setErrorMsg(parseApiError(err, "Failed to upload and extract document package."));
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 backdrop-blur-sm p-4">
      <div className="bg-white border border-slate-200 rounded-3xl max-w-xl w-full p-6 shadow-2xl relative text-slate-900">
        
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-200 pb-3.5 mb-4">
          <div className="flex items-center space-x-3">
            <div className="h-10 w-10 rounded-2xl bg-gradient-to-tr from-emerald-600 to-teal-600 border border-emerald-400/30 flex items-center justify-center text-white shadow-md shadow-emerald-500/20">
              <Upload className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-lg font-black tracking-tight text-slate-900">Upload CBAM Compliance Package</h2>
              <p className="text-xs text-slate-500 font-medium">PDF, JPG/PNG Scans, Excel (.xlsx), & CSV files supported</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-slate-700 transition-colors p-1.5 rounded-xl hover:bg-slate-100 cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {errorMsg && (
          <div className="mb-4 bg-rose-50/90 border border-rose-200/90 text-rose-800 p-3.5 rounded-2xl text-xs font-semibold shadow-xs">
            <div className="flex items-start gap-2.5">
              <AlertTriangle className="w-4 h-4 text-rose-600 flex-shrink-0 mt-0.5" />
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

        <form onSubmit={handleSubmit} className="space-y-3.5">
          
          {/* Package Details */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[10px] font-black uppercase tracking-wider text-slate-600 mb-1">Package Name</label>
              <input
                type="text"
                value={packageName}
                onChange={(e) => setPackageName(e.target.value)}
                className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs font-semibold text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:bg-white shadow-inner"
                required
              />
            </div>
            <div>
              <label className="block text-[10px] font-black uppercase tracking-wider text-slate-600 mb-1">Supplier Name</label>
              <input
                type="text"
                value={supplierName}
                onChange={(e) => setSupplierName(e.target.value)}
                className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs font-semibold text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:bg-white shadow-inner"
                required
              />
            </div>
          </div>

          <div>
            <label className="block text-[10px] font-black uppercase tracking-wider text-slate-600 mb-1">CN Code (Steel Product Category)</label>
            <select
              value={cnCode}
              onChange={(e) => setCnCode(e.target.value)}
              className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs font-semibold text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-600 cursor-pointer shadow-inner"
            >
              <option value="7207.11">CN 7207.11 - Semi-finished products of iron/non-alloy steel</option>
              <option value="7208.38">CN 7208.38 - Flat-rolled products of iron/non-alloy steel</option>
              <option value="7214.20">CN 7214.20 - Concrete reinforcing bars & rods (Rebars)</option>
              <option value="7216.32">CN 7216.32 - I-sections of iron/non-alloy steel</option>
            </select>
          </div>

          {/* File Dropzone */}
          <div
            onClick={() => fileInputRef.current?.click()}
            className="border-2 border-dashed border-slate-200 hover:border-emerald-500 bg-slate-50/80 hover:bg-emerald-50/30 transition-all rounded-2xl p-5 text-center cursor-pointer group shadow-xs"
          >
            <input
              type="file"
              ref={fileInputRef}
              onChange={handleFileSelect}
              multiple
              accept=".pdf,.png,.jpg,.jpeg,.csv,.xlsx,.xls"
              className="hidden"
            />
            <div className="h-10 w-10 mx-auto rounded-2xl bg-white group-hover:bg-emerald-100 flex items-center justify-center text-slate-500 mb-2 transition-colors border border-slate-200 shadow-xs">
              <Upload className="w-5 h-5 text-emerald-600" />
            </div>
            <p className="text-xs font-bold text-slate-900">Click to select files or drag & drop them here</p>
            <p className="text-[11px] text-slate-500 font-normal mt-0.5">
              Supplier Declarations, Invoices, Bills of Lading, Mill Certificates, Verifier Statements
            </p>
          </div>

          {/* Selected Files List */}
          {selectedFiles.length > 0 && (
            <div className="max-h-36 overflow-y-auto space-y-1.5 pr-1">
              <p className="text-[10px] font-black text-slate-600 uppercase tracking-wider">Selected Files ({selectedFiles.length}):</p>
              {selectedFiles.map((file, idx) => (
                <div
                  key={idx}
                  className="flex items-center justify-between bg-slate-50 px-3 py-2 rounded-xl border border-slate-200 text-xs"
                >
                  <div className="flex items-center space-x-2 truncate">
                    {getFileBadge(file.name)}
                    <span className="truncate font-semibold text-slate-900">{file.name}</span>
                    <span className="text-[10px] text-slate-500 font-mono">({(file.size / 1024).toFixed(1)} KB)</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => removeFile(idx)}
                    className="text-slate-400 hover:text-rose-600 p-1 transition-colors cursor-pointer"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
            </div>
          )}

          {/* Submit Button */}
          <div className="pt-2 flex justify-end space-x-2.5 border-t border-slate-200">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl text-xs font-bold transition-colors cursor-pointer border border-slate-200"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isUploading || selectedFiles.length === 0}
              className="flex items-center space-x-2 bg-emerald-600 hover:bg-emerald-700 text-white px-5 py-2 rounded-xl text-xs font-black shadow-md shadow-emerald-600/20 transition-all hover:scale-105 active:scale-95 disabled:opacity-50 cursor-pointer"
            >
              {isUploading ? (
                <>
                  <div className="w-3.5 h-3.5 border-2 border-white border-t-transparent rounded-full animate-spin" />
                  <span>Extracting with Gemini AI...</span>
                </>
              ) : (
                <>
                  <Sparkles className="w-3.5 h-3.5 text-white" />
                  <span>Upload & Verify Package</span>
                </>
              )}
            </button>
          </div>

        </form>

      </div>
    </div>
  );
}
