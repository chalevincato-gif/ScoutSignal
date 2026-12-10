import { useEffect, useState } from 'react';
import { request } from './api';
import { RunStatus } from './ChangeCard';
import type { Page, Run } from './api';
import './monitoring.css';

const watchStatus = (page: Page) => {
  if (!page.watch_id) return 'Unregistered';
  return page.monitoring_enabled ? 'Scheduled' : 'Paused';
};

export function MonitoredPages({ pages, runs, busy, canManage, onUpdate, act }: {
  pages: Page[]; runs: Run[]; busy: boolean; canManage: boolean; onUpdate: () => Promise<void>;
  act: (path: string, message: string) => void;
}) {
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  if (!pages.length) return <p className="empty">Add a competitor to register its first watch.</p>;
  const query = search.trim().toLocaleLowerCase();
  const visible = pages.filter(page =>
    (!status || watchStatus(page) === status) &&
    [page.competitor_name, page.url].some(value => value.toLocaleLowerCase().includes(query)),
  );
  return <div className="watch-board">
    <div className="watch-filters">
      <label>Search watched pages<input type="search" value={search} placeholder="Competitor or URL"
        onChange={event => setSearch(event.target.value)} /></label>
      <label>Watch status<select value={status} onChange={event => setStatus(event.target.value)}>
        <option value="">All statuses</option>
        <option>Scheduled</option><option>Paused</option><option>Unregistered</option>
      </select></label>
    </div>
    <div className="watch-scroll" role="region" aria-label="Watched pages table" tabIndex={0}>
      <table className="watch-table" aria-label="Watched pages">
        <thead><tr>
          <th scope="col">Competitor page</th><th scope="col">Status</th>
          <th scope="col">Next check</th><th scope="col">Last success</th><th scope="col">Actions and history</th>
        </tr></thead>
        <tbody>{visible.map(page => {
          const state = watchStatus(page);
          return <tr key={page.id}>
            <th scope="row"><strong>{page.competitor_name}</strong>
              <a href={page.url} target="_blank" rel="noreferrer">{page.url}</a>
              <RunStatus runs={runs} id={page.id} />
            </th>
            <td><span className="watch-state" data-state={state}>{state}</span>
              {page.watch_id && <small>Every {page.interval_minutes} min</small>}
            </td>
            <td>{timeLabel(page.next_check)}</td><td>{timeLabel(page.last_success)}</td>
            <td>
              {canManage && (page.watch_id
                ? <button className="secondary" disabled={busy}
                  onClick={() => act('/pages/' + page.id + '/sync', '')}>Retrieve changes</button>
                : <button disabled={busy}
                  onClick={() => act('/pages/' + page.id + '/register', 'Watch registered.')}>Register watch</button>)}
              <Monitoring page={page} canManage={canManage} onUpdate={onUpdate} />
            </td>
          </tr>;
        })}</tbody>
      </table>
      {!visible.length && <p className="watch-no-results">No watched pages match these filters.</p>}
    </div>
  </div>;
}

type Execution = { id: string; trigger: string; status: string; scheduled_at: number;
  attempts: number; retry_at: number | null; error: string | null };
const intervals = [15, 30, 60, 360, 720, 1440];
const timeLabel = (value: number | null) => value === null ? '—' : new Date(value * 1000).toLocaleString();

export default function Monitoring({ page, canManage, onUpdate }: {
  page: Page; canManage: boolean; onUpdate: () => Promise<void>;
}) {
  const path = '/pages/' + page.id;
  const [history, setHistory] = useState<Execution[] | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    if (!page.watch_id) return;
    let active = true;
    request<Execution[]>(path + '/executions').then(items => {
      if (active) setHistory(items);
    }).catch(cause => { if (active) setError(cause.message); });
    return () => { active = false; };
  }, [path, page.watch_id, refresh]);

  async function change(action: string, body: object, message: string, method?: string) {
    setBusy(true);
    setError('');
    setNotice('');
    try {
      await request(path + action, body, method);
      setNotice(message);
      setRefresh(value => value + 1);
      await onUpdate();
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Monitoring update failed.'); }
    finally { setBusy(false); }
  }

  if (!page.watch_id) return null;
  const schedule = (enabled: boolean, interval: number) =>
    change('/schedule', { monitoring_enabled: enabled, interval_minutes: interval }, 'Schedule saved.', 'PUT');

  return <div className="watch-controls" role="group" aria-label={'Monitoring for ' + page.competitor_name}>
    {history?.[0] && <p>Latest execution {history[0].status}</p>}
    {history?.find(item => item.error)?.error && <p className="run-error">
      {history.find(item => item.error)?.error}</p>}
    {canManage && <div className="watch-actions">
      <label>Frequency <select disabled={busy} value={page.interval_minutes}
        onChange={event => void schedule(page.monitoring_enabled, Number(event.target.value))}>
        {intervals.map(value => <option key={value} value={value}>{value} minutes</option>)}
      </select></label>
      <button className="secondary" disabled={busy} onClick={() => void schedule(!page.monitoring_enabled, page.interval_minutes)}>
        {page.monitoring_enabled ? 'Pause' : 'Resume'}
      </button>
      <button disabled={busy} onClick={() => void change('/executions', {}, 'Monitoring queued.')}>Run now</button>
    </div>}
    {error && <p role="alert" className="run-error">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    <details onToggle={event => { if (event.currentTarget.open) setRefresh(value => value + 1); }}>
      <summary>Execution history</summary>
      <button className="secondary" onClick={() => { setError(''); setRefresh(value => value + 1); }}>Refresh history</button>
      {!history && !error && <p role="status">Loading executions...</p>}
      {history?.length === 0 && <p>No monitoring executions yet.</p>}
      {history && history.length > 0 && <ul className="watch-history">{history.map(item => <li key={item.id}>
        {timeLabel(item.scheduled_at)} · {item.trigger} · {item.status} · {item.attempts} attempts
        {item.retry_at !== null && ' · retry ' + timeLabel(item.retry_at)}
        {item.error && <p className="run-error">{item.error}</p>}
        {canManage && item.status === 'failed' && !item.error?.startsWith('configuration:') &&
          <button disabled={busy} onClick={() => void change('/executions/' + item.id + '/retry', {}, 'Retry queued.')}>Retry</button>}
      </li>)}</ul>}
    </details>
  </div>;
}
