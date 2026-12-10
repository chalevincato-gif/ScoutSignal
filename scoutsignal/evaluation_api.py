"""Workspace-scoped evaluation exports and blinded review."""

import re
from collections import defaultdict
from itertools import combinations
from time import time
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import select, update

from scoutsignal.auth import Principal
from scoutsignal.benchmark import summarize_run
from scoutsignal.models import (
    EvaluationCaseResult,
    EvaluationReview,
    EvaluationReviewBatch,
    EvaluationReviewSample,
    EvaluationRun,
)

RUBRIC = {
    "factual_accuracy": "Factual accuracy",
    "evidence_relevance": "Evidence relevance",
    "unsupported_claims": "Freedom from unsupported claims",
    "strategic_usefulness": "Strategic usefulness",
    "experiment_actionability": "Experiment actionability",
    "confidence_calibration": "Confidence calibration",
}


class ReviewBatchInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    run_ids: list[str] = Field(min_length=1, max_length=12)
    minimum_reviewers: int = Field(default=2, ge=1, le=20)
    matched_cases_only: bool = False


Score = Annotated[int, Field(ge=1, le=5, strict=True)]


class Scores(BaseModel):
    model_config = ConfigDict(extra="forbid")
    factual_accuracy: Score
    evidence_relevance: Score
    unsupported_claims: Score
    strategic_usefulness: Score
    experiment_actionability: Score
    confidence_calibration: Score


class ReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    blind_id: str
    scores: Scores
    comment: str | None = Field(default=None, max_length=4000)


def batch_rows(session, batch_id):
    return list(
        session.execute(
            select(EvaluationReviewSample, EvaluationCaseResult, EvaluationRun)
            .join(EvaluationCaseResult, EvaluationCaseResult.id == EvaluationReviewSample.result_id)
            .join(EvaluationRun, EvaluationRun.id == EvaluationCaseResult.run_id)
            .where(EvaluationReviewSample.batch_id == batch_id)
            .order_by(EvaluationReviewSample.id)
        )
    )


def review_rows(session, batch_id):
    groups = defaultdict(list)
    for review in session.scalars(
        select(EvaluationReview)
        .join(EvaluationReviewSample)
        .where(EvaluationReviewSample.batch_id == batch_id)
        .order_by(EvaluationReview.reviewer_id)
    ):
        groups[review.sample_id].append(review)
    return groups


def progress(batch, rows, reviews):
    counts = [len(reviews[sample.id]) for sample, *_ in rows]
    return {
        "id": batch.id,
        "name": batch.name,
        "published": batch.published_at is not None,
        "minimum_reviewers": batch.minimum_reviewers,
        "samples": len(rows),
        "review_submissions": sum(counts),
        "samples_ready": sum(count >= batch.minimum_reviewers for count in counts),
    }


def human_report(rows, reviews):
    groups = defaultdict(list)
    for sample, result, run in rows:
        groups[run.id].append((sample, result, run))
    report = []
    for run_id, samples in groups.items():
        run = samples[0][2]
        submissions = []
        distances = defaultdict(list)
        for sample, result, _ in samples:
            individual = reviews[sample.id]
            for first, second in combinations(individual, 2):
                for key in RUBRIC:
                    distances[key].append(abs(first.scores[key] - second.scores[key]))
            submissions.append(
                {
                    "blind_id": sample.id,
                    "case_id": result.case_key,
                    "individual_scores": [
                        {
                            "reviewer_id": item.reviewer_id,
                            "scores": item.scores,
                            "comment": item.comment,
                        }
                        for item in individual
                    ],
                }
            )
        people = [item for sample, _, _ in samples for item in reviews[sample.id]]
        dimensions = {}
        for key in RUBRIC:
            values = [item.scores[key] for item in people]
            delta = distances[key]
            dimensions[key] = {
                "ratings": len(values),
                "mean": sum(values) / len(values) if values else None,
                "histogram": {score: values.count(score) for score in range(1, 6)},
                "reviewer_pairs": len(delta),
                "exact_agreement": delta.count(0) / len(delta) if delta else None,
                "mean_absolute_disagreement": sum(delta) / len(delta) if delta else None,
            }
        report.append(
            {
                "run_id": run_id,
                "provider": run.provider,
                "model": run.model,
                "prompt_version": run.prompt_version,
                "samples": len(samples),
                "reviewers": len({item.reviewer_id for item in people}),
                "dimensions": dimensions,
                "submissions": submissions,
            }
        )
    return report


def install_evaluation_routes(app, sessions, authenticated, authorize):
    def get_batch(session, batch_id, workspace_id, lock=False):
        condition = (
            EvaluationReviewBatch.id == batch_id,
            EvaluationReviewBatch.workspace_id == workspace_id,
        )
        if lock:
            session.execute(
                update(EvaluationReviewBatch)
                .where(*condition)
                .values(created_at=EvaluationReviewBatch.created_at)
            )
        batch = session.scalar(select(EvaluationReviewBatch).where(*condition))
        if batch is None:
            raise HTTPException(404, "Review batch not found.")
        return batch

    def runs_for(session, principal):
        return list(
            session.scalars(
                select(EvaluationRun)
                .where(EvaluationRun.workspace_id == principal.workspace_id)
                .order_by(EvaluationRun.created_at.desc(), EvaluationRun.id)
                .limit(100)
            )
        )

    @app.get("/api/evaluations")
    def evaluation_summary(principal: Principal = Depends(authenticated)):
        with sessions() as session:
            batches = list(
                session.scalars(
                    select(EvaluationReviewBatch)
                    .where(
                        EvaluationReviewBatch.workspace_id == principal.workspace_id,
                    )
                    .order_by(EvaluationReviewBatch.created_at.desc())
                    .limit(50)
                )
            )
            published_runs = (
                select(EvaluationCaseResult.run_id)
                .join(
                    EvaluationReviewSample,
                    EvaluationReviewSample.result_id == EvaluationCaseResult.id,
                )
                .join(EvaluationReviewBatch)
                .where(
                    EvaluationReviewBatch.workspace_id == principal.workspace_id,
                    EvaluationReviewBatch.published_at.is_not(None),
                )
            )
            visible = set(session.scalars(published_runs)) if principal.role != "owner" else None
            return {
                "runs": [
                    summarize_run(session, run)
                    for run in runs_for(session, principal)
                    if visible is None or run.id in visible
                ],
                "batches": [
                    progress(batch, batch_rows(session, batch.id), review_rows(session, batch.id))
                    for batch in batches
                ],
            }

    @app.get("/api/evaluations/export")
    def export_comparison(principal: Principal = Depends(authenticated)):
        authorize(principal, "owner")
        with sessions() as session:
            runs = [
                summarize_run(session, run, include_cases=True)
                for run in runs_for(session, principal)
            ]
            batches = session.scalars(
                select(EvaluationReviewBatch).where(
                    EvaluationReviewBatch.workspace_id == principal.workspace_id,
                    EvaluationReviewBatch.published_at.is_not(None),
                )
            )
            reviews = [
                {
                    "id": batch.id,
                    "name": batch.name,
                    "results": human_report(
                        batch_rows(session, batch.id), review_rows(session, batch.id)
                    ),
                }
                for batch in batches
            ]
        return JSONResponse(
            {"runs": runs, "published_reviews": reviews},
            headers={
                "Content-Disposition": 'attachment; filename="scoutsignal-comparison.json"',
                "Cache-Control": "no-store",
            },
        )

    @app.post("/api/evaluations/reviews", status_code=201)
    def create_batch(data: ReviewBatchInput, principal: Principal = Depends(authenticated)):
        authorize(principal, "owner")
        with sessions.begin() as session:
            runs = list(
                session.scalars(
                    select(EvaluationRun).where(
                        EvaluationRun.workspace_id == principal.workspace_id,
                        EvaluationRun.id.in_(data.run_ids),
                    )
                )
            )
            if len(runs) != len(set(data.run_ids)):
                raise HTTPException(404, "Benchmark run not found.")
            if len({run.dataset_digest for run in runs}) != 1:
                raise HTTPException(409, "Select runs from the same benchmark case set.")
            first_party = {
                (run.prompt_version, run.config.get("prompt_digest"))
                for run in runs
                if run.config["live"]
            }
            if len(first_party) > 1:
                raise HTTPException(409, "Select live runs using the same prompt version.")
            by_id = {run.id: run for run in runs}
            results = list(
                session.scalars(
                    select(EvaluationCaseResult).where(
                        EvaluationCaseResult.run_id.in_(by_id),
                        EvaluationCaseResult.status == "succeeded",
                    )
                )
            )
            safe = []
            model_names = set()
            for run in runs:
                if run.config["live"]:
                    name = run.model.lower()
                    family = re.sub(r"\d+(?:\.\d+)?$", "", name.rsplit("/", 1)[-1].split(":")[0])
                    model_names.update(value for value in (name, family) if len(value) >= 4)
            for row in results:
                # Generated prose can self-identify. Exclude obvious disclosures.
                text = str(row.detail["result"]).lower()
                if any(
                    name in text
                    for name in ("openai", "anthropic", "chatgpt", "claude", "system prompt")
                ):
                    continue
                if any(name in text for name in model_names):
                    continue
                safe.append(row)
            if data.matched_cases_only:
                candidates_by_case = defaultdict(set)
                for row in safe:
                    candidates_by_case[row.case_key].add(row.run_id)
                safe = [row for row in safe if len(candidates_by_case[row.case_key]) == len(runs)]
            if not safe:
                raise HTTPException(409, "No successful outputs are eligible for blind review.")
            batch = EvaluationReviewBatch(
                workspace_id=principal.workspace_id,
                name=data.name,
                minimum_reviewers=data.minimum_reviewers,
                created_at=int(time()),
            )
            session.add(batch)
            session.flush()
            session.add_all(
                EvaluationReviewSample(batch_id=batch.id, result_id=row.id) for row in safe
            )
            return {"id": batch.id, "samples": len(safe), "excluded": len(results) - len(safe)}

    @app.get("/api/evaluations/reviews/{batch_id}/packet")
    def packet(batch_id: str, principal: Principal = Depends(authenticated)):
        authorize(principal, "owner", "reviewer")
        with sessions() as session:
            batch = get_batch(session, batch_id, principal.workspace_id)
            samples = [
                {
                    "blind_id": sample.id,
                    "before": row.source["before"],
                    "after": row.source["after"],
                    "research": row.detail["result"],
                }
                for sample, row, _ in batch_rows(session, batch.id)
            ]
        return JSONResponse(
            {
                "batch_id": batch_id,
                "rubric": RUBRIC,
                "instructions": "Score each dimension from 1 to 5. For unsupported claims, 5 means none.",
                "samples": samples,
                "scorecard_template": [
                    {"blind_id": item["blind_id"], "scores": dict.fromkeys(RUBRIC), "comment": None}
                    for item in samples
                ],
            },
            headers={
                "Content-Disposition": 'attachment; filename="scoutsignal-blind-review.json"',
                "Cache-Control": "no-store",
            },
        )

    @app.post("/api/evaluations/reviews/{batch_id}/import")
    def import_reviews(
        batch_id: str,
        data: Annotated[list[ReviewInput], Field(min_length=1, max_length=432)],
        principal: Principal = Depends(authenticated),
    ):
        authorize(principal, "owner", "reviewer")
        with sessions.begin() as session:
            batch = get_batch(session, batch_id, principal.workspace_id, lock=True)
            if batch.published_at is not None:
                raise HTTPException(409, "This review batch is already published.")
            ids = set(
                session.scalars(
                    select(EvaluationReviewSample.id).where(
                        EvaluationReviewSample.batch_id == batch.id,
                    )
                )
            )
            submitted = 0
            reviewer = principal.user_id or "demo"
            for item in data:
                if item.blind_id not in ids:
                    raise HTTPException(404, "Blind sample not found in this batch.")
                scores = item.scores.model_dump()
                prior = session.get(EvaluationReview, (item.blind_id, reviewer))
                if prior:
                    if prior.scores != scores or prior.comment != item.comment:
                        raise HTTPException(
                            409, "A different review already exists for this sample."
                        )
                    continue
                session.add(
                    EvaluationReview(
                        sample_id=item.blind_id,
                        reviewer_id=reviewer,
                        scores=scores,
                        comment=item.comment,
                        created_at=int(time()),
                    )
                )
                session.flush()
                submitted += 1
        return {"submitted": submitted}

    @app.post("/api/evaluations/reviews/{batch_id}/publish")
    def publish(batch_id: str, principal: Principal = Depends(authenticated)):
        authorize(principal, "owner")
        with sessions.begin() as session:
            batch = get_batch(session, batch_id, principal.workspace_id, lock=True)
            rows, reviews = batch_rows(session, batch.id), review_rows(session, batch.id)
            if any(len(reviews[sample.id]) < batch.minimum_reviewers for sample, *_ in rows):
                raise HTTPException(
                    409, "Every sample needs the required number of distinct reviewers."
                )
            if batch.published_at is None:
                batch.published_at = int(time())
        return {"published": True}

    @app.get("/api/evaluations/reviews/{batch_id}/results")
    def results(batch_id: str, principal: Principal = Depends(authenticated)):
        with sessions() as session:
            batch = get_batch(session, batch_id, principal.workspace_id)
            if batch.published_at is None:
                raise HTTPException(409, "Review results are blinded until publication.")
            return human_report(batch_rows(session, batch.id), review_rows(session, batch.id))
