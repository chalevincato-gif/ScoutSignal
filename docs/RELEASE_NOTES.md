# ScoutSignal release notes

These notes describe implementation milestones. The reduced v0.3.5 comparison is complete and frozen. The original five-arm matrix remains incomplete, and human review is pending. [Experiment report](V035_EXPERIMENT_REPORT.md)

| Milestone | Implemented changes |
| --- | --- |
| v0.1 | Local dashboard and FastAPI workflows for brands, competitors, watch registration, snapshot history, evidence-backed analysis and manual proposal decisions. SQLite supports local demos and PostgreSQL supports a service deployment. Monitoring can use changedetection.io or a deterministic fixture. |
| v0.2 | Authenticated workspaces, owner/reviewer/viewer authorization, session and CSRF controls, proposal decision audit records and a database-backed monitoring worker. The migration preserved legacy records in the Demo workspace. |
| v0.3 | Versioned research executions, structured output, exact snapshot quotation checks and research usage history. Existing proposals retain their original analysis version. |
| v0.3.1 | Durable synthetic evaluation runs and blinded review tooling, including review packets, individual scorecards and published comparison views. |
| v0.3.2 | Native local Ollama inference and deterministic mock as supported application and evaluation modes. Existing historical provider records remain readable. |
| v0.3.3 | Completed a historical Gemma 3 4B run on 36 synthetic development cases and documented its CPU latency and quality baseline. |
| v0.3.4 | Diagnosed materiality false positives, ambiguity errors and reference quality using the historical run. |
| v0.3.5 | Added versioned research arms, a frozen 22-case synthetic holdout and separate checkpointing for a five-arm comparison. The arms cover materiality guidance, contextual and comparative citations, a deterministic normalized-empty gate and quote-backed attributed facts. The legacy application default remains in place. |

For migration details and behavioral boundaries, see [architecture](ARCHITECTURE.md), [design decisions](DECISIONS.md) and the [v0.3.3 benchmark diagnosis](V034_QUALITY_DIAGNOSIS.md). The [v0.4 n8n architecture](V04_N8N_ARCHITECTURE.md) is a proposal.
