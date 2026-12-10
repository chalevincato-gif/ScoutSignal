import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { request } from './api';
import type { Account } from './api';
import { PageHeading } from './ui';
import './evaluation.css';

type Metrics = Record<string, number | null>;
type Run = {
  id: string; provider: string; model: string; prompt_version: string; dataset_digest: string;
  cases: number; in_flight: number; created_at: number; live: boolean;
  last_case_attempt_at?: number | null;
  api_cost_usd?: number | null; ceiling_usd: number | null; budget_accounted_usd: number | null; metrics: Metrics;
};
type LocalStatus = {
  available: boolean; ready: boolean; active: boolean; model: string;
  last_inference: { started_at: number; status: string; model: string } | null;
  mean_latency_ms: number | null;
};
type Batch = {
  id: string; name: string; published: boolean; samples: number; samples_ready: number;
  review_submissions: number; minimum_reviewers: number;
};
type Summary = { runs: Run[]; batches: Batch[] };
type Dimension = {
  ratings: number; mean: number | null; exact_agreement: number | null;
  mean_absolute_disagreement: number | null; reviewer_pairs: number; histogram: Record<string, number>;
};
type HumanGroup = {
  run_id: string; provider: string; model: string; prompt_version: string; samples: number; reviewers: number;
  dimensions: Record<string, Dimension>;
  submissions: { blind_id: string; case_id: string; individual_scores: {
    reviewer_id: string; scores: Record<string, number>; comment: string | null;
  }[] }[];
};

const rubric: Record<string, string> = {
  factual_accuracy: 'Factual accuracy', evidence_relevance: 'Evidence relevance',
  unsupported_claims: 'Freedom from unsupported claims', strategic_usefulness: 'Strategic usefulness',
  experiment_actionability: 'Experiment actionability', confidence_calibration: 'Confidence calibration',
};
const labels: Record<string, string> = {
  classification_accuracy: 'Classification accuracy', assessment_accuracy: 'Assessment accuracy',
  ambiguous_accuracy: 'Ambiguous-case accuracy',
  meaningful_precision: 'Meaningful-change precision', meaningful_recall: 'Meaningful-change recall',
  false_positive_rate: 'False positive rate', structured_output_validity: 'Schema validity',
  grounding_validity: 'Grounding validity', citation_set_accuracy: 'Expected citation set',
  citation_precision: 'Citation precision', citation_recall: 'Citation recall',
  evidence_reference_validity: 'Evidence reference validity', quotation_exact_match_rate: 'Exact quotation match',
  unsupported_presented_fact_rate: 'Unsupported structured facts',
  unsupported_reference_rate: 'Unsupported evidence references',
  analysis_completeness: 'Research completeness', experiment_completeness: 'Experiment completeness',
};
const pct = (value: number | null) => value === null ? '—' : (value * 100).toFixed(1) + '%';
const usd = (value: number | null | undefined) => value == null ? '—' : '$' + value.toFixed(6);

// Documented in docs/V035_EXPERIMENT_REPORT.md under Reduced A versus E evaluation.
const frozenComparison = [
  ['Category accuracy', '56.2%', '81.2%', '68.2%', '68.2%'],
  ['Meaningful-change precision', '58.3%', '61.5%', '50.0%', '52.6%'],
  ['Meaningful-change recall', '87.5%', '100.0%', '90.0%', '100.0%'],
  ['False-positive rate', '62.5%', '62.5%', '75.0%', '75.0%'],
  ['Citation precision', '69.2%', '57.7%', '65.0%', '60.5%'],
  ['Citation recall', '52.9%', '88.2%', '48.1%', '85.2%'],
  ['Evidence verification', '75.0%', '100.0%', '81.8%', '100.0%'],
  ['Mean latency', '102.46 s', '92.71 s', '89.17 s', '80.77 s'],
];

function FrozenComparison() {
  return <details className="evaluation-panel evaluation-reference">
    <summary>Frozen v0.3.5 benchmark</summary>
    <p className="evaluation-muted">Reduced A/E comparison on synthetic data. A used the original prompt and E combined the interventions.
      The original five-arm matrix remains incomplete. Independent human ratings are pending.</p>
    <div className="table-wrap" tabIndex={0} role="region" aria-label="Frozen A and E metrics">
      <table className="data-table frozen-table">
        <thead><tr><th scope="col" rowSpan={2}>Metric</th><th scope="colgroup" colSpan={2}>Development (16 cases)</th>
          <th scope="colgroup" colSpan={2}>Holdout (22 cases)</th></tr>
          <tr><th scope="col">Arm A</th><th scope="col">Arm E</th><th scope="col">Arm A</th><th scope="col">Arm E</th></tr></thead>
        <tbody>{frozenComparison.map(([metric, ...values]) => <tr key={metric}>
          <th scope="row">{metric}</th>{values.map((value, index) => <td key={index}>{value}</td>)}
        </tr>)}</tbody>
      </table>
    </div>
    <p className="evaluation-muted">Failed cases remain in the primary scoring denominators. Mean latency includes the deterministic cases.</p>
  </details>;
}

export function BenchmarkComparison({ runs }: { runs: Run[] }) {
  const [cohort, setCohort] = useState('');
  const [outcome, setOutcome] = useState('');
  const [metric, setMetric] = useState('classification_accuracy');
  const comparisonKey = (run: Run) => JSON.stringify([run.dataset_digest, run.prompt_version]);
  const cohorts = new Map(runs.map(run => [comparisonKey(run), run]));
  if (!runs.length) return <p>No evaluation runs are visible yet.</p>;
  const activeCohort = cohorts.has(cohort) ? cohort : comparisonKey(runs[0]);
  const visible = runs.filter(run => comparisonKey(run) === activeCohort &&
    (!outcome || (outcome === 'failed' && (run.metrics.failed ?? 0) > 0) ||
      (outcome === 'active' && run.in_flight > 0) ||
      (outcome === 'completed' && (run.metrics.sample_size ?? 0) > 0)));
  return <div className="evaluation-panel">
    <h3>Benchmark results and history</h3>
    <p className="evaluation-muted">Results are grouped by dataset digest and prompt version. Synthetic benchmark results are exploratory.</p>
    <div className="evaluation-filters">
      <label>Dataset and prompt<select value={activeCohort} onChange={event => setCohort(event.target.value)}>
        {[...cohorts].map(([key, run]) => <option key={key} value={key}>
          {run.dataset_digest.slice(0, 12)} · {run.prompt_version}
        </option>)}
      </select></label>
      <label>Run outcome<select value={outcome} onChange={event => setOutcome(event.target.value)}>
        <option value="">All outcomes</option>
        <option value="completed">Has completed cases</option>
        <option value="failed">Has failed cases</option>
        <option value="active">Has cases in flight</option>
      </select></label>
      <label>Comparison metric<select value={metric} onChange={event => setMetric(event.target.value)}>
        {Object.entries(labels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
      </select></label>
    </div>
    {!visible.length ? <p role="status">No runs match the selected filters.</p> : <>
    <figure className="evaluation-chart">
      <figcaption>{labels[metric]} · {visible.length} {visible.length === 1 ? 'run' : 'runs'}</figcaption>
      <ul>
        {visible.map((run, index) => {
          const value = run.metrics[metric];
          return <li key={run.id}>
            <span>{index + 1}. {run.model}</span>
            <div className="evaluation-track" aria-hidden="true">
              {value != null && <div style={{ width: pct(value) }} />}
            </div>
            <strong>{value == null ? 'Unavailable' : pct(value)}</strong>
          </li>;
        })}
      </ul>
    </figure>
    <div className="evaluation-table" tabIndex={0} role="region" aria-label="Benchmark run metrics"><table>
      <thead><tr><th scope="col">Metric</th>{visible.map((run, index) =>
        <th scope="col" key={run.id}>{index + 1}. {run.provider === 'mock' ? 'Deterministic mock' : run.provider} / {run.model}<br />{run.prompt_version}<br />
          {new Date(run.created_at * 1000).toLocaleString()}<br />Dataset {run.dataset_digest.slice(0, 12)}</th>)}</tr></thead>
      <tbody>
        <tr><th scope="row">Completed / planned</th>{visible.map(run => <td key={run.id}>{run.metrics.sample_size} / {run.cases}</td>)}</tr>
        <tr><th scope="row">Failed / in flight</th>{visible.map(run => <td key={run.id}>{run.metrics.failed} / {run.in_flight}</td>)}</tr>
        <tr><th scope="row">Last case attempt</th>{visible.map(run => <td key={run.id}>
          {run.last_case_attempt_at == null ? '—' : new Date(run.last_case_attempt_at * 1000).toLocaleString()}
        </td>)}</tr>
        {Object.entries(labels).map(([key, label]) => <tr key={key}><th scope="row">{label}</th>
          {visible.map(run => <td key={run.id}>{pct(run.metrics[key] ?? null)}</td>)}</tr>)}
        <tr><th scope="row">Mean latency</th>{visible.map(run => <td key={run.id}>{run.metrics.mean_latency_ms ?? '—'} ms</td>)}</tr>
        <tr><th scope="row">Input / output tokens</th>{visible.map(run => <td key={run.id}>
          {run.metrics.input_tokens ?? '—'} / {run.metrics.output_tokens ?? '—'}</td>)}</tr>
        <tr><th scope="row">API cost</th>{visible.map(run => <td key={run.id}>
          {run.api_cost_usd === 0 ? '$0' : usd(run.api_cost_usd)}</td>)}</tr>
        <tr><th scope="row">Estimated cost</th>{visible.map(run => <td key={run.id}>
          {usd(run.metrics.estimated_cost_usd)} ({run.metrics.priced_cases} priced)</td>)}</tr>
        <tr><th scope="row">Cost per success</th>{visible.map(run => <td key={run.id}>{usd(run.metrics.cost_per_successful_analysis_usd)}</td>)}</tr>
        <tr><th scope="row">Budget accounted / ceiling</th>{visible.map(run => <td key={run.id}>
          {usd(run.budget_accounted_usd)} / {usd(run.ceiling_usd)}</td>)}</tr>
      </tbody>
    </table></div>
    </>}
  </div>;
}

function HumanResults({ groups }: { groups: HumanGroup[] }) {
  return <>{groups.map(group => <section key={group.run_id}>
    <h4>{group.provider} / {group.model} · {group.prompt_version}</h4>
    <p>{group.samples} samples · {group.reviewers} distinct reviewers</p>
    <ul>{Object.entries(group.dimensions).map(([key, item]) => <li key={key}>
      {rubric[key]} · mean {item.mean?.toFixed(2) ?? '—'} / 5 · {item.ratings} ratings
      {' · '}{pct(item.exact_agreement)} exact agreement across {item.reviewer_pairs} reviewer pairs
      {' · '}mean absolute disagreement {item.mean_absolute_disagreement?.toFixed(2) ?? '—'}
      <br />{Object.entries(item.histogram).map(([score, count]) => score + ': ' + count).join(' · ')}
    </li>)}</ul>
    <details><summary>Individual reviews</summary>
      {group.submissions.map(sample => <div key={sample.blind_id}>
        <h5>{sample.case_id} · {sample.blind_id}</h5>
        <ul>{sample.individual_scores.map(item => <li key={item.reviewer_id}>
          Reviewer {item.reviewer_id} · {Object.entries(item.scores).map(([key, score]) =>
            rubric[key] + ' ' + score).join(' · ')}
          {item.comment && <p>{item.comment}</p>}
        </li>)}</ul>
      </div>)}
    </details>
  </section>)}</>;
}

export default function Evaluation({ role }: { role: Account['role'] }) {
  const [local, setLocal] = useState<LocalStatus | null>(null);
  const [statusError, setStatusError] = useState(false);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [result, setResult] = useState<{ id: string; groups: HumanGroup[] } | null>(null);
  const [revision, setRevision] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  useEffect(() => {
    let active = true;
    request<Summary>('/evaluations').then(value => { if (active) setSummary(value); })
      .catch(cause => { if (active) setError(cause.message); });
    request<LocalStatus>('/local-inference').then(value => {
      if (active) { setLocal(value); setStatusError(false); }
    }).catch(() => { if (active) { setLocal(null); setStatusError(true); } });
    return () => { active = false; };
  }, [revision]);

  async function act(action: () => Promise<void>) {
    setBusy(true); setError(''); setNotice('');
    try { await action(); setRevision(value => value + 1); }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Evaluation action failed.'); }
    finally { setBusy(false); }
  }

  function createBatch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    void act(async () => {
      const batch = await request<{ samples: number; excluded: number }>('/evaluations/reviews', {
        name: form.get('name'), run_ids: selected, minimum_reviewers: Number(form.get('minimum')),
      });
      setNotice('Review batch ready. ' + batch.samples + ' samples, ' + batch.excluded + ' excluded.');
      setSelected([]);
    });
  }

  function importReviews(event: FormEvent<HTMLFormElement>, id: string) {
    event.preventDefault();
    const file = new FormData(event.currentTarget).get('reviews');
    if (!(file instanceof File)) return;
    void act(async () => {
      const data: unknown = JSON.parse(await file.text());
      if (!Array.isArray(data)) throw new Error('Upload a JSON array of scorecards.');
      const response = await request<{ submitted: number }>('/evaluations/reviews/' + id + '/import', data);
      setNotice(response.submitted + ' reviews submitted.');
    });
  }

  return <section id="evaluations" className="evaluation-console">
    <PageHeading title="AI evaluation" description="Compare saved benchmark runs and manage blinded human evaluation.">
        <button className="secondary" disabled={busy} onClick={() => {
          setError(''); setRevision(value => value + 1);
        }}>Refresh evaluations</button>
        {role === 'owner' && <a href="/api/evaluations/export" download>Export comparison JSON</a>}
    </PageHeading>
    <details className="evaluation-panel">
    <summary>Local inference{local && (local.active ? ' · Ollama mode' : ' · Mock mode')}</summary>
    {statusError && <p role="status">Local provider status could not be loaded.</p>}
    {local && <>
      <p>Ollama {local.available ? 'available' : 'unavailable'} · {local.model} ·
        {' '}{local.ready ? 'Model ready' : 'Model not ready'} · {local.active ? 'Ollama mode' : 'Mock mode'}</p>
      <p>Last workspace research attempt {local.last_inference
        ? new Date(local.last_inference.started_at * 1000).toLocaleString() + ' · '
          + local.last_inference.model + ' · ' + local.last_inference.status : '—'}.
        Mean workspace research latency {local.mean_latency_ms == null
          ? '—' : local.mean_latency_ms.toFixed(1) + ' ms'}.</p>
      {!local.available && <p>Install and start Ollama on this machine, then refresh evaluations.
        See the <a href="https://docs.ollama.com/windows">Ollama Windows setup</a>.</p>}
      {local.available && !local.ready && <p>Install a local model with Ollama, then set
        <code> OLLAMA_MODEL</code> to its tag in ScoutSignal.</p>}
      {local.ready && !local.active && <p>Set <code>LLM_MODE=ollama</code> and restart ScoutSignal
        to use local inference for workspace research.</p>}
    </>}
    </details>
    {error && <p role="alert" className="message error">{error}</p>}
    {notice && <p role="status" className="message success">{notice}</p>}
    {role === 'owner' && <FrozenComparison />}
    {!summary && !error && <p role="status">Loading evaluations...</p>}
    {summary && <>
      <BenchmarkComparison runs={summary.runs} />
      <div className="evaluation-panel evaluation-reviews">
      <h3>Blinded human review</h3>
      {role === 'owner' && summary.runs.length > 0 && <form onSubmit={createBatch}>
        <fieldset disabled={busy}><legend>New review batch</legend>
          {summary.runs.map(run => <label key={run.id}>
            <input type="checkbox" checked={selected.includes(run.id)} onChange={event =>
              setSelected(items => event.target.checked ? [...items, run.id] : items.filter(id => id !== run.id))} />
            {run.provider} / {run.model} · {new Date(run.created_at * 1000).toLocaleString()}
          </label>)}
          <label>Batch name<input name="name" required maxLength={120} /></label>
          <label>Reviewers per sample<input name="minimum" type="number" min={1} max={20} defaultValue={2} required /></label>
          <button disabled={!selected.length}>Create blind packet</button>
        </fieldset>
      </form>}
      {!summary.batches.length && <p>No review batches yet.</p>}
      {summary.batches.map(batch => <article className="analysis" key={batch.id}>
        <h4>{batch.name}</h4>
        <p>{batch.samples_ready} of {batch.samples} ready · {batch.review_submissions} scorecards · {batch.minimum_reviewers} reviewers required per sample</p>
        <p>{batch.published ? 'Published' : 'Blinded'}</p>
        {role !== 'viewer' && !batch.published && <>
          <p><a href={'/api/evaluations/reviews/' + batch.id + '/packet'} download>Download blind packet</a></p>
          <form onSubmit={event => importReviews(event, batch.id)}>
            <label>Scorecards JSON<input type="file" name="reviews" accept=".json,application/json" required /></label>
            <button disabled={busy}>Import reviews</button>
          </form>
        </>}
        {role === 'owner' && !batch.published && batch.samples_ready === batch.samples &&
          <button disabled={busy} onClick={() => void act(async () => {
            await request('/evaluations/reviews/' + batch.id + '/publish', {});
            setNotice('Published results and provider identities.');
          })}>Publish and unblind</button>}
        {batch.published && <button disabled={busy} onClick={() => void act(async () => {
          const groups = await request<HumanGroup[]>('/evaluations/reviews/' + batch.id + '/results');
          setResult({ id: batch.id, groups });
        })}>View human evaluation results</button>}
        {result?.id === batch.id && <HumanResults groups={result.groups} />}
      </article>)}
      </div>
    </>}
  </section>;
}
