# Architecture

ScoutSignal is a modular monolith. The React dashboard invokes typed FastAPI endpoints. API handlers validate requests, compose dependencies and delegate persistence to repositories. Application workflows coordinate changes across the repository and two provider interfaces.

| Module | Responsibility |
| --- | --- |
| `scoutsignal/domain.py` | Analysis and evidence contracts, pure evidence extraction and reference validation |
| `scoutsignal/workflows.py` | Register, retrieve, analyze and propose workflows |
| `scoutsignal/models.py`, `repositories.py` | SQLAlchemy mapping, aggregate queries, concurrency and durable run state |
| `scoutsignal/adapters.py` | changedetection.io REST, compatible chat endpoint and deterministic fixtures |
| `scoutsignal/research_providers.py`, `prompts.py` | SDK adapters, retry policy, usage reporting and versioned prompt |
| `scoutsignal/evaluate.py` | Synthetic research benchmark for mock and local Ollama |
| `scoutsignal/api.py` | API schemas, routing, dashboard read model and proposal decision |
| `frontend/src/dashboard` | Brand workspace, change and evidence display, review and action feedback |
| `migrations` | Versioned PostgreSQL and SQLite schema |

## Workflow and evidence

A brand owns competitors. Each competitor created in v0.1 starts with one monitored page. Registration records its watch ID and monitor provider. Retrieval uses the newest persisted Unix timestamp as a cursor and processes newer snapshots in order. The initial snapshot is the baseline. For each consecutive pair, a pure comparison identifies added or removed line occurrences and keeps up to 12 excerpts per side. Excerpts are capped at 500 characters and link to immutable full snapshots. Line reordering and edge whitespace are ignored by design.

The analyst receives these excerpts and returns schema-validated interpretation and evidence IDs. The server rejects unknown or duplicate IDs and constructs observed facts directly from the cited snapshot excerpts. The analyst has no persistence or publishing capability. Summaries, implications, confidence and experiment suggestions are analyst output. A separate command creates a pending proposal from the saved suggestion. An explicit review action atomically writes an immutable terminal decision and timestamp. Approval records a decision in ScoutSignal.

## Execution

Each operation has a persisted run keyed by entity and operation. A claim records an incremented attempt and a five-minute lease before contacting a provider. Result writes and the matching run completion commit together. A failed operation stores the error for display and can be retried. An expired attempt can be reclaimed and a stale attempt cannot commit after a newer claim. Register, analyze and propose return the existing outcome as a no-op after success. Retrieval can run again and deduplicates by cursor and snapshot constraints. An identical terminal review is idempotent, and a conflicting terminal review returns HTTP 409.

For an uncertain watch creation, the retry looks for a provider watch with the page’s stable ScoutSignal title and URL before sending a new create request. This is reconciliation around an external side effect. It assumes the watch title and URL remain intact and the provider returns the created watch in its list.

## Workspaces and sessions

Client brands reference a workspace. Competitors, pages, snapshots, changes, analyses and proposals inherit ownership through their foreign-key chain. API root lookups scope by workspace, and aggregate reads and writes operate only on authorized roots. Review writes use a conditional transition from pending and insert one audit record in the same transaction. Demo review records have no user identity.

Registration commits the user, workspace, owner membership and session together. Scrypt protects passwords with a per-password salt. The browser holds an opaque HttpOnly SameSite=Lax cookie. The database holds its SHA-256 digest, selected workspace and expiration. The API checks membership on every authenticated request and checks a session-bound CSRF header on mutations. The frontend keeps the CSRF value in memory.

## Scheduled monitoring

The API stores scheduling configuration on the page. A worker claims due pages with PostgreSQL row locking and conditional updates. SQLite uses conditional updates. The page's active execution ID and lease serialize cycles, and an attempt number fences stale completion writes. Each queued cycle keeps its trigger, attempt count, timestamps, status, retry deadline and latest error in monitoring execution history. A crash leaves a recoverable execution lease. Retryable failures use exponential backoff with a bounded attempt count.

The worker invokes the existing retrieval and analysis workflows. A retrieval checkpoint commits with the snapshots, changes and successful workflow run. Once retrieval commits, a resumed cycle skips it and analyzes outstanding changes. The subprocess deadline bounds an attempt, including a provider that stalls. Successful analysis and snapshot writes continue to use the existing operation leases and unique constraints. changedetection.io still owns external content fetching and retention.

## Versioned research

The analysis workflow verifies change excerpts against the before and after snapshots on the same monitored page and records the exact character spans of matching quotations. The original snapshots remain immutable. The provider only receives bounded excerpts and evidence IDs. Its response carries interpretations, confidence, uncertainty and a proposed experiment. The server constructs observations from verified citations. Website instructions stay in the untrusted input envelope. Provider requests carry no tools or actions.

An analysis claim creates a research execution tied to a workspace and two snapshots. Success appends an analysis version and records usage in the same transaction as workflow completion. Provider and validation failures keep their own execution record. Revision 0003 removes the one-analysis-per-change constraint so existing proposal and approval foreign keys can continue to reference their original version. The feed selects the latest successful version. Older versions and their proposals appear in history. Legacy analyses have no provider usage metadata.

The workspace usage endpoint aggregates current UTC month records. Ollama executions record zero API cost. Historical paid-provider estimates remain available and may cover only a subset of older calls. PostgreSQL and SQLite share the existing workflow lease for changes, including manual re-analysis. Demo-mode workers only claim demo pages, and authenticated-mode workers only claim account-owned pages.

## Synthetic benchmark and blinded evaluation

The evaluation CLI reads the bundled synthetic cases and never selects client snapshots. Ollama receives the bundled before and after context, extracted evidence and the versioned prompt. The offline scorer measures classification, evidence linkage, structure, completeness and usage separately from human quality. Candidate outputs are retained as validated JSON and, where available, bounded raw validated text. Failed responses retain sanitized errors and reported usage.

Evaluation runs hold a workspace-scoped fingerprint, dataset hash and execution configuration. Transactions serialize a unique case claim in SQLite and PostgreSQL. An interrupted case is recorded as failed after the lease expires. An intentional repeat uses a new replicate label. Paid-provider histories remain readable.

Ollama uses its native chat endpoint over loopback with OS proxy settings and redirects disabled. Readiness checks the installed model list. Generation sends the existing research prompt and requests JSON Schema output, then validates the response with the shared research schema. The application verifies evidence against stored snapshots before constructing observations. The benchmark uses the same 36 cases and records schema and grounding results independently. Benchmark rows and research executions retain latency and available token usage. The dashboard shows workspace research attempts and benchmark history with role-based visibility. See the [README setup and troubleshooting](../README.md#ai-providers-evidence-and-evaluation) for Windows CPU setup, downloads and blinded review.

A review sample maps a random evaluation ID to a successful result. Downloaded packets contain the ID, synthetic source texts and research only. The mapping stays server-side. Review records are keyed by blind sample and authenticated reviewer, and the batch is frozen at publication. The workspace owner controls publication. Unblinded reporting retains dimensional distributions, individual scorecards, exact pairwise agreement and absolute disagreements.


## Versioned research quality arms

The Ollama adapter selects a versioned research arm. The common wire schema and local model settings remain fixed for the A through E matrix. Materiality and citation instructions are isolated in separate arms. Citation arms expose up to four verified unchanged after-snapshot lines as context. They are still untrusted evidence and carry explicit context IDs. Benchmarks pass the snapshots and derived excerpts to Ollama, and keep annotations and experiment labels out of the request.

The normalized-empty gate applies the existing line-multiset extractor to the original snapshot pair and records a deterministic reason. A missing snapshot or inconsistent empty extraction fails instead of becoming an unchanged result. The combined runtime derives attributed facts from selected, verified verbatim quotes. Historical results retain their existing JSON shape on disk and can be read without the optional claim and decision fields. Interpretations, hypotheses and recommendations keep their existing fields.

The v0.3.5 runner checkpoints each arm and dataset separately in a dedicated database. Run fingerprints record the prompt version, prompt digest, case digest, output budget and runtime configuration. Scoring distinguishes canonical citation overlap, off-target valid references, invalid references, and exact quotation verification.
