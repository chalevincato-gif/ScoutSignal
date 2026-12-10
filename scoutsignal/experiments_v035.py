"""Execute the frozen v0.3.5 matrix against a dedicated evaluation database."""

import argparse
import json
from contextlib import ExitStack
from pathlib import Path

from sqlalchemy import select

from scoutsignal.benchmark import case_inputs, load_cases, open_run, run_benchmark, summarize_run
from scoutsignal.config import Settings
from scoutsignal.database import make_engine, make_sessions
from scoutsignal.models import DEMO_WORKSPACE, EvaluationRun, Workspace
from scoutsignal.research_providers import build_ollama

ROOT = Path(__file__).resolve().parent.parent
CHECKPOINT = ROOT / ".runtime" / "v035-experiments.db"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, default=58, help="Maximum passes over the matrix.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--status", action="store_true", help="Read progress without inference.")
    mode.add_argument("--gates-only", action="store_true", help="Record only deterministic cases.")
    args = parser.parse_args()
    if not CHECKPOINT.is_file():
        parser.error("Migrate the dedicated v035-experiments.db checkpoint first.")
    settings = Settings(
        database_url=f"sqlite:///{CHECKPOINT.as_posix()}",
        llm_mode="ollama",
        llm_model="gemma3:4b",
        ollama_num_ctx=4096,
        ollama_keep_alive_seconds=600,
        ollama_generation_timeout_seconds=265,
        ollama_max_retries=0,
        ollama_connect_timeout_seconds=2,
        llm_max_output_tokens=2048,
        ollama_base_url="http://127.0.0.1:11434",
    )
    engine = make_engine(settings.database_url)
    sessions = make_sessions(engine)
    try:
        if args.status:
            with sessions() as session:
                runs = session.scalars(
                    select(EvaluationRun).order_by(EvaluationRun.config["replicate"].as_string())
                )
                print(json.dumps([summarize_run(session, run) for run in runs], indent=2))
            return
        with sessions.begin() as session:
            if session.get(Workspace, DEMO_WORKSPACE) is None:
                session.add(Workspace(id=DEMO_WORKSPACE, name="V035 experiment workspace"))
        with ExitStack() as stack:
            matrix = []
            for arm in "DE" if args.gates_only else "ABCDE":
                analyst = build_ollama(settings.model_copy(update={"ollama_quality_arm": arm}))
                stack.enter_context(analyst.client)
                if not args.gates_only and not analyst.health()["ready"]:
                    raise SystemExit("Local Gemma is not ready.")
                for dataset in ("development", "holdout"):
                    cases = load_cases(dataset=dataset)
                    replicate = f"v035-{arm}-{dataset}"
                    run_id = open_run(sessions, DEMO_WORKSPACE, analyst, cases, settings, replicate)
                    print(dataset, arm, run_id, flush=True)
                    matrix.append((dataset, arm, cases, replicate, analyst))
            if args.gates_only:
                for dataset, arm, cases, replicate, analyst in matrix:
                    keys = {case["id"] for case in cases if not case_inputs(case)[0]}
                    report = run_benchmark(
                        sessions,
                        DEMO_WORKSPACE,
                        analyst,
                        cases,
                        settings,
                        replicate=replicate,
                        case_keys=keys,
                    )
                    print(dataset, arm, report["metrics"]["deterministic_decisions"], flush=True)
                return
            for _ in range(args.rounds):
                unfinished = []
                for dataset, arm, cases, replicate, analyst in matrix:
                    report = run_benchmark(
                        sessions,
                        DEMO_WORKSPACE,
                        analyst,
                        cases,
                        settings,
                        replicate=replicate,
                        case_limit=1,
                    )
                    completed = report["metrics"]["sample_size"]
                    print(dataset, arm, completed, "/", report["cases"], flush=True)
                    if completed < report["cases"]:
                        unfinished.append((dataset, arm, cases, replicate, analyst))
                    else:
                        destination = CHECKPOINT.with_name(f"v035-{dataset}-{arm}.json")
                        if not destination.exists():
                            with destination.open("x", encoding="utf-8") as output:
                                json.dump(report, output, indent=2)
                if not unfinished:
                    break
                matrix = unfinished
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
