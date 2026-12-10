import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import Dashboard from './dashboard/Dashboard';
import { LoadingState, Wordmark } from './dashboard/ui';
import { request, RequestError, setCsrf } from './dashboard/api';
import type { Account } from './dashboard/api';

export default function App() {
  const [account, setAccount] = useState<Account | null>(null);
  const [loading, setLoading] = useState(true);
  const [register, setRegister] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [available, setAvailable] = useState(false);

  useEffect(() => {
    let active = true;
    request<Account>('/auth/me').then(user => {
      if (!active) return;
      setCsrf(user.csrf);
      setAccount(user);
      setAvailable(true);
    }).catch(cause => {
      if (!active) return;
      if (cause instanceof RequestError && cause.status === 401) setAvailable(true);
      else setError(cause.message);
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      await request(register ? '/auth/register' : '/auth/login',
        Object.fromEntries(new FormData(event.currentTarget)));
      const user = await request<Account>('/auth/me');
      setCsrf(user.csrf);
      setAccount(user);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Authentication failed.');
    } finally { setBusy(false); }
  }

  async function logout() {
    setBusy(true);
    setError('');
    try {
      await request('/auth/logout', {});
      setCsrf(null);
      setAccount(null);
      setRegister(false);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Sign out failed.');
    } finally { setBusy(false); }
  }

  if (loading) return <main className="auth-main"><LoadingState label="Loading workspace?" /></main>;
  if (account) return <Dashboard key={account.workspace_name + ':' + account.email} account={account}
    onLogout={() => void logout()} signingOut={busy} authError={error} />;

  return <div className="auth-layout">
    <div className="auth-identity">
      <Wordmark />
      <p>Competitive Intelligence<br />Workspace</p>
    </div>
    <main className="auth-main">
      <div className="auth-content">
        <h1>{register ? 'Create your workspace' : 'Sign in'}</h1>
        <p className="auth-description">{register ? 'Set up a private ScoutSignal workspace.' : 'Access your ScoutSignal workspace.'}</p>
        {error && <p className="message error" role="alert">{error}</p>}
        {available && <form className="auth-form" onSubmit={event => void submit(event)}>
          {register && <label>Workspace name<input name="workspace_name" required maxLength={120} /></label>}
          <label>Email<input name="email" type="email" autoComplete="username" required /></label>
          <label>Password<input name="password" type="password" minLength={12} maxLength={256}
            autoComplete={register ? 'new-password' : 'current-password'} required
            aria-describedby={register ? 'password-rule' : undefined} /></label>
          {register && <p className="muted" id="password-rule">Use at least 12 characters.</p>}
          <button disabled={busy}>{busy ? 'Working?' : register ? 'Create workspace' : 'Sign in'}</button>
          <button type="button" className="secondary" disabled={busy} onClick={() => {
            setRegister(value => !value); setError('');
          }}>{register ? 'Back to sign in' : 'Create account'}</button>
        </form>}
      </div>
    </main>
  </div>;
}
