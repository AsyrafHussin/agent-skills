---
title: "#[FailOnTimeout] — Don't Burn Attempts on Hangs"
impact: HIGH
impactDescription: "A hung HTTP call kills 5 attempts at 30s each before failing — 2.5 min of wasted worker time per stuck job"
tags: retry, timeout, attributes
---

## #[FailOnTimeout] — Don't Burn Attempts on Hangs

**Impact: HIGH (A hung HTTP call kills 5 attempts at 30s each before failing — 2.5 min of wasted worker time per stuck job)**

A timeout is not handled like a thrown exception. When a job runs past `$timeout`, the worker marks the attempt as used (and fails the job if that was the last attempt), then **kills its own process** — Supervisor has to start a new one. The job is never released with its backoff: it stays reserved until the connection's `retry_after` (90 seconds by default in `config/queue.php`; the SQS visibility timeout on SQS) expires, and only then is it picked up again.

For a hung HTTP call (third-party API not responding), the second attempt will likely hang too. And the third. With `$tries = 5`, `$timeout = 30` and the default `retry_after = 90`, a single stuck dispatch blocks a worker for 150 seconds, kills 5 worker processes, and takes over six minutes to reach `failed_jobs`.

`#[FailOnTimeout]` tells Laravel: "if this job times out, it's done. Mark it failed; don't retry." That's almost always what you want for timeout-prone jobs.

## Incorrect — default behaviour wastes attempts

```php
// ❌ Without FailOnTimeout, each timeout kills the worker and the job comes back after retry_after

#[Backoff([1, 5, 30])]
class FetchOrderFromShopify implements ShouldQueue
{
    use Queueable;

    public int $tries = 5;
    public int $timeout = 30;

    public function handle(): void
    {
        // Shopify is down; this HTTP call hangs for the full 30s timeout
        $data = Http::get("https://api.shopify.com/orders/{$this->orderId}")->json();
        // …
    }
}
```

**Timeline of a hung job (`retry_after = 90`):**

| Attempt | Starts at | Outcome | Next pickup |
|---|---|---|---|
| 1 | 0s | Killed at 30s, worker process exits | after `retry_after`: 90s |
| 2 | 90s | Killed at 120s | 180s |
| 3 | 180s | Killed at 210s | 270s |
| 4 | 270s | Killed at 300s | 360s |
| 5 | 360s | Killed at 390s, job marked failed | — |

The `#[Backoff]` values never apply — they are used when a job throws, not when it times out. Meanwhile real jobs wait behind it and Supervisor restarts a worker five times.

## Correct — `#[FailOnTimeout]` for I/O-bound jobs

```php
// ✅ Timeout = immediate failure; don't burn more attempts

use Illuminate\Queue\Attributes\Backoff;
use Illuminate\Queue\Attributes\FailOnTimeout;

#[Backoff([1, 5, 30])]
#[FailOnTimeout]
class FetchOrderFromShopify implements ShouldQueue
{
    use Queueable;

    public int $tries = 5;
    public int $timeout = 30;

    public function handle(): void
    {
        // Shopify hangs → job dies at 30s → failed() called → no further retries
        $data = Http::timeout($this->timeout - 1)         // belt-and-braces: HTTP-level timeout too
            ->get("https://api.shopify.com/orders/{$this->orderId}")
            ->json();
        // …
    }

    public function failed(Throwable $e): void
    {
        report($e);   // alert; investigate Shopify status
    }
}
```

Now the same hung job burns 30 seconds, hits `failed()`, and is not retried. The worker process still exits on a timeout (Supervisor restarts it), which is one more reason to set the HTTP timeout below the job timeout so the job fails by exception before the worker has to be killed.

## When NOT to use `#[FailOnTimeout]`

For jobs where the timeout is set generously and a single timeout might just mean "this input was large" rather than "the operation is genuinely stuck":

- Long-running data processing (PDF generation, video transcoding)
- Operations that get faster on subsequent retries (caches warm up, etc.)
- Jobs where the timeout is a generous upper bound rather than a strict deadline

For those, **let the timeout consume an attempt and retry.** Pair with a sensible `$tries` (3 is fine), and remember the retry comes after `retry_after`, not after `#[Backoff]`.

## Keep `retry_after` above the timeout

`retry_after` (per connection in `config/queue.php`) must be longer than the longest job `$timeout` on that connection — by several seconds. If it is shorter, the queue hands the job to a second worker while the first is still running it, and the job is processed twice.

```php
// config/queue.php
'redis' => [
    'driver' => 'redis',
    // …
    'retry_after' => (int) env('REDIS_QUEUE_RETRY_AFTER', 90),   // > every #[Timeout] on this connection
],
```

## Setting the HTTP-level timeout to less than the job timeout

A common bug: the job's `$timeout = 30` but the HTTP client has no timeout, so the call hangs longer than the job, the job killer interrupts mid-write, and you get partial state. Always:

```php
$response = Http::timeout($this->timeout - 1)   // shave 1s for cleanup
    ->retry(0)                                   // disable client-level retry; let the job's retry handle it
    ->post('https://api.example.com/charge', $payload);
```

Cross-references the [`technical-debt`'s `defensive-missing-real`](../../technical-debt/rules/defensive-missing-real.md) rule.

## Detection

```bash
# Jobs that touch external services without #[FailOnTimeout]
for f in app/Jobs/*.php; do
  has_io=$(grep -qE 'Http::|Stripe::|Mail::' "$f" && echo y || echo n)
  has_fail_on_timeout=$(grep -qE '#\[FailOnTimeout\]' "$f" && echo y || echo n)
  has_timeout=$(grep -qE '\$timeout\s*=' "$f" && echo y || echo n)

  if [ "$has_io" = "y" ] && [ "$has_fail_on_timeout" = "n" ]; then
    echo "CONSIDER #[FailOnTimeout]: $f (touches I/O, no FailOnTimeout)"
  fi
done

# Jobs with no $timeout at all (uses worker default of 60s)
for f in app/Jobs/*.php; do
  grep -q 'implements ShouldQueue' "$f" || continue
  grep -qE '\$timeout\s*=|--timeout' "$f" || echo "NO TIMEOUT SET: $f"
done
```

Reference: [Laravel 13 — Queues: Timeout](https://laravel.com/docs/13.x/queues#timeout) · [Laravel 13 — Queues: Failing on Timeout](https://laravel.com/docs/13.x/queues#failing-on-timeout) · [Laravel 13 — Queues: Job Expirations and Timeouts](https://laravel.com/docs/13.x/queues#job-expirations-and-timeouts)
