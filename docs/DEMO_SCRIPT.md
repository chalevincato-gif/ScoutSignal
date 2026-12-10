# ScoutSignal three-minute demo

Use the deterministic mock dashboard with a separate demo database and synthetic records. Prepare a second tab or screenshot for the saved evaluation view. If that view is unavailable, use a labeled screenshot or the documented v0.3.3 metrics table. The mock illustrates the workflow live and runs with mock monitoring and mock research. [Demo walkthrough](../README.md#demo-walkthrough)

| Time | On screen | Narration | Suggested screenshot |
| --- | --- | --- | --- |
| 0:00–0:25 | Under a brand named Fieldwork, add Northline Studio with `https://example.com/pricing`, then select **Register watch**. | “ScoutSignal tracks competitor pages for a brand. I’m using a synthetic fixture so the walkthrough is reproducible.” | Competitor card with registered watch. |
| 0:25–0:45 | Show the page’s schedule, pause/resume and run-now controls. | “changedetection.io handles site fetching in live mode. ScoutSignal’s worker controls when to import history and analyze changes.” | Monitoring controls with cadence and status. |
| 0:45–1:10 | Select **Retrieve changes**. Expand the $39 to $29 monthly pricing change. | “The first snapshot is the baseline. ScoutSignal compares it with the next version and preserves both for inspection.” | Change card with before and after evidence. |
| 1:10–1:45 | Open **AI research**, select the pricing change, and choose **Generate analysis**. Show the source or snapshot links and the interpretation fields. | “The observed fact is the quoted price change. ScoutSignal verifies the quotation against stored text. The possible competitive impact is a model interpretation a reviewer can challenge.” | Verified quotation and interpretation in the same frame. |
| 1:45–2:15 | Select **Create proposal**, then open **Review** and expand **Proposal evidence**. Show the hypothesis, metric and next step, then select **Approve proposal** with a synthetic comment. | “Research suggests an experiment. A reviewer decides whether it should proceed. Approval saves the decision and audit entry here.” | Pending proposal and persisted approved state as two frames. |
| 2:15–2:45 | Open **AI evaluation** or the prepared fallback. | “The saved v0.3.3 Gemma 3 4B run covered 36 synthetic development cases. It found all meaningful cases and flagged 11 of 13 non-meaningful cases. The dashboard separates scoring from blinded human review. The reduced v0.3.5 A/E comparison is complete and frozen. The original five-arm matrix is incomplete, and independent human ratings are pending.” | Saved run with visible version and case count. |
| 2:45–3:00 | Return to the research card or show the architecture document. | “ScoutSignal can also run research with an installed model over loopback through Ollama. That keeps model requests local and API spend at zero. CPU latency is the trade-off.” | Research card or [architecture diagram](ARCHITECTURE.md). |

Prepare screenshots from synthetic or otherwise approved demo data. Keep account details, credentials and blinded reviewer materials out of the recording. The [historical benchmark table](V034_QUALITY_DIAGNOSIS.md#scope-and-benchmark-summary) supports the evaluation segment.

For a rehearsal on Windows, build the dashboard, apply the migrations to a new database in the ignored runtime directory, and start the API.

```powershell
npm.cmd --prefix frontend run build
if ($LASTEXITCODE -ne 0) { throw 'Dashboard build failed' }
New-Item -ItemType Directory -Force .runtime | Out-Null
$env:DATABASE_URL = 'sqlite:///./.runtime/demo-' + [guid]::NewGuid().ToString('N') + '.db'
$env:ENVIRONMENT = 'development'
$env:AUTH_MODE = 'demo'
$env:MONITOR_MODE = 'mock'
$env:LLM_MODE = 'mock'
.\.venv\Scripts\python.exe -m alembic upgrade head
if ($LASTEXITCODE -ne 0) { throw 'Demo database migration failed' }
.\.venv\Scripts\python.exe -m uvicorn scoutsignal.api:app --host 127.0.0.1 --port 8000
```

Open the loopback dashboard and follow the timed walkthrough. Use the historical table for the evaluation segment when the disposable workspace has no saved run.
