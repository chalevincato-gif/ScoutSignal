# Final security audit

**Release candidate working tree · 2026-12-10**

## Dependency and artifact checks

| Check | Evidence |
| --- | --- |
| JavaScript dependency advisories | `npm.cmd audit --json` exited 0 and reported zero advisories across 250 dependencies in the frontend lockfile. |
| Installed Python advisories | Existing pip-audit 2.10.1 scanned `.venv/Lib/site-packages` with the PyPI service and exited 0 with no known vulnerabilities. `python -m pip check` reported no broken requirements. |
| Python build inputs | The Dockerfile hash-pins bootstrap pip 26.2.2. Application requirements use version ranges. Confirm the built image's actual inventory and advisories when container builds are available. |
| Candidate paths and signatures | The Git ignore-aware inventory contained 101 eligible paths and no matches for local databases, private key/model files, runtime directories, or evaluation exports and review packets. A path-only signature check found no private key headers or matching AWS, GitHub, or OpenAI token shapes in the scanned source tree. |
| Commit and image evidence | The index had zero tracked paths and `HEAD` did not resolve. Repeat the artifact scan on the intended release commit and its history. Container image advisories remain unverified because the engine was unavailable. |

The dependency results describe the audited lockfile and installed environment at scan time. Container dependency resolution and operating-system packages remain separate checks. [Frontend lockfile](../frontend/package-lock.json) · [Backend requirements](../requirements.txt) · [Deployment verification](DEPLOYMENT_VERIFICATION.md)

## Application boundaries

`python -m pytest -q tests/test_v02.py tests/test_research.py` passed all 11 tests. Starlette emitted one warning about future TestClient HTTPX compatibility.

- Passwords use salted scrypt. Authenticated sessions use random tokens whose digests are stored with expiry, and requests verify current workspace membership. Mutating authenticated app routes check a token-derived CSRF header. Production requires authenticated mode and sets Secure, HttpOnly, and SameSite=Lax on the session cookie. [Auth](../scoutsignal/auth.py) · [Settings](../scoutsignal/config.py)
- The API checks role permissions and roots access in the caller's workspace. Tests exercise authentication lifecycle, rejection of an invalid CSRF token, workspace isolation and proposal review auditing. Validation redacts raw input. [API](../scoutsignal/api.py) · [Repositories](../scoutsignal/repositories.py) · [Auth and isolation tests](../tests/test_v02.py)
- Research excerpts and snapshots enter structured untrusted-data fields. The prompt tells providers to avoid acting on excerpt instructions. The workflow verifies evidence references and snapshot quotations, and performs no model-directed tool actions. Tests cover inert payload construction, research versioning and cross-workspace isolation. These controls leave model interpretation and prompt-injection robustness dependent on output quality and human review. [Prompt](../scoutsignal/prompts.py) · [Provider](../scoutsignal/research_providers.py) · [Research tests](../tests/test_research.py)

## Production gates

Use authenticated HTTPS, a dedicated credentialed PostgreSQL role, and restricted database network membership. Rate-limit login and registration at ingress. Before enabling external monitoring for untrusted users, verify upstream URL and redirect policies and prevent the monitoring service from reaching private infrastructure. Keep runtime data and review packets excluded from the publication candidate, and verify the final committed tree and image inventory. [Security review](SECURITY_REVIEW.md) · [Deployment verification](DEPLOYMENT_VERIFICATION.md)
