# ScoutSignal v0.4 n8n architecture

This is a proposal. ScoutSignal owns monitor configuration, snapshots, change detection, local research, evidence verification, proposals and approval decisions. n8n coordinates downstream notifications, summaries, reminders and integrations. The application and its worker continue to operate with integrations disabled. changedetection.io keeps its fetch schedule and retention. ScoutSignal keeps its retrieval and analysis schedule. n8n owns only downstream delivery and reporting timers.

See the [current architecture](ARCHITECTURE.md) and the [repository Compose configuration](../compose.yaml).

```mermaid
flowchart LR
  Web[Competitor pages] --> CD[changedetection.io]
  CD --> Worker[ScoutSignal worker]
  Worker --> Ollama[Loopback Ollama]
  Worker --> DB[(ScoutSignal database and proposed outbox)]
  UI[Dashboard and human reviewer] --> API[ScoutSignal API]
  API --> DB
  DB --> Relay[ScoutSignal outbox relay]
  Relay -->|Authenticated webhook| N[n8n]
  N -->|Scoped reads and delivery receipts| API
  N --> Dest[Workspace-approved destinations]
```

## Proposed delivery and API contracts

Write an outbox record in the transaction that commits a change, a successful analysis version, a proposal transition or a terminal execution failure. Include a workspace-scoped integration subscription and a uniqueness constraint on subscription, event type, resource ID and version or transition. A small ScoutSignal relay claims due records with expiring leases and fences stale attempts. Its lease and retry state are independent of monitoring. Pause new deliveries when a subscription is disabled and require explicit replay after re-enabling. Preserve event IDs on replay. Consumers read current state before acting so out-of-order events and backlogs are safe.

- `POST /webhook/scoutsignal-v1/{subscription_id}` is a private n8n production webhook. Use TLS and a distinct, rotatable header credential per workspace subscription. The configured route and credential determine the workspace. Reject a mismatched workspace, invalid schema or oversize body. Generate destination URLs from trusted configuration. Acknowledge with `202` after a durable inbox insert through the receipt API. Return the same response for an identical event already accepted and `409` for a conflicting body at the same ID.
- `GET /api/integrations/v1/resources/{kind}/{id}` returns an allowlisted projection and version for a change, research version, proposal or execution. Return `404` for missing or out-of-workspace IDs. Use a proposed integration bearer token bound server-side to one workspace and subscription. Scope read access separately from receipt writes. Keep human sessions and CSRF-protected mutations on existing routes.
- `GET /api/integrations/v1/report-items?from=…&to=…&cursor=…` returns cursor-paginated committed items for the UTC half-open interval, including source links, research state, proposal status and sanitized terminal failures. Freeze the reporting cutoff across pages and order by timestamp plus ID. `GET /api/integrations/v1/pending-proposals?due_before=…&cursor=…` returns pending proposals and due times for a reminder sweep. Both reads derive workspace from the credential.
- `PUT /api/integrations/v1/inbox/{event_id}` durably accepts the event for this subscription. A bounded n8n recovery sweep claims accepted items through `POST /api/integrations/v1/inbox/claim` with a lease and acknowledges completion through the receipt contract. A restart can resume accepted work from the API.
- `PUT /api/integrations/v1/deliveries/{key}` conditionally claims or records a delivery using an attempt token and states such as `claimed`, `sent`, `retryable`, `suppressed`, `failed` and `unknown`. A claim response includes an attempt token and expiration. Result writes require the current token. GET on the same resource supports reconciliation. Restrict integration credentials to their subscription's inbox and receipts. Enforce unique keys and store the canonical destination ID plus the provider receipt where available.

Example webhook envelope and receipt response. Identifiers are illustrative.

```json
{
  "schema_version": 1,
  "event_id": "evt_01",
  "type": "research.completed",
  "workspace_id": "ws_12",
  "occurred_at": "2026-12-08T07:00:00Z",
  "data": {"change_id": "chg_7", "analysis_id": "an_18", "version": 2}
}
```

```json
{"key":"research:an_18:ops", "status":"sent", "provider_receipt":"msg_501"}
```

```mermaid
sequenceDiagram
  participant S as ScoutSignal transaction
  participant R as Outbox relay
  participant N as n8n
  participant A as ScoutSignal integration API
  participant D as Destination
  S->>S: Commit domain state and outbox together
  R->>N: POST event with stable ID
  N->>A: Persist inbox or find identical event
  N-->>R: 202 accepted
  N->>A: Claim inbox and delivery key
  N->>A: Read current scoped resource
  N->>D: Send with delivery key where supported
  N->>A: Record delivery and complete inbox
```

### Shared delivery rules

Use one delivery key per notification type, semantic resource or reporting window, and configured destination within a subscription. Reserve before sending. Where a provider supports idempotency, forward the stable key across retries. Where delivery is ambiguous and the provider lacks deduplication or lookup, mark `unknown` and hold for operator reconciliation. SMTP can produce ambiguous outcomes even with a stable Message-ID. A lease fences receipt writes and cannot undo an external send.

Retry relay and notification transport failures separately on connection failures, HTTP 429 and 5xx with jittered exponential delays starting at 30 seconds, capped at 30 minutes, with six total attempts per stage. Honor Retry-After within the recovery policy. Route exhausted attempts and permanent errors to operator review. A 401/403 pauses that subscription for credential repair. Reject malformed requests, suppress stale work and handle ambiguous sends by the delivery rule above. Record event ID, resource/version, workspace, subscription, destination alias, workflow/execution ID, attempt, UTC times, outcome and sanitized error code. Keep raw snapshots, cookies, tokens and unfiltered provider errors out of delivery data and execution history. Use dashboard links built from configured origins, subject to normal sign-in.

## Workflows

Each workflow uses the shared retry and audit rules. Event triggers use webhook credentials and scoped API reads. Timer triggers run in the configured subscription context and use that subscription's scoped integration token.

| Workflow and trigger | Input and authentication | Processing and output | Errors, retry and idempotency | Additional audit |
| --- | --- | --- | --- | --- |
| New competitor change, after change commit | `change.detected`, `{change_id,page_id,competitor_id}`, webhook plus scoped read | Resolve approved destination and current change. Send a compact change notice with a dashboard link. | Suppress unavailable or disabled resources. Apply shared transport retries. Key by change ID and destination. | Record change ID and notice disposition. |
| Research completed, after verified version commit | `research.completed` as above, webhook plus scoped read | Confirm persisted success. Build a notice from allowed fields with observed facts and interpretation labeled separately. Link to the version. | Suppress superseded results if configured. Apply shared retries. Key by analysis ID and destination. | Record analysis version and supersession decision. |
| Important research awaiting approval, daily reminder sweep | Pending proposal projection `{proposal_id,analysis_id,priority,status,due_at}`, scoped read | Select due pending proposals using a workspace-controlled importance rule, recheck pending immediately before sending, then link to the existing review UI. | Skip decided proposals and stop after configured reminder limit. Retry transient fetch/send failures in the same reminder slot. Key by proposal ID, local date slot and destination. | Record priority rule version, slot and decision state at send. |
| Experiment approved, after terminal approval commit | `experiment.approved`, `{proposal_id,decision_id,analysis_id}`, webhook plus scoped read | Confirm approval and version, then notify or create a configured task carrying the proposal link. | Suppress missing or non-approved resources. Apply shared retries and reconcile ambiguous task creation. Key by decision ID and destination. | Record task ID or receipt and approval decision reference. |
| Weekly competitor intelligence, workspace-local schedule | `{from,to,destination_id}` derived from the previous completed local week, scoped paginated read | Convert week boundaries to UTC, read pages to completion, then render a deterministic digest of changes, verified research and approval state. Send email or archive a report. | Retry the same window on fetch failure and withhold incomplete digests. An empty window follows workspace policy. Key by local week and destination. | Record UTC bounds, timezone, item counts and report format version. |
| Failed execution, after terminal monitoring or research failure | `execution.failed`, `{execution_kind,execution_id,error_code,incident_id}`, webhook plus scoped read | Confirm terminal status, group related research and parent cycle failures under a stable incident ID when applicable, and notify with a recovery link. | Suppress retryable intermediate failures. Apply shared delivery retries. Key by incident ID and destination. Use relay health logs for integration failures to avoid alert loops. | Record execution type, safe error code, attempt count and incident correlation. |

## Zero-paid-API deployment

Start with a separate single-process n8n pilot and its own SQLite state. Confirm Docker Engine and Compose availability before choosing containers. Without Engine, plan a supported native n8n installation after checking its runtime prerequisites, or defer orchestration and keep the current Windows-host ScoutSignal setup. If Engine is available later, add an opt-in Compose profile with a pinned n8n image, a named volume at `/home/node/.n8n`, a loopback-only editor binding and a dedicated integration network or restricted gateway. The existing Compose stack's database network and development trust configuration stay outside the n8n trust boundary. For a production deployment use authenticated ScoutSignal, a dedicated PostgreSQL role and credentials held by ScoutSignal. If n8n outgrows its SQLite store, give it its own database and credentials.

Keep native ScoutSignal API and worker alongside Windows Ollama for CPU inference. Current inference validation requires loopback, and a container has its own loopback namespace. A containerized n8n pilot can reach a narrowly scoped ScoutSignal integration gateway only after host/container connectivity and firewall rules are validated. Keep Ollama bound to loopback. Use private SMTP, an existing relay with no per-call charge, or a local sink for pilot delivery. Weekly summaries use templates. Optional paid connectors stay disabled. Hosting, bandwidth and electricity still have costs.

Use a dedicated n8n administrator, restricted editor access and HTTPS for remote access. Keep the editor private behind an authenticated private network or ingress. Restrict webhook ingress to ScoutSignal and egress to configured destinations. Disable unneeded nodes and telemetry where supported, bound payload and execution retention, and redact audit logs. Keep per-workspace integration credentials and `N8N_ENCRYPTION_KEY` outside source control. Back up the n8n state volume or database, workflow definitions and encryption key, with the key protected separately. Back up ScoutSignal state and delivery receipts through its own operator procedures. Restore in isolation with delivery disabled, verify credentials and reconcile receipts against destinations before resuming dispatch.

On the 16 GB CPU-only laptop, validate memory and CPU with one lightweight workflow at a time after the experiment. Avoid concurrent browser rendering, builds, backups, full-stack container trials and Ollama runs. Prefer a single n8n instance without queue-mode infrastructure and bounded concurrency, and schedule digest or recovery maintenance outside heavy inference windows. The pilot needs measurements before setting resource limits or production capacity.

Official references cover [Compose deployment](https://docs.n8n.io/deploy/host-n8n/install-options/install-using-docker-compose.md), [credential encryption](https://docs.n8n.io/hosting/configuration/configuration-examples/encryption-key/) and [webhook authentication](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.webhook/).
