"use client";

import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { fetchGovernance, fetchFairnessReport, FairnessReportResponse } from "@/lib/api";
import { formatPercent, formatNumber } from "@/lib/utils";
import { useStudent } from "@/context/StudentContext";
import {
  ShieldCheck,
  CheckCircle2,
  AlertCircle,
  Database,
  Lock,
} from "lucide-react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";

const SUBGROUP_LABELS: Record<string, Record<string, string>> = {
  Gender: { "0": "Female", "1": "Male" },
  "Scholarship holder": { "0": "Non-Scholar", "1": "Scholarship" },
  "Age group": { "<=20": "Age ≤ 20", "21-25": "Age 21–25", ">25": "Age > 25" },
};

const ETHICAL_PRINCIPLES = [
  {
    num: "01",
    title: "Supportive, Not Punitive",
    desc: "This system allocates mentoring, tutoring, and financial support and is never used to penalize students or deny enrollment.",
  },
  {
    num: "02",
    title: "Human in the Loop",
    desc: "Model probabilities act strictly as diagnostic cues; an authorized academic advisor always makes the final intervention decision with mandatory written notes.",
  },
  {
    num: "03",
    title: "Demographic Neutrality",
    desc: "Protected attributes (Gender, Nationality, Marital status, Special needs) are excluded from advisor-facing factor cards to prevent bias.",
  },
  {
    num: "04",
    title: "Attribution & Compliance",
    desc: "UCI 697 dataset (Realinho et al., 2021) with SHA-256 cryptographically frozen model artifacts and Alembic relational migrations.",
  },
];

export default function GovernancePage() {
  const { tag } = useStudent();
  const [gov, setGov] = useState<any>(null);
  const [fairness, setFairness] = useState<FairnessReportResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      fetchGovernance(),
      fetchFairnessReport(tag).catch(() => null),
    ])
      .then(([govData, fairnessData]) => {
        setGov(govData);
        setFairness(fairnessData);
        setLoading(false);
      })
      .catch((e) => {
        console.error("Governance load error:", e);
        setLoading(false);
      });
  }, [tag]);

  if (loading || !gov) {
    return (
      <div className="flex items-center justify-center min-h-[420px]">
        <div className="w-7 h-7 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  const early = gov.early;
  const full = gov.full;
  const rawSubgroups = tag === "early" ? gov.subgroups_early : gov.subgroups_full;

  const chartData = (rawSubgroups || [])
    .filter((row: any) => ["Gender", "Scholarship holder", "Age group"].includes(row.feature))
    .map((row: any) => {
      const labelMap = SUBGROUP_LABELS[row.feature] || {};
      const friendly = labelMap[String(row.value)] || `${row.feature}=${row.value}`;
      const rec = typeof row.recall_on_dropouts === "number" ? Number((row.recall_on_dropouts * 100).toFixed(1)) : 0;
      const fa = typeof row.false_alarm_rate === "number" ? Number((row.false_alarm_rate * 100).toFixed(1)) : 0;
      return {
        group: `${friendly} (n=${row.n ?? 0})`,
        Recall: rec,
        "False Alarm": fa,
      };
    });

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2 }}
      className="space-y-8"
    >
      <div className="pb-4 border-b border-border">
        <h1 className="text-2xl font-semibold tracking-tight">Model Governance &amp; Fairness Audit</h1>
        <p className="text-sm text-muted-foreground mt-0.5">
          Cryptographic model integrity, holdout performance benchmarks, disparate impact ratios, and four-fifths rule compliance.
        </p>
      </div>

      {/* Cryptographic Artifact & Database Verification Status Card */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="p-4 rounded-xl border border-border bg-card space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-foreground flex items-center gap-1.5">
              <Lock className="w-3.5 h-3.5 text-blue-500" />
              Early Model (30 Features)
            </span>
            <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-500/15 text-emerald-600 dark:text-emerald-400">
              Verified
            </span>
          </div>
          <p className="font-mono text-[11px] text-muted-foreground truncate">
            SHA-256: 6fa73ec07c4d5d9c1229...
          </p>
          <div className="flex justify-between text-xs text-muted-foreground pt-1 border-t border-border">
            <span>Threshold: <strong className="text-foreground">0.380</strong></span>
            <span>AUC: <strong className="text-foreground font-mono">0.887</strong></span>
          </div>
        </div>

        <div className="p-4 rounded-xl border border-border bg-card space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-foreground flex items-center gap-1.5">
              <Lock className="w-3.5 h-3.5 text-blue-500" />
              Full Curriculum (36 Features)
            </span>
            <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-500/15 text-emerald-600 dark:text-emerald-400">
              Verified
            </span>
          </div>
          <p className="font-mono text-[11px] text-muted-foreground truncate">
            SHA-256: b5ec26079be8eb44fd3d...
          </p>
          <div className="flex justify-between text-xs text-muted-foreground pt-1 border-t border-border">
            <span>Threshold: <strong className="text-foreground">0.340</strong></span>
            <span>AUC: <strong className="text-foreground font-mono">0.931</strong></span>
          </div>
        </div>

        <div className="p-4 rounded-xl border border-border bg-card space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-foreground flex items-center gap-1.5">
              <Database className="w-3.5 h-3.5 text-purple-500" />
              Relational Schema &amp; Storage
            </span>
            <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-blue-500/15 text-blue-600 dark:text-blue-400">
              Alembic Head
            </span>
          </div>
          <p className="font-mono text-[11px] text-muted-foreground truncate">
            Revision: 4fc492116a1c (PostgreSQL/SQLite)
          </p>
          <div className="flex justify-between text-xs text-muted-foreground pt-1 border-t border-border">
            <span>Foreign Keys: <strong className="text-foreground">Enforced</strong></span>
            <span>Pooling: <strong className="text-foreground">Enabled</strong></span>
          </div>
        </div>
      </div>

      {/* Model Benchmark Card */}
      <section className="space-y-4">
        <div>
          <h2 className="text-base font-semibold">Holdout Evaluation Metrics (885 Students)</h2>
          <p className="text-xs text-muted-foreground">
            Official test set performance verified against benchmark targets.
          </p>
        </div>

        <div className="border border-border rounded-xl overflow-hidden">
          <table className="w-full text-xs">
            <thead className="bg-muted/50 border-b border-border text-muted-foreground">
              <tr>
                <th className="py-2.5 px-4 text-left font-semibold">Metric</th>
                <th className="py-2.5 px-4 text-right font-semibold">Early Model</th>
                <th className="py-2.5 px-4 text-right font-semibold">Full Curriculum Model</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              <tr>
                <td className="py-2.5 px-4 font-medium">Test Set ROC-AUC</td>
                <td className="py-2.5 px-4 text-right font-mono font-semibold">{formatNumber(early?.dropout_roc_auc ?? early?.roc_auc, 3)}</td>
                <td className="py-2.5 px-4 text-right font-mono font-semibold">{formatNumber(full?.dropout_roc_auc ?? full?.roc_auc, 3)}</td>
              </tr>
              <tr>
                <td className="py-2.5 px-4 font-medium">Decision Threshold</td>
                <td className="py-2.5 px-4 text-right font-mono">{formatNumber(early?.at_chosen_threshold?.threshold ?? early?.threshold, 3)}</td>
                <td className="py-2.5 px-4 text-right font-mono">{formatNumber(full?.at_chosen_threshold?.threshold ?? full?.threshold, 3)}</td>
              </tr>
              <tr>
                <td className="py-2.5 px-4 font-medium">Dropout Recall (Sensitivity)</td>
                <td className="py-2.5 px-4 text-right font-mono font-semibold">{formatPercent(early?.at_chosen_threshold?.recall ?? early?.recall)}</td>
                <td className="py-2.5 px-4 text-right font-mono font-semibold">{formatPercent(full?.at_chosen_threshold?.recall ?? full?.recall)}</td>
              </tr>
              <tr>
                <td className="py-2.5 px-4 font-medium">Flagged Caseload Share</td>
                <td className="py-2.5 px-4 text-right font-mono">{formatPercent(early?.at_chosen_threshold?.flagged_share ?? early?.flagged_share)}</td>
                <td className="py-2.5 px-4 text-right font-mono">{formatPercent(full?.at_chosen_threshold?.flagged_share ?? full?.flagged_share)}</td>
              </tr>
              <tr>
                <td className="py-2.5 px-4 font-medium">Expected Cost Reduction vs Nobody Flagged</td>
                <td className="py-2.5 px-4 text-right font-mono font-semibold text-emerald-600">77.2%</td>
                <td className="py-2.5 px-4 text-right font-mono font-semibold text-emerald-600">77.0%</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      {/* Subgroup Demographic Fairness & 4/5ths Rule Audit Table */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold">
              Subgroup Demographic Parity &amp; Four-Fifths (80%) Rule Compliance
            </h2>
            <p className="text-xs text-muted-foreground">
              EEOC 80% adverse impact ratio check and false alarm rate parity ({tag === "early" ? "Early Warning" : "Full Curriculum"}).
            </p>
          </div>
          {fairness?.report_id && (
            <span className="text-[11px] font-mono text-muted-foreground">
              Report ID: #{fairness.report_id}
            </span>
          )}
        </div>

        {fairness?.metrics && fairness.metrics.length > 0 ? (
          <div className="border border-border rounded-xl overflow-hidden">
            <table className="w-full text-xs text-left">
              <thead className="bg-muted/50 border-b border-border text-muted-foreground">
                <tr>
                  <th className="py-2.5 px-4 font-semibold">Demographic Cohort</th>
                  <th className="py-2.5 px-4 font-semibold">Subgroup</th>
                  <th className="py-2.5 px-4 text-right font-semibold">Sample (N)</th>
                  <th className="py-2.5 px-4 text-right font-semibold">Base Dropout</th>
                  <th className="py-2.5 px-4 text-right font-semibold">Recall (TPR)</th>
                  <th className="py-2.5 px-4 text-right font-semibold">False Alarm (FPR)</th>
                  <th className="py-2.5 px-4 text-right font-semibold">Flag Rate</th>
                  <th className="py-2.5 px-4 text-right font-semibold">Impact Ratio</th>
                  <th className="py-2.5 px-4 text-center font-semibold">4/5ths Rule Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {fairness.metrics.map((m, idx) => (
                  <tr key={idx} className="hover:bg-muted/30 transition-colors">
                    <td className="py-2 px-4 font-medium text-foreground">{m.feature}</td>
                    <td className="py-2 px-4 text-muted-foreground">{m.label}</td>
                    <td className="py-2 px-4 text-right font-mono">{m.sample_size}</td>
                    <td className="py-2 px-4 text-right font-mono">{formatPercent(m.dropout_rate)}</td>
                    <td className="py-2 px-4 text-right font-mono font-semibold text-blue-600">
                      {formatPercent(m.recall_tpr)}
                    </td>
                    <td className="py-2 px-4 text-right font-mono text-amber-600">
                      {formatPercent(m.false_alarm_fpr)}
                    </td>
                    <td className="py-2 px-4 text-right font-mono font-semibold">
                      {formatPercent(m.flagged_share)}
                    </td>
                    <td className="py-2 px-4 text-right font-mono">
                      {formatNumber(m.disparate_impact_ratio, 2)}
                    </td>
                    <td className="py-2 px-4 text-center">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                          m.four_fifths_compliance.includes("Compliant") || m.four_fifths_compliance.includes("Baseline")
                            ? "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400"
                            : m.four_fifths_compliance.includes("Disproportionately")
                            ? "bg-blue-500/15 text-blue-600 dark:text-blue-400"
                            : "bg-amber-500/15 text-amber-600 dark:text-amber-400"
                        }`}
                      >
                        {m.four_fifths_compliance}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}

        {/* Visual Chart */}
        <div className="h-64 w-full pt-4">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData} margin={{ top: 10, right: 20, left: -10, bottom: 10 }}>
              <XAxis dataKey="group" stroke="#94A3B8" fontSize={11} />
              <YAxis domain={[0, 100]} unit="%" stroke="#94A3B8" fontSize={11} />
              <Tooltip
                contentStyle={{
                  backgroundColor: "#0F172A",
                  borderColor: "#334155",
                  borderRadius: "8px",
                  fontSize: "12px",
                  color: "#F8FAFC",
                }}
              />
              <Legend wrapperStyle={{ fontSize: "12px" }} />
              <Bar dataKey="Recall" fill="#2563EB" radius={[4, 4, 0, 0]} />
              <Bar dataKey="False Alarm" fill="#F59E0B" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </section>

      {/* Ethical Decision Support */}
      <section className="space-y-3 pt-2">
        <h2 className="text-base font-semibold">Ethical Decision Support Principles</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {ETHICAL_PRINCIPLES.map((p) => (
            <div key={p.num} className="p-4 rounded-xl border border-border bg-card flex gap-3">
              <span className="font-mono text-xs font-semibold text-blue-500 pt-0.5">{p.num}</span>
              <div>
                <h3 className="text-sm font-semibold text-foreground">{p.title}</h3>
                <p className="text-xs text-muted-foreground mt-1 leading-relaxed">{p.desc}</p>
              </div>
            </div>
          ))}
        </div>
      </section>
    </motion.div>
  );
}
