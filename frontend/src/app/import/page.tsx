"use client";

import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  UploadCloud,
  CheckCircle2,
  AlertTriangle,
  FileText,
  Clock,
  ArrowRight,
  Database,
  RefreshCw,
} from "lucide-react";
import {
  ImportValidationResult,
  ImportBatchRecord,
  validateImportCsv,
  uploadImportCsv,
  listImportBatches,
} from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

export default function ImportPage() {
  const { user } = useAuth();
  const [file, setFile] = useState<File | null>(null);
  const [validating, setValidating] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [validationResult, setValidationResult] = useState<ImportValidationResult | null>(null);
  const [recentBatches, setRecentBatches] = useState<ImportBatchRecord[]>([]);
  const [loadingBatches, setLoadingBatches] = useState(true);
  const [uploadSuccess, setUploadSuccess] = useState<ImportBatchRecord | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadBatches = async () => {
    try {
      setLoadingBatches(true);
      const data = await listImportBatches();
      setRecentBatches(data);
    } catch (e: any) {
      console.error("Failed to load batches:", e);
    } finally {
      setLoadingBatches(false);
    }
  };

  useEffect(() => {
    loadBatches();
  }, []);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      setFile(e.target.files[0]);
      setValidationResult(null);
      setUploadSuccess(null);
      setErrorMsg(null);
    }
  };

  const handleValidate = async () => {
    if (!file) return;
    try {
      setValidating(true);
      setErrorMsg(null);
      const res = await validateImportCsv(file);
      setValidationResult(res);
    } catch (e: any) {
      setErrorMsg(e.message || "Failed to validate file");
    } finally {
      setValidating(false);
    }
  };

  const handleUpload = async () => {
    if (!file) return;
    try {
      setUploading(true);
      setErrorMsg(null);
      const batch = await uploadImportCsv(file);
      setUploadSuccess(batch);
      setValidationResult(null);
      setFile(null);
      loadBatches();
    } catch (e: any) {
      setErrorMsg(e.message || "Failed to ingest student records");
    } finally {
      setUploading(false);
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
          <h1 className="text-2xl font-semibold tracking-tight">Institutional SIS Data Import</h1>
          <p className="text-sm text-muted-foreground mt-0.5">
            Bulk ingest student cohort records, enforce deterministic schema validation, and log audit batches.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={loadBatches}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium border border-border rounded-lg bg-card hover:bg-muted text-foreground transition-colors"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh Log
          </button>
        </div>
      </div>

      {errorMsg && (
        <div className="p-4 rounded-xl border border-red-500/30 bg-red-500/10 text-red-700 dark:text-red-400 text-sm flex items-start gap-3">
          <AlertTriangle className="w-5 h-5 shrink-0 mt-0.5" />
          <div>
            <p className="font-semibold">Import Error</p>
            <p className="mt-0.5 text-xs">{errorMsg}</p>
          </div>
        </div>
      )}

      {uploadSuccess && (
        <div className="p-4 rounded-xl border border-emerald-500/30 bg-emerald-500/10 text-emerald-800 dark:text-emerald-300 text-sm flex items-start gap-3">
          <CheckCircle2 className="w-5 h-5 shrink-0 mt-0.5" />
          <div>
            <p className="font-semibold">Batch Ingestion Successful!</p>
            <p className="mt-0.5 text-xs">
              Batch Ref: <span className="font-mono font-bold">{uploadSuccess.batch_ref}</span> &bull; Valid Rows: {uploadSuccess.valid_rows} of {uploadSuccess.total_rows}
            </p>
            <p className="mt-1 text-[11px] text-muted-foreground">
              Students and background records have been indexed and scored with the active ML model.
            </p>
          </div>
        </div>
      )}

      {/* Upload & Validation Workspace */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="md:col-span-2 p-6 rounded-2xl border border-border bg-card space-y-5">
          <div className="flex items-center gap-2 text-sm font-semibold text-foreground">
            <UploadCloud className="w-4 h-4 text-blue-500" />
            <span>Select Institutional Student CSV File</span>
          </div>

          <div className="border-2 border-dashed border-border rounded-xl p-8 text-center hover:border-blue-500/50 transition-colors bg-muted/20">
            <input
              type="file"
              id="csvUpload"
              accept=".csv"
              onChange={handleFileChange}
              className="hidden"
            />
            <label
              htmlFor="csvUpload"
              className="cursor-pointer flex flex-col items-center justify-center gap-2"
            >
              <div className="w-12 h-12 rounded-full bg-blue-500/10 text-blue-600 flex items-center justify-center">
                <FileText className="w-6 h-6" />
              </div>
              <p className="text-sm font-medium text-foreground">
                {file ? file.name : "Click to browse or drop CSV here"}
              </p>
              <p className="text-xs text-muted-foreground">
                Supports comma-separated or semicolon-separated UCI 697 SIS exports
              </p>
            </label>
          </div>

          <div className="flex items-center justify-between pt-2">
            <div className="text-xs text-muted-foreground">
              {file ? `Selected file: ${file.name} (${(file.size / 1024).toFixed(1)} KB)` : "No file selected"}
            </div>
            <div className="flex gap-2">
              <button
                disabled={!file || validating || uploading}
                onClick={handleValidate}
                className="px-4 py-2 text-xs font-medium rounded-lg border border-border bg-card hover:bg-muted text-foreground disabled:opacity-50 transition-colors"
              >
                {validating ? "Validating..." : "1. Dry-Run Validate"}
              </button>
              <button
                disabled={!validationResult || !validationResult.is_ready_for_import || uploading}
                onClick={handleUpload}
                className="px-4 py-2 text-xs font-semibold rounded-lg bg-blue-600 hover:bg-blue-700 text-white disabled:opacity-50 transition-colors inline-flex items-center gap-1.5"
              >
                {uploading ? "Ingesting..." : "2. Commit Ingestion"}
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>

          {/* Validation Result Box */}
          {validationResult && (
            <div className="mt-4 p-4 rounded-xl border border-border bg-muted/30 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  Dry-Run Validation Report
                </span>
                <span
                  className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                    validationResult.is_ready_for_import
                      ? "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400"
                      : "bg-red-500/15 text-red-600 dark:text-red-400"
                  }`}
                >
                  {validationResult.is_ready_for_import ? "Ready for Ingestion" : "Validation Constraints Failed"}
                </span>
              </div>

              <div className="grid grid-cols-3 gap-3 text-center">
                <div className="p-2.5 rounded-lg border border-border bg-card">
                  <div className="text-lg font-bold text-foreground">{validationResult.total_rows}</div>
                  <div className="text-[11px] text-muted-foreground">Total Rows</div>
                </div>
                <div className="p-2.5 rounded-lg border border-border bg-card">
                  <div className="text-lg font-bold text-emerald-600">{validationResult.valid_rows}</div>
                  <div className="text-[11px] text-muted-foreground">Valid Rows</div>
                </div>
                <div className="p-2.5 rounded-lg border border-border bg-card">
                  <div className="text-lg font-bold text-red-600">{validationResult.invalid_rows}</div>
                  <div className="text-[11px] text-muted-foreground">Invalid Rows</div>
                </div>
              </div>

              {validationResult.errors.length > 0 && (
                <div className="mt-3 space-y-1.5">
                  <div className="text-xs font-semibold text-red-600 dark:text-red-400">
                    Row-Level Errors ({validationResult.errors.length}):
                  </div>
                  <div className="max-h-40 overflow-y-auto space-y-1 text-xs border border-border rounded-lg p-2 bg-card">
                    {validationResult.errors.map((err, i) => (
                      <div key={i} className="flex gap-2 text-muted-foreground">
                        <span className="font-mono text-foreground shrink-0 font-medium">
                          {err.row_number === 0 ? "Header" : `Row ${err.row_number}`}:
                        </span>
                        <span className="text-red-500">{err.error}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Audit & Requirements Sidebar */}
        <div className="p-6 rounded-2xl border border-border bg-card space-y-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-foreground">
            <Database className="w-4 h-4 text-emerald-500" />
            <span>Ingestion Governance</span>
          </div>
          <div className="text-xs text-muted-foreground space-y-2.5 leading-relaxed">
            <p>
              <strong className="text-foreground">Deterministic Range Checks:</strong> Ages are restricted to [15, 100], admission grades to [0, 200], and semester grades to [0, 20].
            </p>
            <p>
              <strong className="text-foreground">Academic Consistency:</strong> Curricular units approved cannot exceed enrolled units or evaluation moments.
            </p>
            <p>
              <strong className="text-foreground">Automatic Scoring:</strong> Ingested students are immediately scored with TreeSHAP explanations generated and linked in the triage queue.
            </p>
            <p>
              <strong className="text-foreground">Immutable Audit Log:</strong> Every batch is cryptographically stamped with the uploader identity, timestamp, and row count.
            </p>
          </div>
        </div>
      </div>

      {/* Historical Import Batches Table */}
      <div className="p-6 rounded-2xl border border-border bg-card space-y-4">
        <div className="flex items-center gap-2 text-sm font-semibold text-foreground">
          <Clock className="w-4 h-4 text-blue-500" />
          <span>Historical Import Batches</span>
        </div>

        {loadingBatches ? (
          <div className="text-center py-8 text-xs text-muted-foreground">Loading batches...</div>
        ) : recentBatches.length === 0 ? (
          <div className="text-center py-8 text-xs text-muted-foreground">
            No historical CSV import batches recorded yet.
          </div>
        ) : (
          <div className="border border-border rounded-xl overflow-hidden">
            <table className="w-full text-left text-xs">
              <thead className="bg-muted/50 border-b border-border text-muted-foreground">
                <tr>
                  <th className="py-2.5 px-4 font-semibold">Batch Ref</th>
                  <th className="py-2.5 px-4 font-semibold">Filename</th>
                  <th className="py-2.5 px-4 font-semibold">Uploaded By</th>
                  <th className="py-2.5 px-4 font-semibold">Total Rows</th>
                  <th className="py-2.5 px-4 font-semibold">Valid / Invalid</th>
                  <th className="py-2.5 px-4 font-semibold">Status</th>
                  <th className="py-2.5 px-4 font-semibold">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {recentBatches.map((batch) => (
                  <tr key={batch.id} className="hover:bg-muted/30 transition-colors">
                    <td className="py-2.5 px-4 font-mono font-medium text-foreground">{batch.batch_ref}</td>
                    <td className="py-2.5 px-4 text-muted-foreground">{batch.filename}</td>
                    <td className="py-2.5 px-4 text-muted-foreground">{batch.uploaded_by_username}</td>
                    <td className="py-2.5 px-4 text-foreground font-semibold">{batch.total_rows}</td>
                    <td className="py-2.5 px-4 text-muted-foreground">
                      <span className="text-emerald-600 font-medium">{batch.valid_rows}</span> /{" "}
                      <span className={batch.invalid_rows > 0 ? "text-red-500 font-medium" : ""}>
                        {batch.invalid_rows}
                      </span>
                    </td>
                    <td className="py-2.5 px-4">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase tracking-wider ${
                          batch.status === "completed"
                            ? "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400"
                            : "bg-amber-500/15 text-amber-600 dark:text-amber-400"
                        }`}
                      >
                        {batch.status.replace("_", " ")}
                      </span>
                    </td>
                    <td className="py-2.5 px-4 text-muted-foreground">
                      {new Date(batch.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </motion.div>
  );
}
