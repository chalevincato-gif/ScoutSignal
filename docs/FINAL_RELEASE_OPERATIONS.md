# Final release operations

## Independent human review

Read-only checks of the isolated database found one unpublished batch requiring two reviewers, with 60 samples, zero scorecards, zero users and zero workspace memberships. SQLite integrity returned `ok`, with zero foreign-key violations. The private coordinator map records 30 pairs and eight exclusions.

1. Arrange two real reviewers who did not generate, tune, select or previously inspect the candidate outputs. Assign a separate owner who stays out of scoring. Have an authorized operator enroll each person with only the intended workspace membership and confirm the role on sign-in.
2. Serve the isolated workspace privately with authentication and mock providers. Give reviewers only the private sign-in location, blinded packet and rubric. Keep the coordinator map, benchmark cohort labels, run metadata and prior ratings private until unblinding.
3. Have each reviewer independently submit 60 scorecards with a score for every rubric dimension. Confirm submission with each reviewer. Then verify both identities and per-account coverage in a consistent read-only database snapshot.

```sql
SELECT r.reviewer_id,
       COUNT(*) AS scorecards,
       COUNT(DISTINCT r.sample_id) AS distinct_samples
FROM evaluation_reviews AS r
JOIN evaluation_review_samples AS s ON s.id = r.sample_id
WHERE s.batch_id = :batch_id
GROUP BY r.reviewer_id;
```

The result must contain exactly the two designated reviewer IDs, 60 distinct samples and 60 scorecards each, and 120 scorecards total. The dashboard should show 60 of 60 ready. Confirm the owner is absent from the scores and resolve any independence concerns privately. Only the owner may publish and unblind within the workspace after these checks and authorization. [Human review guide](HUMAN_REVIEW_GUIDE.md)

## Release handoff

- Bind test, dependency, migration and security evidence to the reviewed candidate tree. Record unresolved findings and fresh verification of any remediation.
- Verify local startup, health, persistence, shutdown and restore with disposable data, then verify target-specific deployment settings before exposing an instance.
- Use synthetic demo materials and confirm public claims against the frozen assessment. Record the reduced comparison as frozen, the original five-arm matrix as incomplete, and ratings as pending until the review gate is met.
- Have the owner approve licensing, contributor rights and publication scope. Review the staged tree, author metadata and local commit before requesting separate authorization to publish. [Public release checklist](RELEASE_CHECKLIST.md) · [Git release readiness](GIT_RELEASE_READINESS.md)
