import { useEffect, useId, useState } from 'react';
import { request } from './api';
import type { Analysis, Change, DashboardData, Experiment, Proposal, ResearchExecution, ResearchHistoryItem, WorkspaceUsage } from './api';
import './research.css';

export function ResearchSummary({ result }: { result: Analysis['result'] }) {
  const { research, verified_quotes: verified = [] } = result;
  const id = useId();
  const quotes = new Map(verified.map((quote, index) => [quote.id, id + '-quote-' + index]));
  function jump(target: string) {
    const element = document.getElementById(target);
    element?.scrollIntoView({ block: 'start' });
    element?.focus({ preventScroll: true });
  }
  const interpretation = research ? [
    ['Positioning', research.competitor_positioning],
    ['Pricing and promotions', research.pricing_and_promotions],
    ['Products and offerings', research.products_and_offerings],
    ['Audience', research.audience_observations],
  ].filter(([, text]) => text) : [];
  return <div className="research-report">
    <div className="research-report-header"><h4>Research summary</h4>
    <p>{result.summary}</p>
    {research && <p>Change assessment: {research.change_assessment} · Confidence {Math.round(result.confidence * 100)}%</p>}
    {result.decision_reason === 'normalized_line_multisets_equal' &&
      <p>The normalized snapshot lines match. The model did not run.</p>}
    <nav className="research-links" aria-label="Research report">
      <button type="button" className="research-link" onClick={() => jump(id + '-evidence')}>Snapshot evidence</button>
      <button type="button" className="research-link" onClick={() => jump(id + '-interpretations')}>Interpretations</button>
    </nav></div>
    <section className="research-section" id={id + '-evidence'} tabIndex={-1}>
    <h4>{verified.length ? 'Verified snapshot evidence' : 'Snapshot evidence'}</h4>
    {!!result.factual_claims?.length && <ul>{result.factual_claims.map((claim, index) =>
      <li key={index}>{claim.text} {claim.evidence_references.map(reference => {
        const target = quotes.get(reference);
        return target && <button key={reference} type="button" className="research-link" onClick={() => jump(target)}>{reference}</button>;
      })}</li>)}</ul>}
    {verified.length > 0 ? <ul className="quotes">{verified.map(item => <li key={item.id} className={item.kind} id={quotes.get(item.id)} tabIndex={-1}>
      <span>Exact match · {item.kind}</span>
      <q>{item.quote}</q>
      <a href={'/api/snapshots/' + item.snapshot_id} target="_blank" rel="noreferrer">Stored snapshot</a>
      {/^https?:\/\//i.test(item.source_url) &&
        <a href={item.source_url} target="_blank" rel="noreferrer">Source website</a>}
    </li>)}</ul> : result.observed_facts.length > 0 ?
      <ul className="quotes">{result.observed_facts.map(item =>
        <li key={item.id}><q>{item.quote}</q>
          <a href={'/api/snapshots/' + item.snapshot_id} target="_blank" rel="noreferrer">Legacy excerpt</a></li>)}</ul> :
      <p>No verified quotations selected.</p>}
    </section><section className="research-section" id={id + '-interpretations'} tabIndex={-1}>
    <h4>Interpretations</h4>
    {interpretation.length > 0 && <dl>{interpretation.map(([label, text]) =>
      <div key={label}><dt>{label}</dt><dd>{text}</dd></div>)}</dl>}
    <ul>{result.inferred_implications.map((item, index) => <li key={index}>{item}</li>)}</ul>
    {research?.uncertainty && <p>Uncertainty: {research.uncertainty}</p>}
    {research && research.strategic_opportunities.length > 0 && <>
      <h4>Strategic opportunities</h4>
      <ul>{research.strategic_opportunities.map((item, index) => <li key={index}>{item}</li>)}</ul>
    </>}
    </section>
  </div>;
}

function cost(value: number | null) {
  return value === null ? 'Unavailable' : '$' + value.toFixed(6);
}

export function ExecutionDetails({ execution }: { execution: ResearchExecution }) {
  return <>
    <p>Analysis {execution.status} · {execution.provider} / {execution.model} · {execution.prompt_version}</p>
    <p>{execution.input_tokens ?? '—'} input tokens · {execution.output_tokens ?? '—'} output tokens
      {' · '}{execution.duration_ms ?? '—'} ms · {execution.retries} retries</p>
    <p>Estimated cost: {cost(execution.estimated_cost_usd)}</p>
    {execution.error && <p role="alert" className="run-error">{execution.error}</p>}
    <a href={'/api/snapshots/' + execution.before_id} target="_blank" rel="noreferrer">Before snapshot</a>
    {' · '}<a href={'/api/snapshots/' + execution.after_id} target="_blank" rel="noreferrer">After snapshot</a>
  </>;
}

export default function ResearchHistory({ changeId, analysisId, attempt, decision }: {
  changeId: string; analysisId?: string; attempt?: number; decision?: string;
}) {
  const [open, setOpen] = useState(false);
  const [revision, setRevision] = useState(0);
  const [items, setItems] = useState<ResearchHistoryItem[] | null>(null);
  const [error, setError] = useState('');
  useEffect(() => {
    if (!open) return;
    let active = true;
    request<ResearchHistoryItem[]>('/changes/' + changeId + '/research').then(value => {
      if (active) { setItems(value); setError(''); }
    }).catch(cause => { if (active) setError(cause.message); });
    return () => { active = false; };
  }, [open, changeId, analysisId, attempt, decision, revision]);
  return <details onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>Analysis history and usage</summary>
    <button className="secondary" onClick={() => setRevision(value => value + 1)}>Refresh analyses</button>
    {error && <p role="alert">{error}</p>}
    {!items && open && !error && <p role="status">Loading analyses...</p>}
    {items?.length === 0 && <p>No analysis attempts yet.</p>}
    {items?.map(item => <article className="analysis" key={item.execution?.id ?? item.analysis?.id}>
      {item.execution ? <ExecutionDetails execution={item.execution} /> : <p>Legacy analysis</p>}
      {item.analysis && item.analysis.id !== analysisId && <>
        <ResearchSummary result={item.analysis.result} />
        <h4>Suggested experiment</h4>
        <p>{item.analysis.result.suggested_marketing_experiment.title}</p>
        <dl>
          <dt>Hypothesis</dt><dd>{item.analysis.result.suggested_marketing_experiment.hypothesis}</dd>
          <dt>Audience</dt><dd>{item.analysis.result.suggested_marketing_experiment.target_audience}</dd>
          <dt>Action</dt><dd>{item.analysis.result.suggested_marketing_experiment.proposed_action}</dd>
          <dt>Success metric</dt><dd>{item.analysis.result.suggested_marketing_experiment.success_metric}</dd>
        </dl>
      </>}
      {item.proposal && item.analysis?.id !== analysisId && <p>Proposal {item.proposal.status}
        {item.proposal.audit?.reviewer && ' · ' + item.proposal.audit.reviewer}
        {item.proposal.audit?.comment && ' · ' + item.proposal.audit.comment}</p>}
    </article>)}
  </details>;
}

export function MonthlyUsage({ revision }: { revision: object }) {
  const [usage, setUsage] = useState<WorkspaceUsage | null>(null);
  const [error, setError] = useState('');
  useEffect(() => {
    let active = true;
    request<WorkspaceUsage>('/research/usage').then(value => {
      if (active) { setUsage(value); setError(''); }
    }).catch(cause => { if (active) setError(cause.message); });
    return () => { active = false; };
  }, [revision]);
  return <details><summary>Workspace AI usage</summary>
    {error && <p role="alert">{error}</p>}
    {!usage && !error && <p role="status">Loading workspace usage...</p>}
    {usage && <>
      <p>{usage.month} UTC · {usage.executions} executions · {usage.input_tokens} input tokens · {usage.output_tokens} output tokens</p>
      <p>Estimated cost: {cost(usage.estimated_cost_usd)} · {usage.priced_executions} priced executions</p>
      {usage.monthly_budget_usd !== null && <p>Monthly budget: {cost(usage.monthly_budget_usd)}</p>}
    </>}
  </details>;
}

type Act = (path: string, message: string, body?: object) => void;
type DeskProps = { data: DashboardData; busy: boolean; canReview: boolean; act: Act };

function ExperimentDetails({ experiment }: { experiment: Experiment }) {
  return <dl className="research-fields">
    <div><dt>Hypothesis</dt><dd>{experiment.hypothesis}</dd></div>
    <div><dt>Audience</dt><dd>{experiment.target_audience}</dd></div>
    <div><dt>Action</dt><dd>{experiment.proposed_action}</dd></div>
    <div><dt>Success metric</dt><dd>{experiment.success_metric}</dd></div>
  </dl>;
}

export function ProposalDetails({ proposal, busy, canReview, act }: Omit<DeskProps, 'data'> & { proposal: Proposal }) {
  const [comment, setComment] = useState('');
  const { audit, experiment, status } = proposal;
  const statusLabel = { pending: 'Awaiting decision', approved: 'Approved', rejected: 'Rejected' }[status];

  function decide(decision: 'approved' | 'rejected') {
    act('/proposals/' + proposal.id + '/decision', decision === 'approved' ? 'Proposal approved.' : 'Proposal rejected.',
      { decision, comment: comment.trim() || null });
  }

  return <div className="research-proposal">
    <div className="research-item-heading"><h3>{experiment.title}</h3><span className={'badge ' + status}>{statusLabel}</span></div>
    <ExperimentDetails experiment={experiment} />
    {audit && <div className="research-audit">
      <h4>Decision record</h4>
      <dl className="research-fields">
        <div><dt>Reviewer</dt><dd>{audit.reviewer ?? 'Demo or legacy reviewer'}</dd></div>
        <div><dt>Recorded</dt><dd><time dateTime={new Date(audit.timestamp * 1000).toISOString()}>
          {new Date(audit.timestamp * 1000).toLocaleString()}</time></dd></div>
        <div><dt>Status change</dt><dd>{audit.previous_status} to {audit.new_status}</dd></div>
        {audit.comment && <div><dt>Comment</dt><dd>{audit.comment}</dd></div>}
      </dl>
    </div>}
    {status === 'pending' && canReview && <div className="research-decision">
      <label>Reviewer comment <textarea value={comment} maxLength={2000} onChange={event => setComment(event.target.value)} /></label>
      <div className="actions">
        <button disabled={busy} onClick={() => decide('approved')}>Approve proposal</button>
        <button disabled={busy} className="secondary" onClick={() => decide('rejected')}>Reject proposal</button>
      </div>
    </div>}
  </div>;
}

export function ReviewDesk({ data, ...actions }: DeskProps) {
  const [status, setStatus] = useState('all');
  const proposals = data.changes.flatMap(change => change.proposal ? [{ change, proposal: change.proposal }] : [])
    .sort((a, b) => Number(b.proposal.status === 'pending') - Number(a.proposal.status === 'pending') ||
      (b.proposal.audit?.timestamp ?? b.change.timestamp) - (a.proposal.audit?.timestamp ?? a.change.timestamp));
  const filtered = proposals.filter(({ proposal }) => status === 'all' || proposal.status === status);

  return <div className="research-desk">
    <div className="research-toolbar">
      <p>{proposals.filter(({ proposal }) => proposal.status === 'pending').length} awaiting decision</p>
      <label>Decision status <select value={status} onChange={event => setStatus(event.target.value)}>
        <option value="all">All proposals</option><option value="pending">Awaiting decision</option>
        <option value="approved">Approved</option><option value="rejected">Rejected</option>
      </select></label>
    </div>
    {filtered.length === 0 && <p className="empty">{proposals.length ? 'No proposals match this status.' :
      'Create a proposal from a research report to review it here.'}</p>}
    {filtered.map(({ change, proposal }) => <article className="research-desk-card" key={proposal.id}>
      <p className="research-context">{data.pages.find(page => page.id === change.page_id)?.competitor_name ?? 'Competitor'}</p>
      <ProposalEvidence change={change} proposalId={proposal.id} />
      <ProposalDetails proposal={proposal} {...actions} />
    </article>)}
  </div>;
}

function ProposalEvidence({ change, proposalId }: { change: Change; proposalId: string }) {
  const [open, setOpen] = useState(false);
  const [result, setResult] = useState<Analysis['result'] | null | undefined>(undefined);
  useEffect(() => {
    if (!open) return;
    let active = true;
    request<ResearchHistoryItem[]>('/changes/' + change.id + '/research')
      .then(items => {
        if (active) setResult(items.find(item => item.proposal?.id === proposalId)?.analysis?.result ?? null);
      })
      .catch(() => { if (active) setResult(null); });
    return () => { active = false; };
  }, [open, change.id, proposalId]);

  return <details className="research-proposal-evidence" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>Proposal evidence</summary>
    {open && result === undefined && <p role="status">Loading proposal evidence…</p>}
    {result && <ResearchSummary result={result} />}
    {result === null && <>
      <p>Proposal analysis unavailable. These excerpts are from the underlying change.</p>
      {change.evidence.length > 0 ? <ul className="quotes">{change.evidence.map(item =>
        <li key={item.id} className={item.kind}><span>{item.kind}</span><q>{item.quote}</q>
          <a href={'/api/snapshots/' + item.snapshot_id} target="_blank" rel="noreferrer">Stored snapshot</a>
        </li>)}</ul> : <p>No change excerpts available.</p>}
    </>}
  </details>;
}

export function ResearchDesk({ data, busy, canReview, act }: DeskProps) {
  const [changeId, setChangeId] = useState('');
  const change = data.changes.find(item => item.id === changeId) ?? data.changes[0];
  const competitor = (pageId: string) => data.pages.find(page => page.id === pageId)?.competitor_name ?? 'Competitor';
  if (!change) return <p className="empty">Retrieve a monitored page’s changes to start research.</p>;

  const { analysis, proposal } = change;
  return <div className="research-desk">
    <div className="research-toolbar">
      <label>Change to analyze <select value={change.id} onChange={event => setChangeId(event.target.value)}>
        {data.changes.map(item => <option key={item.id} value={item.id}>
          {competitor(item.page_id)} · {new Date(item.timestamp * 1000).toLocaleString()}
        </option>)}
      </select></label>
    </div>
    <article className="research-desk-card" key={change.id}>
      <h3>{competitor(change.page_id)}</h3>
      {analysis ? <ResearchSummary result={analysis.result} /> : <p>No research has been generated for this change.</p>}
      <div className="actions">
        {canReview && (analysis
          ? <button className="secondary" disabled={busy} onClick={() =>
            act('/changes/' + change.id + '/reanalyze', 'Research updated.')}>Re-analyse</button>
          : <button disabled={busy} onClick={() =>
            act('/changes/' + change.id + '/analyze', 'Analysis generated.')}>Generate analysis</button>)}
        {canReview && analysis && !proposal && <button disabled={busy} onClick={() =>
          act('/analyses/' + analysis.id + '/propose', 'Proposal ready for review.')}>Create proposal</button>}
      </div>
      {analysis && !proposal && <details>
        <summary>Suggested experiment</summary>
        <h4>{analysis.result.suggested_marketing_experiment.title}</h4>
        <ExperimentDetails experiment={analysis.result.suggested_marketing_experiment} />
      </details>}
      {proposal && <ProposalDetails key={proposal.id} proposal={proposal} busy={busy} canReview={false} act={act} />}
      <ResearchHistory changeId={change.id} analysisId={analysis?.id}
        attempt={data.runs.find(run => run.entity_id === change.id && run.operation === 'analyze')?.attempts}
        decision={proposal?.status} />
    </article>
  </div>;
}
