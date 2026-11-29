"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { GraduationCap, Lock, User, ArrowRight, ShieldCheck, AlertCircle } from "lucide-react";
import { useAuth } from "@/context/AuthContext";

export default function LoginPage() {
  const router = useRouter();
  const { login } = useAuth();
  const [username, setUsername] = useState("advisor1");
  const [password, setPassword] = useState("AdvisorPass123!");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      await login(username, password);
      router.push("/triage");
    } catch (err: any) {
      setError(err.message || "Authentication failed. Check institutional credentials.");
    } finally {
      setLoading(false);
    }
  };

  const setPreset = (u: string, p: string) => {
    setUsername(u);
    setPassword(p);
    setError(null);
  };

  return (
    <div className="min-h-[calc(100vh-4rem)] flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-card border border-border rounded-xl shadow-lg p-6 sm:p-8">
        {/* Header */}
        <div className="text-center mb-6">
          <div className="inline-flex w-12 h-12 rounded-xl bg-blue-600 text-white items-center justify-center mb-3 shadow-md shadow-blue-500/20">
            <GraduationCap className="w-6 h-6" />
          </div>
          <h1 className="text-xl font-bold tracking-tight text-foreground">Institutional Portal Sign-In</h1>
          <p className="text-xs text-muted-foreground mt-1">
            Student Retention Intelligence & Human-in-the-Loop Advisor Workflow
          </p>
        </div>

        {/* Error Alert */}
        {error && (
          <div className="mb-4 p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-600 dark:text-red-400 text-xs flex items-start gap-2">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        {/* Form */}
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-foreground mb-1">Staff Username</label>
            <div className="relative">
              <User className="w-4 h-4 absolute left-3 top-2.5 text-muted-foreground" />
              <input
                type="text"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                required
                className="w-full pl-9 pr-3 py-2 text-sm rounded-lg border border-border bg-background focus:outline-none focus:ring-2 focus:ring-blue-500"
                placeholder="e.g. advisor1"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-foreground mb-1">Password</label>
            <div className="relative">
              <Lock className="w-4 h-4 absolute left-3 top-2.5 text-muted-foreground" />
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                className="w-full pl-9 pr-3 py-2 text-sm rounded-lg border border-border bg-background focus:outline-none focus:ring-2 focus:ring-blue-500"
                placeholder="••••••••"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-lg bg-blue-600 hover:bg-blue-700 text-white font-medium text-sm transition-colors shadow-sm disabled:opacity-50"
          >
            {loading ? "Authenticating..." : "Sign In to Caseload"}
            <ArrowRight className="w-4 h-4" />
          </button>
        </form>

        {/* Institutional Demo Presets */}
        <div className="mt-6 pt-5 border-t border-border">
          <div className="flex items-center gap-1.5 text-xs text-muted-foreground mb-2.5">
            <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
            <span className="font-semibold uppercase tracking-wider text-[10px]">Institutional Demo Logins</span>
          </div>
          <div className="grid grid-cols-3 gap-2">
            <button
              type="button"
              onClick={() => setPreset("advisor1", "AdvisorPass123!")}
              className="text-left p-2 rounded-lg border border-border bg-muted/40 hover:bg-muted text-[11px] transition-colors"
            >
              <div className="font-semibold text-foreground">Advisor</div>
              <div className="text-[10px] text-muted-foreground">advisor1</div>
            </button>
            <button
              type="button"
              onClick={() => setPreset("counselor1", "CounselorPass123!")}
              className="text-left p-2 rounded-lg border border-border bg-muted/40 hover:bg-muted text-[11px] transition-colors"
            >
              <div className="font-semibold text-foreground">Counselor</div>
              <div className="text-[10px] text-muted-foreground">counselor1</div>
            </button>
            <button
              type="button"
              onClick={() => setPreset("admin", "AdminPass123!")}
              className="text-left p-2 rounded-lg border border-border bg-muted/40 hover:bg-muted text-[11px] transition-colors"
            >
              <div className="font-semibold text-foreground">Admin</div>
              <div className="text-[10px] text-muted-foreground">admin</div>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
