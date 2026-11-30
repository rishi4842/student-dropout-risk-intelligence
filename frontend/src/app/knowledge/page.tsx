"use client";

import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  BookOpen,
  Search,
  FileText,
  ShieldAlert,
  Calendar,
  Layers,
  ArrowRight,
  Plus,
  RefreshCw,
  CheckCircle2,
  AlertTriangle,
  Lock,
} from "lucide-react";
import {
  DocumentItem,
  PolicyCitationItem,
  SearchKnowledgeResponse,
  fetchKnowledgeDocuments,
  searchKnowledgePolicies,
  createKnowledgeDocument,
} from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

const CATEGORIES = [
  { id: "all", label: "All Categories" },
  { id: "academic", label: "Academic Regulations" },
  { id: "financial", label: "Tuition & Financial Relief" },
  { id: "attendance", label: "Working Student & Attendance" },
  { id: "counselling", label: "Psychological Support" },
];

export default function KnowledgeBasePage() {
  const { user } = useAuth();
  const [activeTab, setActiveTab] = useState<"search" | "catalog">("search");
  const [selectedCategory, setSelectedCategory] = useState("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<PolicyCitationItem[]>([]);
  const [searchStatus, setSearchStatus] = useState<string | null>(null);
  const [searchMessage, setSearchMessage] = useState<string | null>(null);
  const [searching, setSearching] = useState(false);

  // Documents Catalog
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [loadingDocs, setLoadingDocs] = useState(true);

  // Modal state
  const [showAddModal, setShowAddModal] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [newCategory, setNewCategory] = useState("academic");
  const [newDept, setNewDept] = useState("Academic Affairs");
  const [newVersion, setNewVersion] = useState("v1.0");
  const [newDate, setNewDate] = useState("2026-09-01");
  const [newContent, setNewContent] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const loadDocuments = async () => {
    try {
      setLoadingDocs(true);
      const docs = await fetchKnowledgeDocuments();
      setDocuments(docs);
    } catch (e: any) {
      console.error("Failed to load documents:", e);
    } finally {
      setLoadingDocs(false);
    }
  };

  useEffect(() => {
    loadDocuments();
  }, []);

  const handleSearch = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!searchQuery.trim()) return;

    try {
      setSearching(true);
      setSearchStatus(null);
      setSearchMessage(null);
      const res = await searchKnowledgePolicies(searchQuery, selectedCategory);
      setSearchStatus(res.status);
      setSearchMessage(res.message || null);
      setSearchResults(res.citations || []);
    } catch (e: any) {
      setSearchStatus("error");
      setSearchMessage(e.message || "Search failed");
      setSearchResults([]);
    } finally {
      setSearching(false);
    }
  };

  const handleCreateDocument = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      setSubmitting(true);
      await createKnowledgeDocument({
        title: newTitle,
        category: newCategory,
        owner_dept: newDept,
        version_tag: newVersion,
        effective_date: newDate,
        content: newContent,
      });
      setShowAddModal(false);
      setNewTitle("");
      setNewContent("");
      loadDocuments();
    } catch (e: any) {
      alert(e.message || "Failed to create document");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2 }}
      className="space-y-6 max-w-6xl mx-auto"
    >
      <div className="pb-4 border-b border-border flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Institutional Policy Knowledge Base</h1>
          <p className="text-sm text-muted-foreground mt-0.5">
            RAG retrieval engine: semantic vector and lexical policy search with verified section and clause citations.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {user && (user.role === "admin" || user.role === "super_admin") && (
            <button
              onClick={() => setShowAddModal(true)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold bg-blue-600 hover:bg-blue-700 text-white rounded-lg transition-colors"
            >
              <Plus className="w-3.5 h-3.5" />
              Upload Policy
            </button>
          )}
          <button
            onClick={loadDocuments}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium border border-border rounded-lg bg-card hover:bg-muted text-foreground transition-colors"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh
          </button>
        </div>
      </div>

      {/* Synthetic Policy Disclaimer Alert Banner */}
      <div className="p-4 rounded-xl border border-amber-500/30 bg-amber-500/10 text-amber-800 dark:text-amber-300 text-xs flex items-start gap-3">
        <ShieldAlert className="w-5 h-5 shrink-0 mt-0.5 text-amber-600 dark:text-amber-400" />
        <div className="space-y-0.5">
          <p className="font-semibold text-foreground">
            Synthetic Benchmark Policy Pack &bull; Non-Production Regulatory Demo
          </p>
          <p className="text-muted-foreground leading-relaxed">
            These documents model realistic Portuguese Higher Education (ECTS) retention and academic regulations for automated RAG evaluation. No student PII is ever transmitted to the knowledge engine; queries operate strictly on diagnostic policy topics.
          </p>
        </div>
      </div>

      {/* Tab Navigation */}
      <div className="flex gap-2 border-b border-border pb-2">
        <button
          onClick={() => setActiveTab("search")}
          className={`px-4 py-1.5 text-xs font-medium rounded-lg transition-colors ${
            activeTab === "search"
              ? "bg-blue-600 text-white"
              : "text-muted-foreground hover:bg-muted hover:text-foreground"
          }`}
        >
          Policy Search &amp; Citations
        </button>
        <button
          onClick={() => setActiveTab("catalog")}
          className={`px-4 py-1.5 text-xs font-medium rounded-lg transition-colors ${
            activeTab === "catalog"
              ? "bg-blue-600 text-white"
              : "text-muted-foreground hover:bg-muted hover:text-foreground"
          }`}
        >
          Document Catalog ({documents.length})
        </button>
      </div>

      {activeTab === "search" && (
        <div className="space-y-6">
          {/* Search Bar & Category Filters */}
          <div className="p-6 rounded-2xl border border-border bg-card space-y-4 shadow-sm">
            <form onSubmit={handleSearch} className="flex gap-2">
              <div className="relative flex-1">
                <Search className="w-4 h-4 absolute left-3.5 top-1/2 -translate-y-1/2 text-muted-foreground" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Ask a policy topic (e.g., 'tuition installment agreement', 'working student attendance exemption', 'academic probation minimum ECTS')..."
                  className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-border bg-background text-foreground text-xs focus:outline-none focus:ring-2 focus:ring-blue-500/30"
                />
              </div>
              <button
                type="submit"
                disabled={searching || !searchQuery.trim()}
                className="px-5 py-2.5 bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold rounded-xl disabled:opacity-50 transition-colors shrink-0"
              >
                {searching ? "Searching..." : "Retrieve Policy Citations"}
              </button>
            </form>

            <div className="flex flex-wrap items-center gap-1.5 pt-1">
              <span className="text-[11px] font-medium text-muted-foreground mr-1">Category Filter:</span>
              {CATEGORIES.map((cat) => (
                <button
                  key={cat.id}
                  onClick={() => setSelectedCategory(cat.id)}
                  className={`px-2.5 py-1 text-[11px] rounded-lg transition-colors ${
                    selectedCategory === cat.id
                      ? "bg-blue-600 text-white font-medium"
                      : "bg-muted text-muted-foreground hover:text-foreground"
                  }`}
                >
                  {cat.label}
                </button>
              ))}
            </div>
          </div>

          {/* Search Status & Citations List */}
          {searchStatus === "no_matching_policy" && (
            <div className="p-6 rounded-2xl border border-border bg-card text-center space-y-2">
              <AlertTriangle className="w-6 h-6 text-amber-500 mx-auto" />
              <h3 className="text-sm font-semibold text-foreground">No Institutional Policy Found</h3>
              <p className="text-xs text-muted-foreground max-w-md mx-auto">
                {searchMessage || "No published regulations cleared the minimum relevance threshold (0.35). The retrieval engine refuses to guess or hallucinate."}
              </p>
            </div>
          )}

          {searchResults.length > 0 && (
            <div className="space-y-4">
              <div className="flex items-center justify-between text-xs text-muted-foreground px-1">
                <span>Top Citations ({searchResults.length} verified passages)</span>
                <span>Hybrid Fusion: Dense Semantic + Lexical Match</span>
              </div>

              <div className="grid grid-cols-1 gap-4">
                {searchResults.map((c) => (
                  <div
                    key={c.chunk_id}
                    className="p-5 rounded-xl border border-border bg-card space-y-3 hover:border-blue-500/40 transition-colors shadow-sm"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="text-xs font-bold text-foreground">{c.document_title}</span>
                          <span className="text-[10px] px-2 py-0.5 rounded-full font-mono font-semibold bg-muted text-muted-foreground border border-border">
                            {c.version_tag}
                          </span>
                          <span className="text-[10px] px-2 py-0.5 rounded-full uppercase tracking-wider font-semibold bg-blue-500/10 text-blue-600 dark:text-blue-400">
                            {c.category}
                          </span>
                        </div>
                        <h4 className="text-sm font-semibold text-blue-600 dark:text-blue-400 mt-1">
                          {c.section_heading} {c.clause_number ? `(${c.clause_number})` : ""}
                        </h4>
                      </div>

                      <div className="text-right shrink-0">
                        <span className="px-2.5 py-1 rounded-full text-xs font-mono font-bold bg-emerald-500/15 text-emerald-600 dark:text-emerald-400">
                          {Math.round(c.relevance_score * 100)}% Match
                        </span>
                        <div className="text-[10px] text-muted-foreground mt-1 flex items-center gap-1 justify-end">
                          <Calendar className="w-3 h-3" />
                          <span>Eff: {c.effective_date}</span>
                        </div>
                      </div>
                    </div>

                    <div className="p-3.5 rounded-lg bg-muted/30 border border-border text-xs text-foreground font-mono leading-relaxed whitespace-pre-line">
                      {c.content}
                    </div>

                    <div className="flex items-center justify-between text-[11px] text-muted-foreground pt-1">
                      <span>Chunk ID: #{c.chunk_id}</span>
                      <span className="text-blue-500 hover:underline cursor-pointer">
                        Cite in Advisor Recommendation &rarr;
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {activeTab === "catalog" && (
        <div className="space-y-4">
          {loadingDocs ? (
            <div className="text-center py-12 text-xs text-muted-foreground">Loading documents...</div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {documents.map((doc) => (
                <div key={doc.id} className="p-5 rounded-2xl border border-border bg-card space-y-3">
                  <div className="flex items-start justify-between">
                    <div>
                      <span className="text-[10px] font-semibold uppercase tracking-wider px-2 py-0.5 rounded-md bg-muted text-muted-foreground border border-border">
                        {doc.category}
                      </span>
                      <h3 className="font-semibold text-sm text-foreground mt-2">{doc.title}</h3>
                      <p className="text-xs text-muted-foreground mt-0.5">Owner: {doc.owner_dept}</p>
                    </div>
                    {doc.role_visibility === "counselor" && (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-purple-500/15 text-purple-600 dark:text-purple-400">
                        <Lock className="w-3 h-3" />
                        Restricted
                      </span>
                    )}
                  </div>

                  <div className="pt-2 border-t border-border space-y-1.5 text-xs text-muted-foreground">
                    {doc.versions.map((v) => (
                      <div key={v.id} className="flex items-center justify-between py-1 px-2 rounded-lg bg-muted/20">
                        <span className="font-mono font-medium text-foreground">
                          {v.version_tag} &bull; Effective {v.effective_date}
                        </span>
                        <div className="flex items-center gap-2">
                          <span className="text-[11px] text-muted-foreground">{v.chunks_count} clauses</span>
                          <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase bg-emerald-500/15 text-emerald-600 dark:text-emerald-400">
                            {v.status}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Upload/Create Policy Modal */}
      {showAddModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm p-4">
          <div className="bg-card border border-border rounded-2xl p-6 max-w-lg w-full space-y-4 shadow-xl max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between pb-2 border-b border-border">
              <h3 className="font-semibold text-base text-foreground">Author Institutional Policy Document</h3>
              <button
                onClick={() => setShowAddModal(false)}
                className="text-muted-foreground hover:text-foreground text-sm"
              >
                &times;
              </button>
            </div>

            <form onSubmit={handleCreateDocument} className="space-y-3.5 text-xs">
              <div>
                <label className="block font-medium text-foreground mb-1">Document Title</label>
                <input
                  type="text"
                  required
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  placeholder="e.g. Special Examination Season Regulations"
                  className="w-full px-3 py-2 rounded-lg border border-border bg-background text-foreground"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-medium text-foreground mb-1">Category</label>
                  <select
                    value={newCategory}
                    onChange={(e) => setNewCategory(e.target.value)}
                    className="w-full px-3 py-2 rounded-lg border border-border bg-background text-foreground"
                  >
                    <option value="academic">Academic</option>
                    <option value="financial">Financial</option>
                    <option value="attendance">Attendance</option>
                    <option value="counselling">Counselling</option>
                    <option value="regulations">General Regulations</option>
                  </select>
                </div>
                <div>
                  <label className="block font-medium text-foreground mb-1">Version Tag</label>
                  <input
                    type="text"
                    required
                    value={newVersion}
                    onChange={(e) => setNewVersion(e.target.value)}
                    placeholder="e.g. v1.0"
                    className="w-full px-3 py-2 rounded-lg border border-border bg-background text-foreground"
                  />
                </div>
              </div>

              <div>
                <label className="block font-medium text-foreground mb-1">Effective Date</label>
                <input
                  type="date"
                  required
                  value={newDate}
                  onChange={(e) => setNewDate(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-border bg-background text-foreground"
                />
              </div>

              <div>
                <label className="block font-medium text-foreground mb-1">
                  Policy Body (Markdown with # Headings &amp; § Clauses)
                </label>
                <textarea
                  rows={8}
                  required
                  value={newContent}
                  onChange={(e) => setNewContent(e.target.value)}
                  placeholder="# Section 1: Heading&#10;§ 1.1 Clause description...&#10;§ 1.2 Additional clause..."
                  className="w-full px-3 py-2 rounded-lg border border-border bg-background text-foreground font-mono"
                />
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
                  {submitting ? "Indexing..." : "Publish Document"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </motion.div>
  );
}
