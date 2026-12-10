"""Deterministic scoring and durable execution for the bundled synthetic cases."""

import hashlib
import json
from collections import Counter
from pathlib import Path
from time import perf_counter, time

from sqlalchemy import select, update

from scoutsignal.domain import WorkflowError, extract_evidence, ground_analysis, verify_quotes
from scoutsignal.models import EvaluationCaseResult, EvaluationRun, Workspace
from scoutsignal.prompts import SYSTEM_PROMPT
from scoutsignal.research_providers import Usage
from scoutsignal.research_quality import contextual_evidence

DATASET = Path(__file__).with_name("evaluation_cases.json")
HOLDOUT = Path(__file__).with_name("holdout_v035.json")
HOLDOUT_DIGEST = "5784d067e27098ccdb09b8d6105b7f94da04412e9c9358ce02a9fe71d56ec32c"
MICRO = 1_000_000
LEASE_SECONDS = 300


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def load_cases(case_id=None, dataset="development"):
    if dataset not in ("development", "holdout"):
        raise ValueError("Unknown evaluation dataset.")
    path = HOLDOUT if dataset == "holdout" else DATASET
    source = json.loads(path.read_text(encoding="utf-8"))
    if dataset == "holdout" and digest(source) != HOLDOUT_DIGEST:
        raise ValueError("Frozen v0.3.5 holdout digest has changed.")
    cases = [case for case in source if case_id is None or case["id"] == case_id]
    if not cases:
        raise ValueError("Unknown evaluation case.")
    return cases


def case_inputs(case):
    return (
        extract_evidence("before", case["before"], "after", case["after"]),
        {"before": case["before"], "after": case["after"]},
    )


def run_case(analyst, case, live=False):
    started = perf_counter()
    evidence, snapshots = case_inputs(case)
    experiment = getattr(analyst, "experiment", None)
    usage = Usage()
    detail = {"id": case["id"], "valid": False, "schema_valid": False}
    try:
        if experiment and experiment.citations:
            evidence += contextual_evidence(snapshots["before"], snapshots["after"], "after")
        quotes = verify_quotes(evidence, snapshots, "before", "after", "https://example.test/")
        output = (
            analyst.interpret(evidence, usage, snapshots) if live else analyst.interpret(evidence)
        )
        by_id = {quote.id: quote for quote in quotes}
        refs = output.evidence_references
        valid_refs = {ref for ref in refs if ref in by_id}
        exact = sum(
            ref in by_id
            and snapshots[by_id[ref].snapshot_id][by_id[ref].start : by_id[ref].end]
            == by_id[ref].quote
            for ref in valid_refs
        )
        detail.update(
            schema_valid=True,
            category=output.category,
            assessment=output.change_assessment,
            citations=refs,
            citation_attempts=len(refs),
            valid_references=len(valid_refs),
            verified_reference_ids=sorted(valid_refs),
            exact_matches=exact,
            research_complete=bool(
                output.summary and output.uncertainty and output.inferred_implications
            ),
            experiment_complete=all(output.suggested_marketing_experiment.model_dump().values()),
        )
        grounded = ground_analysis(
            output,
            evidence,
            quotes,
            claim_evidence=bool(experiment and experiment.claims),
            decision_reason=usage.decision_reason,
        )
        detail.update(valid=True, result=grounded.model_dump())
    except WorkflowError as error:
        detail["error"] = str(error)
    detail.update(
        latency_ms=round((perf_counter() - started) * 1000, 2),
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        retries=usage.retries,
        resolved_model=usage.resolved_model,
    )
    if usage.decision_reason:
        detail["decision_reason"] = usage.decision_reason
    if live and analyst.provider == "ollama":
        detail["ollama_timings_ms"] = usage.timings_ms
        detail["retry_overhead_ms"] = round(usage.retry_overhead_ms, 2)
    return detail, usage.raw_output


def metrics(cases, details, *, context_enabled=False):
    expected = {case["id"]: case for case in cases}
    count = len(details)
    counts = Counter()
    for row in details:
        case = expected[row["id"]]
        counts["nonmeaningful"] += case["assessment"] != "meaningful"
        counts["actual_meaningful"] += case["assessment"] == "meaningful"
        counts["predicted_meaningful"] += row.get("assessment") == "meaningful"
        counts["true_positive"] += case["assessment"] == row.get("assessment") == "meaningful"
        counts["false_positive"] += (
            case["assessment"] != "meaningful" and row.get("assessment") == "meaningful"
        )
        counts["classification"] += row.get("category") == case["category"]
        counts["assessment"] += row.get("assessment") == case["assessment"]
        counts["citation_set"] += row.get("schema_valid", False) and set(
            row.get("citations", [])
        ) == set(case["citations"])
        cited = set(row.get("citations", []))
        expected_refs = set(case["citations"])
        allowed = set(case.get("valid_evidence_references", case["citations"]))
        counts["ambiguous"] += case["assessment"] == "ambiguous"
        counts["ambiguous_correct"] += case["assessment"] == row.get("assessment") == "ambiguous"
        counts["cited"] += len(cited)
        counts["expected_citations"] += len(expected_refs)
        counts["matched_citations"] += len(cited & expected_refs)
        known = row.get("verified_reference_ids")
        if known is None:
            evidence, _ = case_inputs(case)
            if context_enabled:
                evidence += contextual_evidence(case["before"], case["after"], "after")
            known = {entry.id for entry in evidence} & cited
        known = set(known)
        counts["annotation_off_target"] += len(known - allowed)
        counts["valid_unique_refs"] += len(known)
        counts["unknown_ids"] += sum(ref not in known for ref in row.get("citations", []))
        counts["duplicate_refs"] += len(row.get("citations", [])) - len(cited)
        counts["deterministic"] += bool(row.get("decision_reason"))
        counts["citation_attempts"] += row.get("citation_attempts", 0)
        counts["exact"] += row.get("exact_matches", 0)
        counts["valid_refs"] += row.get("valid_references", 0)
        counts["schema"] += row.get("schema_valid", False)
        counts["grounded"] += row.get("valid", False)
        counts["research"] += row.get("research_complete", False)
        counts["experiment"] += row.get("experiment_complete", False)
        result = row.get("result", {})
        counts["facts"] += len(result.get("observed_facts", []))
        counts["unsupported"] += len(result.get("observed_facts", [])) - len(
            result.get("verified_quotes", [])
        )
        quote_by_id = {item["id"]: item["quote"] for item in result.get("verified_quotes", [])}
        for claim in result.get("factual_claims", []):
            counts["attributed_facts"] += 1
            refs = claim["evidence_references"]
            counts["unsupported_attributed_facts"] += not refs or any(
                quote_by_id.get(ref) != claim["text"] for ref in refs
            )

    def rate(key, denominator):
        return counts[key] / denominator if denominator else None

    def total(field):
        values = [row[field] for row in details if row.get(field) is not None]
        return sum(values) if values else None

    cost = total("estimated_cost_usd")
    latencies = [row["latency_ms"] for row in details if row.get("latency_ms") is not None]
    return {
        "sample_size": count,
        "successful": counts["grounded"],
        "failed": count - counts["grounded"],
        "classification_accuracy": rate("classification", count),
        "ambiguous_accuracy": rate("ambiguous_correct", counts["ambiguous"]),
        "citation_precision": rate("matched_citations", counts["cited"]),
        "citation_recall": rate("matched_citations", counts["expected_citations"]),
        "annotation_off_target_rate": rate("annotation_off_target", counts["valid_unique_refs"]),
        "invalid_reference_count": counts["unknown_ids"],
        "invalid_reference_rate": rate("unknown_ids", counts["citation_attempts"]),
        "duplicate_reference_count": counts["duplicate_refs"],
        "attributed_factual_claims": counts["attributed_facts"],
        "unsupported_attributed_factual_claims": counts["unsupported_attributed_facts"],
        "deterministic_decisions": counts["deterministic"],
        "assessment_accuracy": rate("assessment", count),
        "meaningful_precision": rate("true_positive", counts["predicted_meaningful"]),
        "meaningful_recall": rate("true_positive", counts["actual_meaningful"]),
        "false_positive_rate": rate("false_positive", counts["nonmeaningful"]),
        "structured_output_validity": rate("schema", count),
        "grounding_validity": rate("grounded", count),
        "citation_set_accuracy": rate("citation_set", count),
        "evidence_reference_validity": rate("valid_refs", counts["citation_attempts"]),
        "quotation_exact_match_rate": rate("exact", counts["citation_attempts"]),
        "unsupported_reference_rate": (
            (counts["citation_attempts"] - counts["valid_refs"]) / counts["citation_attempts"]
            if counts["citation_attempts"]
            else None
        ),
        "unsupported_presented_fact_rate": rate("unsupported", counts["facts"]),
        "analysis_completeness": rate("research", count),
        "experiment_completeness": rate("experiment", count),
        "mean_latency_ms": round(sum(latencies) / len(latencies), 2) if latencies else None,
        "input_tokens": total("input_tokens"),
        "output_tokens": total("output_tokens"),
        "priced_cases": sum(row.get("estimated_cost_usd") is not None for row in details),
        "estimated_cost_usd": cost,
        "cost_per_successful_analysis_usd": (
            cost / counts["grounded"]
            if cost is not None
            and counts["grounded"]
            and all(row.get("estimated_cost_usd") is not None for row in details)
            else None
        ),
    }


def open_run(sessions, workspace, analyst, cases, settings, replicate):
    local = analyst.provider == "ollama"
    config = {
        "selected_cases": [case["id"] for case in cases],
        "replicate": replicate,
        "live": local,
        "output_limit": analyst.max_tokens if local else None,
        "timeout_seconds": settings.ollama_generation_timeout_seconds if local else None,
        "connect_timeout_seconds": settings.ollama_connect_timeout_seconds if local else None,
        "provider_retries": analyst.max_retries if local else 0,
        "prompt_digest": digest(SYSTEM_PROMPT) if local else None,
    }
    if local and getattr(analyst, "arm", "legacy") != "legacy":
        config["experiment_arm"] = analyst.arm
        config["prompt_digest"] = digest(analyst.experiment.prompt)
    if local and analyst.runtime_options:
        config["ollama_options"] = analyst.runtime_options
    dataset_digest = digest(cases)
    fingerprint = digest(
        [dataset_digest, analyst.provider, analyst.model, analyst.prompt_version, config]
    )
    with sessions.begin() as session:
        # Serialize creation for the workspace across PostgreSQL and SQLite.
        matched = session.execute(
            update(Workspace).where(Workspace.id == workspace).values(name=Workspace.name)
        )
        if not matched.rowcount:
            raise ValueError("Workspace not found. Apply migrations and verify the workspace ID.")
        run = session.scalar(
            select(EvaluationRun).where(
                EvaluationRun.workspace_id == workspace, EvaluationRun.fingerprint == fingerprint
            )
        )
        if run is None:
            run = EvaluationRun(
                workspace_id=workspace,
                fingerprint=fingerprint,
                provider=analyst.provider,
                model=analyst.model,
                prompt_version=analyst.prompt_version,
                dataset_digest=dataset_digest,
                config=config,
                created_at=int(time()),
            )
            session.add(run)
            session.flush()
        return run.id


def lock_run(session, run_id):
    session.execute(
        update(EvaluationRun)
        .where(EvaluationRun.id == run_id)
        .values(created_at=EvaluationRun.created_at)
    )


def claim_case(sessions, run_id, case):
    now = int(time())
    with sessions.begin() as session:
        lock_run(session, run_id)
        for expired in session.scalars(
            select(EvaluationCaseResult).where(
                EvaluationCaseResult.run_id == run_id,
                EvaluationCaseResult.status == "running",
                EvaluationCaseResult.started_at <= now - LEASE_SECONDS,
            )
        ):
            expired.status = "failed"
            expired.detail = {
                "id": expired.case_key,
                "valid": False,
                "error": "Interrupted before completion. Provider usage is unknown.",
            }
        if session.scalar(
            select(EvaluationCaseResult.id).where(
                EvaluationCaseResult.run_id == run_id,
                EvaluationCaseResult.case_key == case["id"],
            )
        ):
            return "existing", None
        result = EvaluationCaseResult(
            run_id=run_id,
            case_key=case["id"],
            source=case,
            started_at=now,
            reserved_microusd=0,
            status="running",
        )
        session.add(result)
        session.flush()
        return "claimed", result.id


def run_benchmark(
    sessions,
    workspace,
    analyst,
    cases,
    settings=None,
    live=False,
    ceiling=None,
    replicate="default",
    case_limit=None,
    case_keys=None,
):
    if analyst.provider not in ("mock", "ollama") or ceiling is not None:
        raise ValueError("Evaluations accept only mock and local Ollama with zero paid API cost.")
    local = analyst.provider == "ollama"
    if live and not local:
        raise ValueError("Real inference requires local Ollama.")
    if local and settings is None:
        raise ValueError("Ollama benchmarks require local settings.")
    run_id = open_run(sessions, workspace, analyst, cases, settings, replicate)
    processed = 0
    for case in cases:
        if case_keys is not None and case["id"] not in case_keys:
            continue
        if case_limit is not None and processed >= case_limit:
            break
        state, result_id = claim_case(sessions, run_id, case)
        if state != "claimed":
            continue
        detail, raw = run_case(analyst, case, local)
        processed += 1
        with sessions.begin() as session:
            lock_run(session, run_id)
            result = session.get(EvaluationCaseResult, result_id)
            if result.status == "running":
                result.detail, result.raw_output = detail, raw
                result.status = "succeeded" if detail["valid"] else "failed"
    with sessions() as session:
        run = session.get(EvaluationRun, run_id)
        report = summarize_run(session, run, include_cases=True)
    return report


def summarize_run(session, run, include_cases=False):
    rows = list(
        session.scalars(
            select(EvaluationCaseResult)
            .where(EvaluationCaseResult.run_id == run.id)
            .order_by(EvaluationCaseResult.case_key)
        )
    )
    details = [row.detail for row in rows if row.detail]
    latest = max(rows, key=lambda row: (row.started_at, row.id), default=None)
    summary = {
        "id": run.id,
        "provider": run.provider,
        "model": run.model,
        "prompt_version": run.prompt_version,
        "dataset_digest": run.dataset_digest,
        "configuration": run.config,
        "created_at": run.created_at,
        "live": run.config["live"],
        "api_cost_usd": 0 if run.provider in ("mock", "ollama") else None,
        "cases": len(run.config["selected_cases"]),
        "budget_bound_breached": run.config.get("bound_breach", False),
        "in_flight": sum(row.status == "running" for row in rows),
        "last_case_attempt_at": latest.started_at if latest else None,
        "metrics": metrics(
            [row.source for row in rows],
            details,
            context_enabled=run.config.get("experiment_arm") in {"C", "E"},
        ),
        "ceiling_usd": run.ceiling_microusd / MICRO if run.ceiling_microusd is not None else None,
        "budget_accounted_usd": (
            sum(
                row.charged_microusd if row.charged_microusd is not None else row.reserved_microusd
                for row in rows
            )
            / MICRO
            if run.ceiling_microusd is not None
            else None
        ),
    }
    if include_cases:
        summary["details"] = details
    return summary
