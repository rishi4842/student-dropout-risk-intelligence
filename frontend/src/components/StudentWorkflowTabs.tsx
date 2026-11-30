"use client";

import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  Award,
  BookOpen,
  Calendar,
  CheckCircle2,
  Clock,
  Compass,
  FileText,
  Lock,
  Plus,
  RefreshCw,
  Search,
  Shield,
  Sparkles,
  UserCheck,
  XCircle,
} from "lucide-react";
import {
  CaseNote,
  Intervention,
  InterventionType,
  PolicyCitationItem,
  Recommendation,
  assignManualIntervention,
  createCaseNote,
  fetchInterventionTypes,
  fetchStudentCaseNotes,
  fetchStudentInterventions,
  fetchStudentRecommendations,
  generateStudentRecommendations,
  recordInterventionOutcome,
  searchKnowledgePolicies,
  submitRecommendationReview,
} from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { AIAdvisorPanel } from "./AIAdvisorPanel";
import { ActionPlanPanel } from "./ActionPlanPanel";

interface Props {
  studentId: number;
  studentRef: string;
  riskTier: string;
}

export function StudentWorkflowTabs({ studentId, studentRef, riskTier }: Props) {
  const { user } = useAuth();
  const [activeTab, setActiveTab] = useState<"recommendations" | "interventions" | "notes" | "policies" | "ai_assistant" | "action_plans">("recommendations");

  // State
  const [recommendations, setRecommendations] = useState<Recommendation[]>([]);
  const [interventions, setInterventions] = useState<Intervention[]>([]);
  const [caseNotes, setCaseNotes] = useState<CaseNote[]>([]);
  const [catalogue, setCatalogue] = useState<InterventionType[]>([]);
  const [loading, setLoading] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Policy Retrieval State
  const [policyCitations, setPolicyCitations] = useState<PolicyCitationItem[]>([]);
  const [policyQuery, setPolicyQuery] = useState("");
  const [policyLoading, setPolicyLoading] = useState(false);

  // Review Modal State
  const [reviewModal, setReviewModal] = useState<{
    open: boolean;
    recommendation: Recommendation | null;
    decision: "approved" | "rejected";
    note: string;
  }>({
    open: false,
    recommendation: null,
    decision: "approved",
    note: "",
  });

  // Assign Intervention Modal State
  const [assignModal, setAssignModal] = useState<{
    open: boolean;
    typeId: number;
    notes: string;
  }>({
    open: false,
    typeId: 0,
    notes: "",
  });

  // Outcome Modal State
  const [outcomeModal, setOutcomeModal] = useState<{
    open: boolean;
    interventionId: number;
    retainedStatus: "retained" | "dropped_out" | "graduated";
    enrolled: number;
    approved: number;
    grade: number;
    notes: string;
  }>({
    open: false,
    interventionId: 0,
    retainedStatus: "retained",
    enrolled: 6,
    approved: 6,
    grade: 14.0,
    notes: "",
  });

  // New Note State
  const [newNote, setNewNote] = useState<{
    title: string;
    content: string;
    isConfidential: boolean;
  }>({
    title: "",
    content: "",
    isConfidential: false,
  });

  const loadAll = async () => {
    if (!studentId || !user) return;
    setLoading(true);
    setError(null);
    try {
      const [recs, invs, notes, types] = await Promise.all([
        fetchStudentRecommendations(studentId).catch(() => []),
        fetchStudentInterventions(studentId).catch(() => []),
        fetchStudentCaseNotes(studentId).catch(() => []),
        fetchInterventionTypes().catch(() => []),
      ]);
      setRecommendations(recs);
      setInterventions(invs);
      setCaseNotes(notes);
      setCatalogue(types);
      if (types.length > 0 && assignModal.typeId === 0) {
        setAssignModal((prev) => ({ ...prev, typeId: types[0].id }));
      }
    } catch (err: any) {
      setError(err.message || "Failed to load workflow data.");
    } finally {
      setLoading(false);
    }
  };

  const loadPolicies = async (queryText?: string) => {
    const q = queryText || (riskTier === "High" ? "academic probation minimum credits tutoring" : "tuition payment relief and degree progression");
    try {
      setPolicyLoading(true);
      const res = await searchKnowledgePolicies(q, undefined, 4);
      setPolicyCitations(res.citations || []);
    } catch {
      setPolicyCitations([]);
    } finally {
      setPolicyLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
    loadPolicies();
  }, [studentId, riskTier, user]);

  const handleGenerateProposals = async () => {
    setActionLoading(true);
    setError(null);
    try {
      const recs = await generateStudentRecommendations(studentId);
      setRecommendations(recs);
    } catch (err: any) {
      setError(err.message || "Failed to generate recommendations.");
    } finally {
      setActionLoading(false);
    }
  };

  const handleReviewSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!reviewModal.recommendation) return;
    if (reviewModal.note.trim().length < 5) {
      setError("Mandatory justification note must be at least 5 characters.");
      return;
    }
    setActionLoading(true);
    setError(null);
    try {
      await submitRecommendationReview(
        reviewModal.recommendation.id,
        reviewModal.decision,
        reviewModal.note
      );
      setReviewModal({ open: false, recommendation: null, decision: "approved", note: "" });
      await loadAll();
    } catch (err: any) {
      setError(err.message || "Failed to record review decision.");
    } finally {
      setActionLoading(false);
    }
  };

  const handleAssignSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!assignModal.typeId) return;
    setActionLoading(true);
    setError(null);
    try {
      await assignManualIntervention(studentId, assignModal.typeId, assignModal.notes);
      setAssignModal({ open: false, typeId: catalogue[0]?.id || 0, notes: "" });
      await loadAll();
    } catch (err: any) {
      setError(err.message || "Failed to assign intervention.");
    } finally {
      setActionLoading(false);
    }
  };

  const handleOutcomeSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!outcomeModal.interventionId) return;
    setActionLoading(true);
    setError(null);
    try {
      await recordInterventionOutcome(outcomeModal.interventionId, {
        retained_status: outcomeModal.retainedStatus,
        next_term_enrolled: Number(outcomeModal.enrolled),
        next_term_approved: Number(outcomeModal.approved),
        next_term_grade: Number(outcomeModal.grade),
        evaluation_notes: outcomeModal.notes,
      });
      setOutcomeModal({
        open: false,
        interventionId: 0,
        retainedStatus: "retained",
        enrolled: 6,
        approved: 6,
        grade: 14.0,
        notes: "",
      });
      await loadAll();
    } catch (err: any) {
      setError(err.message || "Failed to record intervention outcome.");
    } finally {
      setActionLoading(false);
    }
  };

  const handleAddNoteSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newNote.content.trim()) return;
    setActionLoading(true);
    setError(null);
    try {
      await createCaseNote(
        studentId,
        newNote.content,
        newNote.title || undefined,
        newNote.isConfidential
      );
      setNewNote({ title: "", content: "", isConfidential: false });
      await loadAll();
    } catch (err: any) {
      setError(err.message || "Failed to record case note.");
    } finally {
      setActionLoading(false);
    }
  };

  const isAdvisorOrAdmin = user?.role === "advisor" || user?.role === "admin";
  const isCounselorOrAdmin = user?.role === "counselor" || user?.role === "admin";

  return (
    <div className="space-y-6">
      {/* Institutional Governance Banner */}
      <div className="p-3.5 rounded-xl border border-border bg-card flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
        <div className="flex items-start sm:items-center gap-2.5">
          <Shield className="w-4 h-4 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5 sm:mt-0" />
          <span className="text-muted-foreground leading-relaxed">
            <strong className="text-foreground">Human-in-the-Loop Decision Support:</strong> AI diagnostic briefs and multi-step action plans are advisory drafts. Formal interventions require explicit written advisor authorization.
          </span>
        </div>
        <span className="self-start sm:self-auto px-2.5 py-1 rounded-full text-[10px] font-bold uppercase tracking-wider bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800 shrink-0">
          Advisor Review Gate Active
        </span>
      </div>

      {/* Workflow Navigation Sub-tabs */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-border pb-3">
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => setActiveTab("action_plans")}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold inline-flex items-center gap-1.5 transition-colors ${activeTab === "action_plans"
              ? "bg-indigo-600 text-white shadow-sm"
              : "border border-border bg-card text-muted-foreground hover:text-foreground"
              }`}
          >
            <Compass className="w-3.5 h-3.5" />
            AI Action Plans
          </button>

          <button
            onClick={() => setActiveTab("ai_assistant")}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold inline-flex items-center gap-1.5 transition-colors ${activeTab === "ai_assistant"
              ? "bg-purple-600 text-white shadow-sm"
              : "border border-border bg-card text-muted-foreground hover:text-foreground"
              }`}
          >
            <Sparkles className="w-3.5 h-3.5 text-purple-400" />
            AI Advisor Assistant
          </button>

          <button
            onClick={() => setActiveTab("interventions")}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold inline-flex items-center gap-1.5 transition-colors ${activeTab === "interventions"
              ? "bg-blue-600 text-white shadow-sm"
              : "border border-border bg-card text-muted-foreground hover:text-foreground"
              }`}
          >
            <CheckCircle2 className="w-3.5 h-3.5" />
            Authorized Interventions ({interventions.length})
          </button>

          <button
            onClick={() => setActiveTab("recommendations")}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold inline-flex items-center gap-1.5 transition-colors ${activeTab === "recommendations"
              ? "bg-blue-600 text-white shadow-sm"
              : "border border-border bg-card text-muted-foreground hover:text-foreground"
              }`}
          >
            <Clock className="w-3.5 h-3.5" />
            Rule Recommendations ({recommendations.length})
          </button>

          <button
            onClick={() => setActiveTab("policies")}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold inline-flex items-center gap-1.5 transition-colors ${activeTab === "policies"
              ? "bg-blue-600 text-white shadow-sm"
              : "border border-border bg-card text-muted-foreground hover:text-foreground"
              }`}
          >
            <BookOpen className="w-3.5 h-3.5" />
            Policy Citations ({policyCitations.length})
          </button>

          <button
            onClick={() => setActiveTab("notes")}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold inline-flex items-center gap-1.5 transition-colors ${activeTab === "notes"
              ? "bg-blue-600 text-white shadow-sm"
              : "border border-border bg-card text-muted-foreground hover:text-foreground"
              }`}
          >
            <FileText className="w-3.5 h-3.5" />
            Case Notes ({caseNotes.length})
          </button>
        </div>

        <button
          onClick={loadAll}
          disabled={loading}
          className="inline-flex items-center gap-1.5 px-2.5 py-1 text-xs rounded border border-border bg-card hover:bg-muted text-muted-foreground hover:text-foreground transition-colors"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
          Sync State
        </button>
      </div>

      {/* Global Error Banner */}
      {error && (
        <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-600 dark:text-red-400 text-xs flex items-center justify-between">
          <span>{error}</span>
          <button onClick={() => setError(null)} className="font-semibold underline ml-2">
            Dismiss
          </button>
        </div>
      )}

      {/* =========================================================================
          TAB 1: RECOMMENDATIONS & HUMAN-IN-THE-LOOP REVIEW
         ========================================================================= */}
      {activeTab === "recommendations" && (
        <div className="space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-4 rounded-xl border border-border bg-card">
            <div>
              <h3 className="text-sm font-semibold text-foreground">Algorithmic Recommendation Engine</h3>
              <p className="text-xs text-muted-foreground">
                Deterministic rule engine maps SHAP risk drivers and academic/financial indicators to approved institutional interventions. All outputs require human advisor review before execution.
              </p>
            </div>
            {isAdvisorOrAdmin && (
              <button
                onClick={handleGenerateProposals}
                disabled={actionLoading}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium transition-colors shrink-0 shadow-sm disabled:opacity-50"
              >
                <Sparkles className="w-3.5 h-3.5" />
                {actionLoading ? "Evaluating..." : "Generate Recommendations"}
              </button>
            )}
          </div>

          {recommendations.length === 0 ? (
            <div className="p-10 rounded-xl border border-dashed border-border text-center">
              <Clock className="w-8 h-8 text-muted-foreground mx-auto mb-2 opacity-50" />
              <div className="text-sm font-medium text-foreground">No Recommendations on File</div>
              <p className="text-xs text-muted-foreground mt-1 max-w-sm mx-auto">
                Click &ldquo;Generate Recommendations&rdquo; to evaluate the student against deterministic retention rules.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {recommendations.map((rec) => {
                const isPending = rec.status === "pending";
                const isApproved = rec.status === "approved";

                return (
                  <div
                    key={rec.id}
                    className="p-4 rounded-xl border border-border bg-card space-y-3 hover:border-border/80 transition-colors"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-sm text-foreground">
                          {rec.intervention_title || "Proposed Intervention"}
                        </span>
                        <span className="px-2 py-0.5 rounded text-[10px] font-semibold uppercase tracking-wider bg-muted text-muted-foreground border border-border">
                          {rec.intervention_category || "Academic"}
                        </span>
                        <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-blue-50 text-blue-700 dark:bg-blue-950 dark:text-blue-300 border border-blue-200 dark:border-blue-800">
                          Source: {rec.source === "rule_engine" ? "Rule Engine (Deterministic)" : "Staff Referral"}
                        </span>
                      </div>

                      <div className="flex items-center gap-2">
                        {isPending ? (
                          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300 border border-amber-200 dark:border-amber-800">
                            <Clock className="w-3 h-3" />
                            Pending Advisor Review
                          </span>
                        ) : isApproved ? (
                          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800">
                            <CheckCircle2 className="w-3 h-3" />
                            Approved
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-300 border border-red-200 dark:border-red-800">
                            <XCircle className="w-3 h-3" />
                            Rejected
                          </span>
                        )}
                      </div>
                    </div>

                    <p className="text-xs text-foreground bg-muted/40 p-2.5 rounded-lg border border-border/60">
                      <strong>Diagnostic Rationale:</strong> {rec.rationale}
                    </p>

                    {/* Review decision details if already reviewed */}
                    {rec.review && (
                      <div className="text-xs p-3 rounded-lg bg-card border border-border flex items-start gap-2.5">
                        <UserCheck className="w-4 h-4 text-blue-600 mt-0.5 shrink-0" />
                        <div className="space-y-1">
                          <div className="font-semibold text-foreground">
                            Advisor Decision: {rec.review.decision.toUpperCase()} (Staff ID #{rec.review.reviewer_user_id})
                          </div>
                          <div className="text-muted-foreground">{rec.review.justification_note}</div>
                          <div className="text-[10px] text-muted-foreground">
                            Reviewed at: {new Date(rec.review.reviewed_at).toLocaleString()}
                          </div>
                        </div>
                      </div>
                    )}

                    {/* Pending Action Buttons */}
                    {isPending && isAdvisorOrAdmin && (
                      <div className="flex items-center justify-end gap-2 pt-2 border-t border-border">
                        <button
                          onClick={() =>
                            setReviewModal({
                              open: true,
                              recommendation: rec,
                              decision: "rejected",
                              note: "",
                            })
                          }
                          className="px-3 py-1.5 rounded-lg border border-border bg-card hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950/40 text-xs font-medium transition-colors"
                        >
                          Reject with Note
                        </button>
                        <button
                          onClick={() =>
                            setReviewModal({
                              open: true,
                              recommendation: rec,
                              decision: "approved",
                              note: "",
                            })
                          }
                          className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-medium transition-colors shadow-sm"
                        >
                          Approve Intervention
                        </button>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* =========================================================================
          TAB 2: INTERVENTIONS & OUTCOME TRACKING
         ========================================================================= */}
      {activeTab === "interventions" && (
        <div className="space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-4 rounded-xl border border-border bg-card">
            <div>
              <h3 className="text-sm font-semibold text-foreground">Active & Historical Student Interventions</h3>
              <p className="text-xs text-muted-foreground">
                Approved interventions track ongoing support initiatives. Record subsequent-term academic and retention outcomes to measure effectiveness.
              </p>
            </div>
            {isAdvisorOrAdmin && (
              <button
                onClick={() => setAssignModal((prev) => ({ ...prev, open: true }))}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium transition-colors shrink-0 shadow-sm"
              >
                <Plus className="w-3.5 h-3.5" />
                Assign Manual Intervention
              </button>
            )}
          </div>

          {interventions.length === 0 ? (
            <div className="p-10 rounded-xl border border-dashed border-border text-center">
              <CheckCircle2 className="w-8 h-8 text-muted-foreground mx-auto mb-2 opacity-50" />
              <div className="text-sm font-medium text-foreground">No Interventions Assigned</div>
              <p className="text-xs text-muted-foreground mt-1 max-w-sm mx-auto">
                Approve an algorithmic recommendation or manually assign an intervention from the institutional catalogue.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {interventions.map((inv) => {
                const isCompleted = inv.status === "completed";

                return (
                  <div
                    key={inv.id}
                    className="p-4 rounded-xl border border-border bg-card space-y-3 hover:border-border/80 transition-colors"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-sm text-foreground">
                          {inv.intervention_type_title || "Student Intervention"}
                        </span>
                        <span className="px-2 py-0.5 rounded text-[10px] font-semibold uppercase tracking-wider bg-muted text-muted-foreground border border-border">
                          {inv.intervention_type_category || "Support"}
                        </span>
                        <span className="text-xs text-muted-foreground flex items-center gap-1">
                          <Calendar className="w-3.5 h-3.5" />
                          Started: {new Date(inv.start_date).toLocaleDateString()}
                        </span>
                      </div>

                      <div className="flex items-center gap-2">
                        <span
                          className={`inline-flex px-2.5 py-0.5 rounded-full text-xs font-medium border ${isCompleted
                            ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300 border-emerald-200"
                            : "bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300 border-blue-200"
                            }`}
                        >
                          Status: {inv.status.toUpperCase()}
                        </span>
                      </div>
                    </div>

                    {inv.notes && (
                      <p className="text-xs text-muted-foreground bg-muted/30 p-2.5 rounded-lg border border-border/50">
                        <strong>Advisor Notes:</strong> {inv.notes}
                      </p>
                    )}

                    {/* Outcome Card if completed */}
                    {inv.outcome ? (
                      <div className="p-3 rounded-lg bg-emerald-50/50 dark:bg-emerald-950/20 border border-emerald-200 dark:border-emerald-800 space-y-2">
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-bold text-emerald-700 dark:text-emerald-300 flex items-center gap-1.5">
                            <Award className="w-4 h-4" />
                            Retention Outcome Verified: {inv.outcome.retained_status.toUpperCase()}
                          </span>
                          <span className="text-[11px] text-muted-foreground">
                            Recorded: {new Date(inv.outcome.recorded_at).toLocaleDateString()}
                          </span>
                        </div>
                        <div className="grid grid-cols-3 gap-2 text-xs pt-1 border-t border-emerald-200/50 dark:border-emerald-800/50">
                          <div>
                            <span className="text-muted-foreground block text-[10px]">Enrolled Units</span>
                            <span className="font-semibold text-foreground">{inv.outcome.next_term_enrolled}</span>
                          </div>
                          <div>
                            <span className="text-muted-foreground block text-[10px]">Approved Units</span>
                            <span className="font-semibold text-emerald-600 dark:text-emerald-400">
                              {inv.outcome.next_term_approved}
                            </span>
                          </div>
                          <div>
                            <span className="text-muted-foreground block text-[10px]">Average Grade</span>
                            <span className="font-semibold text-foreground">
                              {inv.outcome.next_term_grade.toFixed(1)} / 20
                            </span>
                          </div>
                        </div>
                        {inv.outcome.evaluation_notes && (
                          <p className="text-xs text-muted-foreground italic mt-1">
                            &ldquo;{inv.outcome.evaluation_notes}&rdquo;
                          </p>
                        )}
                      </div>
                    ) : (
                      isAdvisorOrAdmin && (
                        <div className="flex justify-end pt-2 border-t border-border">
                          <button
                            onClick={() =>
                              setOutcomeModal({
                                open: true,
                                interventionId: inv.id,
                                retainedStatus: "retained",
                                enrolled: 6,
                                approved: 6,
                                grade: 14.0,
                                notes: "",
                              })
                            }
                            className="px-3 py-1.5 rounded-lg border border-border bg-card hover:bg-muted text-xs font-medium text-foreground transition-colors inline-flex items-center gap-1.5"
                          >
                            <Award className="w-3.5 h-3.5 text-blue-600" />
                            Record Subsequent Term Outcome
                          </button>
                        </div>
                      )
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* =========================================================================
          TAB 3: ADVISORY & CONFIDENTIAL CASE NOTES
         ========================================================================= */}
      {activeTab === "notes" && (
        <div className="space-y-4">
          {/* Note Input Box */}
          <div className="p-4 rounded-xl border border-border bg-card space-y-3">
            <h3 className="text-sm font-semibold text-foreground">Add Longitudinal Advisory Case Note</h3>
            <form onSubmit={handleAddNoteSubmit} className="space-y-3">
              <div>
                <input
                  type="text"
                  placeholder="Note Title / Meeting Subject (optional)..."
                  value={newNote.title}
                  onChange={(e) => setNewNote({ ...newNote, title: e.target.value })}
                  className="w-full px-3 py-1.5 text-xs rounded-lg border border-border bg-background focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
              <div>
                <textarea
                  required
                  rows={3}
                  placeholder="Record advising conversation, support plan details, or behavioral observations..."
                  value={newNote.content}
                  onChange={(e) => setNewNote({ ...newNote, content: e.target.value })}
                  className="w-full p-3 text-xs rounded-lg border border-border bg-background focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>

              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-1">
                {isCounselorOrAdmin ? (
                  <label className="flex items-center gap-2 text-xs text-muted-foreground cursor-pointer">
                    <input
                      type="checkbox"
                      checked={newNote.isConfidential}
                      onChange={(e) => setNewNote({ ...newNote, isConfidential: e.target.checked })}
                      className="rounded border-border text-purple-600 focus:ring-purple-500"
                    />
                    <span className="flex items-center gap-1 text-purple-600 dark:text-purple-400 font-medium">
                      <Lock className="w-3.5 h-3.5" />
                      Confidential Counseling Note (Restricted to Counselors & Admins)
                    </span>
                  </label>
                ) : (
                  <div className="text-[11px] text-muted-foreground flex items-center gap-1">
                    <Shield className="w-3.5 h-3.5" />
                    Standard academic advising note (visible across caseload)
                  </div>
                )}

                <button
                  type="submit"
                  disabled={actionLoading}
                  className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium transition-colors shadow-sm disabled:opacity-50"
                >
                  {actionLoading ? "Saving..." : "Save Case Note"}
                </button>
              </div>
            </form>
          </div>

          {/* Notes List */}
          {caseNotes.length === 0 ? (
            <div className="p-8 rounded-xl border border-dashed border-border text-center text-xs text-muted-foreground">
              No advisory notes recorded yet for this student.
            </div>
          ) : (
            <div className="space-y-3">
              {caseNotes.map((note) => (
                <div
                  key={note.id}
                  className={`p-4 rounded-xl border transition-colors ${note.is_confidential
                    ? "border-purple-200 dark:border-purple-900 bg-purple-50/40 dark:bg-purple-950/20"
                    : "border-border bg-card"
                    }`}
                >
                  <div className="flex items-center justify-between mb-2">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-xs text-foreground">
                        {note.title || "Advisory Check-in"}
                      </span>
                      {note.is_confidential && (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-semibold bg-purple-100 text-purple-800 dark:bg-purple-900/60 dark:text-purple-300">
                          <Lock className="w-3 h-3" />
                          Confidential
                        </span>
                      )}
                    </div>
                    <div className="text-[11px] text-muted-foreground">
                      {note.author_username ? `By ${note.author_username} · ` : ""}
                      {new Date(note.created_at).toLocaleString()}
                    </div>
                  </div>
                  <p className="text-xs text-foreground whitespace-pre-line leading-relaxed">{note.content}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* =========================================================================
          TAB 4: RAG POLICY CONTEXT & INSTITUTIONAL CITATIONS
         ========================================================================= */}
      {activeTab === "policies" && (
        <div className="space-y-4">
          <div className="p-4 rounded-xl border border-border bg-card space-y-3">
            <div>
              <h3 className="text-sm font-semibold text-foreground flex items-center gap-2">
                <BookOpen className="w-4 h-4 text-blue-500" />
                Institutional Regulatory Grounding (RAG Policy Citations)
              </h3>
              <p className="text-xs text-muted-foreground mt-0.5">
                Exact citations retrieved from published institutional policy documents to support advisor decision-making. No student PII is transmitted to the search engine.
              </p>
            </div>

            <div className="flex gap-2 pt-1">
              <div className="relative flex-1">
                <Search className="w-3.5 h-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
                <input
                  type="text"
                  value={policyQuery}
                  onChange={(e) => setPolicyQuery(e.target.value)}
                  placeholder="Search policy topic (e.g. tuition debt clearance, academic probation, tutoring criteria)..."
                  className="w-full pl-9 pr-3 py-1.5 text-xs rounded-lg border border-border bg-background text-foreground"
                />
              </div>
              <button
                onClick={() => loadPolicies(policyQuery)}
                disabled={policyLoading}
                className="px-3 py-1.5 text-xs font-semibold rounded-lg bg-blue-600 hover:bg-blue-700 text-white disabled:opacity-50 transition-colors"
              >
                {policyLoading ? "Retrieving..." : "Search Regulations"}
              </button>
            </div>
          </div>

          {policyLoading ? (
            <div className="text-center py-8 text-xs text-muted-foreground">Retrieving policy citations...</div>
          ) : policyCitations.length === 0 ? (
            <div className="p-6 rounded-xl border border-border bg-card text-center space-y-2">
              <AlertTriangle className="w-6 h-6 text-amber-500 mx-auto" />
              <p className="text-xs font-semibold text-foreground">No Institutional Policy Found</p>
              <p className="text-[11px] text-muted-foreground max-w-sm mx-auto">
                No published regulations cleared the minimum relevance threshold (0.35). Advisors must consult departmental leadership for novel exception cases.
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-3">
              {policyCitations.map((c) => (
                <div key={c.chunk_id} className="p-4 rounded-xl border border-border bg-card space-y-2.5">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex items-center gap-1.5 flex-wrap">
                        <span className="text-xs font-bold text-foreground">{c.document_title}</span>
                        <span className="text-[10px] px-1.5 py-0.5 rounded font-mono font-semibold bg-muted text-muted-foreground border border-border">
                          {c.version_tag}
                        </span>
                        <span className="text-[10px] px-1.5 py-0.5 rounded uppercase font-semibold bg-blue-500/10 text-blue-600 dark:text-blue-400">
                          {c.category}
                        </span>
                      </div>
                      <h4 className="text-xs font-semibold text-blue-600 dark:text-blue-400 mt-1">
                        {c.section_heading} {c.clause_number ? `(${c.clause_number})` : ""}
                      </h4>
                    </div>

                    <div className="text-right shrink-0">
                      <span className="px-2 py-0.5 rounded-full text-[11px] font-mono font-bold bg-emerald-500/15 text-emerald-600 dark:text-emerald-400">
                        {Math.round(c.relevance_score * 100)}% Match
                      </span>
                      <div className="text-[10px] text-muted-foreground mt-0.5">Eff: {c.effective_date}</div>
                    </div>
                  </div>

                  <div className="p-3 rounded-lg bg-muted/30 border border-border text-xs text-foreground font-mono leading-relaxed whitespace-pre-line">
                    {c.content}
                  </div>

                  <div className="flex items-center justify-between text-[10px] text-muted-foreground pt-0.5">
                    <span>Chunk Reference: #{c.chunk_id}</span>
                    <span className="text-[10px] text-amber-600 dark:text-amber-400 font-medium">
                      Synthetic Benchmark Regulation
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* =========================================================================
          TAB 5: GENAI ADVISOR ASSISTANT (PHASE 8)
         ========================================================================= */}
      {activeTab === "ai_assistant" && (
        <AIAdvisorPanel
          studentId={studentId}
          studentRef={studentRef}
          riskTier={riskTier}
          onNoteCreated={loadAll}
        />
      )}

      {/* =========================================================================
          TAB 6: CONTROLLED AGENT ACTION PLANS (PHASE 9)
         ========================================================================= */}
      {activeTab === "action_plans" && (
        <ActionPlanPanel
          studentId={studentId}
          studentRef={studentRef}
          riskTier={riskTier}
          onInterventionsChanged={loadAll}
        />
      )}

      {/* =========================================================================
          MODAL 1: HUMAN-IN-THE-LOOP REVIEW DECISION
         ========================================================================= */}
      {reviewModal.open && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-card border border-border rounded-xl shadow-xl max-w-lg w-full p-6 space-y-4">
            <h3 className="text-base font-bold text-foreground">
              {reviewModal.decision === "approved" ? "Approve Intervention" : "Reject Recommendation"}
            </h3>
            <p className="text-xs text-muted-foreground">
              Institutional policy requires an authorized advisor justification note before any intervention takes effect or is declined.
            </p>

            <div className="p-3 rounded-lg bg-muted/50 border border-border text-xs space-y-1">
              <div className="font-semibold text-foreground">
                {reviewModal.recommendation?.intervention_title}
              </div>
              <div className="text-muted-foreground">{reviewModal.recommendation?.rationale}</div>
            </div>

            <form onSubmit={handleReviewSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-foreground mb-1">
                  Mandatory Justification Note (min 5 characters) *
                </label>
                <textarea
                  required
                  rows={3}
                  value={reviewModal.note}
                  onChange={(e) => setReviewModal({ ...reviewModal, note: e.target.value })}
                  placeholder="e.g. Reviewed midterm metrics with student. Proceeding with structured remediation plan."
                  className="w-full p-2.5 text-xs rounded-lg border border-border bg-background focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-2 border-t border-border">
                <button
                  type="button"
                  onClick={() => setReviewModal({ open: false, recommendation: null, decision: "approved", note: "" })}
                  className="px-3.5 py-2 rounded-lg border border-border bg-card text-xs font-medium text-foreground hover:bg-muted"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={actionLoading || reviewModal.note.trim().length < 5}
                  className={`px-4 py-2 rounded-lg text-white text-xs font-medium transition-colors shadow-sm disabled:opacity-50 ${reviewModal.decision === "approved"
                    ? "bg-emerald-600 hover:bg-emerald-700"
                    : "bg-red-600 hover:bg-red-700"
                    }`}
                >
                  {actionLoading ? "Submitting..." : `Confirm ${reviewModal.decision.toUpperCase()}`}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* =========================================================================
          MODAL 2: ASSIGN MANUAL INTERVENTION
         ========================================================================= */}
      {assignModal.open && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-card border border-border rounded-xl shadow-xl max-w-lg w-full p-6 space-y-4">
            <h3 className="text-base font-bold text-foreground">Assign Manual Intervention</h3>
            <p className="text-xs text-muted-foreground">
              Select an intervention from the approved institutional catalogue to assign directly to this student.
            </p>

            <form onSubmit={handleAssignSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-foreground mb-1">
                  Approved Catalogue Intervention *
                </label>
                <select
                  value={assignModal.typeId}
                  onChange={(e) => setAssignModal({ ...assignModal, typeId: Number(e.target.value) })}
                  className="w-full p-2 text-xs rounded-lg border border-border bg-background"
                >
                  {catalogue.map((it) => (
                    <option key={it.id} value={it.id}>
                      {it.title} ({it.category.toUpperCase()} · {it.default_duration_weeks} wks)
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-foreground mb-1">
                  Assignment Notes & Instructions
                </label>
                <textarea
                  rows={3}
                  value={assignModal.notes}
                  onChange={(e) => setAssignModal({ ...assignModal, notes: e.target.value })}
                  placeholder="Detail the scope and timeline agreed with the student..."
                  className="w-full p-2.5 text-xs rounded-lg border border-border bg-background"
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-2 border-t border-border">
                <button
                  type="button"
                  onClick={() => setAssignModal({ open: false, typeId: catalogue[0]?.id || 0, notes: "" })}
                  className="px-3.5 py-2 rounded-lg border border-border bg-card text-xs font-medium text-foreground hover:bg-muted"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={actionLoading}
                  className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium shadow-sm disabled:opacity-50"
                >
                  {actionLoading ? "Assigning..." : "Assign Intervention"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* =========================================================================
          MODAL 3: RECORD SUBSEQUENT TERM OUTCOME
         ========================================================================= */}
      {outcomeModal.open && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-card border border-border rounded-xl shadow-xl max-w-lg w-full p-6 space-y-4">
            <h3 className="text-base font-bold text-foreground">Record Subsequent Term Outcome</h3>
            <p className="text-xs text-muted-foreground">
              Record subsequent semester matriculation status and academic units to measure the real-world impact of the completed intervention.
            </p>

            <form onSubmit={handleOutcomeSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-foreground mb-1">
                  Subsequent Term Retention Status *
                </label>
                <select
                  value={outcomeModal.retainedStatus}
                  onChange={(e) =>
                    setOutcomeModal({
                      ...outcomeModal,
                      retainedStatus: e.target.value as any,
                    })
                  }
                  className="w-full p-2 text-xs rounded-lg border border-border bg-background"
                >
                  <option value="retained">Retained (Active & Continuing)</option>
                  <option value="graduated">Graduated (Completed Degree)</option>
                  <option value="dropped_out">Dropped Out (Left Program)</option>
                </select>
              </div>

              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label className="block text-[11px] text-muted-foreground mb-1">Enrolled Units</label>
                  <input
                    type="number"
                    min={0}
                    max={100}
                    value={outcomeModal.enrolled}
                    onChange={(e) => setOutcomeModal({ ...outcomeModal, enrolled: Number(e.target.value) })}
                    className="w-full p-2 text-xs rounded border border-border bg-background font-mono"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-muted-foreground mb-1">Approved Units</label>
                  <input
                    type="number"
                    min={0}
                    max={100}
                    value={outcomeModal.approved}
                    onChange={(e) => setOutcomeModal({ ...outcomeModal, approved: Number(e.target.value) })}
                    className="w-full p-2 text-xs rounded border border-border bg-background font-mono"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-muted-foreground mb-1">Average Grade (0-20)</label>
                  <input
                    type="number"
                    min={0}
                    max={20}
                    step={0.5}
                    value={outcomeModal.grade}
                    onChange={(e) => setOutcomeModal({ ...outcomeModal, grade: Number(e.target.value) })}
                    className="w-full p-2 text-xs rounded border border-border bg-background font-mono"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-foreground mb-1">
                  Evaluation & Effectiveness Notes
                </label>
                <textarea
                  rows={2}
                  value={outcomeModal.notes}
                  onChange={(e) => setOutcomeModal({ ...outcomeModal, notes: e.target.value })}
                  placeholder="Note student response to intervention and continuing trajectory..."
                  className="w-full p-2.5 text-xs rounded-lg border border-border bg-background"
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-2 border-t border-border">
                <button
                  type="button"
                  onClick={() =>
                    setOutcomeModal({
                      open: false,
                      interventionId: 0,
                      retainedStatus: "retained",
                      enrolled: 6,
                      approved: 6,
                      grade: 14.0,
                      notes: "",
                    })
                  }
                  className="px-3.5 py-2 rounded-lg border border-border bg-card text-xs font-medium text-foreground hover:bg-muted"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={actionLoading}
                  className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-medium shadow-sm disabled:opacity-50"
                >
                  {actionLoading ? "Recording..." : "Save Verified Outcome"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
