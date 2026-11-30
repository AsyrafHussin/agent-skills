---
title: $tries and #[Backoff] — Configure Both
impact: HIGH
impactDescription: "Default of 1 attempt fails on the first blip; many tries with no backoff cause retry storms"
tags: retry, tries, backoff, attributes
---

## $tries and #[Backoff] — Configure Both

**Impact: HIGH (Default of 1 attempt fails on the first blip; many tries with no backoff cause retry storms)**

Laravel's default retry behaviour is conservative: **1 attempt** (`queue:work` defaults to `--tries=1`) unless the job sets `#[Tries]` / `$tries` or the worker is started with a higher `--tries`. That's almost never enough for jobs that touch external services — Stripe blips, network glitches, third-party rate limits all warrant a retry. But retrying immediately with no delay is just as bad — you hammer the same failing dependency 5 times in a row.

**Set both:** `#[Tries(...)]` (or `$tries`, or the `--tries` flag) and `#[Backoff(...)]` (or `$backoff`) for delays. Use **exponential delays** for transient failures.

## Incorrect

```php
// ❌ Default 1 attempt — any transient failure is fatal
class ChargeCustomer implements ShouldQueue { /* … */ }
// No $tries → 1 attempt → first Stripe blip = job marked failed

// ❌ Many tries with no backoff — retry storm
class ChargeCustomer implements ShouldQueue
{
    public int $tries = 5;
    // No backoff → 5 immediate retries → if Stripe is rate-limiting you, you're rate-limited worse
}

// ❌ Constant backoff = naive
class ChargeCustomer implements ShouldQueue
{
    public int $tries = 5;
    public int $backoff = 30;
    // 5 retries × 30s apart = 150s recovery on a service that's been down for 5 minutes
}
```

## Correct — Laravel 13 idiom: `#[Backoff]` attribute with exponential delays

```php
// ✅ Production-grade retry config

namespace App\Jobs;

use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Foundation\Queue\Queueable;
use Illuminate\Queue\Attributes\Backoff;
use Illuminate\Queue\Attributes\MaxExceptions;
use Illuminate\Queue\Attributes\Timeout;
use Illuminate\Queue\Attributes\Tries;

#[Tries(5)]
#[Backoff([1, 5, 30, 120, 600])]   // exponential-ish: 1s, 5s, 30s, 2min, 10min
#[Timeout(30)]
#[MaxExceptions(3)]                // fail after 3 unhandled exceptions, even if tries remain
class ChargeCustomer implements ShouldQueue
{
    use Queueable;

    // …
}
```

**What each setting does:**

| Setting | Effect |
|---|---|
| `#[Tries(5)]` | Up to 5 attempts. Every attempt counts — an exception, a `release()`, a middleware release (`WithoutOverlapping`, `RateLimited`), a timeout |
| `#[Backoff([1, 5, 30, 120, 600])]` | Delay before the next attempt after an exception: 1s, 5s, 30s, 2min, 10min (the last value repeats if attempts outnumber values) |
| `#[Timeout(30)]` | Each attempt has 30s before the worker kills it (retried after `retry_after`, or failed with `#[FailOnTimeout]`) |
| `#[MaxExceptions(3)]` | Fail once 3 **unhandled exceptions** of any type have been thrown. Attempts ended by `release()` don't count, so `#[Tries]` can be high for jobs that release often while bugs still fail fast |

Need a time window instead of a count? `#[RetryFor(minutes: 30)]` (or a `retryUntil()` method, which wins over both) lets the job retry any number of times until the window closes.

## Property vs attribute

Both forms work in Laravel 13. The attributes (`#[Tries]`, `#[Backoff]`, `#[Timeout]`, `#[MaxExceptions]`, all in `Illuminate\Queue\Attributes`) are what the Laravel 13 docs use — they sit next to the class declaration:

```php
// ✅ Attributes (as in the Laravel 13 docs)
#[Tries(3)]
#[Backoff([1, 5, 30])]
class X implements ShouldQueue {}

// ✅ Properties (still work)
class X implements ShouldQueue {
    public int $tries = 3;
    public array $backoff = [1, 5, 30];
}

// ✅ Computed backoff via method
public function backoff(): array
{
    return [1, 5, 30 * $this->attempts()];   // dynamic
}
```

## What value should `$tries` be?

| Job type | Recommended `$tries` |
|---|---|
| Payment / external charge | 5–7 (with idempotency) |
| External API call (Stripe, Shopify, etc.) | 3–5 |
| Email / notification | 3 |
| Internal pure computation | 1 (don't retry on real bugs) |
| Data export / batch processing | 3 (with chunking) |

For internal-only jobs (no external dependencies), `$tries = 1` is often right — retrying on a programmer error is just wasted compute.

## Setting at the worker level vs the job level

```bash
# Worker-level defaults (apply to all jobs unless overridden)
php artisan queue:work --tries=3 --backoff=3 --max-time=3600
```

Job-level settings (`$tries`, `#[Backoff]`) override worker-level. Use **job-level** for production — different jobs need different policies. Use **worker-level** as a sensible default for unconfigured jobs.

## Detection

```bash
# Jobs without $tries / #[Tries] / #[RetryFor] / #[Backoff]
for f in app/Jobs/*.php; do
  if grep -q 'implements ShouldQueue' "$f" && ! grep -qE '\$tries|#\[Tries|#\[RetryFor|#\[Backoff' "$f"; then
    echo "NO RETRY CONFIG: $f"
  fi
done

# Find jobs with constant backoff (= 0 or a single int) on external-facing work
grep -rEn 'public int \$backoff = [0-9]+;' --include='*.php' app/Jobs/
```

Reference: [Laravel 13 — Queues: Max Job Attempts & Timeout](https://laravel.com/docs/13.x/queues#max-job-attempts-and-timeout) · [Laravel 13 — Queues: Max Exceptions](https://laravel.com/docs/13.x/queues#max-exceptions) · [Laravel 13 — Queues: Dealing With Failed Jobs (backoff)](https://laravel.com/docs/13.x/queues#dealing-with-failed-jobs)
