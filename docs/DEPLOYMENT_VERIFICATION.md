# Deployment verification

**Release candidate working tree · 2026-12-10**

| Check | Result |
| --- | --- |
| `docker info --format '{{.OSType}} {{.ServerVersion}}'` | Exit 1. The Windows `docker_engine` named pipe was absent. The client also warned that its user configuration was unreadable. |
| `docker compose config --quiet` | Exit 0. Default configuration renders. |
| `docker compose --profile live-monitor config --quiet` | Exit 0. The optional monitor configuration renders. |
| Image build, image advisory scan, Docker PostgreSQL migration and restore, reverse-proxy smoke, persistence and shutdown | Pending an accessible Docker Engine. The engine probe prevented the rehearsal from starting. |

The default stack binds the web entry point to loopback and keeps the database unpublished on an internal network. The optional monitor also publishes to loopback. The API image runs Alembic before Uvicorn, and Compose gates startup of the web and worker on database-backed API health. Local Compose uses PostgreSQL trust authentication, development/demo settings, and mock monitoring and inference. [Compose](../compose.yaml) · [Backend image](../Dockerfile) · [Reverse proxy](../frontend/nginx.conf)

Application settings require authenticated mode when `ENVIRONMENT=production`. The session cookie then uses the Secure flag in addition to HttpOnly and SameSite=Lax. The stock local Compose configuration still needs a credentialed database and same-origin HTTPS for production. The target environment also needs ingress rate limits, monitoring egress controls, worker supervision, image review, and a measured backup/restore rehearsal. [Settings](../scoutsignal/config.py) · [Auth](../scoutsignal/auth.py) · [Deployment review](DEPLOYMENT_REVIEW.md)

On a host with an accessible engine, the isolated rehearsal builds images, checks the dashboard and proxied API, exercises PostgreSQL startup and a prior-revision upgrade, restores a synthetic fixture, verifies persistence, and records shutdown results. The project can remain stopped with its rehearsal volume retained. [Docker and PostgreSQL rehearsal](DOCKER_POSTGRES_REHEARSAL.md)
