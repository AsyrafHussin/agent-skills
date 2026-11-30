---
title: Transient vs Permanent Failures — release() or throw?
impact: HIGH
impactDescription: "Treating every error as retryable wastes attempts; treating none as retryable fails on transient blips"
tags: retry, transient, permanent, release
---

## Transient vs Permanent Failures — release() or throw?

**Impact: HIGH (Treating every error as retryable wastes attempts; treating none as retryable fails on transient blips)**

Not all failures deserve a retry. A failed `findOrFail` (the row was deleted) won't be fixed by retrying. A 402 Payment Required from Stripe means the card was declined — retrying with the same token won't help. But a 503 from Stripe's status page is transient — retry IS the right answer.

The job's `handle()` method should distinguish:

- **Transient, unknown duration** — throw; the worker releases the job and `#[Backoff]` sets the delay until the next attempt
- **Transient, known wait** — `$this->release($seconds)` (e.g. the upstream's Retry-After) so the job comes back when it can succeed
- **Permanent** — `$this->fail($e)` so the job goes to `failed_jobs` now; a plain `throw` is retried until `$tries` runs out

Both `throw` and `release()` consume an attempt. Size `#[Tries]` for the number of releases you expect.

## The three responses

```php
public function handle(StripeGateway $stripe): void
{
    $order = Order::findOrFail($this->orderId);
    if ($order->status === 'paid') return;

    try {
        $charge = $stripe->charge($order);
    } catch (CardException $e) {
        // ✅ PERMANENT — card declined, no retry will help
        $order->markCardDeclined($e->getStripeCode());
        $this->fail($e);                // → failed_jobs now, failed() is called
        return;
    } catch (RateLimitException $e) {
        // ✅ RATE LIMITED — release with the delay the provider asked for
        $this->release($e->retryAfterSeconds());
        return;                         // back on the queue after the delay; this still uses one attempt
    } catch (ConnectException $e) {
        // ✅ TRANSIENT — network error, retry with backoff
        throw $e;                       // → counts as an attempt; #[Backoff] kicks in
    }

    $order->markPaid($charge->id);
}
```

## `release()` vs `throw` — what's the difference?

| Action | Effect on `$tries` count | When to use |
|---|---|---|
| `$this->release($seconds)` | Counts as an attempt; job is back on the queue after `$seconds` | Rate-limited; you know when it will work |
| `$this->releaseUsingBackoff()` | Counts as an attempt; delay taken from the job's `#[Backoff]` for this attempt | Polling (e.g. "still pending") with the job's own backoff |
| `throw $e` | Counts as an attempt (and as an exception for `#[MaxExceptions]`); `#[Backoff]` applies; retried until `$tries` runs out | Transient error of unknown duration |
| `$this->fail($e)` | Job moves straight to `failed_jobs`, `failed()` called | Permanent failure; don't waste more attempts |

**Quick mental model:**
- **You know how long to wait** → `release($seconds)`
- **You don't know how long** → `throw`
- **It will never succeed** → `$this->fail($e)`, or let it throw and stop retries for that exception type with `FailOnException` middleware or `dontRetry()`

## Stopping retries for permanent exception types

Instead of try/catch in every job, list the exception types that must never be retried:

```php
// ✅ Per job: FailOnException middleware
use Illuminate\Auth\Access\AuthorizationException;
use Illuminate\Queue\Middleware\FailOnException;

public function middleware(): array
{
    return [new FailOnException([AuthorizationException::class, CardException::class])];
}
```

```php
// ✅ App-wide: bootstrap/app.php
use Illuminate\Foundation\Configuration\Exceptions;

->withExceptions(function (Exceptions $exceptions): void {
    $exceptions->dontRetry([
        CardException::class,
    ]);

    $exceptions->dontRetryWhen(function (InvoiceException $e) {
        return $e->isPermanent();
    });
})
```

## Incorrect

```php
// ❌ Treats everything the same — every error retries

public function handle(): void
{
    $order = Order::findOrFail($this->orderId);     // ModelNotFoundException is retried 5 times
    $charge = $stripe->charge($order);              // CardException is retried 5 times
    // ...
}
```

```php
// ❌ Manual retry loop inside handle() — fighting the queue

public function handle(): void
{
    for ($i = 0; $i < 5; $i++) {
        try {
            $charge = $stripe->charge($order);
            break;
        } catch (Exception $e) {
            sleep(2);   // ← blocks the worker doing nothing useful
        }
    }
}
```

```php
// ❌ Catch + log + return — swallowing failures

public function handle(): void
{
    try {
        $charge = $stripe->charge($order);
    } catch (Exception $e) {
        Log::error('Charge failed');
        return;       // job "succeeded" silently
    }
}
```

## Distinguishing in practice

For Stripe (typical):
- `Stripe\Exception\CardException` (4xx) → **permanent** (card declined, expired, etc.)
- `Stripe\Exception\InvalidRequestException` (4xx) → **permanent bug** (your code is wrong)
- `Stripe\Exception\AuthenticationException` (401) → **permanent infra** (wrong key)
- `Stripe\Exception\RateLimitException` (429) → **rate-limited**, release with delay
- `Stripe\Exception\ApiConnectionException` → **transient**, throw to retry
- `Stripe\Exception\ApiErrorException` (5xx) → **transient**, throw to retry

For HTTP via `Http::*`:
- `Http::failed()` (4xx/5xx) → check the status; 5xx is transient, 4xx usually permanent

For database:
- `QueryException` with deadlock / lock-wait → **transient**, throw
- `QueryException` with constraint violation → **permanent**, `fail($e)` (and check your dispatch site)
- `ModelNotFoundException` → **permanent** (row gone; nothing to retry) — `#[DeleteWhenMissingModels]` if a missing model is expected

For every **permanent** case: `$this->fail($e)`, `FailOnException`, or `dontRetry()` — a plain `throw` is retried until `$tries` runs out.

## Detection

```bash
# Jobs that catch \Exception (or \Throwable) without distinguishing
grep -rEnA3 'catch\s*\(\s*\\?Exception\b' --include='*.php' app/Jobs/

# Jobs using release() — verify they're using it for rate-limit / known-wait scenarios
grep -rEnB1 'this->release\(' --include='*.php' app/Jobs/

# Jobs with sleep() — almost always wrong (blocks worker)
grep -rEnH '\bsleep\(' --include='*.php' app/Jobs/
```

Reference: [Laravel 13 — Queues: Max Attempts](https://laravel.com/docs/13.x/queues#max-attempts) · [Laravel 13 — Queues: Manually Releasing a Job](https://laravel.com/docs/13.x/queues#manually-releasing-a-job) · [Laravel 13 — Queues: Manually Failing a Job](https://laravel.com/docs/13.x/queues#manually-failing-a-job) · [Laravel 13 — Queues: Stopping Retries by Exception](https://laravel.com/docs/13.x/queues#stopping-retries-by-exception) · [Laravel 13 — Queues: Failing Jobs on Specific Exceptions](https://laravel.com/docs/13.x/queues#fail-jobs-on-exceptions)
