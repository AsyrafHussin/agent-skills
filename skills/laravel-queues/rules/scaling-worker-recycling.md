---
title: Worker Recycling — --max-jobs and --max-time
impact: MEDIUM
impactDescription: "Long-running PHP processes leak memory; recycling combats drift before it bites"
tags: scaling, workers, memory-leaks
---

## Worker Recycling — --max-jobs and --max-time

**Impact: MEDIUM (Long-running PHP processes leak memory; recycling combats drift before it bites)**

PHP wasn't designed for forever-running processes. Workers accumulate memory over time — container-bound singletons that collect state, static caches, query logs left enabled, third-party library state. After a few thousand jobs or a few hours, a worker can be using 4× the RAM it started with.

Laravel's queue worker has two flags that solve this **by gracefully exiting and letting Supervisor restart the process**:

- **`--max-jobs=N`** — exit after processing N jobs
- **`--max-time=N`** — exit after N seconds

The worker finishes its current job, exits, and Supervisor immediately restarts a fresh process. Memory resets to baseline.

## The default (without these flags)

```bash
# ❌ Worker runs until it reaches 128MB (the default --memory) — or forever below that
php artisan queue:work redis
```

`--max-jobs` and `--max-time` default to `0` (off). The only built-in brake is `--memory`, **128MB by default**. Symptoms of relying on it alone:
- Workers sit just under the limit, then restart at unpredictable moments
- If `--memory` was raised "to stop the restarts", processes grow until the server or the PHP `memory_limit` stops them
- Occasional `Allowed memory size exhausted` in failed jobs (a single job crossed PHP's `memory_limit`)

## Correct

```bash
# ✅ Recycle every hour (most common)
php artisan queue:work redis --sleep=3 --tries=3 --max-time=3600

# ✅ Or recycle every 1000 jobs (when traffic is bursty)
php artisan queue:work redis --sleep=3 --tries=3 --max-jobs=1000

# ✅ Both (whichever hits first)
php artisan queue:work redis --sleep=3 --tries=3 --max-time=3600 --max-jobs=1000
```

When the limit hits, the worker exits cleanly between jobs (it doesn't interrupt the current one). Supervisor then restarts it.

## Why `--memory` isn't enough

`--memory` (default `128`, in MB, or a percentage of PHP's `memory_limit` such as `--memory=60%`) makes the worker exit once its memory usage reaches the limit. The check runs **between jobs**, after a job finishes — it never interrupts a running job. That also means:

- It triggers only AFTER the leak has grown to the limit
- It does not protect a single job that needs more than PHP's `memory_limit` — that job dies with `Allowed memory size exhausted`
- A percentage limit needs a finite `memory_limit` (not `-1`)

`--max-time` and `--max-jobs` are **preventive**; `--memory` is the **upper bound**. Use all of them.

```bash
# All three
php artisan queue:work redis --sleep=3 --tries=3 --max-time=3600 --max-jobs=1000 --memory=256
```

## Picking the right values

| Worker type | `--max-time` | `--max-jobs` |
|---|---|---|
| Default | 3600 (1h) | 1000 |
| Memory-heavy jobs (PDF, video) | 600 (10min) | 50 |
| Lightweight jobs (notifications, cache warmers) | 7200 (2h) | 5000 |
| Burst processing (data import) | 1800 (30min) | 500 |

These are starting points. Watch your worker memory over time and adjust.

## What happens during recycle

1. Worker finishes its current job (limits are checked between jobs, never mid-job)
2. Worker process exits cleanly (zero exit code)
3. Supervisor (or systemd) immediately starts a new worker
4. Cold-start cost: ~200-500ms while the new worker boots Laravel
5. Net effect: a few hundred ms of "no available worker" per recycle, far less than the memory-leak cost

For an 8-worker pool with `--max-time=3600`, you get roughly one cold-start every 7.5 minutes across the fleet — negligible.

## On Horizon

Horizon-managed workers are recycled by the same three limits, set per supervisor in `config/horizon.php` instead of on the command line:

```php
'environments' => [
    'production' => [
        'supervisor-1' => [
            // ...
            'memory' => 128,      // MB, default 128
            'maxJobs' => 1000,    // default 0 = off
            'maxTime' => 3600,    // seconds, default 0 = off
        ],
    ],
],
```

Horizon restarts the worker process when a limit is reached. `maxJobs` and `maxTime` are off by default, as with `queue:work`.

## Detection

```bash
# Workers running without recycling flags
grep -nH 'queue:work' /etc/supervisor/conf.d/*.conf 2>/dev/null \
  | grep -v -- '--max-time\|--max-jobs'

# Current worker memory usage (sanity check)
ps aux | grep 'queue:work' | awk '{ printf "%s\t%.1f MB\n", $11, $6/1024 }'
```

If any active worker is using > 500MB, recycling is overdue.

Reference: [Laravel 13 — Queues: Processing a Specified Number of Jobs](https://laravel.com/docs/13.x/queues#processing-a-specified-number-of-jobs) · [Laravel 13 — Queues: Resource Considerations](https://laravel.com/docs/13.x/queues#resource-considerations) · [Laravel 13 — Horizon: Other Worker Options](https://laravel.com/docs/13.x/horizon#other-worker-options)
