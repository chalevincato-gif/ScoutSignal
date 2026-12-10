# ScoutSignal portfolio review

ScoutSignal traces a competitor website change from stored snapshots through structured research and a recorded experiment decision. For an ML interview, lead with the evaluation result that changed the engineering decision. The combined treatment improved grounding on the synthetic holdout, while materiality errors and outstanding human review supported retaining the legacy default.

## Claims to use

| Claim | Evidence and scope |
| --- | --- |
| ScoutSignal stores before-and-after snapshots and verifies selected quotations against stored text. | The implementation checks identity, ownership and quoted text. Relevance, interpretation and experiment usefulness still require judgment. [Evidence contracts](../scoutsignal/domain.py) |
| A durable worker processes monitored changes and supports recovery. | Leases and attempt numbers fence stale writes. Retrieval checkpoints support resuming analysis after an earlier snapshot import commits. [Scheduler](../scoutsignal/scheduling.py) · [Worker](../scoutsignal/worker.py) |
| Research and decisions are traceable. | Re-analysis records separate versions. Proposal decisions record status and available reviewer identity. The evaluation review process is separate from proposal approval. [Evaluation API](../scoutsignal/evaluation_api.py) · [Interview preparation](INTERVIEW_PREPARATION.md) |
| The reduced v0.3.5 A/E comparison is complete and frozen. | The reduced checkpoint recorded 82 terminal outcomes, including 8 failures. It reused 53 outcomes and ran 29 new local inference slots for zero inference API fees. The original five-arm matrix stopped at 126 of 290 terminal outcomes. [Experiment report](V035_EXPERIMENT_REPORT.md#reduced-a-versus-e-evaluation) |
| The treatment improved grounding across 22 synthetic holdout cases. | Exact citation-set match increased from 9.1% to 40.9%. Case-level evidence verification increased from 81.8% to 100%. Category accuracy remained 68.2% and the false-positive rate remained 75.0%. The comparison tests the combined treatment. [Holdout results](V035_EXPERIMENT_REPORT.md#reduced-a-versus-e-evaluation) |
| Independent review is prepared and pending. | The blinded batch has 30 matched pairs and 60 samples. Eight candidate pairs were excluded from the packet because baseline evidence validation failed. Owner verification requires full coverage from each of two independent reviewers, for 120 scorecards. Report the exclusion boundary alongside future rating results. [Human review guide](HUMAN_REVIEW_GUIDE.md) · [Experiment report](V035_EXPERIMENT_REPORT.md#evaluation-freeze-and-independent-review) |

The historical v0.3.3 Gemma 3 4B run is a separate 36-case synthetic development run. Its 67.6% precision and 100% recall coexisted with 11 false positives among 13 non-meaningful cases. Keep those metrics attached to that run. Portfolio evidence covers implemented functionality and synthetic measurements. Commercial deployment, customer impact and production accuracy remain unmeasured. [Historical benchmark diagnosis](V034_QUALITY_DIAGNOSIS.md)

## Five-minute presentation

| Time | Show | Say |
| --- | --- | --- |
| 0:00–0:40 | Change investigation in a disposable mock workspace | “A pricing edit can matter, but a page diff alone gives an analyst little basis for deciding what to do. ScoutSignal keeps both page versions and links any proposed experiment to inspectable evidence.” |
| 0:40–1:35 | The $39 to $29 comparison and the research report | “The exact quote is a verified observation. The possible competitive impact is an interpretation. A reviewer can follow the quote back to the stored snapshot.” |
| 1:35–2:20 | Proposal and decision record | “The proposal gives a hypothesis, action and success metric. In this mock demo I record an approval, then refresh to show the stored decision. Independent benchmark rating uses a separate workflow.” |
| 2:20–3:40 | Reduced holdout table | “I compared a baseline with a combined rubric, citation and deterministic gate treatment. On 22 synthetic holdout cases, exact-set matching went from 9.1% to 40.9% and verification from 81.8% to 100%. The false-positive rate stayed at 75%. The tests did not isolate which part of the treatment drove the improvement.” |
| 3:40–4:30 | Worker and evaluation architecture | “Checkpoints let me reuse compatible outcomes. Attempt fencing protects against stale worker writes. The benchmark logged failures as outcomes, and a separate blinded review would measure qualities the automatic scorer cannot.” |
| 4:30–5:00 | Holdout result and next decision | “I kept the legacy default. My next decision depends on reviewing classification errors, completing independent ratings and validating a better materiality policy on fresh data.” |

Use the documented holdout table if the demo workspace has no approved saved evaluation run. [Demo script](DEMO_SCRIPT.md) · [Screenshot checklist](SCREENSHOT_CHECKLIST.md)

## Optiver ML interview practice

These prompts are practice for presenting the project in an ML engineering interview. They make no claim about Optiver’s interview process.

| Prompt | Points to cover |
| --- | --- |
| Why can 100% recall still give a poor operating point? | Recall conditions on true meaningful cases. In v0.3.3, 11 of 13 non-meaningful cases were flagged. Define the costs of false alerts and misses before tuning a threshold or adding abstention. |
| How would you estimate uncertainty in the A/E difference? | Work at the paired case level. Report the counts and a paired interval or exact paired test where appropriate. Preserve failure outcomes, account for correlated variants, and report the small holdout size. |
| Can you infer the value of the empty-comparison gate from the reduced run? | The combined treatment confounds the rubric, citation changes and gate. Compare matched ablations and report inference-only latency separately from end-to-end latency including gated cases. |
| Does exact quotation matching establish factual correctness? | It establishes literal text and linkage. Evidence relevance, implications and uncertain statements need separate scoring. Give an example of a real quote that supports the wrong conclusion. |
| Is the human comparison representative of all cases? | It includes pairs where both arms produced accepted outputs. Report the eight excluded pairs, objective results over the full set, and paired rating results for the accepted subset. |
| How would you choose a production operating point? | Build a fresh sample of realistic changes. Quantify review capacity, error costs and abstention. Validate by change type and time slice, then measure calibration and policy performance before changing defaults. |
| How do retries and concurrency affect correctness? | Explain the claim, two writers competing after lease expiry, the attempt fence, and the durable checkpoint. Separate idempotent local writes from an upstream request with an uncertain result. |
| How would you transfer this evaluation approach to time-dependent data? | Use chronological splits, fit transformations inside training windows, handle shared entities and overlapping labels, and check performance across regimes. Discuss false-positive costs and latency using the target workflow's constraints. |
