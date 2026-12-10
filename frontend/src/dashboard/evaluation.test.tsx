import { renderToStaticMarkup } from 'react-dom/server';
import { expect, it } from 'vitest';
import Evaluation, { BenchmarkComparison } from './Evaluation';

it('renders benchmark rates, coverage, latency, and missing cost separately', () => {
  const html = renderToStaticMarkup(<BenchmarkComparison runs={[{
    id: 'fixture-run', provider: 'openai', model: 'fixture-model', prompt_version: 'research-v2',
    dataset_digest: '123456789123abcdef', cases: 36, in_flight: 1, created_at: 1, live: true,
    ceiling_usd: 2, budget_accounted_usd: 0.5,
    metrics: { sample_size: 12, failed: 1, classification_accuracy: 0.75,
      quotation_exact_match_rate: 1, mean_latency_ms: 400, input_tokens: 4000,
      output_tokens: 1000, estimated_cost_usd: null, priced_cases: 0 },
  }]} />);
  for (const text of ['fixture-model', 'research-v2', '12 / 36', '75.0%', '100.0%', '400 ms',
    '4000 / 1000', '$0.500000 / $2.000000', '0 priced', 'exploratory']) {
    expect(html).toContain(text);
  }
});

it('reserves the unblinded comparison export for owners', () => {
  expect(renderToStaticMarkup(<Evaluation role="owner" />)).toContain('Export comparison JSON');
  expect(renderToStaticMarkup(<Evaluation role="reviewer" />)).not.toContain('Export comparison JSON');
});
