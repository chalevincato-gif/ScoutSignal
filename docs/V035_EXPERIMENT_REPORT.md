# ScoutSignal v0.3.5 experiment report

## Design and provenance

The original benchmark, export, research records and 62-sample blinded packet were preserved. The experiment uses a separate SQLite checkpoint and ten run IDs, one for each arm and dataset. Arm A reruns the original v0.3.3 prompt under the shared optimized configuration. The untouched original historical results remain a separate reference because their timeout and retry policy differed.

| Arm | Prompt version | Intervention |
| --- | --- | --- |
| A | research-v035-a | Original prompt, unchanged wire requirements |
| B | research-v035-b | Commercial materiality rubric |
| C | research-v035-c | Comparative, additive, removal and conflict citation rules with contextual evidence IDs |
| D | research-v035-d | Deterministic normalized-empty gate |
| E | research-v035-e | Rubric, citation rules, empty gate and server-verified claim attribution |

All arms use the installed Gemma 3 4B on CPU, a 4,096-token context, a 2,048-token output limit, temperature zero, a 265-second read timeout, zero retries and a 600-second keep-alive. API cost is zero. There were no paid calls or model downloads. Arms share the same request schema. Arm E adds attributed facts after validation, so its attribution check does not introduce a new generation burden.

The [holdout](../scoutsignal/holdout_v035.json) contains 22 synthetic cases. Its canonical JSON SHA-256 was frozen before the first request as 5784d067e27098ccdb09b8d6105b7f94da04412e9c9358ce02a9fe71d56ec32c. Case labels and citation annotations are used only for scoring. Prompt input contains snapshot text and extracted evidence. The driver runs cases sequentially on one local runner, alternating datasets and arms between cases. Initial requests overlapped local regression tests. CPU timing is observational.

## Historical reference

The prior 36-case Gemma run recorded 80.6% category accuracy, 67.6% meaningful precision, 100% recall, 84.6% false-positive rate, 0% ambiguous-case accuracy, 5.6% exact citation-set matching, four invalid evidence references, 100% structured validity and 129.3 seconds mean latency. See the [v0.3.4 diagnosis](V034_QUALITY_DIAGNOSIS.md).

## Historical partial snapshot of the original matrix

<!-- V035_RESULTS_START -->

Measured checkpoint at 2026-12-07 20:42 China Standard Time. **74/290 case outcomes recorded.**
Coverage is partial. Early cases are not representative and do not establish an improvement.

### Development

| Arm | Outcomes | Valid grounded | Category acc. | Meaningful P/R | False positive | Ambiguous acc. | Citation P/R | Exact set | Invalid refs | Off-target | Structure | Mean seconds | Attributed unsupported / total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 7/36 | 5 | 85.7% | 100.0% / 100.0% | 0.0% | - | 62.5% / 50.0% | 14.3% | 3 / 37.5% | 0.0% | 100.0% | 142.41 | - |
| B | 6/36 | 5 | 83.3% | 100.0% / 100.0% | - | - | 83.3% / 50.0% | 16.7% | 1 / 16.7% | 0.0% | 100.0% | 151.49 | - |
| C | 6/36 | 6 | 83.3% | 100.0% / 100.0% | - | - | 88.9% / 80.0% | 50.0% | 0 / 0.0% | 11.1% | 100.0% | 124.83 | - |
| D | 9/36 | 9 | 88.9% | 100.0% / 100.0% | 0.0% | - | 100.0% / 60.0% | 55.6% | 0 / 0.0% | 0.0% | 100.0% | 82.03 | - |
| E | 9/36 | 9 | 88.9% | 100.0% / 100.0% | 0.0% | - | 77.8% / 70.0% | 44.4% | 0 / 0.0% | 22.2% | 100.0% | 100.15 | 0/9 |

### Holdout

| Arm | Outcomes | Valid grounded | Category acc. | Meaningful P/R | False positive | Ambiguous acc. | Citation P/R | Exact set | Invalid refs | Off-target | Structure | Mean seconds | Attributed unsupported / total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 7/22 | 6 | 85.7% | 42.9% / 100.0% | 100.0% | 0.0% | 57.1% / 50.0% | 14.3% | 1 / 14.3% | 33.3% | 100.0% | 132.34 | - |
| B | 6/22 | 4 | 100.0% | 33.3% / 100.0% | 100.0% | 0.0% | 42.9% / 50.0% | 16.7% | 3 / 42.9% | 25.0% | 100.0% | 132.11 | - |
| C | 6/22 | 6 | 100.0% | 33.3% / 100.0% | 100.0% | 0.0% | 38.5% / 83.3% | 16.7% | 0 / 0.0% | 61.5% | 100.0% | 132.20 | - |
| D | 9/22 | 9 | 88.9% | 50.0% / 100.0% | 50.0% | 0.0% | 66.7% / 50.0% | 44.4% | 0 / 0.0% | 33.3% | 100.0% | 78.75 | - |
| E | 9/22 | 9 | 66.7% | 50.0% / 100.0% | 50.0% | 0.0% | 53.8% / 87.5% | 55.6% | 0 / 0.0% | 46.2% | 100.0% | 73.51 | 0/13 |

Run IDs and deterministic case counts

- v035-A-development `4069bea9-dc28-4b34-bcb5-c65943a985e4` (0 deterministic outcomes)
- v035-A-holdout `ed1351da-94ff-4a10-b42c-91b254154d77` (0 deterministic outcomes)
- v035-B-development `298994d0-c56c-4b70-b2b3-114963f9d0cc` (0 deterministic outcomes)
- v035-B-holdout `ef823e0d-db0b-4466-863e-e316c888539a` (0 deterministic outcomes)
- v035-C-development `572055e6-60ca-46f3-8189-639d5a4ef892` (0 deterministic outcomes)
- v035-C-holdout `56cc4b9a-f624-4052-8488-ada8484c7aab` (0 deterministic outcomes)
- v035-D-development `9f6a57fb-8d33-4db9-afca-049689c79c6e` (3 deterministic outcomes)
- v035-D-holdout `07590d40-c4d8-417d-a231-53e558a1fbb3` (3 deterministic outcomes)
- v035-E-development `8309aecf-e5bd-4eba-a9bc-84c068388c08` (3 deterministic outcomes)
- v035-E-holdout `f0792aae-deed-4b5c-aa8d-0c4ffa708e98` (3 deterministic outcomes)

<!-- V035_RESULTS_END -->

On the first matched pricing pair (`price` and `h-retainer`), all arms returned the expected pricing and meaningful labels. Arm C cited both required snapshots on both cases. A, B and D cited only the updated snapshot on both. Arm E cited both snapshots on the holdout case and only the updated snapshot on the development case. Its three selected factual claims matched verified quotations. These are two observed cases and do not measure the materiality rubric's false-positive or ambiguity performance.

Per-arm latency means include deterministic cases. Those decisions avoid inference, so the mean is end-to-end case latency across the recorded case mix. Use per-case timings for like-for-like generation costs.

Citation precision and recall use micro-averaged overlap with canonical expected IDs. Off-target reference rate counts existing IDs outside the annotated allowlist among unique existing IDs. Invalid reference counts and rates use submitted references and distinguish unknown IDs from duplicates. The original development annotations predate context IDs and can score a semantically useful added context citation as off-target. Exact set and exact quotation matching address different questions.

Unsupported attributed factual claims count claim-text links that lack a matching verified quotation. This is a structural check on accepted server-attributed observations. Unsupported statements in summaries, interpretations, recommendations and rejected outputs still require human review. Empty metric denominators are shown as unavailable.

## Human review and adoption

The original blinded packet remains unpublished and unchanged. No reviews were submitted. A separate authenticated packet can be prepared once there are sufficient accepted improved outputs and an authenticated review workspace. Demo submissions cannot establish independent reviewer identity. Keep legacy application defaults until the development and holdout comparisons are complete and the results have been reviewed.

## Reproduction

Run the dedicated experiment command in the [README](../README.md). Use the read-only status mode during active inference. Completed experiment JSON files are written beside the checkpoint, one per arm and dataset.


## Verification

The backend suite passed 51 tests on SQLite and 51 on PostgreSQL. The frontend passed 12 tests, TypeScript, ESLint and the production build. Regression coverage includes deterministic normalization, a missing-extraction error, comparative and single-sided citations, conflicting evidence, injection isolation, historical result parsing, and experiment rerun and workspace isolation.

The original full matrix budget was 278 Ollama generations plus 12 deterministic decisions. At the prior benchmark's 129-second mean latency, this was roughly ten hours on the CPU. The original matrix stopped before completion. The separately checkpointed reduced comparison below is complete.

## Reduced A versus E evaluation

<!-- V035_REDUCED_START -->

The original runner stopped with **126/290 terminal outcomes** (114 succeeded and 12 failed). One abandoned B-development claim remains marked running in the untouched original checkpoint. It falls outside this comparison. Both SQLite checkpoints passed integrity checks. The original checkpoint hash matched the cutover manifest.

The reduced checkpoint recorded **82/82 terminal outcomes** (74 succeeded and 8 failed). It reused 53 outcomes including all 12 deterministic decisions and executed 29 new local inference slots, with 3 failures and 0 retries. New slots took 41.6 minutes of end-to-end case time, including readiness checks and verification. Ollama reported 41.5 minutes of server time across 29/29 new slots with timings. API expenditure was $0.

The primary scoring below treats failed runs as missing predictions and retains their cases in the benchmark denominators. Citation precision uses submitted references from accepted results. Citation recall retains the expected citations for failed cases. Evidence verification is the case-level grounding pass rate. A dash means the metric has no denominator.

| Dataset | Arm | Outcomes | Failed | Category accuracy | Meaningful P/R | False positives | Ambiguous accuracy | Citation P/R | Exact set | Evidence verification | Unsupported attributed claims | Mean seconds | Mean non-gate seconds |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Development | A | 16 | 4 | 56.2% | 58.3% / 87.5% | 62.5% | 0.0% | 69.2% / 52.9% | 12.5% | 75.0% | — | 102.46 | 102.46 |
| Development | E | 16 | 0 | 81.2% | 61.5% / 100.0% | 62.5% | 0.0% | 57.7% / 88.2% | 37.5% | 100.0% | 0/26 | 92.71 | 114.10 |
| Holdout | A | 22 | 4 | 68.2% | 50.0% / 90.0% | 75.0% | 0.0% | 65.0% / 48.1% | 9.1% | 81.8% | — | 89.17 | 89.17 |
| Holdout | E | 22 | 0 | 68.2% | 52.6% / 100.0% | 75.0% | 0.0% | 60.5% / 85.2% | 40.9% | 100.0% | 0/38 | 80.77 | 93.53 |

On the holdout, E improved grounding and exact citation-set match. Category accuracy, false-positive rate and ambiguous-case accuracy were unchanged. Citation recall increased and citation precision decreased on both datasets. E's mean case latency was lower with the deterministic controls included, while its non-gate mean was higher on both datasets.

A uses the original prompt under shared v0.3.5 settings. E combines the materiality rubric, citation guidance, normalized-empty gate and claim attribution. Both arms cover the same 16 development and 22 holdout cases. Standalone arms remain incomplete, so individual intervention effects cannot be isolated. The gate controls cover six empty comparisons on each of D and E. The development selection is retrospective and both datasets are synthetic. Case-level evidence checks do not establish the truth of free-text interpretations. No human ratings are included.

The isolated local results and manifest preserve reduced run IDs and original case provenance. The historical benchmark and original matrix remain separate. [Selection and protocol](V035_REDUCED_EVALUATION_PLAN.md)

<!-- V035_REDUCED_END -->

## Evaluation freeze and independent review

The freeze verified both v0.3.5 checkpoints and the historical evaluation database with SQLite integrity checks, then captured verified online backups with matching table counts. The original checkpoint matched its recorded cutover SHA-256. The reduced checkpoint, exports, historical manifest and unchanged original blinded packet were recorded in a new local freeze manifest. The original `v035-B-development` claim for `currency-switch` remains an unresolved historical execution with status `running` and no active runner.

An isolated, unpublished batch is ready for authenticated review. It contains **30 matched pairs and 60 anonymous samples**. The candidates were the 16 development and 22 holdout cases in the reduced comparison. Twelve development and 18 holdout pairs had accepted outputs from both arms. Eight pairs were excluded because Arm A failed evidence-reference validation. The exclusion record and pairing map are coordinator-only. The original blinded packet was preserved independently.

Reviewers receive the snapshots, the common research view and a randomized ordering based on opaque sample IDs. The packet omits run metadata, dataset labels, pairing keys and arm-specific attribution and decision fields. Evidence and research wording can still give reviewers clues. Each sample has six 1–5 scores and optional comments. The batch requires two distinct authenticated reviewers per sample and owner publication after coverage is complete. No reviewers have been enrolled and no scores have been submitted. [Final assessment and review protocol](V035_FINAL_ASSESSMENT.md)

