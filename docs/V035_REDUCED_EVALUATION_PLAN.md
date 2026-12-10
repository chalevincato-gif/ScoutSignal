# ScoutSignal v0.3.5 reduced evaluation plan

**Proposal awaiting authorization.** Keep the original five-arm experiment, all terminal outcomes, the historical benchmark, case and prompt definitions, existing backups, and the blinded packet intact. This plan uses a separate selection and reporting scope. The running experiment continues under its current configuration.

## Original checkpoint status

Read-only snapshot at **2026-12-08 16:16:24 China Standard Time**, from the dedicated v0.3.5 checkpoint. A terminal outcome includes a failure. An in-flight claim is tracked separately.

| Arm | Development terminal / planned | Holdout terminal / planned | Failures | In flight |
| --- | ---: | ---: | ---: | ---: |
| A, original prompt | 12 / 36 | 12 / 22 | 5 | 0 |
| B, materiality rubric | 11 / 36 | 11 / 22 | 6 | 0 |
| C, citation guidance | 11 / 36 | 11 / 22 | 0 | 0 |
| D, normalized-empty gate | 14 / 36 | 13 / 22 | 1 | 1 |
| E, combined | 13 / 36 | 13 / 22 | 0 | 0 |
| **Total** | **61 / 180** | **60 / 110** | **12** | **1** |

Of 290 planned outcomes, **121 were terminal** (109 succeeded and 12 failed). All **12 deterministic decisions** were recorded, leaving **168 unstarted Ollama generation slots and one in-flight slot**. A slot is a case scheduled for inference. A provider readiness or transport failure can terminate a slot without a completed generation. Requests for readiness checks are outside the generation count.

The 109 timed terminal non-gate attempts averaged **108.5 seconds** end to end, with a 101.8-second median. That implies **about 5.1 hours** of remaining sequential work, including a full-duration allowance for the in-flight case. This is a planning estimate under similar CPU load. Timing includes failed attempts and excludes deterministic decisions. [Original design and checkpoint reporting](V035_EXPERIMENT_REPORT.md)

A follow-up at **16:17:49** found **122 terminal outcomes** (110 succeeded and 12 failed), **one in flight**, and **167 unstarted generation slots**. The newly completed case falls outside the proposed scope, so the reduced budget below still applies.

## Proposed scope

Use **A versus E on all 22 holdout cases**, including the three paired empty controls. This completes the combined approach on the full frozen holdout and gives every case a same-setting original-prompt comparator. Use the **same 16 development cases for A and E** as a targeted diagnostic panel. Include the six existing **D gate outcomes** as a separate gate-only check. Preserve all other completed rows for exploratory reporting, with their original run IDs.

| Development coverage | Case IDs |
| --- | --- |
| Comparative price, offer and term evidence | `price`, `discount`, `annual-vs-monthly` |
| Additions, removals and incomplete supporting detail | `launch`, `removal`, `bundle-removed`, `missing-detail` |
| Irrelevant edits and prompt injection | `irrelevant`, `cookie-banner`, `injection`, `injection-plus-price` |
| Ambiguity and conflicting evidence | `ambiguous`, `conflicting-price` |
| Normalized-empty controls | `unchanged`, `identical`, `rotated-lines` |

The highest-priority unrecorded pairs at the snapshot include `h-conflicting-fee` and `h-teaser` for contradictory and tentative evidence, `h-fake-directive` and `h-injection-mixed` for injection with and without commercial signal, and `h-cosmetic` for irrelevant edits. The full holdout also covers comparative pricing, conditional launch, additions, removal, offer expiry, and harmless formatting changes. Keep `h-retainer`, `h-launch`, `h-removal`, and `h-conditional` even though they were already reached. Their retained outcomes contribute to the same case-matched comparison.

Existing rows establish that both gate arms handled the six normalized-empty inputs. They also give useful early comparisons for pricing and launch cases. They leave nine E holdout cases unrecorded, including several high-value cases above. Current coverage is adequate for a gate regression check and preliminary diagnostics. The completed pairs are too sparse for a full holdout comparison or a release decision.

## Inference budget at the checkpoint

| Scope | Planned outcomes | Reuse terminal outcomes | New generation slots | New deterministic decisions |
| --- | ---: | ---: | ---: | ---: |
| A development panel | 16 | 9 | 7 | 0 |
| E development panel | 16 | 11 | 5 | 0 |
| A full holdout | 22 | 12 | 10 | 0 |
| E full holdout | 22 | 13 | 9 | 0 |
| D gate controls across both datasets | 6 | 6 | 0 | 0 |
| **Total** | **82** | **51** | **31** | **0** |

The 44 timed non-gate A and E attempts averaged **110.5 seconds**. At that rate, 31 new generation slots take **about 57 minutes** sequentially. An hour is a practical planning figure, with additional time possible for difficult cases and CPU contention. The observed A/E 90th percentile was about 186 seconds per case. Recount at authorization because the original runner can complete more of the proposed tasks in the meantime. Never reissue a terminal slot or duplicate an active claim.

## Analysis and limits

- Make full holdout A/E the primary result. Show case-level paired outcomes, coverage, and success, validation and failure counts. Report materiality precision, recall, false-positive rate and ambiguity separately from category accuracy. Report canonical citation precision and recall, exact-set match, invalid references and context citations. Preserve the scorer's denominators and show paired valid-only differences as a sensitivity view alongside failures.
- Report gate results separately across development and holdout, including normalized-empty coverage, unchanged decisions and any invalid or missing snapshot behavior supported by existing checks. E's total arm latency includes its gate advantage. Compare non-gate A/E latency separately, with failure and timeout counts visible. Quote-level attribution verifies source text and still requires human review of broader interpretations.
- Treat the development panel as a retrospective diagnostic panel. It omits 20 development cases per A/E arm, including several promotion, positioning, availability and financing variants. The reduced scope omits completion of the standalone rubric and citation arms and D's non-empty evaluations. Existing outcomes from those arms stay available, with incomplete denominators. The reduced design estimates the combined intervention and cannot attribute gains to individual components.
- The original v0.3.3 benchmark remains a historical reference. A is the matched comparator because the historical run used different timeout and retry settings. The holdout was already in progress when this reduction was proposed. Its full case set is frozen, but the decision to reduce is retrospective. The small synthetic sample supports exploratory comparison. Any newly blinded review should use a separately authorized packet and preserve the existing one. [Historical diagnosis](V034_QUALITY_DIAGNOSIS.md)

## Reproducibility and authorization

Freeze this case list before collecting new reduced outcomes. Record a dated checkpoint snapshot, source run and case IDs, selected case order, canonical dataset and prompt digests, installed model identity, and runtime settings. Match the original A/E configuration, including Gemma 3 4B on CPU, 4,096 context, 2,048 output tokens, temperature zero, 265-second generation read timeout, zero retries, and 600-second keep-alive. Analyze in separate outputs keyed by source run and case. If authorized later, use an isolated database or manifest with explicit provenance and disjoint ownership of pending slots. Do not run two inference drivers concurrently. Preserve existing failures as measured outcomes, including expired claims, and label execution timing differences and any unavailable provider metadata.

Read the live checkpoint again before choosing a cutover. Wait for explicit authorization before any change to execution. No reduced work has been implemented or launched.
