import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';
import ChangeCard from './ChangeCard';
import { ExecutionDetails, ResearchSummary } from './Research';
import type { Analysis, ResearchExecution } from './api';

const result: Analysis['result'] = {
  summary: 'The published price changed.', category: 'pricing', confidence: 0.8,
  evidence_references: ['added-1'], observed_facts: [], inferred_implications: ['Could attract buyers.'],
  suggested_marketing_experiment: { title: 'Offer test', hypothesis: 'Test offer awareness',
    target_audience: 'Visitors', proposed_action: 'Compare copy', success_metric: 'Signups' },
  verified_quotes: [{ id: 'added-1', snapshot_id: 'snapshot-1', kind: 'added',
    quote: 'Starter $29', source_url: 'https://example.test/prices', start: 0, end: 11,
    verification: 'exact_match' }],
};

describe('research UI', () => {
  it('renders exact supporting quotations with separate source and snapshot links', () => {
    const html = renderToStaticMarkup(<ResearchSummary result={result} />);
    expect(html).toContain('Exact match');
    expect(html).toContain('<q>Starter $29</q>');
    expect(html).toContain('href="/api/snapshots/snapshot-1"');
    expect(html).toContain('href="https://example.test/prices"');
    expect(html).toContain('Interpretations');
  });

  it('renders provider, analysis status, usage and error details', () => {
    const execution: ResearchExecution = {
      id: 'run', provider: 'anthropic', model: 'configured-model', prompt_version: 'research-v1',
      before_id: 'before', after_id: 'after', started_at: 1, duration_ms: 250,
      input_tokens: 120, output_tokens: 30, retries: 1, estimated_cost_usd: 0.001,
      status: 'failed', error: 'AI returned invalid structured analysis.',
    };
    const html = renderToStaticMarkup(<ExecutionDetails execution={execution} />);
    for (const text of ['Analysis failed', 'anthropic', 'configured-model', 'research-v1',
      '120 input tokens', '30 output tokens', '$0.001000', 'role="alert"', execution.error!]) {
      expect(html).toContain(text);
    }
  });

  it('shows re-analysis and retry to reviewers with read-only history for viewers', () => {
    const props = { change: { id: 'change', page_id: 'page', timestamp: 1, evidence: [],
      analysis: { id: 'analysis', result }, proposal: null }, name: 'Competitor',
    runs: [{ entity_id: 'change', operation: 'analyze', status: 'failed', attempts: 2,
      error: 'AI request timed out.' }], busy: false, act: vi.fn() };
    const allowed = renderToStaticMarkup(<ChangeCard {...props} canReview />);
    expect(allowed).toContain('Re-analyse');
    expect(allowed).toContain('AI request timed out.');
    const viewer = renderToStaticMarkup(<ChangeCard {...props} canReview={false} />);
    expect(viewer).not.toContain('Re-analyse');
    expect(viewer).toContain('Analysis history and usage');
  });
});
