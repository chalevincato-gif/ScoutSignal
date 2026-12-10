# ScoutSignal deployment review

This review covers the checked-in configuration. Compose rendering, container builds, migrations and deployment smoke tests remain pending. Docker Engine availability is unverified.

| Area | Verified configuration | Production action |
| --- | --- | --- |
| Database readiness | `pg_isready` gates API startup. The API container runs `alembic upgrade head` before starting Uvicorn. Alembic uses the application database URL and checks foreign keys during SQLite migrations. | Back up and rehearse recovery. Use a single migration job for multi-replica deployments and validate schema readiness before admitting traffic. |
| Health and startup | The API health endpoint queries the workspace table. The worker and web depend on API health at startup. | Monitor worker progress and frontend availability separately. Startup dependencies alone provide no ongoing health supervision. |
| Persistent storage | Named volumes persist PostgreSQL and optional changedetection.io state. | Back up both volumes through application-consistent procedures and test restores outside the active experiment. |
| Environment and secrets | API and worker share Compose environment values. PostgreSQL uses trust authentication and an internal network. The backend build context excludes common local paths including runtime state and environment files. | Use production authenticated settings, a dedicated database role and deployment-managed credentials. Check the rendered service configuration without publishing secret values. |
| Networking | The web port and optional monitor port publish to loopback. Nginx proxies `/api/` to the private API. The database has no published port and its network is internal. | Provide a same-origin TLS entry point. Restrict monitor egress and keep the database private. Validate session cookies and forwarded request handling. |
| Restart and shutdown | Worker has a five-minute stop grace period. Compose has no explicit restart policies. | Define restart policy and monitoring for deployed services. Set worker grace period to fit the configured job timeout. |
| Frontend build | A Node build stage uses `npm ci` and compiles TypeScript and Vite assets. Nginx serves the result. The frontend build context ignores local node modules and prior build output. | Validate the static build and proxy routes in an isolated environment. Review security headers, image versions and proxy timeout settings. |
| Runtime and inference | Default Compose uses mock monitoring and AI. The backend image has no explicit non-root user. Ollama validation requires loopback, and a normal container has its own loopback namespace. | Use the documented native host setup for local Ollama until a compatible topology is validated. Do not expose Ollama publicly. Evaluate a non-root runtime and pinned images before production. |

## Verification after the experiment

1. Confirm Docker Engine and Compose availability, then render the default and optional live-monitor profiles. Inspect network exposure, authentication settings and volume mappings.
2. Rehearse a scratch database migration and restore on SQLite and PostgreSQL. Validate upgrade to head and confirm readiness behavior with a missing or unreachable database.
3. Build the images and inspect their dependency inventory, image user and build contents. Smoke-test the frontend, API health, authorization and worker startup with mock inference.
4. Check production ingress, credential handling, supervised recovery and backup schedules before deploying. Keep any local AI performance trial separate from the deployment smoke test.

[Backend Dockerfile](../Dockerfile) · [Frontend Dockerfile](../frontend/Dockerfile) · [Compose](../compose.yaml) · [Build exclusions](../.dockerignore) · [Frontend build exclusions](../frontend/.dockerignore) · [Environment template](../.env.example) · [Migration configuration](../migrations/env.py) · [Reverse proxy](../frontend/nginx.conf)
