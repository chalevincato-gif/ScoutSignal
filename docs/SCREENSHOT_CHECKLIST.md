# ScoutSignal screenshot checklist

All seven release captures are pending. The workspace contains one historical dashboard smoke screenshot under the ignored `.runtime/` directory. Keep it private and capture the current candidate for the portfolio.

## Capture setup

Use the Windows mock walkthrough from the README with a disposable demo database, mock monitoring and mock research. The fixture shows a monthly price change from $39 to $29. For evaluation, use a separate, approved demo workspace with a saved synthetic evaluation run. If only a mock run is available, label the provider as mock and keep the historical Gemma figures in the README. Preserve the live experiment and its checkpoint throughout capture. [Demo walkthrough](../README.md#demo-walkthrough) · [Demo script](DEMO_SCRIPT.md)

| File under `docs/screenshots/` | Capture when | Verify before sharing |
| --- | --- | --- |
| `01-dashboard.png` | The workspace dashboard lists the synthetic brand and competitor. | Brand and page context are visible. |
| `02-monitoring.png` | The watch is registered and schedule controls are visible. | Show cadence and monitoring status. |
| `03-snapshot-comparison.png` | The pricing change is expanded after retrieval. | Both before and after prices are legible. |
| `04-ai-research.png` | **Generate analysis** has saved the mock report. | Observations and interpretations are visible and the caption identifies mock research. |
| `05-evidence-citations.png` | The verified quotation and its stored snapshot link are visible. | The quote is readable and matches the displayed source text. |
| `06-human-approval.png` | A proposal is approved and the page has been refreshed. | The persisted decision and synthetic comment are visible. |
| `07-benchmark-dashboard.png` | **AI evaluation** displays a saved synthetic run. | Provider, case count and completion status are visible. |

Capture in table order using the synthetic Fieldwork and Northline Studio records from the demo. Use the same viewport throughout. In shot 06, identify the approval as a synthetic demo decision. For shot 07, use the historical table in the demo script if an approved saved run is unavailable and leave the screenshot pending.

Crop browser chrome and remove incidental account identifiers, local paths, personal bookmarks and unrelated records. Keep verified evidence and evaluation labels readable. Add descriptive alt text and captions in the README once the actual images exist. Keep blinded packets and workspace data private.
