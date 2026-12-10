# Demo release check

The frozen frontend rendered all six views in Chrome at 1440 × 950 using the running loopback server and the disposable Fieldwork workspace. Browser automation only read application data. The captures show synthetic monitoring, mock research, and previously recorded demonstration decisions.

| Capture | Evidence inspected |
| --- | --- |
| [Overview](screenshots/redesign/01-dashboard.png) | Six configured pages, one active watch, two paused and three unregistered. Three changes and one pending proposal match the visible activity. |
| [Monitoring](screenshots/redesign/02-monitoring.png) | The visible URL filter selects the three pricing watches. Status, cadence and controls are readable. Last success is empty where the fixture has no successful scheduled check. |
| [Change investigation](screenshots/redesign/03-change-investigation.png) | Northline's before and after excerpts show the $39 to $29 price change with source and snapshot links. |
| [AI research](screenshots/redesign/04-ai-research.png) | Verified quotations are visually distinct from model interpretations, uncertainty and experiment details. |
| [Review](screenshots/redesign/05-review.png) | Northline's pending proposal has its evidence expanded. Synthetic approved and rejected decisions appear below it. |
| [Evaluation](screenshots/redesign/06-evaluation.png) | Frozen A/E development and holdout results are labeled separately from the saved 36-case mock run. The empty review list belongs to the demo database. |

The navigation, headings and controls are visually consistent. Dense evaluation and review details extend below the viewport, so use the full PNGs for close inspection. No private account details, review assignments or blind packet contents appeared in the captures. The prepared review batch belongs to a separate private workspace. [Demo walkthrough](../README.md#demo-walkthrough) · [Portfolio case study](PORTFOLIO_CASE_STUDY.md)
