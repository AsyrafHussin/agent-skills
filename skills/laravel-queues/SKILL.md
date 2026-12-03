---
name: laravel-queues
description: Laravel 13 queue and job patterns — driver choice, job design (idempotency, ShouldQueue, model serialisation), retry and failure handling, worker scaling, Bus batching and chaining, Horizon when warranted, queue testing. Use when designing async jobs, scheduling background work, configuring Horizon, debugging stuck jobs, or auditing queue health. Triggers on "Laravel queue", "Laravel job", "background job", "Horizon setup", "failed jobs", "Bus batch", "queue worker tuning". Not for Laravel for Rust or Laravel for Go apps (laravel-rust crate, go.laravel.com module).
license: MIT
metadata:
  author: agent-skills
  version: "1.1.2"
---

# Laravel Queues & Jobs

Production-grade queue patterns for Laravel 13 (MySQL + Redis). Contains 22 rules across 6 categories covering driver choice, job design, retry/failure handling, worker scaling, batching/chaining, and testing. Targets the failure modes that pass code review but break under load — silent re-dispatch on retry, relations reloaded in full on the worker, missing idempotency on payment jobs, workers leaking memory, and "we forgot ShouldQueue and the request takes 12 seconds in production."

## Metadata

- **Version:** 1.1.2
- **Scope:** PHP / Laravel 13.x (tested 13.43+) + MySQL + Redis (queues), optional Horizon
- **Rule Count:** 22 rules across 6 categories
- **Updated:** December 2026
- **License:** MIT

## How to Use

When the user asks "design this background job", "audit our queue setup", "why is this job not running", or anything queue-related — work through this skill's rules as a checklist against the relevant files (job classes, `config/queue.php`, `config/horizon.php`, supervisor config, the dispatching call sites).

For audit mode, output per-rule verdicts:
- **PASS** — pattern correctly applied
- **FAIL** — anti-pattern present (with file:line + fix recommendation)
- **N/A** — does not apply to this codebase

End with a top-priority fix list (idempotency on payment jobs, missing `ShouldQueue`, supervisor `stopwaitsecs` too low — these are the most common production-bite issues).

## When to Apply

Reference this skill when:
- Writing a new background job (`php artisan make:job`)
- Reviewing a PR that adds or modifies a job class
- Setting up queue workers on a new server (Forge / Vapor / bare server)
- Configuring `config/queue.php` or `config/horizon.php`
- Debugging a stuck, looping, or repeatedly-failing job
- Choosing between `dispatch()`, `dispatchSync()`, `dispatchAfterResponse()`, `Bus::batch()`, `Bus::chain()`
- Adding queue testing (`Queue::fake()`, `Bus::fake()`)
- Deciding whether to adopt Horizon

**Not for Laravel for Rust.** If the project is a Laravel for Rust app (its `Cargo.toml` depends on the `laravel-rust` crate), this skill does not apply: it assumes a Laravel PHP backend. Use the agent skills the app ships in `.agents/skills/` and the version-matched docs bundled with the crate.

**Not for Laravel for Go.** If the project is a Laravel for Go app (its `go.mod` requires the `go.laravel.com` module), this skill does not apply: it assumes a Laravel PHP backend. Use the agent skills the app ships in `.agents/skills/` and the version-matched docs bundled with the module.

## Step 1: Detect Queue Setup

Inspect:

| File | What to learn |
|---|---|
| `config/queue.php` | Default connection (`QUEUE_CONNECTION` env), failed-jobs storage, `after_commit` setting |
| `config/horizon.php` (if present) | Horizon environments, balance strategy, worker counts, timeouts |
| `app/Jobs/*.php` | Job classes, `ShouldQueue` usage, `tries`/`backoff`, `failed()` methods |
| `app/Console/Kernel.php` or `routes/console.php` | Scheduled jobs (`Schedule::job(...)`, `withoutOverlapping`) |
| `database/migrations/0001_01_01_000002_create_jobs_table.php` (or `*_create_failed_jobs_table.php`) | `jobs`, `job_batches`, `failed_jobs` tables; or DynamoDB driver in config |
| `supervisor*.conf` / `/etc/supervisor/conf.d/` | Worker process management, `numprocs`, `--max-time`, `stopwaitsecs` |

Typical setups:

| Stack | Queue driver | Failed driver | Worker manager |
|---|---|---|---|
| Small Laravel + MySQL | `database` | `database` | Supervisor (or systemd) |
| Production Laravel + Redis | `redis` | `database` (or `dynamodb` for serverless) | Supervisor + Horizon |
| Laravel Vapor | `sqs` | `dynamodb` | Vapor-managed |

## Rule Categories by Priority

| Priority | Category | Impact | Prefix |
|----------|----------|--------|--------|
| 1 | Driver & Config | CRITICAL | `config-` |
| 2 | Job Design | CRITICAL | `design-` |
| 3 | Retry & Failure | HIGH | `retry-` |
| 4 | Scaling & Workers | HIGH | `scaling-` |
| 5 | Batching & Chaining | HIGH | `bus-` |
| 6 | Testing & Operations | MEDIUM | `ops-` |

## Quick Reference

### 1. Driver & Config (CRITICAL)

- `config-driver-choice` — `database` for small apps; `redis` for production scale; `sqs` for Laravel Vapor
- `config-after-commit` — set `after_commit: true` to prevent dispatching jobs that reference uncommitted DB rows
- `config-failed-storage` — `failed_jobs` table is required (default `database-uuids` driver, created by the default jobs migration; or DynamoDB on Vapor); schedule `queue:prune-failed` (not supported on DynamoDB — use TTL)

### 2. Job Design (CRITICAL)

- `design-shouldqueue` — every async job MUST implement `ShouldQueue` (the #1 production bug: forgetting it makes the job run synchronously)
- `design-pass-ids-not-models` — `SerializesModels` stores class + key + loaded relation names and re-queries on the worker; use `#[WithoutRelations]` and load what `handle()` needs; pass an ID when the job should own the lookup
- `design-idempotency` — payment, external API, and "create resource" jobs must be safe to run twice (`ShouldBeUnique`, idempotency keys, unique DB constraints)
- `design-constructor-vs-handle` — constructor runs at dispatch (sync); `handle()` runs on the worker. No DB writes or HTTP calls in the constructor.
- `design-debounce-jobs` — `#[DebounceFor(30, maxWait: 120)]` + `debounceId()` so a burst of dispatches runs once, with the latest data; not with `ShouldBeUnique`

### 3. Retry & Failure (HIGH)

- `retry-tries-and-backoff` — set both: `#[Tries(5)]` + `#[Backoff([1, 5, 30])]`; the default is 1 attempt (`queue:work --tries=1`); `#[MaxExceptions]` counts unhandled exceptions of any type
- `retry-failed-method` — implement `failed(Throwable $e)` for permanent-failure handling (alert, refund, mark-as-failed)
- `retry-transient-vs-permanent` — throw for transient errors (backoff applies), `release($delay)` when you know the wait (both use an attempt), `$this->fail($e)` / `FailOnException` / `dontRetry()` for permanent
- `retry-fail-on-timeout` — a timeout kills the worker and the job returns only after `retry_after`; `#[FailOnTimeout]` to avoid burning all attempts on hung jobs; `retry_after` > timeout
- `retry-failure-control` — `#[RetryFor]`, `#[MaxExceptions]`, `#[CountCrashesAsExceptions]`, `FailOnException`, `Release`, `Skip`, `SkipIfBatchCancelled`, `dontRetry()` instead of hand-written retry logic

### 4. Scaling & Workers (HIGH)

- `scaling-supervisor-config` — Supervisor (or systemd) manages workers; `stopwaitsecs > timeout`; `--max-time=3600` to recycle
- `scaling-multi-queue-priority` — high/default/low queue lanes for SLA-critical jobs; `--queue=high,default,low`; on Horizon, `auto` ignores queue order — use a separate supervisor or `balance => false`
- `scaling-worker-recycling` — `--max-jobs` and `--max-time` to combat memory leaks; `--memory` (default 128MB) is checked between jobs; Horizon uses `memory` / `maxJobs` / `maxTime`

### 5. Batching & Chaining (HIGH)

- `bus-batch-vs-chain` — `Bus::batch` for parallel + progress tracking; `Bus::chain` for strict sequential
- `bus-batch-failure-handling` — `then` fires only when every job succeeded; `catch` on the first failure even with `allowFailures()`; report in `finally`; cancelled batches keep running jobs unless they check `cancelled()` / `SkipIfBatchCancelled`
- `bus-chunking-large-sets` — for 1000+ items, chunk via `Bus::batch(...)` rather than one job per item

### 6. Testing & Operations (MEDIUM)

- `ops-queue-fake` — `Queue::fake()` / `Bus::fake()` in tests; `assertDispatched`, `assertPushed`, `assertChained`, `assertBatched`
- `ops-schedule-queued-jobs` — `Schedule::job(new X)->everyMinute()` queues the job; pair with `withoutOverlapping()` for safety
- `ops-horizon-when` — adopt Horizon when on Redis with multiple supervisors; not for `database` queue or single-worker setups; dashboard is local-only until the `viewHorizon` gate allows users

## Essential Patterns

### Minimum-viable job class (Laravel 13)

```php
<?php

namespace App\Jobs;

use App\Models\Order;
use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Foundation\Queue\Queueable;
use Illuminate\Queue\Attributes\Backoff;
use Illuminate\Queue\Attributes\FailOnTimeout;
use Illuminate\Queue\Attributes\Timeout;
use Illuminate\Queue\Attributes\Tries;
use Illuminate\Queue\Attributes\WithoutRelations;
use Throwable;

#[Tries(5)]
#[Backoff([1, 5, 30])]
#[Timeout(30)]
#[FailOnTimeout]
class ChargeOrder implements ShouldQueue
{
    use Queueable;   // Laravel 13 stub: includes Dispatchable, InteractsWithQueue, SerializesModels

    public function __construct(
        #[WithoutRelations]
        public Order $order,          // stored as class + key; re-queried on the worker
    ) {}

    public function handle(PaymentGateway $gateway): void
    {
        if ($this->order->status === 'paid') {
            return;                   // idempotency guard
        }

        $charge = $gateway->charge($this->order);
        $this->order->markPaid($charge->id);
    }

    public function failed(?Throwable $e): void
    {
        $this->order->markPaymentFailed($e?->getMessage());
    }
}
```

### Dispatching

```php
ChargeOrder::dispatch($order);                           // default queue
ChargeOrder::dispatch($order)->onQueue('high');          // priority lane
ChargeOrder::dispatch($order)->delay(now()->addMinutes(5));
ChargeOrder::dispatchAfterResponse($order);              // run after HTTP response sent
```

### Supervisor config (recommended)

```ini
[program:laravel-worker]
process_name=%(program_name)s_%(process_num)02d
command=php /var/www/app/artisan queue:work redis --queue=high,default,low --sleep=3 --tries=3 --max-time=3600 --backoff=3
autostart=true
autorestart=true
stopasgroup=true
killasgroup=true
user=forge
numprocs=8
redirect_stderr=true
stdout_logfile=/var/www/app/storage/logs/worker.log
stopwaitsecs=3600
```

**Critical:** `stopwaitsecs` must be greater than your longest job's timeout, or Supervisor will kill mid-job on deploy.

## References

- [Laravel 13 — Queues](https://laravel.com/docs/13.x/queues)
- [Laravel 13 — Horizon](https://laravel.com/docs/13.x/horizon)
- [Laravel 13 — Task Scheduling](https://laravel.com/docs/13.x/scheduling)
- [Supervisor — A Process Control System](http://supervisord.org/)

## Full Compiled Document

For the complete guide with all rules expanded: `AGENTS.md`
