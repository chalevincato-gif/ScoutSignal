# Disposable Docker and PostgreSQL rehearsal

Run from the candidate repository root in a fresh PowerShell session on a trusted development host with Docker Engine in Linux-container mode. Port 8080 must be free. The rehearsal uses mock providers, demo mode, and a unique Compose project with its own database volume. It needs no accounts or credentials.

## Build and check startup

```powershell
$ErrorActionPreference = 'Stop'
function Invoke-Docker {
    & docker @args
    if ($LASTEXITCODE -ne 0) { throw "Docker exited with code $LASTEXITCODE" }
}
Invoke-Docker info --format '{{.OSType}} {{.ServerVersion}}'
$project = 'scoutsignal-rc-' + [guid]::NewGuid().ToString('N')
Write-Output $project
$env:AUTH_MODE = 'demo'
$env:ENVIRONMENT = 'development'
$env:MONITOR_MODE = 'mock'
$env:LLM_MODE = 'mock'
$env:COMPOSE_PROFILES = ''
function Invoke-RcCompose {
    Invoke-Docker compose --env-file .env.example -f compose.yaml -p $project @args
}
Invoke-RcCompose config --quiet
Invoke-RcCompose --profile live-monitor config --quiet
Invoke-RcCompose build api worker web
Invoke-RcCompose up -d --wait --wait-timeout 180 db api worker web
Invoke-RcCompose ps
Invoke-RcCompose exec -T api alembic current
Invoke-RcCompose exec -T api alembic heads
$health = Invoke-RestMethod http://127.0.0.1:8080/api/health
if ($health.status -ne 'ok') { throw 'Unexpected API health response' }
$web = Invoke-WebRequest http://127.0.0.1:8080/ -UseBasicParsing
if ($web.StatusCode -ne 200 -or $web.Content -notmatch '/assets/') {
    throw 'Expected built frontend at the web endpoint'
}
Invoke-RcCompose logs --tail 30 worker
```

Confirm one matching Alembic head in the two command outputs, a running worker without `worker_error` messages, and port 8080 published only on loopback. Open the local dashboard and confirm it loads and displays the demo workspace. Record image IDs, inspect the configured image users, and run the approved local image advisory scanner before making an image security claim.

## Review container images

Run the image review with an approved local scanner. The following commands use Docker Scout against local image IDs when the plugin is available. Include the monitor image separately if it will ship.

```powershell
Invoke-Docker scout version
Invoke-RcCompose exec -T api python -m pip --version
Invoke-RcCompose exec -T api python -m pip check
$imageIds = Invoke-RcCompose images --quiet | Sort-Object -Unique
foreach ($imageId in $imageIds) {
    Invoke-Docker image inspect --format '{{.Id}} user={{json .Config.User}} digests={{json .RepoDigests}}' $imageId
    Invoke-Docker scout cves "local://$imageId"
}
```

## Rehearse upgrade, restore and persistence

Keep the same PowerShell session. The upgrade database starts empty and uses the existing migration chain to establish the prior revision. A synthetic workspace inserted before the upgrade must survive migration and logical restore.

```powershell
Invoke-RcCompose exec -T db createdb -U scoutsignal rc_upgrade
$upgradeUrl = 'postgresql+psycopg://scoutsignal@db:5432/rc_upgrade'
Invoke-RcCompose run --rm --no-deps -e "DATABASE_URL=$upgradeUrl" api alembic upgrade 0003
Invoke-RcCompose exec -T db psql -U scoutsignal -d rc_upgrade -v ON_ERROR_STOP=1 -c "INSERT INTO workspaces (id, name) VALUES ('00000000-0000-0000-0000-000000000123', 'RC rehearsal workspace');"
Invoke-RcCompose run --rm --no-deps -e "DATABASE_URL=$upgradeUrl" api alembic upgrade head
Invoke-RcCompose exec -T db pg_dump -U scoutsignal -d rc_upgrade -Fc -f /tmp/scoutsignal-rc.dump
Invoke-RcCompose exec -T db createdb -U scoutsignal rc_restore
Invoke-RcCompose exec -T db pg_restore -U scoutsignal -d rc_restore --exit-on-error --no-owner --no-acl /tmp/scoutsignal-rc.dump

function Assert-RehearsalData($database) {
    $query = "SELECT version_num || ':' || name FROM alembic_version CROSS JOIN workspaces WHERE id = '00000000-0000-0000-0000-000000000123';"
    $actual = Invoke-RcCompose exec -T db psql -U scoutsignal -d $database -v ON_ERROR_STOP=1 -Atc $query
    if ($actual -ne '0004:RC rehearsal workspace') { throw "Unexpected revision or data in $database" }
}
Assert-RehearsalData rc_upgrade
Assert-RehearsalData rc_restore
Invoke-RcCompose stop web worker api db
Invoke-RcCompose up -d --wait --wait-timeout 180 db api worker web
Assert-RehearsalData rc_upgrade
Assert-RehearsalData rc_restore
if ((Invoke-RestMethod http://127.0.0.1:8080/api/health).status -ne 'ok') {
    throw 'API did not recover after restart'
}
```

## Stop and record evidence

```powershell
Invoke-RcCompose stop web worker api db
Invoke-RcCompose ps --all
$worker = Invoke-RcCompose ps --all --quiet worker
Invoke-Docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' $worker
Invoke-RcCompose logs --tail 30 worker api
```

Expect an exited worker with status code zero, no OOM kill, and PostgreSQL and API logs consistent with shutdown. Record the candidate identifier, project name, engine version, image IDs, HTTP results, revision, restore and worker results. The project remains stopped with its volume and backup retained for investigation. Any later deletion requires separate authorization.

This rehearsal covers the local Compose topology. Production TLS, database credentials, network controls, and restore time objectives need deployment-specific verification. [Deployment review](DEPLOYMENT_REVIEW.md)
