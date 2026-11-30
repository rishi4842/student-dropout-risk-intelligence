"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  AlertTriangle,
  Award,
  BookOpen,
  Calendar,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock,
  Compass,
  FileCheck2,
  FileText,
  HelpCircle,
  ListChecks,
  Lock,
  Play,
  RefreshCw,
  Shield,
  ShieldAlert,
  Sparkles,
  UserCheck,
  XCircle,
} from "lucide-react";
import {
  ActionPlanDetail,
  ActionPlanItem,
  AgentRunDetail,
  fetchAgentRunTrace,
  fetchStudentActionPlans,
  prepareStudentActionPlan,
  reviewActionPlan,
} from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

interface Props {
  studentId: number;
  studentRef: string;
  riskTier: string;
  onInterventionsChanged?: () => void;
}

export function ActionPlanPanel({
  studentId,
  studentRef,
  riskTier,
  onInterventionsChanged,
}: Props) {
  const { user, isLoading: authLoading } = useAuth();
  const [plans, setPlans] = useState<ActionPlanDetail[]>([]);
  const [loading, setLoading] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Active review form state
  const [reviewingPlanId, setReviewingPlanId] = useState<number | null>(null);
  const [justificationNote, setJustificationNote] = useState<string>("");
  const [itemStatuses, setItemStatuses] = useState<{ [itemId: number]: "approved" | "rejected" }>({});

  // Active step trace state
  const [viewingTraceRunId, setViewingTraceRunId] = useState<number | null>(null);
  const [traceData, setTraceData] = useState<AgentRunDetail | null>(null);
  const [traceLoading, setTraceLoading] = useState(false);

  const loadPlans = async () => {
    if (!user) return;
    setLoading(true);
    setError(null);
    try {
      const data = await fetchStudentActionPlans(studentId);
      setPlans(data || []);
    } catch (err: any) {
      setError(err.message || "Failed to load action plans.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (studentId && user) {
      loadPlans();
    }
  }, [studentId, user]);

  const handlePreparePlan = async () => {
    setActionLoading(true);
    setError(null);
    try {
      await prepareStudentActionPlan(studentId);
      setSuccessMsg("Agent successfully generated 8-step Action Plan draft awaiting your review!");
      await loadPlans();
      setTimeout(() => setSuccessMsg(null), 4000);
    } catch (err: any) {
      setError(err.message || "Failed to prepare action plan.");
    } finally {
      setActionLoading(false);
    }
  };

  const openReviewModal = (plan: ActionPlanDetail) => {
    setReviewingPlanId(plan.id);
    setJustificationNote("");
    const initialStatuses: { [itemId: number]: "approved" | "rejected" } = {};
    plan.items.forEach((it) => {
      initialStatuses[it.item_id] = "approved";
    });
    setItemStatuses(initialStatuses);
  };

  const handleReviewSubmit = async (overallDecision: "approved" | "partially_approved" | "rejected") => {
    if (!reviewingPlanId) return;
    if (justificationNote.trim().length < 5) {
      setError("Justification note must be at least 5 characters.");
      return;
    }
    setActionLoading(true);
    setError(null);
    try {
      const itemDecisions = Object.entries(itemStatuses).map(([itemIdStr, status]) => ({
        item_id: Number(itemIdStr),
        status,
        note: justificationNote,
      }));

      await reviewActionPlan(reviewingPlanId, overallDecision, justificationNote, itemDecisions);
      setSuccessMsg(
        overallDecision === "rejected"
          ? "Action plan declined with justification."
          : "Action plan approved! Verified interventions created in planned state."
      );
      setReviewingPlanId(null);
      await loadPlans();
      if (onInterventionsChanged) onInterventionsChanged();
      setTimeout(() => setSuccessMsg(null), 4000);
    } catch (err: any) {
      setError(err.message || "Failed to submit review.");
    } finally {
      setActionLoading(false);
    }
  };

  const handleViewTrace = async (runId: number) => {
    setViewingTraceRunId(runId);
    setTraceLoading(true);
    try {
      const trace = await fetchAgentRunTrace(runId);
      setTraceData(trace);
    } catch (err: any) {
      setError(err.message || "Failed to load run trace.");
    } finally {
      setTraceLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Institutional Safeguard Banner */}
      <div className="rounded-xl border border-indigo-500/30 bg-indigo-500/5 p-4">
        <div className="flex items-start gap-3">
          <Compass className="w-5 h-5 text-indigo-400 mt-0.5 flex-shrink-0" />
          <div className="space-y-1">
            <h4 className="text-sm font-semibold text-indigo-300 flex items-center gap-2">
              Controlled Multi-Step Agent Orchestrator — Human Review Gate
              <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
                GOVERNANCE VERIFIED · 8-STEP SEQUENCER
              </span>
            </h4>
            <p className="text-xs text-muted-foreground leading-relaxed">
              The agent runs an audited 8-step deterministic sequence: loading student context, reading stored predictions,
              filtering SHAP factors, querying published policies, checking catalogue eligibility, and drafting an Action Plan.
              <strong> The agent has no write permissions to activate interventions autonomously.</strong> All items remain pending until
              authorized advisor review with mandatory justification.
            </p>
          </div>
        </div>
      </div>

      {!user && !authLoading ? (
        <div className="rounded-xl border border-dashed border-border bg-card/50 p-8 text-center space-y-4">
          <div className="w-12 h-12 rounded-full bg-indigo-500/10 text-indigo-500 flex items-center justify-center mx-auto">
            <Lock className="w-6 h-6" />
          </div>
          <div className="space-y-1">
            <h4 className="text-sm font-semibold text-foreground">Advisor Authentication Required</h4>
            <p className="text-xs text-muted-foreground max-w-md mx-auto">
              Synthesizing automated action plans, verifying 8-step sequencer traces, and authorizing interventions require an active advisor session.
            </p>
          </div>
          <Link
            href="/login"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold bg-indigo-600 hover:bg-indigo-700 text-white shadow-sm transition"
          >
            Sign In as Advisor to Review Plans
          </Link>
        </div>
      ) : (
        <>
          {/* Notifications */}
          {error && (
            <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-600 dark:text-red-400 text-xs flex items-center justify-between">
              <span>{error}</span>
              <button onClick={() => setError(null)} className="font-semibold underline ml-2">
                Dismiss
              </button>
            </div>
          )}

          {successMsg && (
            <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-emerald-600 dark:text-emerald-400 text-xs flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4" />
              <span>{successMsg}</span>
            </div>
          )}

          {/* Header Actions */}
          <div className="flex flex-wrap items-center justify-between gap-4 border-b border-border pb-3">
            <div>
              <h4 className="text-sm font-semibold flex items-center gap-2">
                <ListChecks className="w-4 h-4 text-indigo-400" />
                Synthesized Action Plans ({plans.length})
              </h4>
              <p className="text-xs text-muted-foreground">
                Multi-step intervention packages compiled from predictive signals and institutional rules.
              </p>
            </div>

            <div className="flex items-center gap-2">
              <button
                onClick={loadPlans}
                disabled={loading}
                className="p-1.5 rounded border border-border bg-card hover:bg-muted text-xs inline-flex items-center gap-1"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
                Sync
              </button>
              <button
                onClick={handlePreparePlan}
                disabled={actionLoading}
                className="px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-indigo-600 hover:bg-indigo-700 text-white shadow-sm inline-flex items-center gap-1.5 disabled:opacity-50"
              >
                <Play className={`w-3.5 h-3.5 ${actionLoading ? "animate-spin" : ""}`} />
                {actionLoading ? "Executing 8 Steps..." : "Run Agent: Prepare Action Plan"}
              </button>
            </div>
          </div>

          {/* Plans List */}
          {loading ? (
            <div className="text-center py-10 text-xs text-muted-foreground">Loading action plans...</div>
          ) : plans.length === 0 ? (
            <div className="rounded-xl border border-dashed border-border p-10 text-center text-muted-foreground text-xs space-y-3">
              <Compass className="w-10 h-10 mx-auto text-indigo-400/50" />
              <p className="font-semibold text-foreground">No Action Plans Generated Yet</p>
              <p className="text-[11px] max-w-md mx-auto">
                Click "Run Agent: Prepare Action Plan" to trigger the multi-step sequencer. The agent will analyze TreeSHAP
                factors, evaluate catalogue eligibility, link policy citations, and present a draft for your review.
              </p>
            </div>
          ) : (
            <div className="space-y-6">
          {plans.map((plan) => (
            <div key={plan.id} className="rounded-xl border border-border bg-card p-5 space-y-4">
              {/* Plan Header */}
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-3">
                <div className="flex items-center gap-2">
                  <span className="font-bold text-sm">Action Plan #{plan.id}</span>
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-semibold uppercase ${
                      plan.status === "pending_review"
                        ? "bg-amber-500/10 text-amber-500 border border-amber-500/20"
                        : plan.status === "approved"
                        ? "bg-emerald-500/10 text-emerald-500 border border-emerald-500/20"
                        : plan.status === "partially_approved"
                        ? "bg-blue-500/10 text-blue-500 border border-blue-500/20"
                        : "bg-red-500/10 text-red-500 border border-red-500/20"
                    }`}
                  >
                    {plan.status.replace("_", " ")}
                  </span>
                  <span className="text-[11px] text-muted-foreground">
                    Created: {new Date(plan.created_at).toLocaleString()}
                  </span>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    onClick={() => handleViewTrace(plan.agent_run_id)}
                    className="px-2.5 py-1 rounded text-xs border border-border bg-muted/40 hover:bg-muted text-muted-foreground hover:text-foreground inline-flex items-center gap-1"
                  >
                    <Clock className="w-3.5 h-3.5" />
                    Inspect 8-Step Trace
                  </button>

                  {plan.status === "pending_review" && (
                    <button
                      onClick={() => openReviewModal(plan)}
                      className="px-3 py-1 rounded-lg text-xs font-semibold bg-indigo-600 hover:bg-indigo-700 text-white shadow-sm inline-flex items-center gap-1.5"
                    >
                      <FileCheck2 className="w-3.5 h-3.5" />
                      Advisor Review Gate
                    </button>
                  )}
                </div>
              </div>

              {/* Summary */}
              <p className="text-xs text-foreground leading-relaxed bg-muted/20 p-3 rounded-lg border border-border/50">
                {plan.summary}
              </p>

              {/* Proposed Items Table / List */}
              <div className="space-y-2">
                <h5 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
                  Proposed Intervention Items ({plan.items.length})
                </h5>

                <div className="grid grid-cols-1 gap-2.5">
                  {plan.items.map((item) => (
                    <div
                      key={item.item_id}
                      className="rounded-lg border border-border/70 bg-background/50 p-3.5 space-y-2"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="space-y-0.5">
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="font-semibold text-xs text-foreground">
                              {item.item_id}. {item.intervention_title}
                            </span>
                            <span className="px-1.5 py-0.2 rounded text-[10px] font-mono uppercase bg-blue-500/10 text-blue-400">
                              {item.category}
                            </span>
                            <span
                              className={`px-1.5 py-0.2 rounded text-[10px] font-mono uppercase ${
                                item.priority === "high"
                                  ? "bg-red-500/10 text-red-400"
                                  : "bg-slate-500/10 text-slate-400"
                              }`}
                            >
                              {item.priority} Priority
                            </span>
                            <span className="text-[11px] text-muted-foreground">
                              ({item.default_duration_weeks} weeks)
                            </span>
                          </div>
                          <p className="text-xs text-muted-foreground">{item.rationale}</p>
                        </div>

                        <span
                          className={`px-2 py-0.5 rounded text-[10px] font-semibold shrink-0 ${
                            item.status === "approved"
                              ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20"
                              : item.status === "rejected"
                              ? "bg-red-500/10 text-red-400 border border-red-500/20"
                              : "bg-amber-500/10 text-amber-400 border border-amber-500/20"
                          }`}
                        >
                          {item.status.toUpperCase()}
                        </span>
                      </div>

                      <div className="text-[11px] text-indigo-400 font-mono bg-indigo-500/5 px-2.5 py-1 rounded border border-indigo-500/20 flex items-center gap-1.5">
                        <BookOpen className="w-3 h-3 flex-shrink-0" />
                        <span className="truncate">{item.policy_grounding}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Review Audit Detail if Reviewed */}
              {plan.status !== "pending_review" && (
                <div className="border-t border-border pt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
                  <div className="flex items-center gap-2">
                    <UserCheck className="w-3.5 h-3.5 text-emerald-400" />
                    <span>
                      Reviewed by Staff ID #{plan.reviewer_user_id} on{" "}
                      {plan.reviewed_at ? new Date(plan.reviewed_at).toLocaleString() : "N/A"}
                    </span>
                  </div>
                  {plan.review_notes && (
                    <div className="italic text-foreground">
                      Justification: "{plan.review_notes}"
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* =========================================================================
          MODAL 1: ADVISOR REVIEW DECISION GATE
         ========================================================================= */}
      {reviewingPlanId && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-card border border-border rounded-xl shadow-2xl max-w-xl w-full p-6 space-y-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-start justify-between border-b border-border pb-3">
              <div>
                <h3 className="text-base font-bold text-foreground flex items-center gap-2">
                  <FileCheck2 className="w-5 h-5 text-indigo-400" />
                  Advisor Review Gate: Action Plan #{reviewingPlanId}
                </h3>
                <p className="text-xs text-muted-foreground mt-0.5">
                  Approve, selectively modify, or decline proposed interventions. Approved items will create active
                  intervention tracking records.
                </p>
              </div>
              <button
                onClick={() => setReviewingPlanId(null)}
                className="text-muted-foreground hover:text-foreground p-1"
              >
                ✕
              </button>
            </div>

            {/* Individual Item Toggles */}
            <div className="space-y-3">
              <h5 className="text-xs font-semibold text-foreground">Itemized Approval Decisions:</h5>
              {plans
                .find((p) => p.id === reviewingPlanId)
                ?.items.map((item) => (
                  <div
                    key={item.item_id}
                    className="flex items-center justify-between gap-3 p-3 rounded-lg border border-border bg-muted/20 text-xs"
                  >
                    <div>
                      <div className="font-semibold text-foreground">{item.intervention_title}</div>
                      <div className="text-[11px] text-muted-foreground">{item.category} • {item.default_duration_weeks} weeks</div>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() =>
                          setItemStatuses((prev) => ({ ...prev, [item.item_id]: "approved" }))
                        }
                        className={`px-2.5 py-1 rounded text-xs font-semibold transition-colors ${
                          itemStatuses[item.item_id] === "approved"
                            ? "bg-emerald-600 text-white"
                            : "border border-border bg-card text-muted-foreground hover:text-foreground"
                        }`}
                      >
                        Approve
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          setItemStatuses((prev) => ({ ...prev, [item.item_id]: "rejected" }))
                        }
                        className={`px-2.5 py-1 rounded text-xs font-semibold transition-colors ${
                          itemStatuses[item.item_id] === "rejected"
                            ? "bg-red-600 text-white"
                            : "border border-border bg-card text-muted-foreground hover:text-foreground"
                        }`}
                      >
                        Reject
                      </button>
                    </div>
                  </div>
                ))}
            </div>

            {/* Mandatory Justification Note */}
            <div>
              <label className="block text-xs font-semibold text-foreground mb-1">
                Mandatory Institutional Justification Note (min 5 characters) *
              </label>
              <textarea
                rows={3}
                required
                value={justificationNote}
                onChange={(e) => setJustificationNote(e.target.value)}
                placeholder="State educational justification for approving or declining these proposed interventions..."
                className="w-full px-3 py-2 rounded-lg border border-border bg-background text-xs focus:ring-1 focus:ring-indigo-500"
              />
            </div>

            {/* Review Decision Buttons */}
            <div className="flex items-center justify-end gap-2 pt-3 border-t border-border">
              <button
                type="button"
                onClick={() => setReviewingPlanId(null)}
                className="px-3.5 py-2 rounded-lg border border-border bg-card text-xs font-medium text-foreground hover:bg-muted"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={actionLoading || justificationNote.trim().length < 5}
                onClick={() => handleReviewSubmit("rejected")}
                className="px-3.5 py-2 rounded-lg bg-red-600/10 hover:bg-red-600/20 text-red-500 text-xs font-semibold border border-red-500/30 disabled:opacity-50"
              >
                Reject Plan
              </button>
              <button
                type="button"
                disabled={actionLoading || justificationNote.trim().length < 5}
                onClick={() => {
                  const anyRejected = Object.values(itemStatuses).includes("rejected");
                  const allRejected = Object.values(itemStatuses).every((s) => s === "rejected");
                  const dec = allRejected ? "rejected" : anyRejected ? "partially_approved" : "approved";
                  handleReviewSubmit(dec);
                }}
                className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold shadow-sm disabled:opacity-50"
              >
                {actionLoading ? "Submitting..." : "Sign & Authorize Interventions"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* =========================================================================
          MODAL 2: 8-STEP AGENT EXECUTION TRACE
         ========================================================================= */}
      {viewingTraceRunId && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-card border border-border rounded-xl shadow-2xl max-w-2xl w-full p-6 space-y-4 max-h-[85vh] overflow-y-auto">
            <div className="flex items-start justify-between border-b border-border pb-3">
              <div>
                <h3 className="text-base font-bold text-foreground flex items-center gap-2">
                  <Compass className="w-5 h-5 text-indigo-400" />
                  Agent Execution Trace: Run #{viewingTraceRunId}
                </h3>
                <p className="text-xs text-muted-foreground mt-0.5">
                  Complete 8-step deterministic audit trace with inputs and intermediate outputs.
                </p>
              </div>
              <button
                onClick={() => setViewingTraceRunId(null)}
                className="text-muted-foreground hover:text-foreground p-1"
              >
                ✕
              </button>
            </div>

            {traceLoading ? (
              <div className="text-center py-8 text-xs text-muted-foreground">Loading trace...</div>
            ) : traceData ? (
              <div className="space-y-3">
                <div className="flex items-center justify-between text-xs text-muted-foreground bg-muted/20 p-2.5 rounded-lg border border-border/50">
                  <span>Status: <strong className="text-emerald-400 uppercase">{traceData.status}</strong></span>
                  <span>Total Steps: <strong>{traceData.total_steps}/8</strong></span>
                  <span>Started: {new Date(traceData.started_at).toLocaleTimeString()}</span>
                </div>

                <div className="space-y-2">
                  {traceData.steps.map((step) => (
                    <div
                      key={step.id}
                      className="rounded-lg border border-border bg-background p-3 space-y-1.5 text-xs"
                    >
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <span className="w-5 h-5 rounded-full bg-indigo-500/10 text-indigo-400 flex items-center justify-center font-bold text-[11px]">
                            {step.step_number}
                          </span>
                          <span className="font-semibold text-foreground font-mono">{step.step_name}</span>
                        </div>
                        <span className="px-1.5 py-0.2 rounded text-[10px] font-mono bg-emerald-500/10 text-emerald-400">
                          {step.status}
                        </span>
                      </div>

                      <div className="text-[11px] text-muted-foreground bg-muted/30 p-2 rounded border border-border/40 font-mono">
                        {step.input_summary}
                      </div>

                      <div className="text-[10px] text-muted-foreground font-mono truncate">
                        Output: {step.output_summary}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ) : null}
          </div>
        </div>
      )}
        </>
      )}
    </div>
  );
}
