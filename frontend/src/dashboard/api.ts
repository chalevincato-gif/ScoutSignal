export type Brand = { id: string; name: string };
export type Mode = { auth_mode: 'demo' | 'authenticated'; monitor_mode: string; llm_mode: string };
export type Page = {
  id: string; competitor_name: string; url: string;
  monitor_source: string | null; watch_id: string | null;
  monitoring_enabled: boolean; interval_minutes: number; next_check: number | null;
  last_success: number | null; last_attempt: number | null;
};
export type Evidence = {
  id: string; snapshot_id: string; kind: 'added' | 'removed' | 'context'; quote: string;
};
export type Experiment = {
  title: string; hypothesis: string; target_audience: string;
  proposed_action: string; success_metric: string;
};
export type Proposal = {
  id: string; status: 'pending' | 'approved' | 'rejected'; experiment: Experiment;
  audit: null | { reviewer: string | null; previous_status: string; new_status: string;
    timestamp: number; comment: string | null };
};
export type VerifiedQuotation = Evidence & {
  source_url: string; start: number; end: number; verification: 'exact_match';
};
export type ResearchInterpretation = {
  change_assessment: string; competitor_positioning: string | null;
  pricing_and_promotions: string | null; products_and_offerings: string | null;
  audience_observations: string | null; strategic_opportunities: string[]; uncertainty: string;
};
export type Analysis = { id: string; result: {
  summary: string; category: string; confidence: number; evidence_references: string[];
  observed_facts: Evidence[]; inferred_implications: string[];
  suggested_marketing_experiment: Experiment;
  research?: ResearchInterpretation | null; verified_quotes?: VerifiedQuotation[];
  factual_claims?: { text: string; evidence_references: string[] }[];
  decision_reason?: string | null;
} };
export type Change = {
  id: string; page_id: string; timestamp: number; evidence: Evidence[];
  analysis: Analysis | null; proposal: Proposal | null;
};
export type ResearchExecution = {
  id: string; provider: string; model: string; prompt_version: string;
  before_id: string; after_id: string; started_at: number; duration_ms: number | null;
  input_tokens: number | null; output_tokens: number | null; retries: number; status: string;
  estimated_cost_usd: number | null; error: string | null;
};
export type ResearchHistoryItem = {
  analysis: Analysis | null; execution: ResearchExecution | null; proposal: Proposal | null;
};
export type WorkspaceUsage = {
  month: string; executions: number; input_tokens: number; output_tokens: number;
  estimated_cost_usd: number | null; priced_executions: number; monthly_budget_usd: number | null;
};
export type Run = {
  entity_id: string; operation: string; status: string; error: string | null; attempts: number;
};
export type DashboardData = { pages: Page[]; changes: Change[]; runs: Run[] };
export type ActionResult = { count: number };

export type Account = { workspace_name: string; role: 'owner' | 'reviewer' | 'viewer';
  email: string | null; csrf: string | null };

let csrf: string | null = null;
export function setCsrf(value: string | null) { csrf = value; }

export class RequestError extends Error {
  constructor(message: string, readonly status: number) { super(message); }
}

export async function request<T>(path: string, body?: object, method = 'POST'): Promise<T> {
  const response = await fetch('/api' + path, body === undefined ? undefined : {
    method, headers: { 'Content-Type': 'application/json', ...(csrf ? { 'X-CSRF-Token': csrf } : {}) },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    const detail = payload?.detail;
    if (typeof detail === 'string') throw new RequestError(detail, response.status);
    if (Array.isArray(detail)) throw new Error(detail.map(item => item.msg).join(' '));
    throw new Error('Request failed (HTTP ' + response.status + ').');
  }
  return response.json() as Promise<T>;
}

export function counts(data: DashboardData) {
  return {
    watches: data.pages.filter(page => page.watch_id).length,
    changes: data.changes.length,
    pending: data.changes.filter(change => change.proposal?.status === 'pending').length,
  };
}

export function retrievalMessage(count: number) {
  return count === 0 ? 'No new text changes. Check again after the monitor records a new snapshot.'
    : count === 1 ? 'Retrieved 1 change.' : 'Retrieved ' + count + ' changes.';
}
