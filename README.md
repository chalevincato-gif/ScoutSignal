# ScoutSignal v0.3.5

ScoutSignal turns competitor website changes into evidence-backed marketing experiments that a reviewer can approve or reject. The dashboard runs locally and defaults to deterministic monitoring and analysis.

## Why ScoutSignal

Competitor webpages change without a consistent changelog. A pricing edit, launch or promotion can matter, while boilerplate edits can waste review time. ScoutSignal keeps the before-and-after evidence alongside the analysis and proposal so reviewers can inspect the basis for a decision.

## Features

- Register competitor pages with a deterministic demo provider or changedetection.io.
- Schedule recurring retrieval and research with a database-backed worker. Pause schedules, queue a run and inspect execution history from the dashboard.
- Compare stored snapshots and follow verified quotes back to their sources.
- Generate structured research with an installed local Ollama model. Review observed facts, interpretations and experiment hypotheses separately.
- Approve or reject proposals in a workspace with role-based access and decision history.
- Compare saved synthetic evaluation runs and organize blinded reviewer scorecards.

## Architecture

```mermaid
flowchart LR
    Browser[React dashboard] --> API[FastAPI]
    API --> Data[(SQLite or PostgreSQL)]
    Worker[Monitoring worker] --> Data
    API --> Workflows[Shared application workflows]
    Worker --> Workflows
    Workflows --> Monitor[Mock monitor or changedetection.io]
    Workflows --> Research[Mock research or loopback Ollama]
    Workflows --> Data
```

The frontend uses React, TypeScript and Vite. The backend uses Python, FastAPI and SQLAlchemy. Alembic manages PostgreSQL and SQLite migrations. See the [architecture](docs/ARCHITECTURE.md) and [engineering decisions](docs/DECISIONS.md).

## Research workflow

ScoutSignal imports snapshots and extracts added and removed lines. The research provider returns structured analysis with evidence references. The application verifies references against the stored snapshots and constructs observed quotes from the verified evidence. Interpretations and experiment suggestions go through human review. Approval records a decision in ScoutSignal.

In Ollama mode, inference stays on the host and uses a loopback HTTP origin. The model receives untrusted evidence as data and has no tools or publishing capability. Local generation costs zero in API fees and consumes CPU time, memory and electricity.

## Screenshots

The [screenshot checklist](docs/SCREENSHOT_CHECKLIST.md) covers the dashboard, monitoring, snapshot comparison, research, citations, approval and benchmark views. The [three-minute demo script](docs/DEMO_SCRIPT.md) walks through those screens with synthetic data.

Redesign captures from a disposable workspace with mock providers are available for the [overview](docs/screenshots/redesign/01-dashboard.png), [monitoring](docs/screenshots/redesign/02-monitoring.png), [change investigation](docs/screenshots/redesign/03-change-investigation.png), [AI research](docs/screenshots/redesign/04-ai-research.png), [review](docs/screenshots/redesign/05-review.png), and [evaluation](docs/screenshots/redesign/06-evaluation.png). The evaluation capture shows a saved mock run alongside the documented frozen A/E comparison.

![ScoutSignal overview showing recent competitor changes, pending review, and monitoring health in the Fieldwork demo workspace](docs/screenshots/redesign/01-dashboard.png)

[Capture verification and demo data notes](docs/DEMO_RELEASE_CHECK.md) ? [Portfolio review and five-minute presentation](docs/PORTFOLIO_FINAL_REVIEW.md)

## Benchmark results

The completed **v0.3.3 Gemma 3 4B** run used 36 synthetic development cases. [Benchmark diagnosis](docs/V034_QUALITY_DIAGNOSIS.md)

| Metric | Result |
| --- | ---: |
| Development cases | 36 |
| Classification accuracy | 80.6% |
| Meaningful-change precision | 67.6% |
| Meaningful-change recall | 100% |
| False-positive rate | 84.6% |
| Evidence verification | 88.9% |
| Exact citation-set match | 5.6% |
| Mean per-case latency | 129.3 seconds |

The **v0.3.5 reduced A/E comparison is complete and frozen**. It covers a retrospective 16-case development panel and all 22 holdout cases. The original five-arm matrix remains incomplete. A separate blinded batch is prepared and human ratings are pending. [Experiment report](docs/V035_EXPERIMENT_REPORT.md) ? [Human review guide](docs/HUMAN_REVIEW_GUIDE.md)

See the [release notes](docs/RELEASE_NOTES.md) for implementation milestones, the [contributor guide](CONTRIBUTING.md) for development checks, and the [release checklist](docs/RELEASE_CHECKLIST.md) for publication readiness.

## Windows setup

Run these commands from the project root in PowerShell. Use Python 3.12 and Node.js 24. The virtual environment and package caches stay inside the project.

```powershell
python -m venv .venv
$env:PIP_CACHE_DIR = "$PWD/.cache/pip"
.venv/Scripts/python -m pip --disable-pip-version-check install --only-binary=:all: --require-hashes -r requirements-bootstrap.txt
.venv/Scripts/python -m pip install -r requirements-dev.txt
npm.cmd --prefix frontend ci --cache .cache/npm
.venv/Scripts/python -m alembic upgrade head
npm.cmd --prefix frontend run build
.venv/Scripts/python -m uvicorn scoutsignal.api:app --host 127.0.0.1 --port 8000
```

Open [the dashboard](http://127.0.0.1:8000/) or [the API reference](http://127.0.0.1:8000/docs). The demo stores its database in `scoutsignal.db`. For hot reload, leave the API running and run `npm.cmd --prefix frontend run dev` in a second terminal. Open [Vite](http://127.0.0.1:5173/), which proxies API requests to port 8000.

## Demo walkthrough

1. In **Settings**, create a client brand named **Fieldwork**.
2. In **Monitoring**, add **Northline Studio** with `https://example.com/pricing`.
3. Click **Register watch**, then **Retrieve changes**. In **Change investigation**, compare the two snapshots and inspect the source links. The mock records a price change from $39 to $29 a month for any URL and performs no network fetches.
4. In **AI research**, select the change and click **Generate analysis**. Inspect the verified quotations and the model’s interpretation, then click **Create proposal**.
5. In **Review**, open **Proposal evidence**, enter a comment, and choose **Approve proposal** or **Reject proposal**. Refresh to see the persisted decision. To try the other decision, add a second competitor and repeat the walkthrough.

### Local PostgreSQL

Use a dedicated database and a role with permission to migrate its schema. To check a local service, run `pg_isready -h 127.0.0.1 -p 5432` with PostgreSQL's binaries on your PATH. Point `DATABASE_URL` at the dedicated database using your shell environment or an ignored `.env` copied from `.env.example`. Use a SQLAlchemy URL with the `postgresql+psycopg://` driver and URL-encode any special characters in the connection credentials. Run `alembic upgrade head` with the project virtual environment, then start Uvicorn in the same environment. SQLite and PostgreSQL hold separate sets of application data.

### Docker Compose

With a running Docker Engine, start PostgreSQL, the API, the worker, and the built dashboard with `docker compose up --build`. Open [the dashboard](http://127.0.0.1:8080/). Compose creates a dedicated named volume and keeps the database on its internal network. The local Compose database uses trust authentication on that private network.

### Live monitoring and analysis

- Set `MONITOR_MODE=changedetection` and `CHANGEDETECTION_URL` to an existing instance. Set `CHANGEDETECTION_API_KEY` if the instance authenticates API requests. For the bundled service, start it with `docker compose --profile live-monitor up -d monitor`. Copy its key from the **API** tab under **Settings** on port 5000 into your environment, then run `docker compose --profile live-monitor up --build`. The API container uses `http://monitor:5000` by default. Set `COMPOSE_CHANGEDETECTION_URL` for a different instance.
- Add and register a fresh monitored page in live mode. Let changedetection.io establish a baseline and record a second version before clicking **Retrieve changes**. You can use **Recheck** and inspect processing errors in the changedetection.io UI. Retrieval imports up to 10 new snapshots per pass. Configure website fetching and snapshot retention in changedetection.io. ScoutSignal schedules history retrieval and analysis independently.
- For JavaScript-rendered sites, configure a Playwright browser backend on the changedetection.io instance and set `CHANGEDETECTION_BROWSER=true` before registering a new page. HTTP fetching is the default.

[changedetection.io REST API](https://changedetection.io/docs/api_v1/)

## AI providers, evidence and evaluation

ScoutSignal accepts deterministic mock research or local Ollama inference. The application and evaluation CLI reject external providers, including OpenAI, Anthropic and compatible endpoints. Ollama needs no API credentials. ScoutSignal sends inference traffic only to a loopback Ollama HTTP origin and adds no telemetry.

### Windows CPU setup

1. Install Ollama for Windows using the official installer, then open a new PowerShell window. [Ollama Windows installation](https://docs.ollama.com/windows)
2. Set the Windows user environment variable `OLLAMA_NO_CLOUD=1`, quit Ollama from the tray and restart it. For a manually launched server, set `$env:OLLAMA_NO_CLOUD = "1"` before running `ollama serve`. Keep the server bound to loopback. [Ollama local-only settings](https://docs.ollama.com/faq)
3. Choose a quantized instruction model. Start with Qwen 2.5 3B Instruct Q4_K_M (about 1.9 GB on disk) or Gemma 3 4B Q4_K_M (about 3.3 GB). These are starting points for a 16 GB Windows laptop. RAM includes model weights, context and runtime overhead. Close memory-heavy apps and benchmark before considering larger models. [Qwen model tag](https://ollama.com/library/qwen2.5:3b-instruct-q4_K_M), [Gemma model tag](https://ollama.com/library/gemma3:4b)

### Manual model downloads

Run one command for the selected model. Downloads use network bandwidth and disk space. ScoutSignal never pulls models.

```powershell
ollama pull qwen2.5:3b-instruct-q4_K_M
# Alternative
ollama pull gemma3:4b
```

### Local configuration

Set the following in the ignored `.env` or the environment of the API and worker. Run them on the Windows host so they share Ollama's loopback. In ordinary containers, loopback refers to the container itself.

```dotenv
LLM_MODE=ollama
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen2.5:3b-instruct-q4_K_M
OLLAMA_CONNECT_TIMEOUT_SECONDS=2
OLLAMA_GENERATION_TIMEOUT_SECONDS=120
OLLAMA_MAX_RETRIES=1
```

`OLLAMA_GENERATION_TIMEOUT_SECONDS` controls the HTTP read timeout. `LLM_MAX_OUTPUT_TOKENS` controls the output limit. Use `OLLAMA_MODEL` to switch installed tags and clear any legacy `LLM_MODEL` override. If the dashboard reports unavailable, check the tray app and `Invoke-RestMethod http://127.0.0.1:11434/api/tags`. If the model is missing, check its exact tag with `ollama list`. For truncation, check the output limit. For CPU timeouts, consider a smaller model or increase the read timeout while reducing retries to fit the worker deadline and workflow lease. Try one case before running the full suite.

API cost is $0. Inference consumes CPU time, RAM and electricity. Model download size and measured inference latency are separate from API cost.

Malformed, refused or truncated output fails the analysis without affecting stored snapshots. The API exposes sanitized research failure messages. The worker also applies its cycle deadline. Account for retrieval and every analysis when setting that deadline.

The analysis view separates observed snapshot quotations from model interpretations and experiment hypotheses. Exact quotations link to both the source and the stored snapshot. Exact match confirms the stored text contains the quotation. Claims about what the page implies still require human review. Re-analysis appends a version. Use **Analysis history and usage** to review older results, proposal decisions, provider metadata and failed attempts.

**Workspace AI usage** summarizes the current UTC month, including reported token counts and retained historical cost estimates.

### Synthetic benchmark and human review

Run the 36 bundled cases offline. To save runs to the dashboard, first apply the migrations for the evaluation tables.

```powershell
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m scoutsignal.evaluate
```

Run both commands against the same database and workspace to compare all 36 annotated cases. In authenticated mode, append `--workspace <workspace-id>` to each command. Find the ID in `GET /api/auth/me` while signed in. The CLI is a trusted database operator tool.

```powershell
.venv/Scripts/python -m scoutsignal.evaluate --provider mock --save
.venv/Scripts/python -m scoutsignal.evaluate --provider ollama
```

The Ollama run saves automatically. Use `--model gemma3:4b` to select an installed alternative or `--case price` for a smoke run. Repeat the same command to resume without reissuing existing cases. An interrupted case becomes a failure after five minutes when the run is resumed. Use `--replicate NAME` for an intentional repeat. Compare saved runs under **AI evaluation**. Benchmark latency covers the case from preparation through verification, including local health checks and retries. Experiment completeness is an objective field check. Reviewers score experiment actionability and research usefulness separately.

### CPU profiling and tuning

The original Gemma checkpoint uses the default 120-second read timeout, one retry and a 2,048-token output limit. To resume it after its process has exited, use the same checkpoint, model and settings. Leave optional context and persistence settings unset so the run fingerprint stays the same.

```powershell
$env:DATABASE_URL = "sqlite:///./.runtime/v032-evaluation.db"
.venv/Scripts/python -m scoutsignal.evaluate --provider ollama --model gemma3:4b
```

Profile a single case only when the full benchmark is idle. This command keeps the prompt, model, output cap and evidence checks identical and saves no benchmark run. A longer read timeout lets a slow CPU finish the first request. Disabling retries avoids repeating work after a read timeout.

```powershell
$env:OLLAMA_GENERATION_TIMEOUT_SECONDS = "265"
$env:OLLAMA_MAX_RETRIES = "0"
$env:OLLAMA_KEEP_ALIVE_SECONDS = "600"
$env:OLLAMA_NUM_CTX = "4096"
.venv/Scripts/python -m scoutsignal.evaluate --provider ollama --model gemma3:4b --case price --profile
```

The report includes wall time, time spent on failed attempts and backoff, token counts, and Ollama's server-side load, prompt evaluation, generation and total durations when returned. Server durations cover the final response. Measure CPU and memory separately while inference is active. Compare like-for-like cold or warm runs. The 4,096-token context pins the observed Gemma runtime setting. A shorter context or lower output cap can truncate required research fields. Retain the existing prompt and full synthetic snapshots to preserve comparable evidence and injection protections. The benchmark runs sequentially and keeps the model available between requests according to the configured persistence.

In the **AI evaluation** dashboard section, an owner selects comparable runs and creates a review batch. Reviewers download a JSON packet with opaque sample IDs, full synthetic before and after snapshots, validated research, and a blank scorecard template. Each reviewer copies the `scorecard_template` array to a separate JSON file, fills in all six integer scores per sample, optionally adds comments, and uploads the array while signed into their own workspace account. A score of 5 for freedom from unsupported claims means the reviewer found none. Demo has one shared reviewer identity. Use authenticated workspace memberships for multiple reviewers.

The owner publishes only after every sample has enough distinct scorecards. Publishing freezes submissions, reveals provider/model mappings in the results, and enables review of individual scores, distributions, exact pairwise agreement and mean absolute disagreement. Keep coordinators who know the candidate models separate from blinded raters when possible. Download the full comparison JSON as owner. The comparison includes failed and pending counts, latency, usage, estimated cost, classification and evidence metrics. Partial runs and reviewer sample sizes remain visible. The structured unsupported-fact metric covers the verified-quotation channel. Free-text factual accuracy, calibration and usefulness come from human review. Treat this small synthetic benchmark as exploratory.

## Accounts and workspaces

The default local configuration is `AUTH_MODE=demo` and `ENVIRONMENT=development`. All local demo visitors share the Demo workspace. To use accounts locally, set `AUTH_MODE=authenticated`, restart the API and register. Registration creates a private workspace and makes the registrant its owner. Existing v0.1 records stay in the Demo workspace and remain available in demo mode.

Owners can create brands and competitors. Owners and reviewers can manage monitoring, analyze changes, propose experiments and review proposals. Viewers have read-only access. The API checks workspace membership and role. Registration is the only public account creation flow. Assign additional memberships and roles through an authorized database operator. Session life defaults to 24 hours and logout revokes the active session.

### Security considerations

For deployment set `ENVIRONMENT=production` and `AUTH_MODE=authenticated` for both processes. Put the UI and API behind a single HTTPS origin, use a dedicated PostgreSQL role with credentials and restrict database and provider ingress. Production rejects demo mode and sets the Secure session cookie flag. Configure ingress rate limits for registration and login, and restrict the monitoring service's access to internal networks. The bundled Compose database is for local development. Keep runtime data and credentials in ignored local files or your deployment secret store. [Configuration template](.env.example)

## Run scheduled monitoring

Run the API and worker with the same database and provider settings. Apply migrations once before starting or restarting the processes.

```powershell
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m uvicorn scoutsignal.api:app --host 127.0.0.1 --port 8000
# In a separate terminal with the same environment
.venv/Scripts/python -m scoutsignal.worker
```

Back up an existing database before upgrading. Revision `0002` preserves historical records and moves legacy brands into the Demo workspace. It backfills legacy terminal reviews with an unknown reviewer. Revision `0003` adds research execution history and allows multiple analyses per change while retaining existing analysis IDs and proposals. Keep the backup if you need to restore an earlier release.

Register a watch, select a frequency from 15 minutes through 24 hours, then click **Resume**. **Pause** stops new scheduled cycles. Queued or running cycles can finish. **Run now** queues a cycle even when recurring monitoring is paused. **Retrieve changes** remains available for the original immediate ingestion workflow. Refresh execution history to see completed work and retry eligible failures.

The worker polls every two seconds by default. Set `WORKER_POLL_SECONDS`, `WORKER_TIMEOUT_SECONDS` and `WORKER_MAX_ATTEMPTS` in the shared environment. A cycle defaults to four total attempts and a 180-second deadline per attempt. Transient failures retry after 30 seconds, doubling on later attempts up to one hour. Interrupted or timed-out work waits at least five minutes for provider-operation leases to expire. The clock for these values is UTC. Terminal failures are recorded and the next scheduled cycle proceeds normally.

Use `GET /api/health` to check API database connectivity. Supervise the worker as a separate process and collect its JSON execution logs. Allow at least the configured execution deadline for graceful shutdown.

## Verification

```powershell
.venv/Scripts/python -m ruff check scoutsignal migrations tests
.venv/Scripts/python -m ruff format --check scoutsignal migrations tests
.venv/Scripts/python -m pytest
.venv/Scripts/python -m alembic check
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
docker compose config --quiet
docker compose --profile live-monitor config --quiet
```

To repeat backend tests on PostgreSQL, migrate a dedicated test database and set `SCOUTSIGNAL_TEST_DATABASE_URL` to it before running pytest. PostgreSQL tests keep their uniquely named records in that database. The default SQLite tests use temporary databases.

## Research quality experiments

The v0.3.5 CPU experiment uses five arms on the original 36 development cases and a frozen 22-case holdout. It uses the installed `gemma3:4b` on loopback with `num_ctx=4096`, a 2,048-token output cap, a 265-second read timeout, no retries and a 600-second keep-alive. The historical evaluation files retain their original results. See the [experiment report](docs/V035_EXPERIMENT_REPORT.md).

Run or resume the matrix from the workspace root with a single driver process. If the driver is running, use the status command. The driver opens its own checkpoint and skips recorded terminal cases when resumed. An interrupted in-flight case becomes a recorded failure after its lease expires under the existing checkpoint policy. Later unclaimed cases continue normally.

```powershell
New-Item -ItemType Directory -Force .runtime | Out-Null
$env:DATABASE_URL = "sqlite:///./.runtime/v035-experiments.db"
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m scoutsignal.experiments_v035
.venv/Scripts/python -m scoutsignal.experiments_v035 --status
```

For a local workspace trial, set `LLM_MODE=ollama` and `OLLAMA_QUALITY_ARM=E`. Configure a locally installed model and give the worker enough time for the configured Ollama timeout. Existing application defaults retain the legacy prompt pending holdout and human evaluation. The trial keeps observed snapshot quotes separate from model interpretations and hypotheses. It records deterministic unchanged decisions when a comparison reaches the analysis path with no substantive differences. The monitor still avoids creating events for empty normalized diffs.

## Limitations

The synthetic benchmark measures behavior on annotated cases. The historical run produced frequent false positives and rarely matched the full expected citation set. Exact quote checks establish source text and linkage. Relevance, interpretation and experiment quality still need judgment. Monitoring depends on successful page capture and text extraction, and line comparisons can miss visual changes. Local model latency depends on hardware and generation settings.

## Roadmap

Complete independent blinded review and assess materiality and ambiguity errors before choosing a new research default. The proposed v0.4 integration adds optional downstream notifications, reports and reminders while ScoutSignal retains monitoring, research and approval. [v0.4 n8n proposal](docs/V04_N8N_ARCHITECTURE.md)

## License

ScoutSignal's original project code is licensed under the MIT License.
See [LICENSE](LICENSE).

Third-party dependencies, model weights and external services retain
their respective licenses and terms.
