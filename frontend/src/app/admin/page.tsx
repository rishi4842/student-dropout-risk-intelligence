"use client";

import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  Users,
  Shield,
  UserCheck,
  UserX,
  Plus,
  RefreshCw,
  FileText,
  UserPlus,
  AlertCircle,
  CheckCircle2,
} from "lucide-react";
import {
  User,
  AdvisorCaseloadItem,
  AuditLogRecord,
  listAdminUsers,
  createAdminUser,
  toggleUserActive,
  fetchAdvisorsWithCaseload,
  fetchAuditLogs,
} from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

export default function AdminPage() {
  const { user: currentUser } = useAuth();
  const [users, setUsers] = useState<User[]>([]);
  const [advisors, setAdvisors] = useState<AdvisorCaseloadItem[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [feedbackMsg, setFeedbackMsg] = useState<{ type: "success" | "error"; text: string } | null>(null);

  // Form state
  const [showAddModal, setShowAddModal] = useState(false);
  const [newUsername, setNewUsername] = useState("");
  const [newEmail, setNewEmail] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [newRole, setNewRole] = useState("advisor");

  const loadData = async () => {
    try {
      setLoading(true);
      const [uList, advList, logs] = await Promise.all([
        listAdminUsers().catch(() => []),
        fetchAdvisorsWithCaseload().catch(() => []),
        fetchAuditLogs(50).catch(() => []),
      ]);
      setUsers(uList);
      setAdvisors(advList);
      setAuditLogs(logs);
    } catch (e: any) {
      console.error("Admin load error:", e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleToggleActive = async (userId: number) => {
    try {
      setFeedbackMsg(null);
      await toggleUserActive(userId);
      setFeedbackMsg({ type: "success", text: "Staff account status updated." });
      loadData();
    } catch (e: any) {
      setFeedbackMsg({ type: "error", text: e.message || "Failed to update account." });
    }
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      setSubmitting(true);
      setFeedbackMsg(null);
      await createAdminUser({
        username: newUsername,
        email: newEmail,
        password: newPassword,
        role: newRole,
      });
      setFeedbackMsg({ type: "success", text: `Staff account '${newUsername}' provisioned successfully.` });
      setShowAddModal(false);
      setNewUsername("");
      setNewEmail("");
      setNewPassword("");
      loadData();
    } catch (e: any) {
      setFeedbackMsg({ type: "error", text: e.message || "Failed to provision account." });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2 }}
      className="space-y-8 max-w-6xl mx-auto"
    >
      <div className="pb-4 border-b border-border flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Institutional Administration &amp; Governance</h1>
          <p className="text-sm text-muted-foreground mt-0.5">
            Manage staff accounts, monitor advisor caseload assignments, and review immutable audit trails.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setShowAddModal(true)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold bg-blue-600 hover:bg-blue-700 text-white rounded-lg transition-colors"
          >
            <UserPlus className="w-3.5 h-3.5" />
            Provision Staff
          </button>
          <button
            onClick={loadData}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium border border-border rounded-lg bg-card hover:bg-muted text-foreground transition-colors"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh
          </button>
        </div>
      </div>

      {feedbackMsg && (
        <div
          className={`p-3.5 rounded-xl border text-xs flex items-center gap-2.5 ${
            feedbackMsg.type === "success"
              ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
              : "border-red-500/30 bg-red-500/10 text-red-700 dark:text-red-300"
          }`}
        >
          {feedbackMsg.type === "success" ? (
            <CheckCircle2 className="w-4 h-4 shrink-0" />
          ) : (
            <AlertCircle className="w-4 h-4 shrink-0" />
          )}
          <span>{feedbackMsg.text}</span>
        </div>
      )}

      {/* Staff Accounts Management Card */}
      <div className="p-6 rounded-2xl border border-border bg-card space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm font-semibold text-foreground">
            <Users className="w-4 h-4 text-blue-500" />
            <span>Staff Accounts &amp; Access Controls</span>
          </div>
          <span className="text-xs text-muted-foreground">{users.length} registered accounts</span>
        </div>

        <div className="border border-border rounded-xl overflow-hidden">
          <table className="w-full text-left text-xs">
            <thead className="bg-muted/50 border-b border-border text-muted-foreground">
              <tr>
                <th className="py-2.5 px-4 font-semibold">Username</th>
                <th className="py-2.5 px-4 font-semibold">Institutional Email</th>
                <th className="py-2.5 px-4 font-semibold">Assigned Role</th>
                <th className="py-2.5 px-4 font-semibold">Status</th>
                <th className="py-2.5 px-4 font-semibold text-right">Account Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {users.map((u) => {
                const isSelf = currentUser?.id === u.id;
                return (
                  <tr key={u.id} className="hover:bg-muted/30 transition-colors">
                    <td className="py-2.5 px-4 font-medium text-foreground">
                      {u.username} {isSelf && <span className="text-[10px] text-blue-500 font-normal">(You)</span>}
                    </td>
                    <td className="py-2.5 px-4 text-muted-foreground">{u.email}</td>
                    <td className="py-2.5 px-4">
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase tracking-wider bg-muted text-foreground border border-border">
                        {u.role.replace("_", " ")}
                      </span>
                    </td>
                    <td className="py-2.5 px-4">
                      <span
                        className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                          u.is_active
                            ? "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400"
                            : "bg-red-500/15 text-red-600 dark:text-red-400"
                        }`}
                      >
                        {u.is_active ? <UserCheck className="w-3 h-3" /> : <UserX className="w-3 h-3" />}
                        {u.is_active ? "Active" : "Deactivated"}
                      </span>
                    </td>
                    <td className="py-2.5 px-4 text-right">
                      {!isSelf && (
                        <button
                          onClick={() => handleToggleActive(u.id)}
                          className={`px-2.5 py-1 text-[11px] font-medium rounded-lg border transition-colors ${
                            u.is_active
                              ? "border-amber-500/30 text-amber-600 hover:bg-amber-500/10"
                              : "border-emerald-500/30 text-emerald-600 hover:bg-emerald-500/10"
                          }`}
                        >
                          {u.is_active ? "Deactivate" : "Activate"}
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Advisor Caseload Overview */}
      <div className="p-6 rounded-2xl border border-border bg-card space-y-4">
        <div className="flex items-center gap-2 text-sm font-semibold text-foreground">
          <Shield className="w-4 h-4 text-emerald-500" />
          <span>Academic Advisor Caseload Distribution</span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4">
          {advisors.map((adv) => (
            <div key={adv.id} className="p-4 rounded-xl border border-border bg-muted/20 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-foreground">{adv.username}</span>
                <span
                  className={`text-[10px] px-2 py-0.5 rounded-full font-semibold ${
                    adv.is_active
                      ? "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400"
                      : "bg-muted text-muted-foreground"
                  }`}
                >
                  {adv.is_active ? "Active" : "Inactive"}
                </span>
              </div>
              <div className="text-[11px] text-muted-foreground">{adv.email}</div>
              <div className="pt-2 border-t border-border flex items-baseline justify-between">
                <span className="text-[11px] text-muted-foreground">Assigned Students:</span>
                <span className="text-sm font-bold text-foreground font-mono">{adv.caseload_count}</span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* System Audit Log Trail */}
      <div className="p-6 rounded-2xl border border-border bg-card space-y-4">
        <div className="flex items-center gap-2 text-sm font-semibold text-foreground">
          <FileText className="w-4 h-4 text-purple-500" />
          <span>Institutional Immutable Audit Trail</span>
        </div>

        <div className="border border-border rounded-xl overflow-hidden max-h-80 overflow-y-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-muted/50 border-b border-border text-muted-foreground sticky top-0">
              <tr>
                <th className="py-2.5 px-4 font-semibold">Timestamp</th>
                <th className="py-2.5 px-4 font-semibold">User</th>
                <th className="py-2.5 px-4 font-semibold">Action</th>
                <th className="py-2.5 px-4 font-semibold">Resource</th>
                <th className="py-2.5 px-4 font-semibold">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {auditLogs.map((log) => (
                <tr key={log.id} className="hover:bg-muted/30 transition-colors">
                  <td className="py-2 px-4 text-muted-foreground whitespace-nowrap">
                    {new Date(log.timestamp).toLocaleString()}
                  </td>
                  <td className="py-2 px-4 font-medium text-foreground">{log.username}</td>
                  <td className="py-2 px-4">
                    <span className="px-2 py-0.5 rounded-md font-mono text-[10px] font-semibold bg-muted border border-border text-foreground">
                      {log.action}
                    </span>
                  </td>
                  <td className="py-2 px-4 text-muted-foreground">
                    {log.resource_type} {log.resource_id ? `(${log.resource_id})` : ""}
                  </td>
                  <td className="py-2 px-4 font-mono text-[11px] text-muted-foreground truncate max-w-xs">
                    {log.detail_json || "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Provision Staff Modal */}
      {showAddModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm p-4">
          <div className="bg-card border border-border rounded-2xl p-6 max-w-md w-full space-y-4 shadow-xl">
            <div className="flex items-center justify-between pb-2 border-b border-border">
              <h3 className="font-semibold text-base text-foreground">Provision Institutional Staff</h3>
              <button
                onClick={() => setShowAddModal(false)}
                className="text-muted-foreground hover:text-foreground text-sm"
              >
                &times;
              </button>
            </div>

            <form onSubmit={handleCreateUser} className="space-y-3.5 text-xs">
              <div>
                <label className="block font-medium text-foreground mb-1">Username</label>
                <input
                  type="text"
                  required
                  value={newUsername}
                  onChange={(e) => setNewUsername(e.target.value)}
                  placeholder="e.g. advisor3"
                  className="w-full px-3 py-2 rounded-lg border border-border bg-background text-foreground"
                />
              </div>

              <div>
                <label className="block font-medium text-foreground mb-1">Institutional Email</label>
                <input
                  type="email"
                  required
                  value={newEmail}
                  onChange={(e) => setNewEmail(e.target.value)}
                  placeholder="e.g. advisor3@university.edu"
                  className="w-full px-3 py-2 rounded-lg border border-border bg-background text-foreground"
                />
              </div>

              <div>
                <label className="block font-medium text-foreground mb-1">Temporary Password</label>
                <input
                  type="password"
                  required
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="At least 6 characters"
                  className="w-full px-3 py-2 rounded-lg border border-border bg-background text-foreground"
                />
              </div>

              <div>
                <label className="block font-medium text-foreground mb-1">Staff Role</label>
                <select
                  value={newRole}
                  onChange={(e) => setNewRole(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-border bg-background text-foreground"
                >
                  <option value="advisor">Academic Advisor</option>
                  <option value="counselor">Counselor / Support</option>
                  {currentUser?.role === "super_admin" && <option value="admin">Institutional Administrator</option>}
                </select>
              </div>

              <div className="pt-3 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowAddModal(false)}
                  className="px-3 py-1.5 rounded-lg border border-border hover:bg-muted text-foreground transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-4 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white font-semibold disabled:opacity-50 transition-colors"
                >
                  {submitting ? "Provisioning..." : "Create Account"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </motion.div>
  );
}
