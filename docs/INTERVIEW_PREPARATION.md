# ScoutSignal technical interview preparation

## Implemented through v0.3.5

**Why use changedetection.io?** It handles fetching, watch configuration and upstream history. ScoutSignal calls its REST API, imports snapshots and owns the evidence and decision workflows. HTTP fetching is the default, with an optional browser fetcher configured on the monitoring service for JavaScript pages. The mock adapter uses fixed snapshots for reproducible development. [Adapters](../scoutsignal/adapters.py)

**Why separate the worker from FastAPI?** Fetching and CPU generation can outlast a web request. The worker polls durable jobs and uses a subprocess deadline for an attempt. Manual and scheduled entry points share the application workflows, so they use the same persistence and verification rules. [Worker](../scoutsignal/worker.py)

**How does database-backed scheduling work?** A monitored page holds cadence and scheduling state. The worker claims due pages and records execution history for scheduled and manual runs. PostgreSQL claims use row locking with `SKIP LOCKED` and conditional updates. SQLite uses conditional updates. A page's active execution and lease serialize work on it. [Scheduler](../scoutsignal/scheduling.py)

**How do you recover a lease?** A crashed process leaves an expiring claim. A subsequent attempt takes over and increments the attempt number. Completion checks that number, fencing stale writes. When retrieval already committed, the worker resumes from its durable checkpoint and analyzes outstanding changes.

**How do you isolate workspaces?** API lookups start from workspace-scoped roots and role checks govern mutations. Descendants inherit ownership through their parent chain. Authenticated requests verify current membership and writes require a session-bound CSRF header. Demo uses a shared workspace and production requires authenticated mode. [Authentication](../scoutsignal/auth.py)

**Why Ollama and how is inference local?** The adapter checks for an installed model and calls Ollama's native chat API on a loopback HTTP origin. It disables proxy inheritance and redirects. The provider gate allows local inference or deterministic mock, which keeps API cost at zero. Ollama still consumes local resources. [Provider code](../scoutsignal/research_providers.py)

**How does structured generation work?** Ollama receives a JSON Schema format request. ScoutSignal validates the response using the shared research schema before verifying evidence. Assessment, category, confidence, citations, implications and the experiment suggestion have explicit fields. Structure and grounding are scored independently.

**What does evidence verification guarantee?** The server checks citation IDs against the evidence inventory and finds the quoted text in the proper stored snapshot. The combined quality arm derives attributed facts from those selected quotes. This verifies source text and linkage. The reviewer still evaluates relevance, implication and hypothesis. [Domain logic](../scoutsignal/domain.py) · [Quality arms](../scoutsignal/research_quality.py)

**How do you handle prompt injection?** Snapshot text stays in the untrusted evidence envelope, the prompt directs the model to ignore embedded instructions, and the model receives no tools or publication rights. Parsing and citation checks limit what can enter stored observations. A plausible interpretation can still be influenced by the source content. The development suite includes injection cases. [Prompts](../scoutsignal/prompts.py) · [Cases](../scoutsignal/evaluation_cases.json)

**How do you classify materiality?** Assessment distinguishes meaningful, irrelevant, ambiguous and unchanged. Category describes the kind of change. The v0.3.5 reduced A/E comparison is complete and frozen. It tested a combined rubric, citation and empty-comparison intervention. The original five-arm matrix remains incomplete, independent human ratings are pending, and the application retains the legacy default. [Experiment report](V035_EXPERIMENT_REPORT.md)

**How do precision and recall differ here?** Precision asks what fraction of meaningful flags were annotated meaningful. Recall asks what fraction of annotated meaningful cases were flagged. The v0.3.3 Gemma run flagged 34 cases and had 23 true positives, giving 67.6% precision and 100% recall.

**Why was the false-positive rate so high?** The model flagged 11 of 13 annotated non-meaningful cases, including ambiguous and irrelevant edits. That is an 84.6% false-positive rate. The diagnosis identified boilerplate and unresolved conditions as examples and motivated the controlled v0.3.5 arms. [Historical diagnosis](V034_QUALITY_DIAGNOSIS.md)

**How do citation precision and recall work?** The scorer compares submitted citations with annotated canonical IDs. Precision measures the fraction of submitted IDs in the canonical set and recall measures the fraction of expected IDs recovered. Exact-set match requires equality. Valid contextual evidence can be scored off-target if the annotation excludes it. Quotation matching checks a different property. [Benchmark scorer](../scoutsignal/benchmark.py)

**How is human evaluation done?** An owner builds a packet from comparable saved runs. Reviewers see opaque sample IDs, source snapshots and validated research. The server keeps the model mapping until publication, enforces distinct reviewer submissions and freezes scores on publish. The dashboard displays distributions and agreement. That implemented workflow is separate from the still-unpublished original packet. [Evaluation API](../scoutsignal/evaluation_api.py)

**Why support SQLite and PostgreSQL?** SQLite simplifies local demos and isolated checkpoints. PostgreSQL provides row-level locking for shared workloads. The repository uses versioned migrations and database constraints on both. The deployment decision depends on operator and concurrency needs. [Architecture](ARCHITECTURE.md)

**Where do retries occur?** Provider retries are bounded and use provider-specific error handling. The scheduled worker defaults to four total attempts with retryable failures delayed from 30 seconds with exponential backoff. Interrupted work waits long enough for operation leases. The v0.3.5 benchmark uses zero Ollama retries to avoid repeating slow CPU generations. [Worker configuration](../README.md#run-scheduled-monitoring)

**How do you keep retries idempotent?** Persisted workflow claims and uniqueness constraints protect local writes. Snapshot retrieval resumes from persisted timestamps and watch registration reconciles uncertain creates using a stable title and URL. Repeating the same proposal decision is idempotent, while an incompatible terminal decision returns HTTP 409. Intentional re-analysis creates a new version. [Workflows](../scoutsignal/workflows.py) · [API](../scoutsignal/api.py)

**What are the CPU inference trade-offs?** Local inference avoids paid calls and remote model requests. It adds latency and competes for RAM and CPU. The v0.3.3 Gemma run averaged 129.3 seconds per case. Longer timeouts and warm model persistence can improve completion, while trimming context or output can lose required evidence or fields. The evaluation matrix keeps those settings fixed across arms.

## Proposed v0.4

**Why add n8n and what stays in ScoutSignal?** n8n owns delivery, weekly summaries, reminders and downstream coordination. ScoutSignal keeps monitoring, research, verification, scheduling and human decisions. Proposed transactional outbox delivery, a durable inbox, workspace-bound credentials and per-destination receipt keys address retries and isolation. External sends with an uncertain outcome require reconciliation when the destination cannot deduplicate them. Deployment can start with one optional self-hosted instance when laptop capacity and runtime availability are confirmed. [v0.4 architecture](V04_N8N_ARCHITECTURE.md)
