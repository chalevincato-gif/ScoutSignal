import { afterEach, describe, expect, it, vi } from 'vitest';
import { counts, request, retrievalMessage, setCsrf } from './api';

afterEach(() => { vi.unstubAllGlobals(); setCsrf(null); });

describe('dashboard', () => {
  it('counts registered watches, changes and pending decisions', () => {
    const schedule = { monitoring_enabled: false, interval_minutes: 60, next_check: null,
      last_success: null, last_attempt: null };
    const result = counts({
      pages: [
        { ...schedule, id: '1', competitor_name: 'Northline', url: 'https://example.com', monitor_source: 'mock', watch_id: '1' },
        { ...schedule, id: '2', competitor_name: 'Other', url: 'https://example.org', monitor_source: null, watch_id: null },
      ],
      changes: [{ id: '3', page_id: '1', timestamp: 1764547200, evidence: [], analysis: null, proposal: {
        id: '4', status: 'pending', audit: null, experiment: {
          title: 'Test', hypothesis: 'More demos', target_audience: 'Visitors',
          proposed_action: 'Split test', success_metric: 'Demo requests',
        },
      } }],
      runs: [],
    });
    expect(result).toEqual({ watches: 1, changes: 1, pending: 1 });
  });

  it('provides distinct retrieval messages', () => {
    expect(retrievalMessage(0)).toMatch(/^No new text changes/);
    expect(retrievalMessage(1)).toBe('Retrieved 1 change.');
    expect(retrievalMessage(2)).toBe('Retrieved 2 changes.');
  });

  it('submits explicit decisions and surfaces the API error', async () => {
    const fetch = vi.fn().mockResolvedValue(new Response(
      JSON.stringify({ detail: 'Proposal already decided.' }), { status: 409 },
    ));
    vi.stubGlobal('fetch', fetch);
    await expect(request('/proposals/1/decision', { decision: 'approved' }))
      .rejects.toThrow('Proposal already decided.');
    expect(fetch).toHaveBeenCalledWith('/api/proposals/1/decision', expect.objectContaining({
      method: 'POST', body: JSON.stringify({ decision: 'approved' }),
    }));
  });
});

it('sends CSRF with authenticated schedule updates', async () => {
  const fetch = vi.fn().mockResolvedValue(new Response('{}'));
  vi.stubGlobal('fetch', fetch);
  setCsrf('csrf-fixture');
  await request('/pages/1/schedule', { monitoring_enabled: true, interval_minutes: 15 }, 'PUT');
  expect(fetch).toHaveBeenCalledWith('/api/pages/1/schedule', expect.objectContaining({
    method: 'PUT',
    headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': 'csrf-fixture' },
  }));
});
