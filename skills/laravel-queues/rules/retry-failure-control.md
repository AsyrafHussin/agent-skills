---
title: Failure-Control Attributes and Middleware — Use the Built-ins
impact: HIGH
impactDescription: "Hand-written try/catch and attempt counting in handle() drift from what the worker does; the framework already ships the controls"
tags: retry, attributes, middleware, fail-on-exception, retry-for, skip, release
---

## Failure-Control Attributes and Middleware — Use the Built-ins

**Impact: HIGH (Hand-written try/catch and attempt counting in handle() drift from what the worker does; the framework already ships the controls)**

Most "when should this job stop retrying?" logic does not belong in `handle()`. Laravel 13 has a class attribute or a job middleware for each common case. Using them keeps `handle()` about the work, and the worker applies them the same way every time.

| Need | Use | Where |
|---|---|---|
| Retry for a time window, not a count | `#[RetryFor(minutes: 30)]` (13.43+) or `retryUntil()` | `Illuminate\Queue\Attributes` |
| Fail after N unhandled exceptions, even with many tries | `#[MaxExceptions(3)]` | `Illuminate\Queue\Attributes` |
| Count worker crashes (out of memory, killed) towards `MaxExceptions` | `#[CountCrashesAsExceptions]` | `Illuminate\Queue\Attributes` |
| Never retry certain exception types in this job | `new FailOnException([...])` | `Illuminate\Queue\Middleware` |
| Never retry certain exception types anywhere | `$exceptions->dontRetry([...])` / `dontRetryWhen(fn)` | `bootstrap/app.php` |
| Put the job back without running it | `Release::when($condition, releaseAfter: 60)` | `Illuminate\Queue\Middleware` |
| Drop the job without running it | `Skip::when($condition)` | `Illuminate\Queue\Middleware` |
| Stop work once the batch is cancelled | `new SkipIfBatchCancelled` | `Illuminate\Queue\Middleware` |
| Re-release using the job's own backoff | `$this->releaseUsingBackoff()` (13.43+) | `InteractsWithQueue` |
| Delete the job if its model is gone | `#[DeleteWhenMissingModels]` | `Illuminate\Queue\Attributes` |

## Incorrect

```php
// ❌ Retry policy hand-built inside handle()

class SyncInvoiceToLedger implements ShouldQueue
{
    use Queueable;

    public int $tries = 50;

    public function __construct(public Invoice $invoice) {}

    public function handle(LedgerClient $ledger): void
    {
        if ($this->invoice->status === 'void') {
            return;                                        // silently "succeeds"
        }

        if (now()->diffInMinutes($this->invoice->created_at) > 30) {
            $this->fail('Gave up after 30 minutes');       // home-made time window
            return;
        }

        try {
            $ledger->push($this->invoice);
        } catch (AuthorizationException $e) {
            $this->fail($e);                               // repeated in every job
        }
    }
}
```

## Correct

```php
// ✅ Same policy, declared

use Illuminate\Auth\Access\AuthorizationException;
use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Foundation\Queue\Queueable;
use Illuminate\Queue\Attributes\Backoff;
use Illuminate\Queue\Attributes\MaxExceptions;
use Illuminate\Queue\Attributes\RetryFor;
use Illuminate\Queue\Middleware\FailOnException;
use Illuminate\Queue\Middleware\Skip;

#[RetryFor(minutes: 30)]           // any number of attempts within 30 minutes of dispatch
#[MaxExceptions(5)]                // …but a real bug still fails after 5 exceptions
#[Backoff([10, 30, 60])]
class SyncInvoiceToLedger implements ShouldQueue
{
    use Queueable;

    public function __construct(public Invoice $invoice) {}

    public function middleware(): array
    {
        return [
            Skip::when(fn (): bool => $this->invoice->status === 'void'),
            new FailOnException([AuthorizationException::class]),
        ];
    }

    public function handle(LedgerClient $ledger): void
    {
        $ledger->push($this->invoice);
    }
}
```

```php
// ✅ App-wide: exception types that are never worth a retry
// bootstrap/app.php
use Illuminate\Foundation\Configuration\Exceptions;

->withExceptions(function (Exceptions $exceptions): void {
    $exceptions->dontRetry([
        InvalidInvoiceException::class,
    ]);
})
```

```php
// ✅ Polling an external status with the job's own backoff
use App\Models\Payment;
use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Foundation\Queue\Queueable;
use Illuminate\Queue\Attributes\Backoff;
use Illuminate\Queue\Attributes\Tries;

#[Tries(10)]
#[Backoff([10, 30, 60])]
class CheckPaymentStatus implements ShouldQueue
{
    use Queueable;

    public function __construct(public Payment $payment) {}

    public function handle(): void
    {
        if ($this->payment->isPending()) {
            $this->releaseUsingBackoff();   // 10s, 30s, then 60s for every later attempt
            return;
        }

        // …
    }
}
```

## Things to know

- `Release` and `release()` **use an attempt** each time. Size `#[Tries]` (or use `#[RetryFor]`) for the releases you expect.
- `Skip` deletes the job — it does not go to `failed_jobs` and `failed()` is not called.
- If a job has both `retryUntil()` and `#[RetryFor]`, `retryUntil()` wins; a time window wins over `#[Tries]`.
- `#[CountCrashesAsExceptions]` stores a marker in the cache while the job runs; the cache must be shared by all workers.
- `FailOnException` and `dontRetry()` fail the job on the first matching exception; `failed()` is called as usual.

## Detection

```bash
# Home-made time windows and fail() calls inside catch blocks
grep -rEn 'diffIn(Minutes|Seconds|Hours)|->fail\(' --include='*.php' app/Jobs/

# Early returns that may hide a Skip condition
grep -rEnA2 'public function handle' --include='*.php' app/Jobs/ | grep -E 'return;'

# Very high tries without MaxExceptions (bugs retry for a long time)
grep -rEl 'Tries\((2[0-9]|[3-9][0-9]|[0-9]{3,})\)|\$tries = (2[0-9]|[3-9][0-9])' --include='*.php' app/Jobs/ \
  | xargs grep -L 'MaxExceptions'
```

Reference: [Laravel 13 — Queues: Time Based Attempts](https://laravel.com/docs/13.x/queues#time-based-attempts) · [Laravel 13 — Queues: Max Exceptions](https://laravel.com/docs/13.x/queues#max-exceptions) · [Laravel 13 — Queues: Stopping Retries by Exception](https://laravel.com/docs/13.x/queues#stopping-retries-by-exception) · [Laravel 13 — Queues: Releasing Jobs](https://laravel.com/docs/13.x/queues#releasing-jobs) · [Laravel 13 — Queues: Skipping Jobs](https://laravel.com/docs/13.x/queues#skipping-jobs) · [Laravel 13 — Queues: Failing Jobs on Specific Exceptions](https://laravel.com/docs/13.x/queues#fail-jobs-on-exceptions)
