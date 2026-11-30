"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Filter,
  GraduationCap,
  Layers,
  Search,
  ShieldAlert,
  UserCheck,
  ChevronRight,
  RefreshCw,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { TriageStudent, fetchTriageQueue } from "@/lib/api";

export default function TriageQueuePage() {
  const router = useRouter();
  const { user, isLoading: authLoading } = useAuth();
  const [students, setStudents] = useState<TriageStudent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [tierFilter, setTierFilter] = useState<string>("ALL");
  const [searchQuery, setSearchQuery] = useState("");

  const loadQueue = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchTriageQueue(100);
      setStudents(data);
    } catch (err: any) {
      setError(err.message || "Failed to load caseload triage queue.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!authLoading && !user) {
      router.push("/login");
    } else if (user) {
      loadQueue();
    }
  }, [user, authLoading]);

  if (authLoading || (!user && loading)) {
    return (
      <div className="min-h-[50vh] flex items-center justify-center">
        <div className="flex items-center gap-2 text-sm text-muted-foreground">
          <RefreshCw className="w-4 h-4 animate-spin" />
          <span>Verifying institutional session...</span>
        </div>
      </div>
    );
  }

  const filtered = students.filter((s) => {
    const matchesTier = tierFilter === "ALL" || s.tier === tierFilter;
    const matchesQuery =
      s.student_ref.toLowerCase().includes(searchQuery.toLowerCase()) ||
      s.course.toLowerCase().includes(searchQuery.toLowerCase());
    return matchesTier && matchesQuery;
  });

  const highCount = students.filter((s) => s.tier === "High").length;
  const medCount = students.filter((s) => s.tier === "Medium").length;
  const lowCount = students.filter((s) => s.tier === "Low").length;
  const pendingRecsCount = students.reduce((acc, s) => acc + s.pending_recommendations_count, 0);
  const activeInvsCount = students.reduce((acc, s) => acc + s.active_interventions_count, 0);

  return (
    <div className="max-w-[1440px] mx-auto px-4 sm:px-8 py-8 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2 py-0.5 rounded text-[11px] font-semibold uppercase tracking-wider bg-blue-100 text-blue-800 dark:bg-blue-900/50 dark:text-blue-300">
              Human-in-the-Loop Caseload
            </span>
            <span className="text-xs text-muted-foreground">
              Role: <strong className="text-foreground capitalize">{user?.role}</strong>
            </span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground mt-1">
            Advisor Triage & Priority Queue
          </h1>
          <p className="text-xs text-muted-foreground">
            Ranked risk queue for assigned students. Review pending recommendations and coordinate interventions.
          </p>
        </div>

        <button
          onClick={loadQueue}
          disabled={loading}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg border border-border bg-card hover:bg-muted text-xs font-medium text-foreground transition-colors self-start sm:self-auto"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh Caseload
        </button>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <button
          onClick={() => setTierFilter(tierFilter === "High" ? "ALL" : "High")}
          className={`p-4 rounded-xl border text-left transition-all ${
            tierFilter === "High"
              ? "border-red-500 bg-red-50/30 dark:bg-red-950/20 shadow-sm ring-1 ring-red-500"
              : "border-border bg-card hover:border-red-300 dark:hover:border-red-800"
          }`}
        >
          <div className="flex items-center justify-between text-muted-foreground text-xs mb-1">
            <span className="font-medium text-foreground">High Risk Caseload</span>
            <ShieldAlert className="w-4 h-4 text-red-500" />
          </div>
          <div className="text-2xl font-bold text-red-600 dark:text-red-400">{highCount}</div>
          <div className="text-[11px] text-muted-foreground mt-0.5">Click to isolate urgent cases</div>
        </button>

        <button
          onClick={() => setTierFilter(tierFilter === "Medium" ? "ALL" : "Medium")}
          className={`p-4 rounded-xl border text-left transition-all ${
            tierFilter === "Medium"
              ? "border-amber-500 bg-amber-50/30 dark:bg-amber-950/20 shadow-sm ring-1 ring-amber-500"
              : "border-border bg-card hover:border-amber-300 dark:hover:border-amber-800"
          }`}
        >
          <div className="flex items-center justify-between text-muted-foreground text-xs mb-1">
            <span className="font-medium text-foreground">Medium Risk</span>
            <AlertTriangle className="w-4 h-4 text-amber-500" />
          </div>
          <div className="text-2xl font-bold text-amber-600 dark:text-amber-400">{medCount}</div>
          <div className="text-[11px] text-muted-foreground mt-0.5">Click to isolate watch cases</div>
        </button>

        <div className="p-4 rounded-xl border border-border bg-card">
          <div className="flex items-center justify-between text-muted-foreground text-xs mb-1">
            <span>Pending Reviews</span>
            <Clock className="w-4 h-4 text-blue-500" />
          </div>
          <div className="text-2xl font-bold text-blue-600 dark:text-blue-400">{pendingRecsCount}</div>
          <div className="text-[11px] text-muted-foreground mt-0.5">Awaiting advisor approval</div>
        </div>

        <div className="p-4 rounded-xl border border-border bg-card">
          <div className="flex items-center justify-between text-muted-foreground text-xs mb-1">
            <span>Active Interventions</span>
            <CheckCircle2 className="w-4 h-4 text-emerald-500" />
          </div>
          <div className="text-2xl font-bold text-emerald-600 dark:text-emerald-400">{activeInvsCount}</div>
          <div className="text-[11px] text-muted-foreground mt-0.5">Tutoring, grants, flex pacing</div>
        </div>
      </div>

      {/* Filter and Search Bar */}
      <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 p-3 rounded-xl border border-border bg-card">
        <div className="relative flex-1">
          <Search className="w-4 h-4 absolute left-3 top-2.5 text-muted-foreground" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search by student ID or degree course..."
            className="w-full pl-9 pr-3 py-1.5 text-xs rounded-lg border border-border bg-background focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>

        <div className="flex items-center gap-2">
          <span className="text-xs text-muted-foreground flex items-center gap-1">
            <Filter className="w-3.5 h-3.5" />
            Filter:
          </span>
          <div className="flex items-center gap-1 bg-muted/60 p-1 rounded-lg border border-border">
            {[
              { id: "ALL", label: `All (${students.length})` },
              { id: "High", label: `High (${highCount})` },
              { id: "Medium", label: `Medium (${medCount})` },
              { id: "Low", label: `Low (${lowCount})` },
            ].map((tier) => (
              <button
                key={tier.id}
                onClick={() => setTierFilter(tier.id)}
                className={`px-2.5 py-1 text-xs rounded font-medium transition-colors ${
                  tierFilter === tier.id
                    ? "bg-card text-foreground shadow-sm font-semibold"
                    : "text-muted-foreground hover:text-foreground"
                }`}
              >
                {tier.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Table */}
      <div className="border border-border rounded-xl bg-card overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-sm text-muted-foreground flex items-center justify-center gap-2">
            <RefreshCw className="w-4 h-4 animate-spin" />
            <span>Loading assigned caseload queue...</span>
          </div>
        ) : error ? (
          <div className="p-8 text-center text-red-500 text-sm">{error}</div>
        ) : filtered.length === 0 ? (
          <div className="p-12 text-center text-sm text-muted-foreground">
            No students match your filter criteria.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-muted/50 border-b border-border text-[11px] font-semibold uppercase text-muted-foreground">
                <tr>
                  <th className="py-3 px-4">Student Ref</th>
                  <th className="py-3 px-4">Program / Course</th>
                  <th className="py-3 px-4">Age</th>
                  <th className="py-3 px-4">Calibrated Risk</th>
                  <th className="py-3 px-4">Risk Tier</th>
                  <th className="py-3 px-4">Pending Recommendations</th>
                  <th className="py-3 px-4">Active Interventions</th>
                  <th className="py-3 px-4 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {filtered.map((s) => {
                  const riskPct = Math.round(s.risk * 100);
                  const tierColors =
                    s.tier === "High"
                      ? "bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-300 border-red-200 dark:border-red-800"
                      : s.tier === "Medium"
                      ? "bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300 border-amber-200 dark:border-amber-800"
                      : "bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800";

                  return (
                    <tr key={s.student_id} className="hover:bg-muted/40 transition-colors">
                      <td className="py-3 px-4 font-mono font-medium text-foreground">
                        {s.student_ref}
                      </td>
                      <td className="py-3 px-4 max-w-[220px] truncate text-foreground font-medium">
                        {s.course}
                      </td>
                      <td className="py-3 px-4 text-muted-foreground">{s.age}</td>
                      <td className="py-3 px-4">
                        <div className="flex items-center gap-2">
                          <span className="font-semibold text-foreground w-9">{riskPct}%</span>
                          <div className="w-16 h-2 rounded-full bg-muted overflow-hidden">
                            <div
                              className={`h-full ${
                                s.tier === "High"
                                  ? "bg-red-500"
                                  : s.tier === "Medium"
                                  ? "bg-amber-500"
                                  : "bg-emerald-500"
                              }`}
                              style={{ width: `${Math.min(100, riskPct)}%` }}
                            />
                          </div>
                        </div>
                      </td>
                      <td className="py-3 px-4">
                        <span className={`inline-flex px-2 py-0.5 rounded text-[10px] font-semibold border ${tierColors}`}>
                          {s.tier}
                        </span>
                      </td>
                      <td className="py-3 px-4">
                        {s.pending_recommendations_count > 0 ? (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium bg-blue-100 text-blue-800 dark:bg-blue-900/40 dark:text-blue-300">
                            <Clock className="w-3 h-3" />
                            {s.pending_recommendations_count} Awaiting Review
                          </span>
                        ) : (
                          <span className="text-muted-foreground text-[11px]">0 pending</span>
                        )}
                      </td>
                      <td className="py-3 px-4">
                        {s.active_interventions_count > 0 ? (
                          <span className="inline-flex items-center gap-1 text-emerald-600 dark:text-emerald-400 font-medium">
                            <CheckCircle2 className="w-3.5 h-3.5" />
                            {s.active_interventions_count} Active
                          </span>
                        ) : (
                          <span className="text-muted-foreground text-[11px]">None</span>
                        )}
                      </td>
                      <td className="py-3 px-4 text-right">
                        <Link
                          href={`/student?id=${s.student_id}`}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-blue-600 hover:bg-blue-700 text-white font-medium text-xs transition-colors"
                        >
                          <span>Review & Act</span>
                          <ChevronRight className="w-3.5 h-3.5" />
                        </Link>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
