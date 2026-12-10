"""Run the synthetic benchmark. Use mock or local Ollama."""

import argparse
import json
from decimal import Decimal

from scoutsignal.adapters import MockResearch
from scoutsignal.benchmark import load_cases, metrics, run_benchmark, run_case
from scoutsignal.config import Settings
from scoutsignal.database import make_engine, make_sessions
from scoutsignal.models import DEMO_WORKSPACE
from scoutsignal.research_providers import build_research_provider


def evaluate(analyst, live=False, case_id=None, settings=None):
    if analyst.provider != "mock" or live or settings is not None:
        raise ValueError("Offline evaluation accepts mock only. Use the durable runner for Ollama.")
    cases = load_cases(case_id)
    details = [run_case(analyst, case)[0] for case in cases]
    return {
        "provider": analyst.provider,
        "model": analyst.model,
        "prompt_version": analyst.prompt_version,
        "live": False,
        "api_cost_usd": 0,
        "cases": len(cases),
        "metrics": metrics(cases, details),
        "details": details,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--provider", choices=("mock", "ollama", "openai", "anthropic", "compatible")
    )
    parser.add_argument("--model", help="Select an installed Ollama model tag.")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--max-cost-usd", type=Decimal)
    parser.add_argument("--case", help="Select one synthetic case.")
    parser.add_argument(
        "--profile", action="store_true", help="Profile one local case without saving a run."
    )
    parser.add_argument("--workspace", help="Workspace ID. Required for authenticated persistence.")
    parser.add_argument(
        "--save", action="store_true", help="Persist a mock run for dashboard review."
    )
    parser.add_argument(
        "--replicate", default="default", help="New label for an intentional repeat."
    )
    args = parser.parse_args()
    if args.max_cost_usd is not None:
        parser.error("Paid API evaluation is disabled.")
    analyst = None
    engine = None
    try:
        settings = Settings()
        provider = args.provider or (settings.llm_mode if args.live else "mock")
        if provider not in ("mock", "ollama"):
            raise ValueError("Paid and external providers are disabled. Select mock or ollama.")
        local = provider == "ollama"
        if args.profile and (not local or not args.case or args.save or args.workspace):
            raise ValueError("--profile requires --provider ollama and --case and does not save.")
        if args.live and not local:
            raise ValueError("--live requires the local Ollama provider.")
        if not args.profile and (local or args.save):
            if settings.auth_mode == "authenticated" and (
                not args.workspace or args.workspace == DEMO_WORKSPACE
            ):
                raise ValueError("Authenticated persistence requires a non-demo --workspace ID.")
            if settings.auth_mode == "demo" and args.workspace not in (None, DEMO_WORKSPACE):
                raise ValueError("Demo mode can only save to the Demo workspace.")
        analyst = MockResearch()
        if local:
            settings = settings.model_copy(
                update={
                    "llm_mode": "ollama",
                    "llm_model": args.model or settings.llm_model,
                }
            )
            analyst = build_research_provider(settings)
            health = analyst.health()
            if not health["available"]:
                raise ValueError("Ollama is unavailable. Start the local Ollama service.")
            if not health["ready"]:
                raise ValueError(f"Install the local Ollama model {analyst.model} before running.")
        if args.profile:
            cases = load_cases(args.case)
            detail, _ = run_case(analyst, cases[0], live=True)
            report = {
                "provider": provider,
                "model": analyst.model,
                "prompt_version": analyst.prompt_version,
                "ollama_options": analyst.runtime_options,
                "metrics": metrics(cases, [detail]),
                "details": [detail],
            }
        elif local or args.save:
            engine = make_engine(settings.database_url)
            report = run_benchmark(
                make_sessions(engine),
                args.workspace or DEMO_WORKSPACE,
                analyst,
                load_cases(args.case),
                settings,
                replicate=args.replicate,
            )
        else:
            report = evaluate(analyst, case_id=args.case)
    except ValueError as error:
        parser.error(str(error))
    finally:
        if analyst is not None and hasattr(analyst, "client"):
            analyst.client.close()
        if engine is not None:
            engine.dispose()
    print(json.dumps(report, indent=2))
    return int(report["metrics"]["failed"] > 0 or report.get("in_flight", 0) > 0)


if __name__ == "__main__":
    raise SystemExit(main())
