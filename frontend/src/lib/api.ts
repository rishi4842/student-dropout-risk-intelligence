const API_BASE = ""; // Relative path to use Next.js same-origin rewrite proxy

export interface User {
  id: number;
  username: string;
  email: string;
  role: "super_admin" | "admin" | "advisor" | "counselor";
  is_active: boolean;
}

export interface TriageStudent {
  student_id: number;
  student_ref: string;
  course: string;
  age: number;
  risk: number;
  tier: "High" | "Medium" | "Low";
  pending_recommendations_count: number;
  active_interventions_count: number;
}

export interface InterventionType {
  id: number;
  code: string;
  title: string;
  category: "academic" | "financial" | "wellbeing" | "administrative";
  description?: string;
  default_duration_weeks: number;
}

export interface Review {
  id: number;
  reviewer_user_id: number;
  decision: "approved" | "rejected";
  justification_note: string;
  reviewed_at: string;
}

export interface Outcome {
  id: number;
  intervention_id: number;
  recorded_by_user_id: number;
  retained_status: "retained" | "dropped_out" | "graduated";
  next_term_enrolled: number;
  next_term_approved: number;
  next_term_grade: number;
  evaluation_notes?: string;
  recorded_at: string;
}

export interface Intervention {
  id: number;
  student_id: number;
  intervention_type_id: number;
  intervention_type_title?: string;
  intervention_type_category?: string;
  status: "planned" | "active" | "completed" | "cancelled";
  start_date: string;
  completion_date?: string;
  notes?: string;
  assigned_by_user_id: number;
  outcome?: Outcome;
}

export interface Recommendation {
  id: number;
  student_id: number;
  suggested_intervention_id: number;
  intervention_title?: string;
  intervention_category?: string;
  source: string;
  risk_tier: string;
  rationale: string;
  status: "pending" | "approved" | "rejected";
  created_at: string;
  review?: Review;
}

export interface CaseNote {
  id: number;
  student_id: number;
  author_user_id: number;
  author_username?: string;
  is_confidential: boolean;
  title?: string;
  content: string;
  created_at: string;
}

export interface PredictResponse {
  risk: number;
  raw_p: number;
  tier: "High" | "Medium" | "Low";
  threshold: number;
  is_flagged?: boolean;
  flagged?: boolean;
  risk_gap_pp?: number;
  probs: {
    Dropout: number;
    Enrolled: number;
    Graduate: number;
  };
  contributions: Array<{
    feature: string;
    display: string;
    impact: number;
    direction: "Increases Risk" | "Reduces Risk";
  }>;
  talking_points: string[];
  review_window: string;
  suggested_action?: string;
  guideline?: string;
  model_version?: string;
}

export interface SimulateResponse {
  baseline_risk: number;
  baseline_tier: "High" | "Medium" | "Low";
  simulated_risk: number;
  simulated_tier: "High" | "Medium" | "Low";
  risk_diff: number;
  validated_values: Record<string, any>;
}

export interface BatchResponse {
  total_students: number;
  flagged_count: number;
  flagged_rate: number;
  high_risk_count: number;
  medium_risk_count: number;
  low_risk_count: number;
  average_risk: number;
  students: Array<{
    id: number;
    risk: number;
    tier: "High" | "Medium" | "Low";
    flagged: boolean;
    course: string;
    age: number;
    tuition_paid: boolean;
    approved_sem1: number;
    enrolled_sem1: number;
    grade_sem1: number;
    actual_outcome: string;
  }>;
}

export interface OverviewResponse {
  tag: "early" | "full";
  n_test: number;
  threshold: number;
  high_tier_cutoff: number;
  roc_auc: number;
  recall: number;
  precision: number;
  flagged_share: number;
  cost_reduction_nobody: string;
  cost_reduction_all: string;
  tier_counts: { High: number; Medium: number; Low: number };
  risk_distribution: Array<{ bucket: string; count: number; zone: "High" | "Medium" | "Low" }>;
  priority_students: Array<{
    id: number;
    course: string;
    age: number;
    enrolled: number;
    approved: number;
    grade: number;
    tuition: boolean;
    debt: boolean;
    risk: number;
    tier: "High" | "Medium" | "Low";
    actual_outcome: string;
    values: Record<string, any>;
  }>;
}

// =============================================================================
// AUTHENTICATION CLIENT
// =============================================================================
export async function getCurrentUser(): Promise<User | null> {
  try {
    const res = await fetch(`${API_BASE}/api/auth/me`, { credentials: "include" });
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}

export async function loginUser(username: string, password: string): Promise<User> {
  const res = await fetch(`${API_BASE}/api/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({ username, password }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Invalid login credentials.");
  }
  return await res.json();
}

export async function logoutUser(): Promise<void> {
  await fetch(`${API_BASE}/api/auth/logout`, {
    method: "POST",
    credentials: "include",
  });
}

// =============================================================================
// ADVISOR WORKFLOW CLIENT
// =============================================================================
export async function fetchTriageQueue(limit: number = 50): Promise<TriageStudent[]> {
  const res = await fetch(`${API_BASE}/api/advisor/triage-queue?limit=${limit}`, {
    credentials: "include",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to load advisor triage queue.");
  }
  return await res.json();
}

export async function fetchInterventionTypes(): Promise<InterventionType[]> {
  const res = await fetch(`${API_BASE}/api/interventions/types`, {
    credentials: "include",
  });
  if (!res.ok) throw new Error("Failed to load intervention catalogue.");
  return await res.json();
}

export async function fetchStudentRecommendations(studentId: number): Promise<Recommendation[]> {
  const res = await fetch(`${API_BASE}/api/students/${studentId}/recommendations`, {
    credentials: "include",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to fetch student recommendations.");
  }
  return await res.json();
}

export async function generateStudentRecommendations(studentId: number): Promise<Recommendation[]> {
  const res = await fetch(`${API_BASE}/api/students/${studentId}/generate-recommendations`, {
    method: "POST",
    credentials: "include",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to generate algorithmic recommendations.");
  }
  return await res.json();
}

export async function submitRecommendationReview(
  recommendationId: number,
  decision: "approved" | "rejected",
  justificationNote: string
): Promise<Review> {
  const res = await fetch(`${API_BASE}/api/recommendations/${recommendationId}/review`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({
      decision,
      justification_note: justificationNote,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Review submission failed.");
  }
  return await res.json();
}

export async function fetchStudentInterventions(studentId: number): Promise<Intervention[]> {
  const res = await fetch(`${API_BASE}/api/students/${studentId}/interventions`, {
    credentials: "include",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to fetch student interventions.");
  }
  return await res.json();
}

export async function assignManualIntervention(
  studentId: number,
  interventionTypeId: number,
  notes?: string
): Promise<Intervention> {
  const res = await fetch(`${API_BASE}/api/students/${studentId}/interventions`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({
      intervention_type_id: interventionTypeId,
      notes,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to assign intervention.");
  }
  return await res.json();
}

export async function recordInterventionOutcome(
  interventionId: number,
  payload: {
    retained_status: "retained" | "dropped_out" | "graduated";
    next_term_enrolled: number;
    next_term_approved: number;
    next_term_grade: number;
    evaluation_notes?: string;
  }
): Promise<Outcome> {
  const res = await fetch(`${API_BASE}/api/interventions/${interventionId}/outcome`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to record intervention outcome.");
  }
  return await res.json();
}

export async function fetchStudentCaseNotes(studentId: number): Promise<CaseNote[]> {
  const res = await fetch(`${API_BASE}/api/students/${studentId}/notes`, {
    credentials: "include",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to fetch case notes.");
  }
  return await res.json();
}

export async function createCaseNote(
  studentId: number,
  content: string,
  title?: string,
  isConfidential: boolean = false
): Promise<CaseNote> {
  const res = await fetch(`${API_BASE}/api/students/${studentId}/notes`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({
      content,
      title,
      is_confidential: isConfidential,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to save case note.");
  }
  return await res.json();
}

// =============================================================================
// DIAGNOSTIC SCORING & OVERVIEW CLIENT
// =============================================================================
export async function fetchStudentDetails(studentId: number, tag: string = "early"): Promise<any> {
  const res = await fetch(`${API_BASE}/api/students/${studentId}?tag=${tag}`, {
    credentials: "include",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Failed to fetch student details for ID ${studentId}`);
  }
  return await res.json();
}

export async function fetchMetadata() {
  const res = await fetch(`${API_BASE}/api/metadata`);
  if (!res.ok) throw new Error("Failed to load metadata");
  return res.json();
}

export async function fetchRandomStudent(tag: string = "early") {
  const res = await fetch(`${API_BASE}/api/random_student?tag=${tag}`);
  if (!res.ok) throw new Error("Failed to sample student");
  return res.json();
}

export async function predictStudent(tag: string, values: Record<string, any>): Promise<PredictResponse> {
  const res = await fetch(`${API_BASE}/api/predict`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ tag, values }),
  });
  if (!res.ok) throw new Error("Prediction request failed");
  return res.json();
}

export async function simulateIntervention(
  tag: string,
  baseline_values: Record<string, any>,
  tutoring_boost: number,
  grant_relief: boolean,
  grade_boost: number
): Promise<SimulateResponse> {
  const res = await fetch(`${API_BASE}/api/simulate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      tag,
      baseline_values,
      tutoring_boost,
      grant_relief,
      grade_boost,
    }),
  });
  if (!res.ok) throw new Error("Simulation request failed");
  return res.json();
}

export async function uploadBatchFile(file: File, tag: string = "early"): Promise<BatchResponse> {
  const formData = new FormData();
  formData.append("file", file);
  const res = await fetch(`${API_BASE}/api/batch?tag=${tag}`, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Batch scoring failed");
  }
  return res.json();
}

export async function fetchGovernance() {
  const res = await fetch(`${API_BASE}/api/governance`);
  if (!res.ok) throw new Error("Failed to load governance metrics");
  return res.json();
}

export async function fetchOverview(tag: "early" | "full" = "early"): Promise<OverviewResponse> {
  const res = await fetch(`${API_BASE}/api/overview?tag=${tag}`);
  if (!res.ok) throw new Error("Failed to load overview analytics");
  return res.json();
}

export async function fetchSampleBatch(tag: "early" | "full" = "early", n: number = 50): Promise<BatchResponse> {
  const res = await fetch(`${API_BASE}/api/sample_batch?tag=${tag}&n=${n}`);
  if (!res.ok) throw new Error("Failed to sample batch cohort");
  return res.json();
}

// =============================================================================
// PHASE 6: IMPORTS, AUDITING & GOVERNANCE APIs
// =============================================================================

export interface ImportValidationErrorItem {
  row_number: number;
  error: string;
}

export interface ImportValidationResult {
  filename: string;
  total_rows: number;
  valid_rows: number;
  invalid_rows: number;
  is_ready_for_import: boolean;
  errors: { row_number: number; error: string }[];
}

export interface ImportBatchRecord {
  id: number;
  batch_ref: string;
  filename: string;
  uploaded_by_username: string;
  total_rows: number;
  valid_rows: number;
  invalid_rows: number;
  status: string;
  error_summary?: string;
  created_at: string;
}

export interface SubgroupFairnessMetric {
  feature: string;
  raw_value: string;
  label: string;
  sample_size: number;
  dropout_rate: number;
  recall_tpr: number;
  false_alarm_fpr: number;
  flagged_share: number;
  disparate_impact_ratio: number | null;
  four_fifths_compliance: string;
}

export interface FairnessReportResponse {
  tag: string;
  model_version: string;
  model_sha256: string;
  report_id: number | null;
  metrics: SubgroupFairnessMetric[];
}

export interface AdvisorCaseloadItem {
  id: number;
  username: string;
  email: string;
  is_active: boolean;
  caseload_count: number;
}

export interface AuditLogRecord {
  id: number;
  user_id?: number;
  username: string;
  action: string;
  resource_type: string;
  resource_id?: string;
  detail_json?: string;
  ip_address?: string;
  timestamp: string;
}

export async function validateImportCsv(file: File): Promise<ImportValidationResult> {
  const formData = new FormData();
  formData.append("file", file);
  const res = await fetch(`${API_BASE}/api/imports/validate`, {
    method: "POST",
    credentials: "include",
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Validation failed");
  }
  return res.json();
}

export async function uploadImportCsv(file: File): Promise<ImportBatchRecord> {
  const formData = new FormData();
  formData.append("file", file);
  const res = await fetch(`${API_BASE}/api/imports/upload`, {
    method: "POST",
    credentials: "include",
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "CSV Ingestion failed");
  }
  return res.json();
}

export async function listImportBatches(): Promise<ImportBatchRecord[]> {
  const res = await fetch(`${API_BASE}/api/imports/batches`, {
    credentials: "include",
  });
  if (!res.ok) throw new Error("Failed to load historical import batches");
  return res.json();
}

export async function fetchFairnessReport(tag: string = "early"): Promise<FairnessReportResponse> {
  const res = await fetch(`${API_BASE}/api/governance/fairness?tag=${tag}`, {
    credentials: "include",
  });
  if (!res.ok) throw new Error("Failed to load subgroup fairness report");
  return res.json();
}

export async function listAdminUsers(): Promise<User[]> {
  const res = await fetch(`${API_BASE}/api/admin/users`, {
    credentials: "include",
  });
  if (!res.ok) throw new Error("Failed to list staff accounts");
  return res.json();
}

export async function createAdminUser(data: {
  username: string;
  email: string;
  password: string;
  role: string;
}): Promise<User> {
  const res = await fetch(`${API_BASE}/api/admin/users`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to provision staff account");
  }
  return res.json();
}

export async function toggleUserActive(userId: number): Promise<User> {
  const res = await fetch(`${API_BASE}/api/admin/users/${userId}/toggle-active`, {
    method: "POST",
    credentials: "include",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to update account status");
  }
  return res.json();
}

export async function fetchAdvisorsWithCaseload(): Promise<AdvisorCaseloadItem[]> {
  const res = await fetch(`${API_BASE}/api/admin/advisors`, {
    credentials: "include",
  });
  if (!res.ok) throw new Error("Failed to fetch advisor caseloads");
  return res.json();
}

export async function fetchAuditLogs(limit: number = 100): Promise<AuditLogRecord[]> {
  const res = await fetch(`${API_BASE}/api/admin/audit-log?limit=${limit}`, {
    credentials: "include",
  });
  if (!res.ok) throw new Error("Failed to fetch audit log trail");
  return res.json();
}

// =============================================================================
// PHASE 7: RAG KNOWLEDGE BASE & POLICY CITATION APIs
// =============================================================================

export interface DocumentVersionItem {
  id: number;
  version_tag: string;
  effective_date: string;
  status: string;
  created_at: string;
  chunks_count: number;
}

export interface DocumentItem {
  id: number;
  title: string;
  category: string;
  owner_dept: string;
  role_visibility: string;
  is_synthetic: boolean;
  created_at: string;
  versions: DocumentVersionItem[];
}

export interface PolicyCitationItem {
  chunk_id: number;
  document_id: number;
  document_title: string;
  version_tag: string;
  category: string;
  section_heading: string;
  clause_number?: string;
  effective_date: string;
  content: string;
  relevance_score: number;
  is_synthetic: boolean;
}

export interface SearchKnowledgeResponse {
  status: string;
  query?: string;
  count: number;
  message?: string;
  citations: PolicyCitationItem[];
}

export async function fetchKnowledgeDocuments(category?: string): Promise<DocumentItem[]> {
  const url = category && category !== "all"
    ? `${API_BASE}/api/knowledge/documents?category=${category}`
    : `${API_BASE}/api/knowledge/documents`;
  const res = await fetch(url, { credentials: "include" });
  if (!res.ok) throw new Error("Failed to load knowledge base documents");
  return res.json();
}

export async function searchKnowledgePolicies(
  query: string,
  category?: string,
  limit: number = 5,
  minRelevance: number = 0.35
): Promise<SearchKnowledgeResponse> {
  let url = `${API_BASE}/api/knowledge/search?q=${encodeURIComponent(query)}&limit=${limit}&min_relevance=${minRelevance}`;
  if (category && category !== "all") {
    url += `&category=${encodeURIComponent(category)}`;
  }
  const res = await fetch(url, { credentials: "include" });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Knowledge search failed");
  }
  return res.json();
}

export async function createKnowledgeDocument(data: {
  title: string;
  category: string;
  owner_dept?: string;
  role_visibility?: string;
  version_tag: string;
  effective_date: string;
  content: string;
}): Promise<DocumentItem> {
  const res = await fetch(`${API_BASE}/api/knowledge/documents`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to create document");
  }
  return res.json();
}

export async function publishDocumentVersion(versionId: number): Promise<{ status: string }> {
  const res = await fetch(`${API_BASE}/api/knowledge/versions/${versionId}/publish`, {
    method: "POST",
    credentials: "include",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to publish version");
  }
  return res.json();
}

// -------------------------------------------------------------
// Phase 8: GenAI Advisor Assistant Types & API Clients
// -------------------------------------------------------------

export interface AIGenerationResponse {
  run_id: number;
  task_type: string;
  output: string;
  is_fallback: boolean;
  validation_passed: boolean;
  latency_ms: number;
  policy_citations_count: number;
  disclaimer: string;
}

export interface LLMRunItem {
  id: number;
  student_id: number;
  user_id: number;
  task_type: string;
  prompt_hash: string;
  prompt_template: string;
  output_text: string;
  validation_passed: boolean;
  validation_notes?: string;
  is_fallback: boolean;
  latency_ms: number;
  created_at: string;
}

export async function generateStudentAISummary(studentId: number, focusArea?: string): Promise<AIGenerationResponse> {
  const res = await fetch(`${API_BASE}/api/students/${studentId}/ai/summary`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ focus_area: focusArea || null }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to generate AI summary");
  }
  return res.json();
}

export async function generateStudentOutreachDraft(studentId: number, channel?: string): Promise<AIGenerationResponse> {
  const res = await fetch(`${API_BASE}/api/students/${studentId}/ai/draft-message`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ channel: channel || "email" }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to draft outreach message");
  }
  return res.json();
}

export async function explainStudentIntervention(studentId: number, interventionTitle: string): Promise<AIGenerationResponse> {
  const res = await fetch(`${API_BASE}/api/students/${studentId}/ai/explain-intervention`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ intervention_title: interventionTitle }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to explain intervention");
  }
  return res.json();
}

export async function askStudentAICaseQuestion(studentId: number, question: string): Promise<AIGenerationResponse> {
  const res = await fetch(`${API_BASE}/api/students/${studentId}/ai/ask`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to query AI advisor");
  }
  return res.json();
}

export async function fetchStudentLLMRuns(studentId: number): Promise<LLMRunItem[]> {
  const res = await fetch(`${API_BASE}/api/students/${studentId}/ai/runs`, {
    credentials: "include",
  });
  if (!res.ok) throw new Error("Failed to load AI audit log");
  return res.json();
}

// -------------------------------------------------------------
// Phase 9: Controlled Agent & Action Plan Types & API Clients
// -------------------------------------------------------------

export interface ActionPlanItem {
  item_id: number;
  intervention_type_id: number;
  intervention_code: string;
  intervention_title: string;
  category: string;
  default_duration_weeks: number;
  priority: string;
  rationale: string;
  policy_grounding: string;
  status: "pending" | "approved" | "rejected";
  review_note?: string;
}

export interface ActionPlanDetail {
  id: number;
  student_id: number;
  agent_run_id: number;
  created_by_user_id: number;
  status: "pending_review" | "approved" | "partially_approved" | "rejected";
  summary: string;
  items: ActionPlanItem[];
  review_notes?: string;
  reviewer_user_id?: number;
  reviewed_at?: string;
  created_at: string;
}

export interface AgentStep {
  id: number;
  step_number: number;
  step_name: string;
  input_summary: string;
  output_summary: string;
  status: string;
  created_at: string;
}

export interface AgentRunDetail {
  id: number;
  student_id: number;
  advisor_user_id: number;
  status: string;
  total_steps: number;
  error_message?: string;
  started_at: string;
  completed_at?: string;
  steps: AgentStep[];
}

export async function prepareStudentActionPlan(studentId: number): Promise<any> {
  const res = await fetch(`${API_BASE}/api/students/${studentId}/agent/prepare-plan`, {
    method: "POST",
    credentials: "include",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to prepare action plan");
  }
  return res.json();
}

export async function fetchStudentActionPlans(studentId: number): Promise<ActionPlanDetail[]> {
  const res = await fetch(`${API_BASE}/api/students/${studentId}/agent/action-plans`, {
    credentials: "include",
  });
  if (!res.ok) throw new Error("Failed to load student action plans");
  return res.json();
}

export async function fetchAgentRunTrace(runId: number): Promise<AgentRunDetail> {
  const res = await fetch(`${API_BASE}/api/agent/runs/${runId}`, {
    credentials: "include",
  });
  if (!res.ok) throw new Error("Failed to load agent run trace");
  return res.json();
}

export async function reviewActionPlan(
  planId: number,
  decision: "approved" | "partially_approved" | "rejected",
  justificationNote: string,
  itemDecisions?: { item_id: number; status: string; note?: string }[]
): Promise<any> {
  const res = await fetch(`${API_BASE}/api/action-plans/${planId}/review`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      decision,
      justification_note: justificationNote,
      item_decisions: itemDecisions || [],
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to submit action plan review");
  }
  return res.json();
}

// -------------------------------------------------------------
// Phase 10: Outcome & Feedback Intelligence Types & API Clients
// -------------------------------------------------------------

export interface InterventionEfficacyItem {
  intervention_type_id: number;
  code: string;
  title: string;
  category: string;
  sample_size: number;
  is_suppressed: boolean;
  retention_rate?: number;
  avg_next_term_approved?: number;
  avg_next_term_grade?: number;
  suppression_note?: string;
  association_statement?: string;
}

export interface InterventionEfficacyResponse {
  total_outcomes_recorded: number;
  minimum_privacy_threshold: number;
  efficacy_by_intervention: InterventionEfficacyItem[];
  governance_caveat: string;
}

export interface WorkflowVelocityResponse {
  recommendations: {
    total_generated: number;
    pending: number;
    approved: number;
    rejected: number;
    approval_rate: number;
    override_rate: number;
  };
  action_plans: {
    total_generated: number;
    pending_review: number;
    approved: number;
    partially_approved: number;
    rejected: number;
  };
  velocity: {
    median_review_latency_hours: number;
    target_service_level_hours: number;
    compliance_status: string;
  };
}

export interface SubgroupItem {
  category: string;
  group_name: string;
  sample_size: number;
  is_suppressed: boolean;
  high_risk_flag_rate?: number;
  intervention_coverage_rate?: number;
}

export interface SubgroupMonitoringResponse {
  total_students_monitored: number;
  privacy_threshold: number;
  programs: SubgroupItem[];
  age_cohorts: SubgroupItem[];
  financial_cohorts: SubgroupItem[];
}

export interface FeatureDriftItem {
  feature: string;
  baseline_mean: number;
  active_mean: number;
  z_drift: number;
}

export interface DistributionDriftResponse {
  overall_status: string;
  max_z_drift: number;
  cohort_sample_size: number;
  evaluated_at: string;
  drift_indicators: FeatureDriftItem[];
  retraining_policy: string;
}

export async function fetchInterventionEfficacy(): Promise<InterventionEfficacyResponse> {
  const res = await fetch(`${API_BASE}/api/analytics/outcomes`, {
    credentials: "include",
  });
  if (!res.ok) throw new Error("Failed to load intervention outcomes analytics");
  return res.json();
}

export async function fetchWorkflowVelocity(): Promise<WorkflowVelocityResponse> {
  const res = await fetch(`${API_BASE}/api/analytics/workflow`, {
    credentials: "include",
  });
  if (!res.ok) throw new Error("Failed to load advisor workflow velocity");
  return res.json();
}

export async function fetchSubgroupMonitoring(): Promise<SubgroupMonitoringResponse> {
  const res = await fetch(`${API_BASE}/api/analytics/subgroups`, {
    credentials: "include",
  });
  if (!res.ok) throw new Error("Failed to load subgroup equity monitoring");
  return res.json();
}

export async function fetchDistributionDrift(): Promise<DistributionDriftResponse> {
  const res = await fetch(`${API_BASE}/api/analytics/drift`, {
    credentials: "include",
  });
  if (!res.ok) throw new Error("Failed to load distribution drift metrics");
  return res.json();
}
