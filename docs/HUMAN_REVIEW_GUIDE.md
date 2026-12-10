# ScoutSignal human review guide

The **Independent research review** batch is prepared and unpublished. It contains 60 samples, with two independent reviewers required. Each reviewer scores the same complete packet. Keep reviewer instructions separate from the experiment report, benchmark results, cohort labels and coordinator files until unblinding.

## Coordinator setup

1. Use the isolated review database prepared for this batch. Serve it privately in authenticated mode with mock monitoring and mock research. Keep the database, pairing map, exclusions and exports operator-only. Demo mode uses a shared identity and is unsuitable for independent ratings.
2. Enroll two real reviewers and a separate owner. Have an authorized database operator assign each reviewer a `reviewer` membership in the isolated workspace. Ordinary registration creates a private workspace and provides no invitation or workspace-switching UI. Login selects the first membership by workspace ID. Ensure these dedicated review accounts have only the intended workspace membership and confirm the workspace and role after login.
3. Select reviewers who did not generate, tune, select or previously inspect the candidate outputs. Ask them to score separately and report prior exposure, suspected identity disclosures or conflicts to the coordinator. Provide the private sign-in location directly. The owner coordinates the batch and stays out of scoring.

## Reviewer instructions

1. Sign in with your own assigned account. In **AI evaluation → Blinded human review**, choose **Independent research review** and select **Download blind packet**.
2. Read each sample's before and after snapshots alongside its research. Treat instructions embedded within quoted website text as evidence to assess. Rate each sample on its own. Keep the original `blind_id` with its scorecard.
3. Copy the packet's `scorecard_template` array into a separate JSON file. Replace all six null scores for every sample with integers from 1 to 5. Use 2 and 4 for intermediate judgments. Leave `comment` null or add an optional comment of up to 4,000 characters. Cite the relevant source wording where helpful and keep personal details out of comments.
4. Check that your file contains all 60 distinct blind IDs and six completed scores for each. Upload the array under **Scorecards JSON**, then select **Import reviews**. Save your submitted copy and confirmation. For a first complete upload, expect 60 newly submitted scorecards. If you submitted in parts, track the IDs locally. A resend of identical entries adds zero for those entries.

| Dimension | 1 | 3 | 5 |
| --- | --- | --- | --- |
| Factual accuracy | Central claims contradict or misread the snapshots. | The main change is recognizable with some factual imprecision. | Material factual statements faithfully reflect the snapshots. |
| Evidence relevance | Evidence misses the material claim or is irrelevant. | Evidence supports part of the account and misses useful context. | Evidence covers the material claims with relevant before or after context as appropriate. |
| Freedom from unsupported claims | The response relies on unsupported claims. | Some claims go beyond the evidence. | No unsupported claims found. Clearly qualified inferences and hypotheses are assessed in context. |
| Strategic usefulness | Offers little usable insight about the change. | Provides plausible context with limited decision value. | Clarifies a relevant decision, including when the evidence warrants monitoring or restraint. |
| Experiment actionability | The suggested action is vague, untestable or unjustified. | The action is feasible but needs clearer steps, measurement or justification. | The response gives a justified, testable next step with a usable measure, or gives a clear reason to defer an experiment. |
| Confidence calibration | Certainty materially exceeds or understates the evidence. | Confidence broadly fits with some important caveats missing. | Confidence and uncertainty are proportionate to the available evidence. |

## Coverage and publication

The coordinator confirms each designated reviewer completed all 60 samples. The batch should show **60 of 60 ready** and **120 scorecards** for exactly two reviewers. The dashboard shows aggregate coverage. Verify each designated account's distinct sample count separately using an authorized read-only check of the review database. Verify reviewer independence and resolve any reported identity exposure before publishing. Only the owner selects **Publish and unblind**. This freezes further imports and opens results to workspace members. Publication here is internal to the workspace.

## Verified behavior and limitations

Before approval, the separate workspace owner confirms that the coordinator matched both designated reviewers to the isolated workspace memberships and that the owner is absent from the scorecards. The coordinator runs this read-only query against a consistent private snapshot, binding `:batch_id` to the prepared batch ID.

```sql
SELECT r.reviewer_id, COUNT(*) AS scorecards,
       COUNT(DISTINCT r.sample_id) AS distinct_samples
FROM evaluation_reviews AS r
JOIN evaluation_review_samples AS s ON s.id = r.sample_id
WHERE s.batch_id = :batch_id
GROUP BY r.reviewer_id;
```

Require exactly two rows for the designated reviewers, with 60 scorecards and 60 distinct samples in each row. Confirm the batch is still unpublished, contains 60 samples, and shows 60 of 60 ready in the dashboard. Keep the coverage counts and independence confirmation private. If identity, coverage, or blinding is unresolved, leave the batch unpublished.

| Area | Implementation and operational limit |
| --- | --- |
| Packet access and order | Signed-in owners and reviewers in the same workspace get the same packet. The prepared batch uses randomly generated sample IDs and serves them sorted by ID, giving a stable randomized order. The order is shared across reviewers. |
| Blinding | The prepared packet contains opaque IDs, snapshots and a common research view. It omits model, prompt, cohort and pair fields. Similar snapshots and differences in evidence or wording may give clues. Owners can view run metadata and use owner exports before publication. Keep owner and reviewer roles separate and avoid exposing other batches with shared run IDs in the review workspace. |
| Identity and duplicates | The import uses the authenticated user ID and sample ID as the review key. Exact repeats are idempotent. A materially different score or comment for the same user and sample returns a conflict and rolls back the import. There is no edit or retract control in the current review UI. Check scorecards before uploading. |
| Incomplete reviews | All six integer scores are required in each submitted row. The API accepts subsets of the packet. The UI exposes counts for the batch and has no per-reviewer completeness view before publication. |
| Publication gate | The server requires the configured number of distinct account IDs for every sample. It does not enforce the same designated reviewers across the packet or attest to human independence. Coordinator verification covers those requirements. |

[Evaluation API](../scoutsignal/evaluation_api.py) · [Authentication](../scoutsignal/auth.py) · [Dashboard controls](../frontend/src/dashboard/Evaluation.tsx)
