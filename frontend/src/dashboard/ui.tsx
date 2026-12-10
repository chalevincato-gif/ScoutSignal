import type { ReactNode } from 'react';

import { useEffect, useId, useRef } from 'react';

const icons = {
  overview: 'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  monitors: 'M3 5h18v12H3z M8 21h8 M12 17v4 M6 11h3l2-3 3 6 2-3h2',
  changes: 'M3 12h4l3-7 4 14 3-7h4',
  research: 'M6 3h9l4 4v14H6z M14 3v5h5 M9 12h7 M9 16h7',
  review: 'M9 5H5v16h14V5h-4 M9 3h6v4H9z M8 13l3 3 5-5',
  evaluations: 'M4 4v16h17 M8 16v-4 M13 16V7 M18 16V4',
  settings: 'M4 7h16 M4 12h16 M4 17h16 M8 5v4 M15 10v4 M10 15v4',
  arrow: 'M4 12h15 M13 6l6 6-6 6',
  refresh: 'M20 11a8 8 0 1 0-2 7 M20 5v6h-6',
  plus: 'M12 5v14 M5 12h14',
  globe: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0z M2 12h20 M12 2a18 18 0 0 1 0 20 18 18 0 0 1 0-20z',
} as const;

export type IconName = keyof typeof icons;

export function Icon({ name }: { name: IconName }) {
  return <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor"
    strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d={icons[name]} />
  </svg>;
}

export function Wordmark() {
  return <div className="wordmark">
    <svg className="mark" viewBox="0 0 32 32" fill="none" aria-hidden="true">
      <path d="M6 20h5l4-9 4 12 3-7h4" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
    <div><strong>ScoutSignal</strong><small>Competitive intelligence</small></div>
  </div>;
}

export function PageHeading({ title, description, children }: {
  title: string; description: string; children?: ReactNode;
}) {
  return <header className="page-heading">
    <div><h1>{title}</h1><p>{description}</p></div>
    {children && <div className="actions">{children}</div>}
  </header>;
}

export function LoadingState({ label }: { label: string }) {
  return <div className="loading-panel" role="status">
    <span>{label}</span>
    <div className="skeleton" aria-hidden="true" />
    <div className="skeleton skeleton-short" aria-hidden="true" />
  </div>;
}

export function WorkspaceDialog({ title, onDismiss, children }: {
  title: string; onDismiss: () => void; children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => {
    const dialog = ref.current;
    if (dialog && !dialog.open) dialog.showModal();
  }, []);

  function dismiss() {
    ref.current?.close();
    onDismiss();
  }

  return <dialog ref={ref} className="workspace-dialog" aria-labelledby={id} onCancel={event => {
    event.preventDefault();
    dismiss();
  }}>
    <header className="panel-heading"><h2 id={id}>{title}</h2>
      <button type="button" className="secondary" onClick={dismiss}>Close</button></header>
    <div className="dialog-content">{children}</div>
  </dialog>;
}
