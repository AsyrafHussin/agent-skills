---
title: Deploy Checklist: Listen Address, Graceful Stop, Migrations, Workers, Health Check
impact: MEDIUM
impactDescription: Prevents unreachable containers, requests cut off on deploy, hung migrations, workers on old code, and health checks that hide a broken database
tags: laravel-go, deployment, server, shutdown, migrations, queue-restart, health-check
---

## Deploy Checklist: Listen Address, Graceful Stop, Migrations, Workers, Health Check

**Impact: MEDIUM (Prevents unreachable containers, requests cut off on deploy, hung migrations, workers on old code, and health checks that hide a broken database)**

## Why It Matters

- **The server listens on localhost**: "The server listens on `127.0.0.1:8000` by default, which only your own machine can reach. In a container, or anywhere the server must accept connections from other machines, listen on every interface instead"
- **The stop timeout must be shorter than the kill timeout**: "The server waits up to 20 seconds. To change that limit, set `SERVER_SHUTDOWN_TIMEOUT` to a number of seconds a little below the time your process manager waits before it kills the process". "If a request is still running when the limit runs out, Laravel cancels the request's context and answers with a `503`"
- **`migrate` asks in production**: "In production, `migrate` asks you to confirm before it runs, so pass `--force` in a deploy script". Migrations are compiled into the binary ("with your migrations, seeders, and views built in"), so run the new release's binary. "When `APP_ENV` isn't set, your application runs as `production`"
- **Workers and the scheduler run the old binary until told**: "A worker runs the code it was built with, so restart your workers on every deploy ... Run `./app queue:restart` after you replace the binary", and run `./app schedule:interrupt` when the schedule has sub-minute tasks. Both signal through the cache (`ops-shared-cache-store`)
- **`/up` means the process is up, nothing more**: "The health route answers `GET` requests with a `200` before any middleware runs", and Laravel "doesn't connect to the database until the first query". A load balancer that uses `/up` keeps sending traffic to an instance whose database is unreachable
- **There is no maintenance mode**: "Laravel no longer has a maintenance mode. The `down` and `up` commands, `laravel.IsDownForMaintenance`, and `middleware.PreventRequestsDuringMaintenance` have been removed". "To take an application offline during a deploy, use your load balancer or hosting platform instead". A deploy script written for an older release that still runs `./app down` stops at that line under `set -e`
- **Tested on go.laravel.com v0.5.0**: with `DATABASE_URL` pointing at a PostgreSQL port where no server listens, `/up` returned `200` while a route that queries returned `500`; `./app down` and `./app up` failed with "unknown command"; started without `SERVER_HOST`, the server listened on `127.0.0.1` only, and on `SIGTERM` it logged "Waiting up to 20s for the work in progress"; with `APP_ENV` unset and no answer to the prompt, `./app migrate` printed "The application is in production." and "Command cancelled." and exited `1` without running

## Incorrect

```shell
# Container entrypoint and deploy script
./app migrate          # prompts in production; without an answer the migrations do not run
./app                  # listens on 127.0.0.1: unreachable from outside the container
# process manager stops the old server after 10 seconds, the server waits 20
# no queue:restart: workers keep running the previous build
```

## Correct

```shell
set -e                         # stop at the first failing step
# Environment
#   APP_ENV=production  APP_DEBUG=false  CACHE_STORE=database
#   SERVER_HOST=0.0.0.0
#   SERVER_SHUTDOWN_TIMEOUT=25   (process manager kill timeout: 30 seconds)
# Upload the new build as app.new; migrations are built into the binary, so run the new one
./app.new migrate --force      # once per deploy, from one server or step
mv app.new app                 # then restart the server process
./app queue:restart            # workers finish their jobs and restart on the new binary
./app schedule:interrupt       # only when the schedule has sub-minute tasks
```

For a readiness check that also covers the database, add your own route that runs a query and answers `503` on failure, and keep `/up` for liveness.

## Why

- **Each deploy reaches every process**, without cutting requests off or leaving the old code running
- **The load balancer's check matches what it is used for**: `/up` to restart dead processes, a readiness route to stop sending traffic

Reference: `<docs>/deployment.md` (Running the server, Stopping gracefully, Health checks, Running migrations, Queue workers and the scheduler) · `<docs>/upgrade.md` (Maintenance mode has been removed) · `<docs>/routing.md` (The health route) · `<docs>/lifecycle.md` (Creating the application) · `<docs>/configuration.md` (Determining the current environment) · Internal: `ops-shared-cache-store`, `ops-debug-and-error-messages`
