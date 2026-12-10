# ScoutSignal portfolio case study

## 1. Project overview

ScoutSignal turns competitor website changes into research linked to source evidence and experiment proposals a human can review. The implemented v0.3.5 application runs locally with deterministic demonstration providers or real monitoring and local inference.

The redesigned workspace demonstrates the full analyst workflow using a disposable database and the existing mock providers. The evaluation capture includes a saved mock run and the documented frozen comparison. [Overview](screenshots/redesign/01-dashboard.png) · [Monitoring](screenshots/redesign/02-monitoring.png) · [Investigation](screenshots/redesign/03-change-investigation.png) · [Research](screenshots/redesign/04-ai-research.png) · [Review](screenshots/redesign/05-review.png) · [Evaluation](screenshots/redesign/06-evaluation.png)

## 2. Business problem

Marketing teams need to distinguish changes that could affect competitive positioning from routine website edits. Reviewing pages by hand makes it hard to reconstruct what changed and why a proposed response follows from it. ScoutSignal preserves both page versions and ties the proposed response to an explicitly reviewed analysis.

## 3. System architecture

A React and TypeScript dashboard uses FastAPI endpoints. SQLAlchemy repositories and Alembic migrations support SQLite and PostgreSQL. A separate database-backed worker invokes the same workflows as the API. Provider adapters handle monitoring and local generation. [Architecture](ARCHITECTURE.md)

## 4. Competitor monitoring pipeline

A workspace owns brands, competitors and monitored pages. Registering a page stores its provider watch ID. changedetection.io fetches pages and retains history. ScoutSignal retrieves up to ten new snapshots per pass using a timestamp cursor. The first snapshot establishes a baseline. The worker imports later snapshots, records changes and analyzes outstanding changes. Users can pause recurring work, run a cycle on demand or retrieve changes directly. [Workflows](../scoutsignal/workflows.py) · [Worker](../scoutsignal/worker.py)

## 5. Snapshot and evidence management

ScoutSignal stores full immutable snapshots. It compares consecutive versions as line multisets, ignoring order and edge whitespace. Added and removed line occurrences yield up to 12 excerpts per side, capped at 500 characters each. Evidence records link to the owning snapshots and can be traced back to exact text spans.

## 6. Local LLM integration

Ollama runs an installed model on the same host through its loopback native chat API. The adapter checks the installed model list and requests schema-constrained generation. Redirects and environment proxy use are disabled. Mock mode supports fast local walkthroughs. Real local inference incurs zero API cost and consumes CPU, memory and electricity. [Provider code](../scoutsignal/research_providers.py)

## 7. Structured AI research

The research contract captures assessment, category, cited evidence IDs, implications, confidence, uncertainty and a suggested experiment. The model receives evidence as untrusted input and has no tools. Pydantic validation and evidence checks precede saving. Re-analysis appends a version with its own execution history and available usage metadata. Existing proposals stay linked to their original analysis.

## 8. Evidence verification

The server rejects duplicate or unknown evidence references and verifies selected quotations against the appropriate stored snapshot. It builds observations from verified citations. An exact quotation verifies the presence of text, while relevance and the interpretation of that text still require review. [Evidence contracts](../scoutsignal/domain.py)

## 9. Benchmarking methodology

The saved v0.3.3 Gemma 3 4B run used 36 annotated synthetic development cases. The scorer checks classification, evidence, structure and latency. Classification includes schema-valid decisions that later fail grounding. These results describe this benchmark and configuration. [v0.3.4 diagnosis of the v0.3.3 run](V034_QUALITY_DIAGNOSIS.md)

| v0.3.3 metric | Result |
| --- | ---: |
| Development cases | 36 |
| Classification accuracy | 80.6% |
| Meaningful-change precision | 67.6% |
| Meaningful-change recall | 100% |
| False-positive rate | 84.6% |
| Evidence verification | 88.9% |
| Exact citation-set match | 5.6% |
| Mean latency | 129.3 seconds |

The reduced v0.3.5 A/E comparison is complete and frozen. It covers a retrospective 16-case development panel and the full 22-case synthetic holdout. The original five-arm matrix remains incomplete, and the independent review batch has no ratings. [Experiment report](V035_EXPERIMENT_REPORT.md)

## 10. Materiality classification

The system distinguishes meaningful, irrelevant, ambiguous and unchanged assessments from categories such as pricing and promotion. In v0.3.3, 11 of 13 annotated non-meaningful cases were flagged meaningful. The v0.3.5 design includes standalone rubric, citation and gate arms. The completed reduced comparison measures the combined intervention. The application retains the legacy default.

## 11. Claim-level evidence

The combined v0.3.5 quality arm builds attributed factual observations from selected, verified verbatim quotes. Citation arms can add bounded unchanged context with distinct evidence IDs. Free-text implications, recommendations and hypotheses still need human judgment. [Quality arms](../scoutsignal/research_quality.py)

## 12. Human-in-the-loop review

A separate action creates a pending proposal. A reviewer records approval or rejection with an optional comment. The decision and audit entry commit atomically. Approval records a decision inside ScoutSignal. Evaluation has a separate blinded workflow. Owners prepare packets with opaque IDs, authenticated reviewers submit six-dimensional scorecards, and publication freezes ratings and reveals the provider mapping. The original packet remains unpublished. A separate prepared batch contains 60 samples with no submitted ratings. [Evaluation API](../scoutsignal/evaluation_api.py) · [Experiment report](V035_EXPERIMENT_REPORT.md)

## 13. Security and workspace isolation

Membership and role checks scope resources through workspace-owned roots. Passwords use salted scrypt, session cookies are opaque and HttpOnly, and session-bound CSRF protects mutations. Production requires authenticated mode and secure cookies. Local demo visitors share a workspace. [Authentication](../scoutsignal/auth.py)

## 14. Engineering challenges

A worker crash can leave provider work in flight. Leases allow recovery and attempt numbers fence stale writes. Durable retrieval checkpoints let a retry continue with analysis when snapshots already committed. To handle uncertain watch creation, the adapter reconciles by stable ScoutSignal title and URL before attempting another create. [Scheduling](../scoutsignal/scheduling.py)

## 15. Performance optimization

Requests are sequential in the experiment. The CPU profile controls context size and output limit, keeps the model warm, and uses a longer read timeout with zero retries to avoid repeating generation after a timeout. The normalized-empty gate can bypass generation where applicable. In the reduced comparison, the combined arm had a lower mean latency with gate cases included and a higher mean latency on inference-only cases. [CPU profiling setup](../README.md#cpu-profiling-and-tuning)

## 16. Limitations

Line-based evidence can miss visual changes and changes in order. Fetch quality depends on the monitoring provider and page type. The historical run had weak materiality discrimination and low exact citation agreement. The synthetic dataset is small and CPU inference is slow. The reported evidence establishes local project behavior and synthetic benchmark results. Commercial deployment, savings and production accuracy remain unmeasured.

## 17. Future roadmap

Complete independent review and assess false positives and ambiguous cases before selecting a new default. Pilot optional n8n integration for authenticated downstream delivery, reminders and weekly reports while keeping monitoring, research and approval in ScoutSignal. [v0.4 proposal](V04_N8N_ARCHITECTURE.md)
