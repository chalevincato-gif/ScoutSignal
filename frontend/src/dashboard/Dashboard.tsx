import { useEffect, useState, useSyncExternalStore } from 'react';
import type { FormEvent } from 'react';
import Evaluation from './Evaluation';
import { MonthlyUsage, ResearchDesk, ReviewDesk } from './Research';
import { MonitoredPages } from './Monitoring';
import ChangeCard from './ChangeCard';
import Overview from './Overview';
import { Icon, LoadingState, PageHeading, Wordmark, WorkspaceDialog } from './ui';
import { request, retrievalMessage } from './api';
import type { Account, ActionResult, Brand, DashboardData, Mode, Page } from './api';

const empty: DashboardData = { pages: [], changes: [], runs: [] };
const errorMessage = (error: unknown) => error instanceof Error ? error.message : 'Something went wrong.';
const dashboardUrl = (id: string) => '/brands/' + id + '/dashboard';

const views = {
  overview: 'Overview',
  monitors: 'Monitoring',
  changes: 'Change investigation',
  research: 'AI research',
  review: 'Review',
  evaluations: 'Evaluation',
  settings: 'Settings',
} as const;
type View = keyof typeof views;

function subscribeToHash(callback: () => void) {
  window.addEventListener('hashchange', callback);
  return () => window.removeEventListener('hashchange', callback);
}

function currentHash() {
  return window.location.hash.slice(1);
}

export default function Dashboard({ account, onLogout, signingOut, authError }: {
  account: Account; onLogout: () => void; signingOut: boolean; authError: string;
}) {
  const hash = useSyncExternalStore(subscribeToHash, currentHash);
  const [section, changeId] = hash.split('/');
  const view: View = Object.hasOwn(views, section) ? section as View : 'overview';
  const [changeQuery, setChangeQuery] = useState('');

  const canManage = account.role === 'owner';
  const canReview = account.role !== 'viewer';
  const [brands, setBrands] = useState<Brand[]>([]);
  const [brandId, setBrandId] = useState('');
  const [loaded, setLoaded] = useState<{ id: string; data: DashboardData } | null>(null);
  const [mode, setMode] = useState<Mode | null>(null);
  const [starting, setStarting] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [refresh, setRefresh] = useState(0);
  const [loadError, setLoadError] = useState('');
  const data = loaded?.id === brandId ? loaded.data : empty;
  const brand = brands.find(item => item.id === brandId);
  const pending = data.changes.filter(change => change.proposal?.status === 'pending').length;
  const pageById = new Map(data.pages.map(page => [page.id, page]));
  const query = changeQuery.trim().toLowerCase();
  const selectedChange = data.changes.find(change => encodeURIComponent(change.id) === changeId);
  const visibleChanges = selectedChange ? [selectedChange] : [...data.changes]
    .filter(change => {
      if (!query) return true;
      const page = pageById.get(change.page_id);
      return [page?.competitor_name, page?.url, change.analysis?.result.category,
        ...change.evidence.map(item => item.quote)].some(value => value?.toLowerCase().includes(query));
    })
    .sort((a, b) => b.timestamp - a.timestamp);
  const waitingForBrand = starting || Boolean(brandId && loaded?.id !== brandId && !loadError);
  const hasBrandData = Boolean(brand && loaded?.id === brandId);
  const addingCompetitor = view === 'monitors' && changeId === 'add' && canManage && hasBrandData;

  useEffect(() => {
    return subscribeToHash(() => {
      setNotice('');
      setError('');
      window.scrollTo(0, 0);
    });
  }, []);

  useEffect(() => {
    let current = true;
    Promise.all([request<Brand[]>('/brands'), request<Mode>('/status')])
      .then(([items, status]) => {
        if (!current) return;
        setBrands(items);
        setBrandId(id => items.some(item => item.id === id) ? id : items[0]?.id ?? '');
        setMode(status);
      })
      .catch(cause => { if (current) setLoadError(errorMessage(cause)); })
      .finally(() => { if (current) setStarting(false); });
    return () => { current = false; };
  }, [refresh]);

  useEffect(() => {
    if (!brandId) return;
    let current = true;
    request<DashboardData>(dashboardUrl(brandId))
      .then(result => { if (current) setLoaded({ id: brandId, data: result }); })
      .catch(cause => { if (current) setLoadError(errorMessage(cause)); });
    return () => { current = false; };
  }, [brandId, refresh]);

  async function perform(action: () => Promise<void>) {
    setBusy(true);
    setError('');
    setNotice('');
    try {
      await action();
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  }

  async function reloadBrand() {
    if (brandId) setLoaded({ id: brandId, data: await request<DashboardData>(dashboardUrl(brandId)) });
  }

  function createBrand(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const name = new FormData(form).get('name');
    void perform(async () => {
      const item = await request<Brand>('/brands', { name });
      setBrands(previous => [...previous, item].sort((a, b) => a.name.localeCompare(b.name)));
      setBrandId(item.id);
      form.reset();
      setNotice('Client brand created.');
    });
  }

  function addCompetitor(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = Object.fromEntries(new FormData(form));
    void perform(async () => {
      await request<Page>('/brands/' + brandId + '/competitors', fields);
      form.reset();
      await reloadBrand();
      setNotice('Competitor added. Register the page to start monitoring.');
    });
  }

  function act(path: string, message: string, body: object = {}) {
    void perform(async () => {
      try {
        const result = await request<ActionResult>(path, body);
        setNotice(path.endsWith('/sync') ? retrievalMessage(result.count) : message);
      } catch (cause) {
        await reloadBrand().catch(() => undefined);
        throw cause;
      }
      await reloadBrand();
    });
  }

  function reload() {
    setStarting(true);
    setLoadError('');
    setRefresh(value => value + 1);
  }

  const workspaceView = view !== 'evaluations' && view !== 'settings';

  return <div className="layout">
    <a className="skip-link" href="#workspace-content" onClick={event => {
      event.preventDefault();
      document.getElementById('workspace-content')?.focus();
    }}>Skip to content</a>
    <aside className="sidebar" aria-label="Workspace navigation">
      <a href="#overview" className="brand-link" aria-label="ScoutSignal overview"><Wordmark /></a>
      <div className="workspace-selector">
        <label htmlFor="brand">Client brand</label>
        <select id="brand" value={brandId} disabled={busy || starting} onChange={event => {
          setBrandId(event.target.value); setError(''); setNotice(''); setLoadError(''); setChangeQuery('');
          if (selectedChange) window.location.hash = 'changes';
        }}>
          <option value="" disabled>{brands.length ? 'Select a brand' : 'No brands yet'}</option>
          {brands.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select>
      </div>
      <nav className="workspace-nav" aria-label="Workspace views">
        {(Object.keys(views) as View[]).filter(item => item !== 'settings').map(item => <a key={item}
          href={'#' + item} aria-current={view === item ? 'page' : undefined}>
          <Icon name={item} /><span>{views[item]}</span>
          {item === 'review' && pending > 0 && <span className="nav-count" aria-label={pending + ' pending proposals'}>{pending}</span>}
        </a>)}
      </nav>
      <div className="sidebar-foot">
        <a className="settings-link" href="#settings" aria-current={view === 'settings' ? 'page' : undefined}>
          <Icon name="settings" />Settings
        </a>
        <div className="workspace-account">
          <span className="workspace-initial" aria-hidden="true">{account.workspace_name.trim().slice(0, 1).toUpperCase() || 'S'}</span>
          <div><strong title={account.workspace_name}>{account.workspace_name}</strong>
            <small>{account.email ? account.role : 'Demo workspace'}</small></div>
        </div>
      </div>
    </aside>
    <div className="workspace-body">
      <div className="topbar">
        <div className="breadcrumb"><span>{account.workspace_name}</span><span aria-hidden="true">/</span><strong>{views[view]}</strong></div>
        <div className="actions">
          {mode && <span className="mode-label"><i className={'status-dot ' + (mode.monitor_mode === 'mock' ? '' : 'green')} />
            {mode.monitor_mode === 'mock' ? 'Demo monitoring' : 'Live monitoring'}
            <span className="mode-research"> / {mode.llm_mode === 'mock' ? 'Mock analysis' : 'Live analysis'}</span>
          </span>}
          <button className="secondary icon-button" disabled={busy || starting} onClick={reload}><Icon name="refresh" />Refresh</button>
        </div>
      </div>
      <main id="workspace-content" tabIndex={-1}>
        {notice && !addingCompetitor && <p role="status" className="message success">{notice}</p>}
        {((error && !addingCompetitor) || loadError || authError) && <p role="alert" className="message error">{error || loadError || authError}</p>}
        {busy && <p role="status" className="message">Working?</p>}

        {view === 'overview' && <PageHeading title="Intelligence overview"
          description={brand ? 'Recent competitor activity and watch health for ' + brand.name + '.' : 'Review competitor activity and monitoring health.'}>
          {canManage && brand && <a className="button-link" href="#monitors/add"><Icon name="plus" />Add competitor</a>}
        </PageHeading>}
        {view === 'monitors' && <PageHeading title="Monitoring" description="Manage watched pages, check schedules, and investigate execution errors.">
          {canManage && hasBrandData && <a className="button-link" href="#monitors/add"><Icon name="plus" />Add competitor</a>}
        </PageHeading>}
        {view === 'changes' && <PageHeading title="Change investigation" description="Compare captured website text and trace changes back to their sources." />}
        {view === 'research' && <PageHeading title="AI research" description="Inspect research reports, verified quotations, and generated strategic interpretations." />}
        {view === 'review' && <PageHeading title="Review" description="Assess the evidence behind experiment proposals and record decisions." />}

        {workspaceView && waitingForBrand && <LoadingState label="Loading workspace?" />}
        {workspaceView && !waitingForBrand && !brand && !loadError && <section className="panel panel-empty">
          <Icon name="globe" /><h2>{canManage ? 'Create your first client brand' : 'No client brands yet'}</h2>
          <p>{canManage ? 'Set up a brand to organize competitors and track website changes.' : 'A workspace owner can create a brand.'}</p>
          {canManage && <a className="button-link" href="#settings"><Icon name="plus" />Create brand</a>}
        </section>}
        {hasBrandData && <>
          {view === 'overview' && <Overview data={data} />}
          {view === 'monitors' && <>
            {addingCompetitor && <WorkspaceDialog title="Add competitor" onDismiss={() => { window.location.hash = 'monitors'; }}>
              {error && <p role="alert" className="message error">{error}</p>}
              {notice && <p role="status" className="message success">{notice}</p>}
              <form className="competitor-form" onSubmit={addCompetitor}>
                <label>Competitor name<input name="name" required maxLength={120} placeholder="Company name" /></label>
                <label>Website URL<input name="url" type="url" required placeholder="https://example.com/pricing" /></label>
                <button className="icon-button" disabled={busy}><Icon name="plus" />{busy ? 'Adding…' : 'Add competitor'}</button>
              </form>
            </WorkspaceDialog>}
            <MonitoredPages key={brandId} pages={data.pages} runs={data.runs} busy={busy} canManage={canReview}
              onUpdate={reloadBrand} act={act} />
          </>}
          {view === 'changes' && <>
            {selectedChange ? <div className="view-toolbar"><a className="text-link" href="#changes">? All changes</a></div> :
              <div className="view-toolbar">
                <label>Search changes<input type="search" value={changeQuery} placeholder="Competitor, category, or quotation"
                  onChange={event => setChangeQuery(event.target.value)} /></label>
                <span className="muted">{visibleChanges.length} {visibleChanges.length === 1 ? 'change' : 'changes'}</span>
              </div>}
            {!visibleChanges.length && <p className="empty">{query ? 'No changes match this search.' :
              'Changes appear after you retrieve a watch?s snapshot history.'}</p>}
            <div className="change-list">{visibleChanges.map(change => {
              const page = pageById.get(change.page_id);
              return <ChangeCard key={change.id} change={change} name={page?.competitor_name ?? 'Competitor'}
                pageUrl={page?.url} runs={data.runs} busy={busy} canReview={canReview} act={act} />;
            })}</div>
          </>}
          {view === 'research' && <>
            <ResearchDesk key={brandId} data={data} busy={busy} canReview={canReview} act={act} />
            <div className="card usage-panel"><MonthlyUsage revision={data} /></div>
          </>}
          {view === 'review' && <ReviewDesk key={brandId} data={data} busy={busy} canReview={canReview} act={act} />}
        </>}

        <div hidden={view !== 'evaluations'}><Evaluation role={account.role} /></div>

        {view === 'settings' && <>
          <PageHeading title="Settings" description="Account access, workspace details, and brand management." />
          <div className="settings-grid">
            <section className="panel">
              <header className="panel-heading"><h2>Account and workspace</h2></header>
              <dl className="settings-data">
                <dt>Workspace</dt><dd>{account.workspace_name}</dd>
                <dt>Account</dt><dd>{account.email ?? 'Demo session'}</dd>
                <dt>Role</dt><dd className="role-label">{account.role}</dd>
              </dl>
              {account.email && <footer className="panel-footer">
                <button className="secondary" disabled={signingOut} onClick={onLogout}>Sign out</button>
              </footer>}
            </section>
            <section className="panel">
              <header className="panel-heading"><h2>Client brands</h2></header>
              {brands.length > 0 && <ul className="brand-list">{brands.map(item => <li key={item.id}>{item.name}
                {item.id === brandId && <span className="badge">Selected</span>}</li>)}</ul>}
              {!brands.length && <p className="panel-copy">This workspace has no client brands.</p>}
              {canManage && <form onSubmit={createBrand} className="settings-form">
                <label>New brand name<input name="name" required maxLength={120} placeholder="Brand name" /></label>
                <button disabled={busy || starting}>Create brand</button>
              </form>}
            </section>
          </div>
        </>}
      </main>
    </div>
  </div>;
}
