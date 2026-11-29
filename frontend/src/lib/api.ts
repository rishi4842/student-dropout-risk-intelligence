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
