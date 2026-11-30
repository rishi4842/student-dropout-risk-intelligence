"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  AlertTriangle,
  Bot,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  Copy,
  FileText,
  HelpCircle,
  History,
  Lock,
  Mail,
  MessageSquare,
  RefreshCw,
  Send,
  ShieldAlert,
  Sparkles,
  Zap,
} from "lucide-react";
import {
  AIGenerationResponse,
  LLMRunItem,
  askStudentAICaseQuestion,
  createCaseNote,
  explainStudentIntervention,
  fetchStudentLLMRuns,
  generateStudentAISummary,
  generateStudentOutreachDraft,
} from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

interface Props {
  studentId: number;
  studentRef: string;
  riskTier: string;
  onNoteCreated?: () => void;
}

export function AIAdvisorPanel({ studentId, studentRef, riskTier, onNoteCreated }: Props) {
  const { user, isLoading: authLoading } = useAuth();
  const [activeSubTab, setActiveSubTab] = useState<"brief" | "outreach" | "explain" | "qa" | "audit">("brief");

  // State for outputs
  const [briefResult, setBriefResult] = useState<AIGenerationResponse | null>(null);
  const [outreachResult, setOutreachResult] = useState<AIGenerationResponse | null>(null);
  const [explainResult, setExplainResult] = useState<AIGenerationResponse | null>(null);
  const [qaResult, setQaResult] = useState<AIGenerationResponse | null>(null);

  // Loading & error states
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copySuccess, setCopySuccess] = useState<string | null>(null);

  // Form states
  const [outreachChannel, setOutreachChannel] = useState<string>("email");
  const [selectedIntervention, setSelectedIntervention] = useState<string>("Targeted Academic Tutoring");
  const [qaQuestion, setQaQuestion] = useState<string>("");

  // Audit Log State
  const [auditRuns, setAuditRuns] = useState<LLMRunItem[]>([]);
  const [auditLoading, setAuditLoading] = useState(false);

  const notifyCopy = (msg: string) => {
    setCopySuccess(msg);
    setTimeout(() => setCopySuccess(null), 3000);
  };

  const copyToClipboard = (text: string, label: string) => {
    navigator.clipboard.writeText(text);
    notifyCopy(`Copied ${label} to clipboard!`);
  };

  const handleSaveAsCaseNote = async (text: string, title: string) => {
    try {
      setLoading(true);
      await createCaseNote(studentId, text, `[AI Draft] ${title}`, false);
      notifyCopy("Saved to student case notes successfully!");
      if (onNoteCreated) onNoteCreated();
    } catch (err: any) {
      setError(err.message || "Failed to save note.");
    } finally {
      setLoading(false);
    }
  };

  // Actions
  const handleGenerateBrief = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await generateStudentAISummary(studentId);
      setBriefResult(res);
    } catch (err: any) {
      setError(err.message || "Failed to generate diagnostic brief.");
    } finally {
      setLoading(false);
    }
  };

  const handleGenerateOutreach = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await generateStudentOutreachDraft(studentId, outreachChannel);
      setOutreachResult(res);
    } catch (err: any) {
      setError(err.message || "Failed to generate outreach draft.");
    } finally {
      setLoading(false);
    }
  };

  const handleExplainIntervention = async () => {
    if (!selectedIntervention.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const res = await explainStudentIntervention(studentId, selectedIntervention);
      setExplainResult(res);
    } catch (err: any) {
      setError(err.message || "Failed to explain intervention.");
    } finally {
      setLoading(false);
    }
  };

  const handleAskQuestion = async (q?: string) => {
    const questionToAsk = q || qaQuestion;
    if (!questionToAsk.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const res = await askStudentAICaseQuestion(studentId, questionToAsk);
      setQaResult(res);
      if (q) setQaQuestion(q);
    } catch (err: any) {
      setError(err.message || "Failed to answer case question.");
    } finally {
      setLoading(false);
    }
  };

  const loadAuditHistory = async () => {
    if (!user) return;
    setAuditLoading(true);
    try {
      const runs = await fetchStudentLLMRuns(studentId);
      setAuditRuns(runs || []);
    } catch (err: any) {
      setError(err.message || "Failed to load AI audit log.");
    } finally {
      setAuditLoading(false);
    }
  };

  useEffect(() => {
    if (activeSubTab === "audit" && user) {
      loadAuditHistory();
    }
  }, [activeSubTab, studentId, user]);

  return (
    <div className="space-y-6">
      {/* Regulatory & Institutional Oversight Notice */}
      <div className="rounded-xl border border-purple-500/30 bg-purple-500/5 p-4">
        <div className="flex items-start gap-3">
          <Sparkles className="w-5 h-5 text-purple-400 mt-0.5 flex-shrink-0" />
          <div className="space-y-1">
            <h4 className="text-sm font-semibold text-purple-300 flex items-center gap-2">
              GenAI Decision-Support Assistant — Advisor Review Gate Required
              <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-purple-500/20 text-purple-300 border border-purple-500/30">
                PROTECTED DEMOGRAPHIC FIREWALL ACTIVE
              </span>
            </h4>
            <p className="text-xs text-muted-foreground leading-relaxed">
              All outputs are diagnostic drafts generated using strictly allow-listed, pseudonymized academic signals and
              institutional policy regulations. In compliance with institutional governance, the system prohibits autonomous actions:
              drafts cannot alter risk scores, execute interventions, or contact students without authorized human review.
            </p>
          </div>
        </div>
      </div>

      {!user && !authLoading ? (
        <div className="rounded-xl border border-dashed border-border bg-card/50 p-8 text-center space-y-4">
          <div className="w-12 h-12 rounded-full bg-purple-500/10 text-purple-500 flex items-center justify-center mx-auto">
            <Lock className="w-6 h-6" />
          </div>
          <div className="space-y-1">
            <h4 className="text-sm font-semibold text-foreground">Advisor Authentication Required</h4>
            <p className="text-xs text-muted-foreground max-w-md mx-auto">
              Generating student diagnostic briefs, personalized outreach drafts, and intervention explanations require an authenticated advisor session.
            </p>
          </div>
          <Link
            href="/login"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold bg-purple-600 hover:bg-purple-700 text-white shadow-sm transition"
          >
            Sign In as Advisor to Use AI Tools
          </Link>
        </div>
      ) : (
        <>
          {/* Global Notifications */}
      {error && (
        <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-600 dark:text-red-400 text-xs flex items-center justify-between">
          <span>{error}</span>
          <button onClick={() => setError(null)} className="font-semibold underline ml-2">
            Dismiss
          </button>
        </div>
      )}

      {copySuccess && (
        <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-emerald-600 dark:text-emerald-400 text-xs flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4" />
          <span>{copySuccess}</span>
        </div>
      )}

      {/* Assistant Feature Sub-Nav */}
      <div className="flex flex-wrap items-center gap-2 border-b border-border pb-2">
        <button
          onClick={() => setActiveSubTab("brief")}
          className={`px-3 py-1.5 rounded-lg text-xs font-medium inline-flex items-center gap-1.5 transition-colors ${
            activeSubTab === "brief"
              ? "bg-purple-600 text-white shadow-sm"
              : "border border-border bg-card text-muted-foreground hover:text-foreground"
          }`}
        >
          <FileText className="w-3.5 h-3.5" />
          Diagnostic Brief
        </button>

        <button
          onClick={() => setActiveSubTab("outreach")}
          className={`px-3 py-1.5 rounded-lg text-xs font-medium inline-flex items-center gap-1.5 transition-colors ${
            activeSubTab === "outreach"
              ? "bg-purple-600 text-white shadow-sm"
              : "border border-border bg-card text-muted-foreground hover:text-foreground"
          }`}
        >
          <Mail className="w-3.5 h-3.5" />
          Outreach Message Draft
        </button>

        <button
          onClick={() => setActiveSubTab("explain")}
          className={`px-3 py-1.5 rounded-lg text-xs font-medium inline-flex items-center gap-1.5 transition-colors ${
            activeSubTab === "explain"
              ? "bg-purple-600 text-white shadow-sm"
              : "border border-border bg-card text-muted-foreground hover:text-foreground"
          }`}
        >
          <Zap className="w-3.5 h-3.5" />
          Intervention Explainer
        </button>

        <button
          onClick={() => setActiveSubTab("qa")}
          className={`px-3 py-1.5 rounded-lg text-xs font-medium inline-flex items-center gap-1.5 transition-colors ${
            activeSubTab === "qa"
              ? "bg-purple-600 text-white shadow-sm"
              : "border border-border bg-card text-muted-foreground hover:text-foreground"
          }`}
        >
          <HelpCircle className="w-3.5 h-3.5" />
          Case & Policy Q&A
        </button>

        <button
          onClick={() => setActiveSubTab("audit")}
          className={`px-3 py-1.5 rounded-lg text-xs font-medium inline-flex items-center gap-1.5 transition-colors ${
            activeSubTab === "audit"
              ? "bg-purple-600 text-white shadow-sm"
              : "border border-border bg-card text-muted-foreground hover:text-foreground"
          }`}
        >
          <History className="w-3.5 h-3.5" />
          Run Audit Log
        </button>
      </div>

      {/* Sub-tab 1: Diagnostic Brief */}
      {activeSubTab === "brief" && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h5 className="text-sm font-semibold">Plain-Language Case Summary</h5>
              <p className="text-xs text-muted-foreground">
                Synthesizes TreeSHAP feature drivers, academic performance metrics, and governing institutional regulations.
              </p>
            </div>
            <button
              onClick={handleGenerateBrief}
              disabled={loading}
              className="px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-purple-600 hover:bg-purple-700 text-white shadow-sm inline-flex items-center gap-1.5 disabled:opacity-50"
            >
              <Sparkles className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
              {briefResult ? "Regenerate Brief" : "Generate Case Brief"}
            </button>
          </div>

          {briefResult ? (
            <div className="rounded-xl border border-border bg-card p-5 space-y-4">
              <div className="flex items-center justify-between border-b border-border pb-3">
                <div className="flex items-center gap-2">
                  <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-blue-500/10 text-blue-400 border border-blue-500/20">
                    Run #{briefResult.run_id}
                  </span>
                  <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-slate-500/10 text-slate-400 border border-slate-500/20">
                    Latency: {briefResult.latency_ms}ms
                  </span>
                  {briefResult.is_fallback ? (
                    <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-amber-500/10 text-amber-400 border border-amber-500/20">
                      Baseline Template Fallback
                    </span>
                  ) : (
                    <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                      Grounded LLM
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => copyToClipboard(briefResult.output, "Diagnostic Brief")}
                    className="p-1.5 rounded border border-border bg-muted/30 hover:bg-muted text-xs text-muted-foreground hover:text-foreground inline-flex items-center gap-1"
                    title="Copy to clipboard"
                  >
                    <Copy className="w-3.5 h-3.5" />
                    Copy
                  </button>
                  <button
                    onClick={() => handleSaveAsCaseNote(briefResult.output, "Diagnostic Brief")}
                    disabled={loading}
                    className="p-1.5 rounded border border-border bg-muted/30 hover:bg-muted text-xs text-muted-foreground hover:text-foreground inline-flex items-center gap-1"
                    title="Save to Case Notes"
                  >
                    <FileText className="w-3.5 h-3.5" />
                    Save Note
                  </button>
                </div>
              </div>

              <div className="text-xs text-foreground whitespace-pre-wrap leading-relaxed font-sans">
                {briefResult.output}
              </div>

              <div className="text-[11px] text-muted-foreground italic border-t border-border pt-3">
                {briefResult.disclaimer}
              </div>
            </div>
          ) : (
            <div className="rounded-xl border border-dashed border-border p-8 text-center text-muted-foreground text-xs space-y-2">
              <Sparkles className="w-8 h-8 mx-auto text-purple-400/50" />
              <p>No case brief generated yet for student {studentRef}.</p>
              <p className="text-[11px]">Click "Generate Case Brief" to synthesize academic indicators and regulatory context.</p>
            </div>
          )}
        </div>
      )}

      {/* Sub-tab 2: Outreach Message Draft */}
      {activeSubTab === "outreach" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h5 className="text-sm font-semibold">Empathetic Advisor Outreach Draft</h5>
              <p className="text-xs text-muted-foreground">
                Generates a supportive, non-accusatory message tailored to check-in scheduling.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <select
                value={outreachChannel}
                onChange={(e) => setOutreachChannel(e.target.value)}
                className="px-2.5 py-1.5 rounded-lg border border-border bg-card text-xs"
              >
                <option value="email">Formal Email</option>
                <option value="portal">Student Portal Notification</option>
                <option value="sms">Brief SMS Check-In</option>
              </select>
              <button
                onClick={handleGenerateOutreach}
                disabled={loading}
                className="px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-purple-600 hover:bg-purple-700 text-white shadow-sm inline-flex items-center gap-1.5 disabled:opacity-50"
              >
                <Mail className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
                {outreachResult ? "Regenerate Draft" : "Draft Message"}
              </button>
            </div>
          </div>

          {outreachResult ? (
            <div className="rounded-xl border border-border bg-card p-5 space-y-4">
              <div className="flex items-center justify-between border-b border-border pb-3">
                <div className="flex items-center gap-2">
                  <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-blue-500/10 text-blue-400 border border-blue-500/20">
                    Channel: {outreachChannel.toUpperCase()}
                  </span>
                  <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-slate-500/10 text-slate-400 border border-slate-500/20">
                    {outreachResult.latency_ms}ms
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => copyToClipboard(outreachResult.output, "Outreach Draft")}
                    className="p-1.5 rounded border border-border bg-muted/30 hover:bg-muted text-xs text-muted-foreground hover:text-foreground inline-flex items-center gap-1"
                  >
                    <Copy className="w-3.5 h-3.5" />
                    Copy
                  </button>
                  <button
                    onClick={() => handleSaveAsCaseNote(outreachResult.output, "Outreach Draft")}
                    disabled={loading}
                    className="p-1.5 rounded border border-border bg-muted/30 hover:bg-muted text-xs text-muted-foreground hover:text-foreground inline-flex items-center gap-1"
                  >
                    <FileText className="w-3.5 h-3.5" />
                    Save Note
                  </button>
                </div>
              </div>

              <div className="text-xs text-foreground whitespace-pre-wrap leading-relaxed font-sans bg-muted/20 p-4 rounded-lg border border-border/50">
                {outreachResult.output}
              </div>

              <div className="text-[11px] text-muted-foreground italic border-t border-border pt-3">
                {outreachResult.disclaimer}
              </div>
            </div>
          ) : (
            <div className="rounded-xl border border-dashed border-border p-8 text-center text-muted-foreground text-xs space-y-2">
              <Mail className="w-8 h-8 mx-auto text-purple-400/50" />
              <p>No outreach message drafted yet.</p>
              <p className="text-[11px]">Select your preferred channel and click "Draft Message" to generate a draft.</p>
            </div>
          )}
        </div>
      )}

      {/* Sub-tab 3: Intervention Explainer */}
      {activeSubTab === "explain" && (
        <div className="space-y-4">
          <div>
            <h5 className="text-sm font-semibold">Intervention Rationale Explainer</h5>
            <p className="text-xs text-muted-foreground">
              Explains how a specific support option connects to the student's observed TreeSHAP risk factors.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={selectedIntervention}
              onChange={(e) => setSelectedIntervention(e.target.value)}
              className="flex-1 min-w-[260px] px-3 py-1.5 rounded-lg border border-border bg-card text-xs"
            >
              <option value="Targeted Academic Tutoring">Targeted Academic Tutoring (Curricular deficit)</option>
              <option value="Financial Aid Emergency Micro-Grant">Financial Aid Emergency Micro-Grant (Tuition debt relief)</option>
              <option value="Study Skills & Time Management Coaching">Study Skills & Time Management Coaching</option>
              <option value="Special Exam Season (Época Especial) Registration">Special Exam Season Registration (ECTS recovery)</option>
              <option value="Working-Student Schedule Accommodation">Working-Student Schedule Accommodation (Evening shift)</option>
            </select>
            <button
              onClick={handleExplainIntervention}
              disabled={loading}
              className="px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-purple-600 hover:bg-purple-700 text-white shadow-sm inline-flex items-center gap-1.5 disabled:opacity-50"
            >
              <Zap className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
              Explain Intervention
            </button>
          </div>

          {explainResult && (
            <div className="rounded-xl border border-border bg-card p-5 space-y-4">
              <div className="flex items-center justify-between border-b border-border pb-3">
                <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-purple-500/10 text-purple-400 border border-purple-500/20">
                  {selectedIntervention}
                </span>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => copyToClipboard(explainResult.output, "Intervention Rationale")}
                    className="p-1.5 rounded border border-border bg-muted/30 hover:bg-muted text-xs text-muted-foreground hover:text-foreground inline-flex items-center gap-1"
                  >
                    <Copy className="w-3.5 h-3.5" />
                    Copy
                  </button>
                  <button
                    onClick={() => handleSaveAsCaseNote(explainResult.output, `Rationale: ${selectedIntervention}`)}
                    disabled={loading}
                    className="p-1.5 rounded border border-border bg-muted/30 hover:bg-muted text-xs text-muted-foreground hover:text-foreground inline-flex items-center gap-1"
                  >
                    <FileText className="w-3.5 h-3.5" />
                    Save Note
                  </button>
                </div>
              </div>

              <div className="text-xs text-foreground whitespace-pre-wrap leading-relaxed font-sans">
                {explainResult.output}
              </div>

              <div className="text-[11px] text-muted-foreground italic border-t border-border pt-3">
                {explainResult.disclaimer}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Sub-tab 4: Case & Policy Q&A */}
      {activeSubTab === "qa" && (
        <div className="space-y-4">
          <div>
            <h5 className="text-sm font-semibold">Regulatory & Case Q&A</h5>
            <p className="text-xs text-muted-foreground">
              Ask policy questions regarding this student's case. Responses are strictly grounded in published university regulations.
            </p>
          </div>

          <div className="space-y-2">
            <div className="flex items-center gap-2">
              <input
                type="text"
                placeholder="Ask an advisor policy question (e.g., special season rules, tuition installment plans)..."
                value={qaQuestion}
                onChange={(e) => setQaQuestion(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && handleAskQuestion()}
                className="flex-1 px-3 py-2 rounded-lg border border-border bg-card text-xs focus:ring-1 focus:ring-purple-500"
              />
              <button
                onClick={() => handleAskQuestion()}
                disabled={loading || !qaQuestion.trim()}
                className="px-4 py-2 rounded-lg text-xs font-semibold bg-purple-600 hover:bg-purple-700 text-white shadow-sm inline-flex items-center gap-1.5 disabled:opacity-50"
              >
                <Send className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
                Ask Policy Engine
              </button>
            </div>

            {/* Quick Prompt Chips */}
            <div className="flex flex-wrap items-center gap-1.5 pt-1">
              <span className="text-[11px] text-muted-foreground">Quick queries:</span>
              {[
                "What are the academic probation credit thresholds?",
                "What is the tuition arrears grace period and penalty relief?",
                "How does a working-student qualify for attendance exemptions?",
                "When is a student eligible for the Special Exam Season?",
              ].map((query, idx) => (
                <button
                  key={idx}
                  onClick={() => handleAskQuestion(query)}
                  className="px-2 py-0.5 rounded text-[11px] border border-border bg-muted/40 hover:bg-muted text-muted-foreground hover:text-foreground transition-colors"
                >
                  {query}
                </button>
              ))}
            </div>
          </div>

          {qaResult && (
            <div className="rounded-xl border border-border bg-card p-5 space-y-4">
              <div className="flex items-center justify-between border-b border-border pb-3">
                <span className="text-xs font-semibold text-purple-400">
                  Grounded Advisory Response
                </span>
                <button
                  onClick={() => copyToClipboard(qaResult.output, "Q&A Answer")}
                  className="p-1.5 rounded border border-border bg-muted/30 hover:bg-muted text-xs text-muted-foreground hover:text-foreground inline-flex items-center gap-1"
                >
                  <Copy className="w-3.5 h-3.5" />
                  Copy
                </button>
              </div>

              <div className="text-xs text-foreground whitespace-pre-wrap leading-relaxed font-sans">
                {qaResult.output}
              </div>

              <div className="text-[11px] text-muted-foreground italic border-t border-border pt-3">
                {qaResult.disclaimer}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Sub-tab 5: Audit History Log */}
      {activeSubTab === "audit" && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h5 className="text-sm font-semibold">GenAI Execution Audit Trail</h5>
              <p className="text-xs text-muted-foreground">
                Cryptographic audit trail of all prompts, outputs, latency measurements, and validation checks.
              </p>
            </div>
            <button
              onClick={loadAuditHistory}
              disabled={auditLoading}
              className="p-1.5 rounded border border-border bg-card hover:bg-muted text-xs inline-flex items-center gap-1"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${auditLoading ? "animate-spin" : ""}`} />
              Refresh
            </button>
          </div>

          {auditLoading ? (
            <div className="text-center py-6 text-xs text-muted-foreground">Loading audit log...</div>
          ) : auditRuns.length === 0 ? (
            <div className="rounded-xl border border-dashed border-border p-8 text-center text-muted-foreground text-xs">
              No GenAI executions logged yet for student {studentRef}.
            </div>
          ) : (
            <div className="space-y-3">
              {auditRuns.map((run) => (
                <div key={run.id} className="rounded-lg border border-border bg-card p-3 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <div className="flex items-center gap-2">
                      <span className="font-mono font-semibold">Run #{run.id}</span>
                      <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-purple-500/10 text-purple-400 border border-purple-500/20">
                        {run.task_type}
                      </span>
                      {run.validation_passed ? (
                        <span className="px-1.5 py-0.5 rounded text-[10px] bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                          Validated
                        </span>
                      ) : (
                        <span className="px-1.5 py-0.5 rounded text-[10px] bg-red-500/10 text-red-400 border border-red-500/20">
                          Validation Flagged
                        </span>
                      )}
                      {run.is_fallback && (
                        <span className="px-1.5 py-0.5 rounded text-[10px] bg-amber-500/10 text-amber-400 border border-amber-500/20">
                          Fallback
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-3 text-muted-foreground text-[11px]">
                      <span>{run.latency_ms}ms</span>
                      <span>{new Date(run.created_at).toLocaleString()}</span>
                    </div>
                  </div>

                  <div className="text-[11px] font-mono text-muted-foreground truncate">
                    Prompt SHA-256: {run.prompt_hash}
                  </div>

                  <div className="text-xs text-foreground bg-muted/20 p-2.5 rounded border border-border/40 font-mono text-[11px] max-h-24 overflow-y-auto">
                    {run.output_text}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
        </>
      )}
    </div>
  );
}
