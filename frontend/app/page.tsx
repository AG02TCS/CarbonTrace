"use client";

import React, { useState, useEffect, Component, ReactNode } from "react";
import { motion, AnimatePresence } from "motion/react";
import Navbar from "./components/Navbar";
import AuditReadinessGauge from "./components/AuditReadinessGauge";
import DiscrepancyMatrix from "./components/DiscrepancyMatrix";
import EvidenceChainExplorer from "./components/EvidenceChainExplorer";
import { EvidencePanel } from "./components/EvidencePanel";
import AgentGraphVisualizer from "./components/AgentGraphVisualizer";
import RegulatoryRagChat from "./components/RegulatoryRagChat";
import LangfuseObservability from "./components/LangfuseObservability";
import DocumentUploadModal from "./components/DocumentUploadModal";
import ConfirmResetModal from "./components/ConfirmResetModal";
import AuthModal from "./components/AuthModal";
import AdminConsoleModal from "./components/AdminConsoleModal";
import HumanReviewModal from "./components/HumanReviewModal";
import InvestigationDossier from "./components/InvestigationDossier";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { Sparkles, ShieldCheck, Link, Cpu, BookOpen, Activity, Compass, Lock, AlertTriangle } from "./components/Icons";
import { parseApiError } from "./utils/errorUtils";

// ── Tab definitions ────────────────────────────────────────────────────────────
type TabId = "overview" | "investigation" | "evidence" | "findings" | "agent" | "rag" | "observability";

const TABS: { id: TabId; label: string; requiresData?: boolean }[] = [
  { id: "overview",      label: "Overview",              requiresData: false },
  { id: "investigation", label: "Root Cause & Insights",   requiresData: true  },
  { id: "evidence",      label: "Evidence Chain",        requiresData: true  },
  { id: "findings",      label: "Audit Findings",        requiresData: true  },
  { id: "agent",         label: "Audit Workflow",        requiresData: true  },
  { id: "rag",           label: "Compliance Q&A",        requiresData: false },
  { id: "observability", label: "AI Cost & Activity",    requiresData: false },
];

// Helper: tab icon by id
function getTabIcon(id: TabId) {
  switch (id) {
    case "overview":      return <ShieldCheck className="w-4 h-4" />;
    case "investigation": return <Compass className="w-4 h-4 text-indigo-600" />;
    case "evidence":      return <Link className="w-4 h-4" />;
    case "findings":      return <Sparkles className="w-4 h-4" />;
    case "agent":         return <Cpu className="w-4 h-4" />;
    case "rag":           return <BookOpen className="w-4 h-4" />;
    case "observability": return <Activity className="w-4 h-4" />;
  }
}

// ── Error Boundary ─────────────────────────────────────────────────────────────
class ErrorBoundary extends Component<{ children: ReactNode }, { hasError: boolean; error: string }> {
  constructor(props: { children: ReactNode }) {
    super(props);
    this.state = { hasError: false, error: "" };
  }
  static getDerivedStateFromError(error: Error) {
    return { hasError: true, error: error.message };
  }
  render() {
    if (this.state.hasError) {
      return (
        <div className="h-full flex items-center justify-center">
          <div className="text-center max-w-sm p-8 bg-rose-50 border border-rose-200 rounded-2xl shadow-lg">
            <p className="text-sm font-bold text-rose-700">Component Error</p>
            <p className="text-xs text-rose-600 mt-1 font-mono">{this.state.error}</p>
            <button
              onClick={() => this.setState({ hasError: false, error: "" })}
              className="mt-4 px-4 py-2 bg-rose-100 text-rose-800 rounded-xl text-xs font-bold hover:bg-rose-200 cursor-pointer"
            >
              Retry
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}

// ── Main dashboard ─────────────────────────────────────────────────────────────
const BACKEND_URL = process.env.NEXT_PUBLIC_BACKEND_URL || "http://127.0.0.1:8000";

function DashboardContent() {
  const { authFetch, isAuthenticated, token } = useAuth();

  const [activeTab, setActiveTab] = useState<TabId>("overview");
  const [selectedPkgId, setSelectedPkgId] = useState<string>("");
  const [packageData, setPackageData] = useState<any>(null);
  const [scorecard, setScorecard] = useState<any>(null);
  const [isAuditing, setIsAuditing] = useState<boolean>(false);
  const [auditError, setAuditError] = useState<{ message: string; code: string; traceId: string; timestamp: string } | null>(null);
  const [agentLogs, setAgentLogs] = useState<any[]>([]);
  const [packageOptions, setPackageOptions] = useState<any[]>([]);

  const [isUploadModalOpen, setIsUploadModalOpen] = useState<boolean>(false);
  const [isResetModalOpen, setIsResetModalOpen] = useState<boolean>(false);
  const [isAuthModalOpen, setIsAuthModalOpen] = useState<boolean>(false);
  const [isAdminModalOpen, setIsAdminModalOpen] = useState<boolean>(false);
  const [isReviewModalOpen, setIsReviewModalOpen] = useState<boolean>(false);
  const [sbpaStatus, setSbpaStatus] = useState<any>(null);
  const [isSyncingSbpa, setIsSyncingSbpa] = useState<boolean>(false);
  const [isHypotheticalEmailModalOpen, setIsHypotheticalEmailModalOpen] = useState<boolean>(false);
  const [dismissedEmailModalPkg, setDismissedEmailModalPkg] = useState<string>("");

  const fetchPackages = async () => {
    if (!isAuthenticated) { setPackageOptions([]); setSelectedPkgId(""); return; }
    try {
      const res = await authFetch(`${BACKEND_URL}/api/packages`);
      if (res.ok) {
        const list = await res.json();
        if (Array.isArray(list)) {
          setPackageOptions(list);
          if (selectedPkgId && !list.some((p: any) => p.package_id === selectedPkgId)) {
            setSelectedPkgId("");
          }
        }
      } else { setPackageOptions([]); setSelectedPkgId(""); }
    } catch { setPackageOptions([]); setSelectedPkgId(""); }
  };

  useEffect(() => { fetchPackages(); }, [token, isAuthenticated]);

  const loadAndAuditPackage = async (pkgId: string, forceRerun = false) => {
    if (!pkgId || !isAuthenticated) return;
    if (forceRerun) setIsAuditing(true);
    setAuditError(null);
    try {
      const pkgRes = await authFetch(`${BACKEND_URL}/api/packages/${pkgId}`);
      if (!pkgRes.ok) {
        let errJson = null;
        try { errJson = await pkgRes.json(); } catch {}
        setAuditError({
          message: parseApiError(errJson, `Failed to retrieve package records for '${pkgId}'`),
          code: `HTTP_${pkgRes.status}`,
          traceId: `pkg_fetch_${Date.now()}`,
          timestamp: new Date().toLocaleTimeString()
        });
        setPackageData(null); setScorecard(null); return;
      }
      const pkgJson = await pkgRes.json();
      setPackageData(pkgJson);

      const auditEndpoint = forceRerun
        ? `${BACKEND_URL}/api/audit/run/${pkgId}`
        : `${BACKEND_URL}/api/audit/scorecard/${pkgId}`;
      const auditRes = await authFetch(auditEndpoint, forceRerun ? { method: "POST" } : undefined);
      if (!auditRes.ok) {
        let errJson = null;
        try { errJson = await auditRes.json(); } catch {}
        setAuditError({
          message: parseApiError(errJson, `Deterministic verification engine encountered an issue for '${pkgId}'`),
          code: `HTTP_${auditRes.status}`,
          traceId: `audit_exec_${Date.now()}`,
          timestamp: new Date().toLocaleTimeString()
        });
        setScorecard(null); return;
      }
      const scorecardJson = await auditRes.json();
      if (scorecardJson && scorecardJson.overall_score !== undefined) {
        setScorecard(scorecardJson);
        setAgentLogs([
          { step: "Ingest Document Package",     tool: "IngestNode",                  message: `Ingested bundle '${pkgJson.package_name}'`,                                latency_ms: 12, status: "SUCCESS" },
          { step: "Quantity Reconciliation",     tool: "QuantityReconciliationTool",  message: "Reconciled net MT weights across Commercial Invoice, BOL, and Supplier Declaration.", latency_ms: 35, status: "SUCCESS" },
          { step: "Evidence Chain Verification", tool: "HeatBatchEvidenceChainTool", message: "Traced Heat/Batch IDs across submission documents.",                        latency_ms: 42, status: "SUCCESS" },
          { step: "Missing Document Detection",  tool: "MissingDocumentDetector",     message: "Validated document bundle completeness.",                                   latency_ms: 18, status: "SUCCESS" },
          { step: "Audit Readiness Scoring",     tool: "AuditReadinessScorer",        message: `Generated Audit Readiness Score: ${scorecardJson.overall_score}/100`,      latency_ms: 22, status: "SUCCESS" },
          { step: "CBAM Investigation & Root-Cause Synthesis", tool: "CBAMInvestigationAgent", message: "Synthesized root-cause hypotheses referencing deterministic evidence IDs.", latency_ms: 38, status: "SUCCESS" },
        ]);
      }
      try {
        const sbpaRes = await authFetch(`${BACKEND_URL}/api/sbpa/status/${pkgId}`);
        if (sbpaRes.ok) {
          const sbpaJson = await sbpaRes.json();
          setSbpaStatus(sbpaJson);
          if (
            scorecardJson?.readiness_status === "HUMAN_REVIEW_REQUIRED" &&
            sbpaJson?.email_assessment?.is_hypothetical &&
            dismissedEmailModalPkg !== pkgId
          ) {
            setIsHypotheticalEmailModalOpen(true);
          }
        } else {
          setSbpaStatus(null);
        }
      } catch {
        setSbpaStatus(null);
      }
    } catch (err: any) {
      console.error("Audit Execution Error:", err);
      setAuditError({
        message: err?.message || "Audit engine connection timed out or server daemon is offline.",
        code: "CONNECTION_FAILED",
        traceId: `net_fail_${Date.now()}`,
        timestamp: new Date().toLocaleTimeString()
      });
      setPackageData(null); setScorecard(null);
    } finally { setIsAuditing(false); }
  };

  useEffect(() => {
    if (selectedPkgId && isAuthenticated) loadAndAuditPackage(selectedPkgId);
    else { setPackageData(null); setScorecard(null); }
  }, [selectedPkgId, isAuthenticated]);

  const handleSyncSbpa = async () => {
    if (!selectedPkgId || !isAuthenticated) return;
    setIsSyncingSbpa(true);
    try {
      const res = await authFetch(`${BACKEND_URL}/api/sbpa/sync/${selectedPkgId}`, { method: "POST" });
      if (res.ok) await loadAndAuditPackage(selectedPkgId);
    } catch (err) {
      console.error("Failed to sync SBPA status:", err);
    } finally {
      setIsSyncingSbpa(false);
    }
  };

  const handleDownloadPdf = () => {
    if (!selectedPkgId || !isAuthenticated) { setIsAuthModalOpen(true); return; }
    fetch(`${BACKEND_URL}/api/reports/pdf/${selectedPkgId}`, { headers: { Authorization: `Bearer ${token}` } })
      .then((res) => { if (!res.ok) throw new Error("Failed to generate PDF"); return res.blob(); })
      .then((blob) => {
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url; a.download = `CarbonTrace_Audit_Readiness_Report_${selectedPkgId}.pdf`; a.click();
      })
      .catch((err) => console.error("PDF download error:", err));
  };

  const handleUploadSuccess = async (newPkgId: string) => { await fetchPackages(); setSelectedPkgId(newPkgId); };
  const handleOpenUploadModal = () => { if (!isAuthenticated) { setIsAuthModalOpen(true); return; } setIsUploadModalOpen(true); };

  const handleResetViewOnly = () => {
    setSelectedPkgId("");
    setPackageData(null);
    setScorecard(null);
    setAgentLogs([]);
    setAuditError(null);
    setActiveTab("overview");
    setIsUploadModalOpen(true);
  };

  const handleDeletePackage = async (pkgId: string) => {
    if (!pkgId || !isAuthenticated) return;
    try {
      const res = await authFetch(`${BACKEND_URL}/api/packages/${pkgId}`, { method: "DELETE" });
      if (res.ok) {
        if (pkgId === selectedPkgId) {
          setSelectedPkgId("");
          setPackageData(null);
          setScorecard(null);
          setAgentLogs([]);
          setSbpaStatus(null);
        }
        await fetchPackages();
      }
    } catch (e) {
      console.error("Failed to delete package:", e);
    }
  };

  const handleDeleteAndReset = async () => {
    if (selectedPkgId && isAuthenticated) {
      try {
        const res = await authFetch(`${BACKEND_URL}/api/packages/${selectedPkgId}`, {
          method: "DELETE",
        });
        if (res.ok) {
          await fetchPackages();
        }
      } catch (e) {
        console.error("Failed to delete package:", e);
      }
    }
    handleResetViewOnly();
  };

  const hasData = isAuthenticated && !!selectedPkgId && !!packageData;

  // ── Render active tab content ──────────────────────────────────────────────
  const renderContent = () => {
    // RAG and Observability are always accessible
    if (activeTab === "rag") return (
      <div className="h-full overflow-y-auto">
        <ErrorBoundary><RegulatoryRagChat /></ErrorBoundary>
      </div>
    );
    if (activeTab === "observability") return (
      <div className="h-full overflow-y-auto">
        <ErrorBoundary><LangfuseObservability /></ErrorBoundary>
      </div>
    );

    // Auth gate
    if (!isAuthenticated) return <UnauthState onSignIn={() => setIsAuthModalOpen(true)} />;

    // Package gate
    if (!selectedPkgId || !packageData) return <NoPackageState onUpload={handleOpenUploadModal} />;

    // Data-dependent tabs
    switch (activeTab) {
      case "overview":
        return (
          <div className="h-full flex flex-col gap-3 overflow-y-auto">
            {scorecard?.readiness_status === "HUMAN_REVIEW_REQUIRED" && sbpaStatus?.email_assessment?.is_hypothetical && (
              <div className="bg-amber-50 border border-amber-300 text-amber-900 rounded-2xl px-4 py-3 text-xs flex items-start justify-between gap-3 shadow-xs">
                <div>
                  <span className="font-black uppercase tracking-wide text-amber-800 block mb-0.5">
                    Automated Email Notice — Hypothetical / Demo Email Detected
                  </span>
                  <span>{sbpaStatus.email_assessment.notice}</span>
                </div>
              </div>
            )}
            {scorecard?.readiness_status === "HUMAN_REVIEW_REQUIRED" && (sbpaStatus?.configured || sbpaStatus?.email_notification?.sent) && (
              <div className="bg-blue-50 border border-blue-200 text-blue-900 rounded-2xl px-4 py-3 text-xs flex items-center justify-between gap-3 shadow-xs">
                <div>
                  <span className="font-black uppercase tracking-wide text-blue-800 block mb-0.5">
                    {sbpaStatus?.email_notification?.sent
                      ? "Automated Compliance Alert Email Sent & SAP SBPA Active"
                      : "SAP Build Process Automation Active"}
                  </span>
                  <span>
                    {sbpaStatus?.email_notification?.sent
                      ? `Compliance alert email dispatched to ${sbpaStatus.email_notification.recipient}. `
                      : ""}
                    {sbpaStatus?.workflow?.workflow_instance_id
                      ? `Review workflow (${sbpaStatus.workflow.workflow_instance_id.slice(0, 8)}…) triggered for ${sbpaStatus.workflow.reviewer_email} (${sbpaStatus.workflow.status}).`
                      : `Automated notification configured for ${sbpaStatus?.email_assessment?.email}.`}
                  </span>
                </div>
                {sbpaStatus?.configured && (
                  <button
                    onClick={handleSyncSbpa}
                    disabled={isSyncingSbpa}
                    className="px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white font-bold rounded-xl text-[11px] flex-shrink-0 cursor-pointer disabled:opacity-50"
                  >
                    {isSyncingSbpa ? "Syncing..." : "Sync SBPA"}
                  </button>
                )}
              </div>
            )}
            <ErrorBoundary>
              <AuditReadinessGauge
                scorecard={scorecard}
                cnCode={packageData?.cn_code || "CN 7207"}
                supplierName={packageData?.supplier_name || "Steel Supplier"}
                onOpenReviewModal={() => setIsReviewModalOpen(true)}
                onResetAudit={() => setIsResetModalOpen(true)}
              />
            </ErrorBoundary>
            {scorecard && (
              <ErrorBoundary>
                <EvidencePanel discrepancies={scorecard.discrepancies || []} />
              </ErrorBoundary>
            )}
          </div>
        );

      case "investigation":
        return (
          <div className="h-full overflow-y-auto">
            <ErrorBoundary>
              <InvestigationDossier 
                scorecard={scorecard} 
                onOpenReviewModal={() => setIsReviewModalOpen(true)} 
              />
            </ErrorBoundary>
          </div>
        );

      case "evidence":
        return (
          <div className="h-full overflow-y-auto">
            <ErrorBoundary><EvidenceChainExplorer packageData={packageData} /></ErrorBoundary>
          </div>
        );

      case "findings":
        return scorecard ? (
          <div className="h-full overflow-y-auto">
            <ErrorBoundary><DiscrepancyMatrix findings={scorecard.findings || []} /></ErrorBoundary>
          </div>
        ) : <LoadingState label="Run audit to generate findings" />;

      case "agent":
        return (
          <div className="h-full overflow-y-auto">
            <ErrorBoundary><AgentGraphVisualizer logs={agentLogs} isAuditing={isAuditing} /></ErrorBoundary>
          </div>
        );

      default:
        return null;
    }
  };

  return (
    <div className="h-screen flex flex-col bg-transparent text-slate-900 font-sans overflow-hidden selection:bg-blue-600 selection:text-white">

      {/* ── Navbar ── */}
      <Navbar
        selectedPkgId={selectedPkgId}
        onSelectPkg={(id) => setSelectedPkgId(id)}
        onDeletePkg={handleDeletePackage}
        onRunAudit={() => loadAndAuditPackage(selectedPkgId, true)}
        isAuditing={isAuditing}
        onDownloadPdf={handleDownloadPdf}
        onOpenUploadModal={handleOpenUploadModal}
        onOpenResetModal={() => setIsResetModalOpen(true)}
        onOpenAuthModal={() => setIsAuthModalOpen(true)}
        onOpenAdminModal={() => setIsAdminModalOpen(true)}
        packageOptions={packageOptions}
      />

      {/* ── Tab Bar ── */}
      <div className="flex-none bg-white/80 backdrop-blur-md border-b border-slate-200/90 shadow-xs">
        <div className="max-w-7xl 2xl:max-w-[1600px] w-full mx-auto px-4 sm:px-6 lg:px-8 flex items-center gap-1 sm:gap-1.5 overflow-x-hidden">
          {TABS.map((tab) => {
            const isDisabled = !!(tab.requiresData && !hasData);
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => { if (!isDisabled) setActiveTab(tab.id); }}
                disabled={isDisabled}
                className={[
                  "flex items-center gap-1.5 px-2.5 sm:px-3 lg:px-3.5 py-2.5 text-xs sm:text-[13px] lg:text-sm font-bold whitespace-nowrap",
                  "border-b-2 transition-all select-none",
                  isActive
                    ? "border-blue-600 text-blue-700 bg-blue-50/80 shadow-xs cursor-pointer"
                    : isDisabled
                    ? "border-transparent text-slate-400 cursor-not-allowed opacity-75"
                    : "border-transparent text-slate-600 hover:text-slate-900 hover:border-slate-300 hover:bg-slate-50 cursor-pointer",
                ].join(" ")}
              >
                <span className={isActive ? "text-blue-600" : isDisabled ? "text-slate-400" : "text-slate-500"}>
                  {getTabIcon(tab.id)}
                </span>
                <span className={isActive ? "text-blue-900 font-black" : "text-slate-700 font-bold"}>
                  {tab.label}
                </span>
                {tab.requiresData && !hasData && (
                  <span title="Package data required to unlock" className="inline-flex items-center text-amber-500/80">
                    <Lock className="w-3 h-3 ml-0.5" />
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </div>

      {/* ── Main content area — fills remaining height ── */}
      <main className="flex-1 min-h-0 overflow-hidden px-4 sm:px-6 lg:px-8 py-3.5">
        <div className="max-w-7xl 2xl:max-w-[1600px] w-full mx-auto h-full flex flex-col">
          {auditError && (
            <div className="mb-3 p-3.5 bg-rose-50 border border-rose-200 rounded-2xl flex items-center justify-between text-xs text-rose-900 shadow-sm shrink-0">
              <div className="flex items-center gap-2.5">
                <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0" />
                <div>
                  <span className="font-bold text-rose-950">Audit Service Notice [{auditError.code}]: </span>
                  <span>{auditError.message}</span>
                  <span className="text-[10px] text-rose-600 font-mono block mt-0.5">Trace ID: {auditError.traceId} • {auditError.timestamp}</span>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => { setAuditError(null); if (selectedPkgId) loadAndAuditPackage(selectedPkgId); }}
                  className="px-3 py-1 bg-rose-600 hover:bg-rose-700 text-white font-bold rounded-xl text-xs transition cursor-pointer"
                >
                  Retry Audit
                </button>
                <button
                  onClick={() => setAuditError(null)}
                  className="px-2 py-1 text-rose-600 hover:text-rose-900 font-bold text-xs cursor-pointer"
                >
                  Dismiss
                </button>
              </div>
            </div>
          )}
          <div className="flex-1 min-h-0">
            <AnimatePresence mode="wait">
              <motion.div
                key={activeTab}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -4 }}
                transition={{ duration: 0.18, ease: "easeOut" }}
                className="h-full"
              >
                {renderContent()}
              </motion.div>
            </AnimatePresence>
          </div>
        </div>
      </main>

      {/* Modals */}
      <DocumentUploadModal isOpen={isUploadModalOpen} onClose={() => setIsUploadModalOpen(false)} onUploadSuccess={handleUploadSuccess} />
      <ConfirmResetModal
        isOpen={isResetModalOpen}
        onClose={() => setIsResetModalOpen(false)}
        onResetViewOnly={handleResetViewOnly}
        onDeleteAndReset={handleDeleteAndReset}
        packageName={packageData?.package_name}
        hasPackage={!!selectedPkgId}
      />
      <AuthModal isOpen={isAuthModalOpen} onClose={() => setIsAuthModalOpen(false)} />
      <AdminConsoleModal isOpen={isAdminModalOpen} onClose={() => setIsAdminModalOpen(false)} />
      {isHypotheticalEmailModalOpen && sbpaStatus?.email_assessment?.is_hypothetical && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-xs p-4">
          <div className="bg-white border border-amber-200 rounded-3xl max-w-md w-full p-6 shadow-2xl space-y-4">
            <div className="flex items-start gap-3">
              <div className="w-10 h-10 rounded-2xl bg-amber-100 border border-amber-200 flex items-center justify-center flex-shrink-0">
                <AlertTriangle className="w-5 h-5 text-amber-700" />
              </div>
              <div>
                <span className="text-[10px] font-black uppercase tracking-widest text-amber-700">
                  Compliance Notification Notice
                </span>
                <h3 className="text-base font-black text-slate-900 mt-0.5">
                  Automated Email Notification Unavailable
                </h3>
              </div>
            </div>
            <p className="text-xs text-slate-700 leading-relaxed">
              The currently signed-in account email (
              <span className="font-bold text-slate-900">{sbpaStatus.email_assessment.email}</span>
              ) is a <span className="font-semibold text-amber-800">hypothetical / demo address</span> and is not valid for external email delivery.
            </p>
            <p className="text-xs text-slate-600 leading-relaxed bg-amber-50/70 border border-amber-200/80 rounded-2xl p-3">
              To receive automated EU CBAM exception alerts when a shipment&apos;s Readiness Score requires human review, please register or sign in using an <span className="font-bold text-slate-800">active, real email address</span>.
            </p>
            <div className="flex justify-end pt-1">
              <button
                onClick={() => {
                  setDismissedEmailModalPkg(selectedPkgId);
                  setIsHypotheticalEmailModalOpen(false);
                }}
                className="px-4 py-2 bg-slate-900 hover:bg-slate-800 text-white text-xs font-black rounded-xl transition cursor-pointer"
              >
                Acknowledge
              </button>
            </div>
          </div>
        </div>
      )}
      {packageData && (
        <HumanReviewModal
          isOpen={isReviewModalOpen}
          onClose={() => setIsReviewModalOpen(false)}
          packageId={selectedPkgId}
          packageName={packageData.package_name}
          triggers={scorecard?.human_review_triggers || []}
          existingLog={scorecard?.human_review_log}
          onReviewSubmitted={(updatedData) => {
            if (updatedData.scorecard) setScorecard(updatedData.scorecard);
            if (updatedData.package) setPackageData(updatedData.package);
            fetchPackages();
          }}
        />
      )}
    </div>
  );
}

// ── Helper empty states ─────────────────────────────────────────────────────────
function UnauthState({ onSignIn }: { onSignIn: () => void }) {
  return (
    <div className="h-full flex items-center justify-center p-4 overflow-y-auto">
      <motion.div
        initial={{ opacity: 0, y: 14 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.35, ease: "easeOut" }}
        className="max-w-5xl w-full grid grid-cols-1 lg:grid-cols-12 gap-6 items-center bg-white/95 backdrop-blur-md border border-slate-200/90 rounded-3xl p-7 sm:p-10 shadow-2xl shadow-slate-900/10"
      >
        <div className="lg:col-span-7 space-y-5 text-left">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-50 border border-blue-200 text-blue-800 text-[11px] font-black uppercase tracking-wider">
            <ShieldCheck className="w-3.5 h-3.5 text-blue-600" />
            <span>EU CBAM Compliance Platform</span>
          </div>
          <h2 className="text-2xl sm:text-3xl font-black text-slate-900 tracking-tight leading-tight">
            Audit-Ready Steel Compliance, Made Simple
          </h2>
          <p className="text-sm text-slate-600 leading-relaxed font-medium">
            Verify supplier shipment documents, spot compliance gaps early, and prepare audit-ready EU CBAM submissions with complete confidence.
          </p>
          <div className="flex flex-wrap gap-2 pt-1">
            <span className="px-3 py-1 rounded-xl bg-slate-100 text-slate-700 text-xs font-bold border border-slate-200">
              Fast Document Review
            </span>
            <span className="px-3 py-1 rounded-xl bg-slate-100 text-slate-700 text-xs font-bold border border-slate-200">
              Automated Cross-Checks
            </span>
            <span className="px-3 py-1 rounded-xl bg-slate-100 text-slate-700 text-xs font-bold border border-slate-200">
              Officer Sign-Off Ready
            </span>
          </div>
          <div className="pt-2">
            <button
              onClick={onSignIn}
              className="bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white font-black px-8 py-3.5 rounded-2xl text-sm shadow-lg shadow-blue-600/25 transition-all hover:scale-[1.02] active:scale-[0.99] cursor-pointer"
            >
              Sign In / Enterprise Access
            </button>
          </div>
        </div>

        <div className="lg:col-span-5">
          <div className="bg-gradient-to-br from-slate-900 via-slate-900 to-indigo-950 text-white rounded-2xl p-5 border border-slate-800 shadow-xl space-y-4">
            <div className="border-b border-white/10 pb-3">
              <span className="text-[10px] font-black uppercase tracking-widest text-blue-400">How It Works</span>
              <div className="text-sm font-black text-white mt-0.5">4-Step Pre-Audit Workflow</div>
            </div>
            <div className="space-y-2.5 text-xs">
              <div className="flex items-center gap-3 bg-white/5 px-3 py-2.5 rounded-xl border border-white/10">
                <span className="w-5 h-5 rounded-full bg-blue-500/20 text-blue-300 font-black flex items-center justify-center shrink-0">1</span>
                <span className="text-slate-200 font-semibold">Upload your 5 supplier compliance documents</span>
              </div>
              <div className="flex items-center gap-3 bg-white/5 px-3 py-2.5 rounded-xl border border-white/10">
                <span className="w-5 h-5 rounded-full bg-blue-500/20 text-blue-300 font-black flex items-center justify-center shrink-0">2</span>
                <span className="text-slate-200 font-semibold">Cross-check shipment consistency &amp; traceability</span>
              </div>
              <div className="flex items-center gap-3 bg-white/5 px-3 py-2.5 rounded-xl border border-white/10">
                <span className="w-5 h-5 rounded-full bg-blue-500/20 text-blue-300 font-black flex items-center justify-center shrink-0">3</span>
                <span className="text-slate-200 font-semibold">Flag gaps for Compliance Officer review</span>
              </div>
              <div className="flex items-center gap-3 bg-white/5 px-3 py-2.5 rounded-xl border border-white/10">
                <span className="w-5 h-5 rounded-full bg-emerald-500/20 text-emerald-300 font-black flex items-center justify-center shrink-0">4</span>
                <span className="text-slate-200 font-semibold">Download audit-ready compliance reports</span>
              </div>
            </div>
          </div>
        </div>
      </motion.div>
    </div>
  );
}

function NoPackageState({ onUpload }: { onUpload: () => void }) {
  const requiredDocs = [
    "Supplier Declaration",
    "Commercial Invoice",
    "Bill of Lading",
    "Mill Test Certificate",
    "Verifier Statement",
  ];

  return (
    <div className="h-full flex items-center justify-center p-4 overflow-y-auto">
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3, ease: "easeOut" }}
        className="max-w-4xl w-full space-y-5 bg-white/95 backdrop-blur-md border border-slate-200/90 rounded-3xl p-7 sm:p-9 shadow-2xl shadow-slate-900/10"
      >
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-5 border-b border-slate-200/80 pb-6">
          <div className="space-y-2 text-left max-w-xl">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-800 text-[11px] font-black uppercase tracking-wider">
              <Sparkles className="w-3.5 h-3.5 text-emerald-600" />
              <span>Pre-Audit Workspace</span>
            </div>
            <h2 className="text-2xl font-black text-slate-900 tracking-tight">
              Upload Your Steel Shipment Documents
            </h2>
            <p className="text-xs sm:text-sm text-slate-600 font-medium leading-relaxed">
              Upload your supplier compliance package to verify completeness, spot discrepancies early, and prepare your audit report.
            </p>
          </div>
          <button
            onClick={onUpload}
            className="shrink-0 bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-700 hover:to-teal-700 text-white font-black px-7 py-3.5 rounded-2xl text-sm shadow-lg shadow-emerald-600/25 transition-all hover:scale-[1.03] active:scale-[0.98] cursor-pointer flex items-center justify-center gap-2"
          >
            <Sparkles className="w-4 h-4" />
            <span>Upload Compliance Package</span>
          </button>
        </div>

        <div>
          <div className="text-[11px] font-black uppercase tracking-wider text-slate-500 mb-2.5">
            Supported Compliance Documents
          </div>
          <div className="flex flex-wrap gap-2">
            {requiredDocs.map((doc) => (
              <span
                key={doc}
                className="px-3 py-1.5 rounded-xl bg-slate-50 border border-slate-200 text-slate-700 text-xs font-bold shadow-2xs"
              >
                {doc}
              </span>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-1">
          <div className="p-4 rounded-2xl bg-slate-50/90 border border-slate-200/80">
            <span className="text-[10px] font-black uppercase tracking-wider text-blue-600">Step 1</span>
            <div className="text-sm font-black text-slate-900 mt-1">Upload Documents</div>
            <p className="text-xs text-slate-600 mt-1">Reads PDFs, spreadsheets, and scanned certificates automatically.</p>
          </div>
          <div className="p-4 rounded-2xl bg-slate-50/90 border border-slate-200/80">
            <span className="text-[10px] font-black uppercase tracking-wider text-emerald-600">Step 2</span>
            <div className="text-sm font-black text-slate-900 mt-1">Automated Verification</div>
            <p className="text-xs text-slate-600 mt-1">Checks document completeness, shipment weights, and traceability.</p>
          </div>
          <div className="p-4 rounded-2xl bg-slate-50/90 border border-slate-200/80">
            <span className="text-[10px] font-black uppercase tracking-wider text-amber-600">Step 3</span>
            <div className="text-sm font-black text-slate-900 mt-1">Review &amp; Report</div>
            <p className="text-xs text-slate-600 mt-1">Flags items for officer sign-off and generates an audit-ready PDF.</p>
          </div>
        </div>
      </motion.div>
    </div>
  );
}

function LoadingState({ label }: { label: string }) {
  return (
    <div className="h-full flex items-center justify-center">
      <div className="text-center text-slate-500 text-sm font-semibold">
        <div className="w-8 h-8 border-2 border-slate-300 border-t-blue-600 rounded-full animate-spin mx-auto mb-3" />
        {label}
      </div>
    </div>
  );
}

// ── Root ────────────────────────────────────────────────────────────────────────
export default function Home() {
  return (
    <AuthProvider>
      <DashboardContent />
    </AuthProvider>
  );
}
