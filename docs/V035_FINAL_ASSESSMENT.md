# ScoutSignal v0.3.5 final automated assessment

The reduced evaluation is frozen. It compares the original prompt (A) and combined interventions (E) on a matched 16-case development panel and the full 22-case holdout, plus six standalone gate controls. The checkpoint contains 82 terminal outcomes, 74 successes and eight failures. It reused 53 outcomes and added 29 local generations in 41.6 minutes of measured case time with $0 API expenditure. Independent human evaluation is pending. [Results and methodology](V035_EXPERIMENT_REPORT.md#reduced-a-versus-e-evaluation)

## What improved

- On the holdout, case-level evidence verification rose from 81.8% to 100%, exact citation-set matching from 9.1% to 40.9%, and citation recall from 48.1% to 85.2%. The development panel showed improvements on the same three measures.
- Accepted E outputs achieved 100% meaningful-change recall on both datasets. The server found zero unsupported quote links among 26 development and 38 holdout attributed claims. That check establishes quote linkage. Whether evidence supports a broader inference remains a human judgment.
- The normalized-empty gate handled six controls in each of D and E without generation. E's holdout mean case time was 80.77 seconds with those controls included, compared with 89.17 seconds for A.

## What remains limited

- Holdout category accuracy stayed at 68.2%. The holdout false-positive rate stayed at 75.0%, compared with 62.5% on development for both arms. Ambiguous-case accuracy was 0% in both datasets and arms. Citation precision declined from 65.0% to 60.5% on holdout and from 69.2% to 57.7% on development.
- E was slower on inference-only cases. Holdout means were 93.53 seconds for E and 89.17 seconds for A. Development means were 114.10 and 102.46 seconds. The end-to-end benefit depends on the frequency of deterministic cases.
- The development panel was selected retrospectively. Both datasets are small and synthetic. Standalone arms are incomplete, so the comparison cannot attribute effects to individual changes. The abandoned original B-development claim remains an unresolved historical state. The historical v0.3.3 benchmark is a separate reference with different runtime settings.

## Independent review protocol

The isolated batch contains **12 development pairs and 18 holdout pairs**, with both accepted outputs available for each. The coordinator map records eight exclusions, all from Arm A evidence-reference validation failures. Exclusions cover development removal and three empty controls, and holdout removal and three empty controls. Automated metrics retain these failures. Human scores will describe the matched-success subset and cannot establish comparative failure rates or gate effectiveness.

The six 1–5 dimensions are factual accuracy, evidence relevance, freedom from unsupported claims, strategic usefulness, experiment actionability and confidence calibration. A 5 for freedom from unsupported claims means the reviewer found none. Reviewers can add optional comments. The randomized packet uses opaque IDs and the common research view, with identical presentation fields across arms. Attribution-only and gate metadata are withheld, so this batch evaluates the common presentation and does not independently test the attribution interface.

The coordinator provisions real users with one membership in the isolated workspace, using distinct reviewer accounts and a separate owner account. Serve the isolated database only in authenticated mode, with mock providers and private access. Keep the database and coordinator map in operator-only storage. Reviewers use the existing authenticated packet and scorecard import routes. They receive no run exports, dataset labels, pairing map, identity information or prior scores. Assign two independent reviewers to all 60 samples so within-reviewer comparisons are possible. Verify both completed coverage and reviewer independence before the owner publishes. Analyze paired score differences by cohort after publication and report rating counts and agreement. No accounts or ratings were seeded into the prepared batch. [Human review operations](HUMAN_REVIEW_GUIDE.md) ? [Existing review interface](../scoutsignal/evaluation_api.py)

## Defensible internship interview claims

“I built a local, evidence-grounded research workflow and evaluated an original prompt against a combined intervention. On 22 synthetic holdout cases, exact citation-set matching rose from 9.1% to 40.9% and case-level evidence verification went from 81.8% to 100%. The holdout false-positive rate stayed at 75% and ambiguity accuracy stayed at zero. The evaluation used local CPU inference and incurred no API fees. I froze the results and prepared an independent blinded review because quote checks cannot establish whether recommendations are factually sound or useful.”

Keep these claims tied to the synthetic evaluation. Adoption decisions still need independent review and further evidence on false positives, ambiguity, and real-world cases.
