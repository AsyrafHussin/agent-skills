---
title: Use a Shared Cache Store in Production
impact: MEDIUM
impactDescription: Prevents worker restarts that never reach the workers, scheduler locks and throttles that each process keeps to itself
tags: laravel-go, cache, cache-store, queue-restart, locks, rate-limiting, deployment
---

## Use a Shared Cache Store in Production

**Impact: MEDIUM (Prevents worker restarts that never reach the workers, scheduler locks and throttles that each process keeps to itself)**

## Why It Matters

- **The default store is per process**: `memory` keeps values "In each process's memory, for as long as the process runs. Laravel uses it when `CACHE_STORE` isn't set". New apps set `CACHE_STORE=database` in `.env`, so a server configured only through environment variables, without that line, is on `memory`
- **Several features coordinate through the cache**:
  - Worker restarts: "Restart signals are coordinated through your default cache store, so use a shared store such as `database` or `redis`". On `memory`, `queue:restart` reaches only its own process, so workers keep running the old code
  - Scheduler locks: "`WithoutOverlapping` holds a lock in your cache while the task runs ... the lock needs a store that every process shares", and `OnOneRunner` uses the same locks
  - Throttles: "Because the `memory` store is local to a single process and resets when the process restarts, use it only for local development and tests"
  - Atomic locks and cached values, which each server and worker would otherwise keep separately
- **The warning is easy to miss**: `queue:restart` on `memory` prints a warning, then "Restart signal sent." and exits `0`, so a deploy script carries on
- **Tested on go.laravel.com v0.1.0**: with `CACHE_STORE=memory`, `queue:restart` printed "Cache store `memory` only reaches this process" and exited successfully; for a schedule with `OnOneRunner` tasks, `schedule:list` printed that the store "keeps its locks in one process"

## Incorrect

```ini
# Production environment: no CACHE_STORE, so every process has its own memory cache
APP_ENV=production
APP_DEBUG=false
QUEUE_CONNECTION=database
```

## Correct

```ini
# Production environment: one cache that every server, worker and scheduler run shares
APP_ENV=production
APP_DEBUG=false
QUEUE_CONNECTION=database
CACHE_STORE=database
```

The `database` store needs the `cache` and `cache_locks` tables from the `create_cache_table` migration; `redis` works the same way across servers.

## Why

- **Deploys reach every worker**, `OnOneRunner` and `WithoutOverlapping` locks hold across servers, and so do limits
- **Check the commands' output in deploy logs**: `queue:restart` and `schedule:interrupt` warn when the store cannot coordinate, and `schedule:list` does when a task uses `OnOneRunner` or `WithoutOverlapping`

Reference: `<docs>/cache.md` (Configuration, The database store, Atomic locks) · `<docs>/queues.md` (Restarting workers) · `<docs>/scheduling.md` (Preventing overlap, Running on one runner) · `<docs>/rate-limiting.md` (Cache configuration) · Internal: `jobs-schedule-utc-names-and-locks`, `ops-deploy-checklist`
