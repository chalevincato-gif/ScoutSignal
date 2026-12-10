import type { DashboardData } from './api';
import { Icon } from './ui';

const dateLabel = new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric' });

export default function Overview({ data }: { data: DashboardData }) {
  const active = data.pages.filter(page => page.watch_id && page.monitoring_enabled);
  const paused = data.pages.filter(page => page.watch_id && !page.monitoring_enabled).length;
  const unregistered = data.pages.filter(page => !page.watch_id).length;
  const failed = data.pages.filter(page => data.runs.some(run => run.entity_id === page.id && run.status === 'failed'));
  const awaiting = data.changes.filter(change => change.proposal?.status === 'pending').length;
  const changes = [...data.changes].sort((a, b) => b.timestamp - a.timestamp).slice(0, 6);
  const developments = [...data.changes].filter(change => change.analysis?.result.research?.change_assessment === 'meaningful')
    .sort((a, b) => b.timestamp - a.timestamp).slice(0, 3);
  const pageNames = new Map(data.pages.map(page => [page.id, page.competitor_name]));

  return <>
    <div className="overview-metrics" aria-label="Selected brand totals">
      <div><span>Active watches</span><strong>{active.length}</strong><small>{data.pages.length} monitored {data.pages.length === 1 ? 'page' : 'pages'}</small></div>
      <div><span>Detected changes</span><strong>{data.changes.length}</strong><small>Across monitored pages</small></div>
      <div><span>Awaiting review</span><strong>{awaiting}</strong><a href="#review">Open review queue <Icon name="arrow" /></a></div>
    </div>

    <div className="overview-grid">
      <section className="panel activity-panel">
        <header className="panel-heading">
          <div><h2>Recent intelligence</h2><p>Latest website changes for this brand</p></div>
          <a className="text-link" href="#changes">View all changes <Icon name="arrow" /></a>
        </header>
        {changes.length ? <div className="table-wrap" tabIndex={0} role="region" aria-label="Recent intelligence table">
          <table className="data-table activity-table">
            <thead><tr><th scope="col">Competitor and development</th><th scope="col">Status</th><th scope="col">Detected</th></tr></thead>
            <tbody>{changes.map(change => {
              const status = change.proposal?.status;
              const result = change.analysis?.result;
              const date = new Date(change.timestamp * 1000);
              return <tr key={change.id}>
                <td><a className="activity-title" href={'#changes/' + encodeURIComponent(change.id)}>{pageNames.get(change.page_id) ?? 'Competitor'}</a>
                  <span className="activity-summary">{result?.summary ?? change.evidence[0]?.quote ?? 'Website text changed'}</span></td>
                <td><span className={'badge ' + (status ?? '')}>{status === 'pending' ? 'Awaiting review' : status === 'approved' ?
                  'Approved' : status === 'rejected' ? 'Rejected' : result ? 'Analyzed' : 'New change'}</span></td>
                <td><time dateTime={date.toISOString()}>{dateLabel.format(date)}</time></td>
              </tr>;
            })}</tbody>
          </table>
        </div> : <div className="panel-empty"><Icon name="changes" /><h3>No detected changes</h3>
          <p>Retrieve snapshot history from a registered watch to start investigating changes.</p>
          <a className="text-link" href="#monitors">Open monitoring <Icon name="arrow" /></a></div>}
      </section>

      <div className="overview-side">
        <section className="panel">
          <header className="panel-heading"><div><h2>Monitoring health</h2><p>Current watch status</p></div><Icon name="monitors" /></header>
          <ul className="health-list">
            <li><span><i className="status-dot green" />Active watches</span><strong>{active.length}</strong></li>
            <li><span><i className="status-dot red" />Watch operation failures</span><strong>{failed.length}</strong></li>
            <li><span><i className="status-dot amber" />Paused</span><strong>{paused}</strong></li>
            <li><span><i className="status-dot" />Unregistered</span><strong>{unregistered}</strong></li>
          </ul>
          <footer className="panel-footer"><a className="text-link" href="#monitors">Manage watches <Icon name="arrow" /></a></footer>
        </section>
        <section className="panel">
          <header className="panel-heading"><div><h2>Important developments</h2><p>Changes marked meaningful in research</p></div></header>
          {developments.length ? <ul className="development-list">{developments.map(change => <li key={change.id}>
            <a className="activity-title" href={'#changes/' + encodeURIComponent(change.id)}>{pageNames.get(change.page_id) ?? 'Competitor'}</a>
            <p>{change.analysis?.result.summary}</p>
          </li>)}</ul> : <p className="panel-copy">Meaningful developments appear here once research is available.</p>}
        </section>
      </div>
    </div>
  </>;
}
