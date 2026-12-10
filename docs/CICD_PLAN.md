# Proposed GitHub Actions CI plan

This plan adds no workflow or deployment automation. Use three parallel jobs on a GitHub-hosted Linux runner for pull requests and pushes to the default branch. Set short per-job timeouts, cancel superseded runs for the same ref and cache dependency downloads using the relevant manifest or lockfile. Start with one supported Python and Node version.

| Job | Checks |
| --- | --- |
| Backend and migrations | Python 3.12, install `requirements-dev.txt`, run `python -m ruff check scoutsignal migrations tests`, `python -m ruff format --check scoutsignal migrations tests` and `python -m pytest`. Set `DATABASE_URL` to an isolated temporary SQLite file, then run `python -m alembic upgrade head` and `python -m alembic check`. |
| Frontend | Node.js 24, run `npm ci` from `frontend/`, then `npm run lint`, `npm test` and `npm run build`. The build script runs `tsc --noEmit` before Vite, so it satisfies the TypeScript gate without a duplicate invocation. |
| Secret scanning | Run a reviewed scanner with redacted results against the proposed revision range and tracked tree. Give it enough checkout history for the comparison and fail on confirmed secrets or scanner execution failure. Audit any narrow fixture exceptions. Scan the complete initial history before first publication. |

Default to `contents: read`, disable checkout credential persistence, and avoid exposing repository secrets to pull request code. Verify reusable actions and pin them to full commit SHAs. Use ordinary `pull_request` for contributor tests. Enable GitHub secret scanning and push protection if available after the repository is authorized for publication. [GitHub Actions secure use](https://docs.github.com/en/actions/reference/security/secure-use)

Keep normal jobs on deterministic fixtures. Run PostgreSQL migration and integration verification on demand or before release against an isolated database. Reserve Docker smoke builds for the release gate. Skip model downloads, Ollama, live monitoring, benchmark execution and private artifact uploads. Require the lightweight jobs to pass before merging once CI is enabled. Publication and deployment remain separate operator decisions.
