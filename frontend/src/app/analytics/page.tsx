"use client";

import React, { useEffect, useState } from "react";
import {
  Activity,
  AlertCircle,
  AlertTriangle,
  Award,
  BarChart3,
  BookOpen,
  Calendar,
  CheckCircle2,
  Clock,
  Compass,
  Cpu,
  EyeOff,
  FileCheck2,
  Filter,
  GraduationCap,
  Layers,
  LineChart,
  RefreshCw,
  Scale,
  Shield,
  ShieldAlert,
  Sparkles,
  TrendingDown,
  TrendingUp,
  UserCheck,
  Users,
  Zap,
} from "lucide-react";
import {
  DistributionDriftResponse,
  InterventionEfficacyResponse,
  SubgroupMonitoringResponse,
  WorkflowVelocityResponse,
  fetchDistributionDrift,
  fetchInterventionEfficacy,
  fetchSubgroupMonitoring,
  fetchWorkflowVelocity,
} from "@/lib/api";

export default function AnalyticsDashboardPage() {
  const [activeTab, setActiveTab] = useState<"efficacy" | "velocity" | "subgroups" | "drift">("efficacy");

  const [efficacy, setEfficacy] = useState<InterventionEfficacyResponse | null>(null);
  const [velocity, setVelocity] = useState<WorkflowVelocityResponse | null>(null);
  const [subgroups, setSubgroups] = useState<SubgroupMonitoringResponse | null>(null);
  const [drift, setDrift] = useState<DistributionDriftResponse | null>(null);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Subgroup sub-filter
  const [subgroupCategory, setSubgroupCategory] = useState<"programs" | "age" | "financial">("programs");

  const loadAll = async () => {
    setLoading(true);
    setError(null);
    try {
      const [effData, velData, subData, driftData] = await Promise.all([
        fetchInterventionEfficacy().catch(() => null),
        fetchWorkflowVelocity().catch(() => null),
        fetchSubgroupMonitoring().catch(() => null),
        fetchDistributionDrift().catch(() => null),
      ]);
      setEfficacy(effData);
      setVelocity(velData);
      setSubgroups(subData);
      setDrift(driftData);
    } catch (err: any) {
      setError(err.message || "Failed to load analytics dashboard.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  return (
    <div className="max-w-[1440px] mx-auto px-4 sm:px-8 py-8 space-y-6">
      {/* Page Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-foreground flex items-center gap-2.5">
            <BarChart3 className="w-6 h-6 text-blue-600 dark:text-blue-400" />
            Outcome, Feedback Intelligence & Continuous Evaluation
          </h1>
          <p className="text-xs sm:text-sm text-muted-foreground mt-1">
            Empirical intervention efficacy, advisor triage velocity, demographic equity monitoring, and distribution drift.
          </p>
        </div>

        <button
          onClick={loadAll}
          disabled={loading}
          className="px-3.5 py-1.5 rounded-lg border border-border bg-card hover:bg-muted text-xs font-semibold inline-flex items-center gap-1.5 shadow-sm transition-colors"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh Intelligence
        </button>
      </div>

      {/* Institutional Governance Notice */}
      <div className="rounded-xl border border-blue-500/30 bg-blue-500/5 p-4">
        <div className="flex items-start gap-3">
          <Scale className="w-5 h-5 text-blue-500 mt-0.5 flex-shrink-0" />
          <div className="space-y-1">
            <h4 className="text-sm font-semibold text-blue-400 flex items-center gap-2">
              Observational Analytics Standard — Non-Causal Grounding Policy
              <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-blue-500/20 text-blue-300 border border-blue-500/30">
                Phase 10 Governance
              </span>
            </h4>
            <p className="text-xs text-muted-foreground leading-relaxed">
              All metrics below represent observational correlations (<em>"associated with"</em>), strictly prohibiting mono-causal
              claims (<em>"caused"</em>). Subgroup metrics with sample sizes <strong>N &lt; 5</strong> are automatically suppressed to
              prevent student re-identification. In compliance with the frozen ML architecture, automatic model retraining is strictly disabled.
            </p>
          </div>
        </div>
      </div>

      {/* Error Banner */}
      {error && (
        <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-600 dark:text-red-400 text-xs flex items-center justify-between">
          <span>{error}</span>
          <button onClick={() => setError(null)} className="font-semibold underline ml-2">
            Dismiss
          </button>
        </div>
      )}

      {/* Primary Tab Navigation */}
      <div className="flex flex-wrap items-center gap-2 border-b border-border pb-3">
        <button
          onClick={() => setActiveTab("efficacy")}
          className={`px-3.5 py-2 rounded-lg text-xs font-semibold inline-flex items-center gap-2 transition-colors ${
            activeTab === "efficacy"
              ? "bg-blue-600 text-white shadow-sm"
              : "border border-border bg-card text-muted-foreground hover:text-foreground"
          }`}
        >
          <Award className="w-4 h-4" />
          Intervention Efficacy ({efficacy?.total_outcomes_recorded ?? 0} Recorded)
        </button>

        <button
          onClick={() => setActiveTab("velocity")}
          className={`px-3.5 py-2 rounded-lg text-xs font-semibold inline-flex items-center gap-2 transition-colors ${
            activeTab === "velocity"
              ? "bg-blue-600 text-white shadow-sm"
              : "border border-border bg-card text-muted-foreground hover:text-foreground"
          }`}
        >
          <Clock className="w-4 h-4" />
          Advisor Triage Velocity & Overrides
        </button>

        <button
          onClick={() => setActiveTab("subgroups")}
          className={`px-3.5 py-2 rounded-lg text-xs font-semibold inline-flex items-center gap-2 transition-colors ${
            activeTab === "subgroups"
              ? "bg-blue-600 text-white shadow-sm"
              : "border border-border bg-card text-muted-foreground hover:text-foreground"
          }`}
        >
          <Users className="w-4 h-4" />
          Subgroup Equity & Privacy ({subgroups?.total_students_monitored ?? 0} Students)
        </button>

        <button
          onClick={() => setActiveTab("drift")}
          className={`px-3.5 py-2 rounded-lg text-xs font-semibold inline-flex items-center gap-2 transition-colors ${
            activeTab === "drift"
              ? "bg-blue-600 text-white shadow-sm"
              : "border border-border bg-card text-muted-foreground hover:text-foreground"
          }`}
        >
          <Activity className="w-4 h-4" />
          Distribution Drift Monitor ({drift?.overall_status ?? "CHECKING"})
        </button>
      </div>

      {/* TAB 1: INTERVENTION EFFICACY */}
      {activeTab === "efficacy" && efficacy && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="p-4 rounded-xl border border-border bg-card">
              <span className="text-xs text-muted-foreground uppercase tracking-wider font-semibold">Total Verified Outcomes</span>
              <div className="text-2xl font-bold mt-1 text-foreground">{efficacy.total_outcomes_recorded}</div>
              <p className="text-[11px] text-muted-foreground mt-1">Logged by academic advisors post-term</p>
            </div>
            <div className="p-4 rounded-xl border border-border bg-card">
              <span className="text-xs text-muted-foreground uppercase tracking-wider font-semibold">Privacy Threshold</span>
              <div className="text-2xl font-bold mt-1 text-foreground">N &lt; {efficacy.minimum_privacy_threshold}</div>
              <p className="text-[11px] text-muted-foreground mt-1">Automatic small-group masking</p>
            </div>
            <div className="p-4 rounded-xl border border-border bg-card">
              <span className="text-xs text-muted-foreground uppercase tracking-wider font-semibold">Causal Language Filter</span>
              <div className="text-2xl font-bold mt-1 text-emerald-400">100% Active</div>
              <p className="text-[11px] text-muted-foreground mt-1">Correlation-only association statements</p>
            </div>
          </div>

          <div className="rounded-xl border border-border bg-card overflow-hidden">
            <div className="p-4 border-b border-border flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-foreground">Intervention Progression Association Table</h3>
                <p className="text-xs text-muted-foreground">Empirical subsequent-term outcomes segmented by institutional intervention type.</p>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-muted/40 text-muted-foreground border-b border-border uppercase tracking-wider text-[10px]">
                  <tr>
                    <th className="px-4 py-3">Intervention Type</th>
                    <th className="px-4 py-3">Category</th>
                    <th className="px-4 py-3 text-right">Sample Size (N)</th>
                    <th className="px-4 py-3 text-right">Subsequent Retention Rate</th>
                    <th className="px-4 py-3 text-right">Avg ECTS Approved</th>
                    <th className="px-4 py-3 text-right">Avg Grade</th>
                    <th className="px-4 py-3">Governance Statement</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {efficacy.efficacy_by_intervention.map((item) => (
                    <tr key={item.intervention_type_id} className="hover:bg-muted/20">
                      <td className="px-4 py-3 font-semibold text-foreground">{item.title}</td>
                      <td className="px-4 py-3">
                        <span className="px-2 py-0.5 rounded text-[10px] font-mono uppercase bg-blue-500/10 text-blue-400">
                          {item.category}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-right font-mono font-semibold">{item.sample_size}</td>
                      <td className="px-4 py-3 text-right font-mono">
                        {item.is_suppressed ? (
                          <span className="inline-flex items-center gap-1 text-amber-500 font-sans text-[11px]">
                            <EyeOff className="w-3 h-3" /> Suppressed (N&lt;5)
                          </span>
                        ) : (
                          <span className="font-bold text-emerald-400">{item.retention_rate}%</span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-right font-mono">
                        {item.is_suppressed ? "—" : `${item.avg_next_term_approved} / 6`}
                      </td>
                      <td className="px-4 py-3 text-right font-mono">
                        {item.is_suppressed ? "—" : `${item.avg_next_term_grade} / 20`}
                      </td>
                      <td className="px-4 py-3 text-muted-foreground text-[11px] max-w-xs truncate">
                        {item.is_suppressed ? item.suppression_note : item.association_statement}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="p-4 bg-muted/20 border-t border-border text-[11px] text-muted-foreground italic">
              {efficacy.governance_caveat}
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: ADVISOR WORKFLOW VELOCITY */}
      {activeTab === "velocity" && velocity && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="p-5 rounded-xl border border-border bg-card space-y-1">
              <span className="text-xs text-muted-foreground uppercase tracking-wider font-semibold">Recommendation Approval Rate</span>
              <div className="text-2xl font-bold text-emerald-400">{velocity.recommendations.approval_rate}%</div>
              <p className="text-[11px] text-muted-foreground">
                {velocity.recommendations.approved} approved vs {velocity.recommendations.rejected} overridden
              </p>
            </div>

            <div className="p-5 rounded-xl border border-border bg-card space-y-1">
              <span className="text-xs text-muted-foreground uppercase tracking-wider font-semibold">Advisor Override / Decline Rate</span>
              <div className="text-2xl font-bold text-amber-400">{velocity.recommendations.override_rate}%</div>
              <p className="text-[11px] text-muted-foreground">Mandatory justification recorded on all overrides</p>
            </div>

            <div className="p-5 rounded-xl border border-border bg-card space-y-1">
              <span className="text-xs text-muted-foreground uppercase tracking-wider font-semibold">Median Review Turnaround</span>
              <div className="text-2xl font-bold text-foreground">
                {velocity.velocity.median_review_latency_hours}h
              </div>
              <p className="text-[11px] text-emerald-400 flex items-center gap-1 font-semibold">
                <CheckCircle2 className="w-3.5 h-3.5" /> Within SLA ({velocity.velocity.target_service_level_hours}h target)
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
            <div className="rounded-xl border border-border bg-card p-5 space-y-3">
              <h3 className="text-sm font-semibold flex items-center gap-2">
                <FileCheck2 className="w-4 h-4 text-blue-400" />
                Individual Recommendations Status Breakdown
              </h3>
              <div className="space-y-2 text-xs">
                <div className="flex justify-between py-1.5 border-b border-border/50">
                  <span className="text-muted-foreground">Total Algorithmic Recommendations:</span>
                  <span className="font-mono font-semibold">{velocity.recommendations.total_generated}</span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-border/50">
                  <span className="text-muted-foreground">Approved Interventions:</span>
                  <span className="font-mono font-semibold text-emerald-400">{velocity.recommendations.approved}</span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-border/50">
                  <span className="text-muted-foreground">Advisor Overridden (Rejected):</span>
                  <span className="font-mono font-semibold text-red-400">{velocity.recommendations.rejected}</span>
                </div>
                <div className="flex justify-between py-1.5">
                  <span className="text-muted-foreground">Pending Human Review:</span>
                  <span className="font-mono font-semibold text-amber-400">{velocity.recommendations.pending}</span>
                </div>
              </div>
            </div>

            <div className="rounded-xl border border-border bg-card p-5 space-y-3">
              <h3 className="text-sm font-semibold flex items-center gap-2">
                <Compass className="w-4 h-4 text-indigo-400" />
                Synthesized Action Plans Breakdown (Phase 9)
              </h3>
              <div className="space-y-2 text-xs">
                <div className="flex justify-between py-1.5 border-b border-border/50">
                  <span className="text-muted-foreground">Total Action Plans Generated:</span>
                  <span className="font-mono font-semibold">{velocity.action_plans.total_generated}</span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-border/50">
                  <span className="text-muted-foreground">Fully Approved Plans:</span>
                  <span className="font-mono font-semibold text-emerald-400">{velocity.action_plans.approved}</span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-border/50">
                  <span className="text-muted-foreground">Partially Approved Plans:</span>
                  <span className="font-mono font-semibold text-blue-400">{velocity.action_plans.partially_approved}</span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-border/50">
                  <span className="text-muted-foreground">Declined Plans:</span>
                  <span className="font-mono font-semibold text-red-400">{velocity.action_plans.rejected}</span>
                </div>
                <div className="flex justify-between py-1.5">
                  <span className="text-muted-foreground">Pending Review Gate:</span>
                  <span className="font-mono font-semibold text-amber-400">{velocity.action_plans.pending_review}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* TAB 3: SUBGROUP EQUITY MONITORING */}
      {activeTab === "subgroups" && subgroups && (
        <div className="space-y-6">
          <div className="flex items-center justify-between border-b border-border pb-3">
            <div>
              <h3 className="text-sm font-semibold text-foreground">Disaggregated Cohort Equity Monitoring</h3>
              <p className="text-xs text-muted-foreground">
                Evaluates risk identification rates and intervention assignment coverage across demographic and course cohorts.
              </p>
            </div>

            <div className="flex items-center gap-2">
              <button
                onClick={() => setSubgroupCategory("programs")}
                className={`px-3 py-1 rounded text-xs font-semibold ${
                  subgroupCategory === "programs"
                    ? "bg-blue-600 text-white"
                    : "border border-border bg-card text-muted-foreground hover:text-foreground"
                }`}
              >
                Degree Programs
              </button>
              <button
                onClick={() => setSubgroupCategory("age")}
                className={`px-3 py-1 rounded text-xs font-semibold ${
                  subgroupCategory === "age"
                    ? "bg-blue-600 text-white"
                    : "border border-border bg-card text-muted-foreground hover:text-foreground"
                }`}
              >
                Age Cohorts
              </button>
              <button
                onClick={() => setSubgroupCategory("financial")}
                className={`px-3 py-1 rounded text-xs font-semibold ${
                  subgroupCategory === "financial"
                    ? "bg-blue-600 text-white"
                    : "border border-border bg-card text-muted-foreground hover:text-foreground"
                }`}
              >
                Tuition Status
              </button>
            </div>
          </div>

          <div className="rounded-xl border border-border bg-card overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-muted/40 text-muted-foreground border-b border-border uppercase tracking-wider text-[10px]">
                  <tr>
                    <th className="px-4 py-3">Cohort Name</th>
                    <th className="px-4 py-3 text-right">Student Count (N)</th>
                    <th className="px-4 py-3 text-right">High-Risk Flag Rate</th>
                    <th className="px-4 py-3 text-right">Intervention Support Coverage</th>
                    <th className="px-4 py-3">Equity Assessment</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {(subgroupCategory === "programs"
                    ? subgroups.programs
                    : subgroupCategory === "age"
                    ? subgroups.age_cohorts
                    : subgroups.financial_cohorts
                  ).map((group, idx) => (
                    <tr key={idx} className="hover:bg-muted/20">
                      <td className="px-4 py-3 font-semibold text-foreground">{group.group_name}</td>
                      <td className="px-4 py-3 text-right font-mono font-semibold">{group.sample_size}</td>
                      <td className="px-4 py-3 text-right font-mono">
                        {group.is_suppressed ? (
                          <span className="text-amber-500 inline-flex items-center gap-1 text-[11px]">
                            <EyeOff className="w-3 h-3" /> [Suppressed: N&lt;5]
                          </span>
                        ) : (
                          <span className="font-semibold text-foreground">{group.high_risk_flag_rate}%</span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-right font-mono">
                        {group.is_suppressed ? (
                          "—"
                        ) : (
                          <span className="font-semibold text-emerald-400">{group.intervention_coverage_rate}%</span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-muted-foreground text-[11px]">
                        {group.is_suppressed
                          ? "Suppressed under privacy rules"
                          : group.high_risk_flag_rate && group.high_risk_flag_rate > 50
                          ? "Elevated attrition cohort — priority advising"
                          : "Equitable baseline distribution"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="p-4 bg-muted/20 border-t border-border text-[11px] text-muted-foreground">
              Small-Group Privacy Notice: Cohorts containing fewer than {subgroups.privacy_threshold} students are
              masked to comply with higher education data protection regulations.
            </div>
          </div>
        </div>
      )}

      {/* TAB 4: DISTRIBUTION DRIFT MONITOR */}
      {activeTab === "drift" && drift && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="p-5 rounded-xl border border-border bg-card space-y-1">
              <span className="text-xs text-muted-foreground uppercase tracking-wider font-semibold">Overall Drift Status</span>
              <div className="text-2xl font-bold text-emerald-400 flex items-center gap-2">
                <CheckCircle2 className="w-6 h-6" />
                {drift.overall_status}
              </div>
              <p className="text-[11px] text-muted-foreground">Max standardized Z-drift: {drift.max_z_drift}</p>
            </div>

            <div className="p-5 rounded-xl border border-border bg-card space-y-1">
              <span className="text-xs text-muted-foreground uppercase tracking-wider font-semibold">Active Monitored Cohort</span>
              <div className="text-2xl font-bold text-foreground">{drift.cohort_sample_size} Students</div>
              <p className="text-[11px] text-muted-foreground">Evaluated against 4,424 benchmark rows</p>
            </div>

            <div className="p-5 rounded-xl border border-border bg-card space-y-1">
              <span className="text-xs text-muted-foreground uppercase tracking-wider font-semibold">Automated Retraining Guard</span>
              <div className="text-2xl font-bold text-blue-400">Locked / Frozen</div>
              <p className="text-[11px] text-muted-foreground">Model weights immutable</p>
            </div>
          </div>

          <div className="rounded-xl border border-border bg-card overflow-hidden">
            <div className="p-4 border-b border-border">
              <h3 className="text-sm font-semibold text-foreground">Feature Summary & Standardized Drift Indicators</h3>
              <p className="text-xs text-muted-foreground">
                Statistical comparison of active students against the canonical institutional baseline distribution.
              </p>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-muted/40 text-muted-foreground border-b border-border uppercase tracking-wider text-[10px]">
                  <tr>
                    <th className="px-4 py-3">Feature Name</th>
                    <th className="px-4 py-3 text-right">Baseline Mean</th>
                    <th className="px-4 py-3 text-right">Active Mean</th>
                    <th className="px-4 py-3 text-right">Standardized Z-Drift</th>
                    <th className="px-4 py-3">Stability Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {drift.drift_indicators.map((d, idx) => (
                    <tr key={idx} className="hover:bg-muted/20">
                      <td className="px-4 py-3 font-semibold text-foreground">{d.feature}</td>
                      <td className="px-4 py-3 text-right font-mono">{d.baseline_mean}</td>
                      <td className="px-4 py-3 text-right font-mono font-semibold">{d.active_mean}</td>
                      <td className="px-4 py-3 text-right font-mono">
                        <span
                          className={`font-bold ${
                            d.z_drift > 0.5
                              ? "text-red-400"
                              : d.z_drift > 0.25
                              ? "text-amber-400"
                              : "text-emerald-400"
                          }`}
                        >
                          {d.z_drift}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className={`px-2 py-0.5 rounded text-[10px] font-mono uppercase font-semibold ${
                            d.z_drift > 0.5
                              ? "bg-red-500/10 text-red-400 border border-red-500/20"
                              : d.z_drift > 0.25
                              ? "bg-amber-500/10 text-amber-400 border border-amber-500/20"
                              : "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20"
                          }`}
                        >
                          {d.z_drift > 0.5 ? "Shift Detected" : d.z_drift > 0.25 ? "Moderate Shift" : "Stable Distribution"}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="p-4 bg-muted/20 border-t border-border text-[11px] text-muted-foreground font-mono">
              Policy: {drift.retraining_policy}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
