import { useState } from 'react';
import ResearchHistory, { ResearchSummary } from './Research';
import type { Change, Evidence, Experiment, Run } from './api';
import './monitoring.css';

type Act = (path: string, message: string, body?: object) => void;

export function RunStatus({ runs, id }: { runs: Run[]; id: string }) {
  return runs.filter(run => run.entity_id === id && run.status !== 'succeeded').map(run =>
    <p key={run.operation} className={run.error ? 'run-error' : 'muted'}>
      {run.operation} · attempt {run.attempts} · {run.error ?? 'In progress. Refresh to check status.'}
    </p>,
  );
}

function Quotes({ items }: { items: Evidence[] }) {
  return <ul className="evidence-quotes">{items.map(item =>
    <li key={item.id}>
      <blockquote>{item.quote}</blockquote>
      <a href={'/api/snapshots/' + item.snapshot_id} target="_blank" rel="noreferrer">Snapshot ({item.id})</a>
    </li>,
  )}</ul>;
}

function ExperimentDetails({ experiment }: { experiment: Experiment }) {
  return <>
    <h4>{experiment.title}</h4>
    <dl>
      <dt>Hypothesis</dt><dd>{experiment.hypothesis}</dd>
      <dt>Audience</dt><dd>{experiment.target_audience}</dd>
      <dt>Action</dt><dd>{experiment.proposed_action}</dd>
      <dt>Success metric</dt><dd>{experiment.success_metric}</dd>
    </dl>
  </>;
}

export default function ChangeCard({ change, name, pageUrl, runs, busy, canReview, act }: {
  change: Change; name: string; pageUrl?: string; runs: Run[]; busy: boolean; canReview: boolean; act: Act;
}) {
  const [comment, setComment] = useState('');
  const { analysis, proposal } = change;
  const before = change.evidence.filter(item => item.kind === 'removed');
  const after = change.evidence.filter(item => item.kind === 'added');
  const context = change.evidence.filter(item => item.kind === 'context');
  return <article className="card change evidence-card">
    <div className="card-heading">
      <div><h3>{name}</h3><time dateTime={new Date(change.timestamp * 1000).toISOString()}>
        {new Date(change.timestamp * 1000).toLocaleString()}
      </time>
      {pageUrl && <a className="evidence-source" href={pageUrl} target="_blank" rel="noreferrer">{pageUrl}</a>}
      </div>
      <span className="badge">{analysis?.result.category ?? 'New change'}</span>
    </div>
    <h4>Snapshot evidence</h4>
    {change.evidence.length ? <>
      <div className="evidence-comparison">
        <div className="evidence-pane evidence-before">
          <h5>Before <span>{before.length} removed</span></h5>
          {before.length ? <Quotes items={before} /> : <p>No removed excerpts.</p>}
        </div>
        <div className="evidence-pane evidence-after">
          <h5>After <span>{after.length} added</span></h5>
          {after.length ? <Quotes items={after} /> : <p>No added excerpts.</p>}
        </div>
      </div>
      {context.length > 0 && <details className="evidence-context">
        <summary>Context excerpts ({context.length})</summary><Quotes items={context} />
      </details>}
    </> : <p className="muted">No snapshot excerpts are available for this change.</p>}
    <RunStatus runs={runs} id={change.id} />
    {canReview && !analysis && <button disabled={busy} onClick={() =>
      act('/changes/' + change.id + '/analyze', 'Analysis generated.')}>Generate analysis</button>}
    {analysis && <div className="analysis">
      <ResearchSummary result={analysis.result} />
      {canReview && <button className="secondary" disabled={busy} onClick={() =>
        act('/changes/' + change.id + '/reanalyze', 'Research updated.')}>Re-analyse</button>}
      {!proposal && <>
        <details><summary>Suggested experiment</summary>
          <ExperimentDetails experiment={analysis.result.suggested_marketing_experiment} />
        </details>
        <RunStatus runs={runs} id={analysis.id} />
        {canReview && <button disabled={busy} onClick={() =>
          act('/analyses/' + analysis.id + '/propose', 'Proposal ready for review.')}>Create proposal</button>}
      </>}
    </div>}
    <ResearchHistory changeId={change.id} analysisId={analysis?.id}
      attempt={runs.find(run => run.entity_id === change.id && run.operation === 'analyze')?.attempts}
      decision={proposal?.status} />
    {proposal && <div className="proposal">
      <div className="card-heading"><h4>Experiment proposal</h4>
        <span className={'badge ' + proposal.status}>{proposal.status}</span>
      </div>
      <ExperimentDetails experiment={proposal.experiment} />
      {proposal.audit && <details><summary>Review history</summary>
        <p>{proposal.audit.reviewer ?? 'Demo or legacy reviewer'} · {new Date(proposal.audit.timestamp * 1000).toLocaleString()}</p>
        <p>{proposal.audit.previous_status} to {proposal.audit.new_status}</p>
        {proposal.audit.comment && <p>{proposal.audit.comment}</p>}
      </details>}
      {canReview && proposal.status === 'pending' && <div className="actions">
        <label>Reviewer comment <input value={comment} maxLength={2000} onChange={event => setComment(event.target.value)} /></label>
        <button disabled={busy} onClick={() => act('/proposals/' + proposal.id + '/decision',
          'Proposal approved.', { decision: 'approved', comment: comment.trim() || null })}>Approve proposal</button>
        <button className="secondary" disabled={busy} onClick={() =>
          act('/proposals/' + proposal.id + '/decision', 'Proposal rejected.', { decision: 'rejected', comment: comment.trim() || null })}>
          Reject proposal
        </button>
      </div>}
    </div>}
  </article>;
}
