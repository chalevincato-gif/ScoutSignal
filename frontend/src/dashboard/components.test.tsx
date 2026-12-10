import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';
import ChangeCard from './ChangeCard';
import Monitoring from './Monitoring';
import type { Change, Page } from './api';

const change: Change = {
  id: 'change', page_id: 'page', timestamp: 1764547200, evidence: [], analysis: null,
  proposal: {
    id: 'proposal', status: 'pending', audit: null,
    experiment: { title: 'Test', hypothesis: 'Hypothesis', target_audience: 'Audience',
      proposed_action: 'Action', success_metric: 'Metric' },
  },
};
const page: Page = {
  id: 'page', competitor_name: 'Northline', url: 'https://example.com',
  monitor_source: 'mock', watch_id: 'watch', monitoring_enabled: true,
  interval_minutes: 15, next_check: 1764547200, last_success: null, last_attempt: null,
};

describe('workspace controls', () => {
  it('shows review controls for reviewers and hides them for viewers', () => {
    const props = { change, name: 'Northline', runs: [], busy: false, act: vi.fn() };
    const review = renderToStaticMarkup(<ChangeCard {...props} canReview />);
    expect(review).toContain('Approve proposal');
    expect(review).toContain('Reviewer comment');
    const readOnly = renderToStaticMarkup(<ChangeCard {...props} canReview={false} />);
    expect(readOnly).toContain('Experiment proposal');
    expect(readOnly).not.toContain('Approve proposal');
  });

  it('shows persisted review identity and comments', () => {
    const approved: Change = { ...change, proposal: { ...change.proposal!, status: 'approved',
      audit: { reviewer: 'reviewer@example.test', previous_status: 'pending',
        new_status: 'approved', timestamp: 1764547200, comment: 'Reviewed.' } } };
    const html = renderToStaticMarkup(<ChangeCard change={approved} name="Northline"
      runs={[]} busy={false} act={vi.fn()} canReview={false} />);
    expect(html).toContain('Review history');
    expect(html).toContain('reviewer@example.test');
    expect(html).toContain('Reviewed.');
  });

  it('shows execution history to viewers and reserves scheduling controls for editors', () => {
    const props = { page, onUpdate: async () => undefined };
    const html = renderToStaticMarkup(<Monitoring {...props} canManage />);
    expect(html).toContain('Pause');
    expect(html).toContain('Run now');
    expect(html).toContain('Loading executions');
    const readOnly = renderToStaticMarkup(<Monitoring {...props} canManage={false} />);
    expect(readOnly).toContain('Execution history');
    expect(readOnly).not.toContain('Run now');
  });
});
