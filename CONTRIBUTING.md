# Contributing to ScoutSignal

## Development setup

Use Python 3.12 and Node.js 24. From the repository root, create and activate an isolated Python virtual environment, then run:

```sh
python -m pip install -r requirements-dev.txt
npm --prefix frontend ci
python -m alembic upgrade head
npm --prefix frontend run build
python -m uvicorn scoutsignal.api:app --host 127.0.0.1 --port 8000
```

Run on a fresh local demo database or set `DATABASE_URL` to a dedicated development database before migrating. Use the mock monitoring and analysis defaults for everyday development. See the [README](README.md) for PowerShell commands and optional services. Run `npm --prefix frontend run dev` in a separate terminal for Vite hot reload.

## Project layout

| Path | Role |
| --- | --- |
| `scoutsignal/` | FastAPI, persistence, workflows, scheduler and worker, provider adapters and evaluation |
| `frontend/` | React and TypeScript dashboard, unit tests and production frontend configuration |
| `migrations/` | Alembic schema revisions for SQLite and PostgreSQL |
| `tests/` | Backend, migration, workflow and provider tests |
| `docs/` | Architecture, deployment, evaluation and demo documentation |

## Verification

```sh
python -m ruff check scoutsignal migrations tests
python -m ruff format --check scoutsignal migrations tests
python -m pytest
python -m alembic check
npm --prefix frontend run typecheck
npm --prefix frontend run lint
npm --prefix frontend test
npm --prefix frontend run build
```

Run Alembic checks against a migrated disposable database. For PostgreSQL integration tests, migrate a dedicated test database and set `SCOUTSIGNAL_TEST_DATABASE_URL`. Never point tests at a shared, production or experiment database. Use the [CI plan](docs/CICD_PLAN.md) for the proposed routine check set.

## Contribution practices

- Keep changes focused and describe the behavior and verification in the pull request.
- Preserve workspace authorization and audit behavior across new API and worker paths. Add targeted regression coverage when a change creates a gap.
- Use synthetic examples and keep credentials, databases, private screenshots, exports and blind review material out of commits and issues.
- Preserve frozen evaluation inputs and historical results. Use isolated data and record prompt, dataset and model settings for any new experiment.
- Update relevant docs and migrations when changing setup, configuration, behavior or persistence. State which checks ran and which remain pending.
