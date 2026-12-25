# Laravel Queues & Jobs - Complete Reference

**Version:** 1.1.3
**Organization:** Agent Skills Contributors
**Date:** December 2026
**License:** MIT

**Not for Laravel for Rust.** If the project is a Laravel for Rust app (its `Cargo.toml` depends on the `laravel-rust` crate), this skill does not apply: it assumes a Laravel PHP backend. Use the agent skills the app ships in `.agents/skills/` and the version-matched docs bundled with the crate.

**Not for Laravel for Go.** If the project is a Laravel for Go app (its `go.mod` requires the `go.laravel.com` module), this skill does not apply: it assumes a Laravel PHP backend. Use the agent skills the app ships in `.agents/skills/` and the version-matched docs bundled with the module.

## Abstract

Production-grade queue patterns for **Laravel 13.x (tested 13.43+) with MySQL + Redis**. Contains 22 rules across 6 categories covering driver choice, job design (idempotency, ShouldQueue, model serialisation), retry and failure handling, worker scaling and Supervisor config, Bus batching and chaining, queue testing, and when to adopt Horizon. Targets the failure modes that pass code review but break under load — silent re-dispatch on retry, models stale on serialisation, missing idempotency on payment jobs, workers leaking memory, and "we forgot ShouldQueue and the request takes 12 seconds in production."

## How to Audit

When asked to "audit our queue setup" or "review this job class", work through this skill's rules against the relevant files (job classes, `config/queue.php`, `config/horizon.php`, supervisor config, dispatch call sites). For each rule: **PASS** (correctly applied), **FAIL** (file:line + fix recommendation), or **N/A**.

## References

- [Laravel 13 — Queues](https://laravel.com/docs/13.x/queues)
- [Laravel 13 — Horizon](https://laravel.com/docs/13.x/horizon)
- [Laravel 13 — Task Scheduling](https://laravel.com/docs/13.x/scheduling)
- [Supervisor](http://supervisord.org/)

## Sections (definitions)


This file defines all sections, their ordering, impact levels, and descriptions.
The section ID (in parentheses) is the filename prefix used to group rules.


---


## Queue Driver Choice — database vs redis vs sqs

**Impact: CRITICAL (Wrong driver at scale is the bottleneck; right driver scales until you don't notice it)**

Laravel 13's queue config supports `sync`, `database`, `redis`, `sqs`, `beanstalkd`, `deferred`, `background`, `failover`, and `null`. For most production Laravel + MySQL apps, the realistic choices are **`database`**, **`redis`**, or — on Laravel Vapor — **`sqs`**. The `deferred`/`background`/`failover`/`null` drivers serve niche cases (in-request deferral, request-disabled async, fall-through routing, testing) and aren't covered further here. Pick wrong on the main three and you spend months fighting symptoms.

## When to use each

| Driver | Use when | Avoid when |
|---|---|---|
| **`sync`** | Local dev only (runs jobs inline, ignoring `ShouldQueue`) | Anywhere in production |
| **`database`** | Small apps (< 10k jobs/day), simple setup, no Redis available | High throughput (lock contention on `jobs` table); Laravel 11+ uses `SKIP LOCKED` which helps but doesn't eliminate the issue |
| **`redis`** | Production scale — sub-millisecond pop, `block_for` blocking polling, Horizon support | No Redis in the stack (forces unnecessary infra) |
| **`sqs`** | Laravel Vapor / AWS-native deployments | Self-hosted; the AWS round-trip latency is higher than Redis |

The default for new Laravel 13 apps is `database` — fine to start, **plan to migrate to `redis` before traffic warrants it.**

## Incorrect

```php
// ❌ Using sync in production "for simplicity"
// .env:
QUEUE_CONNECTION=sync

// Result: every dispatched job runs inline, blocking the HTTP request.
// ShouldQueue does nothing. A "queued" email send blocks checkout by 3 seconds.
```

```php
// ❌ Sticking with database driver at scale
// .env:
QUEUE_CONNECTION=database

// At 100 req/s peak, the `jobs` table sees:
//   - INSERT on dispatch (every job)
//   - SELECT ... FOR UPDATE on pop (every worker tick)
//   - UPDATE/DELETE on completion
// MySQL is the bottleneck. Latency rises; jobs back up.
```

## Correct

```php
// ✅ Production: Redis with sensible defaults

// config/queue.php
'connections' => [
    'redis' => [
        'driver' => 'redis',
        'connection' => env('REDIS_QUEUE_CONNECTION', 'default'),
        'queue' => env('REDIS_QUEUE', 'default'),
        'retry_after' => env('REDIS_QUEUE_RETRY_AFTER', 90),
        'block_for' => 5,                 // blocking pop (framework default is `null`); worker idles cheaply
        'after_commit' => true,           // see config-after-commit rule
    ],
],

// .env:
QUEUE_CONNECTION=redis
```

```php
// ✅ Small app or staging: database
// config/queue.php
'connections' => [
    'database' => [
        'driver' => 'database',
        'connection' => env('DB_QUEUE_CONNECTION'),
        'table' => env('DB_QUEUE_TABLE', 'jobs'),
        'queue' => env('DB_QUEUE', 'default'),
        'retry_after' => env('DB_QUEUE_RETRY_AFTER', 90),
        'after_commit' => true,
    ],
],
```

## When to migrate from `database` → `redis`

Watch for these signs:

- Worker tick latency rising (visible in `pg`/`mysql` slow query log)
- Lock waits on the `jobs` table
- Worker poll overhead approaching job execution time
- More than one worker server (the lock contention compounds)
- You start needing Horizon (which is Redis-only)

The migration is mechanical: provision Redis, change `QUEUE_CONNECTION`, restart workers. The `jobs` table is no longer used; archive or drop it after a transition period.

## Detection

```bash
# Current driver
grep 'QUEUE_CONNECTION' .env .env.example 2>/dev/null

# Spot the sync-in-prod foot-gun
grep 'QUEUE_CONNECTION=sync' .env

# Database queue at suspiciously high scale — count jobs/day from logs or DB:
# SELECT COUNT(*) FROM jobs WHERE created_at > NOW() - INTERVAL 1 DAY;
```

Reference: [Laravel 13 — Queues: Driver Notes and Prerequisites](https://laravel.com/docs/13.x/queues#driver-prerequisites)

---


## after_commit: true — Wait for DB Transaction Before Dispatching

**Impact: CRITICAL (Without this, queued jobs reference rows that don't exist yet; jobs fail with ModelNotFoundException at random)**

When you dispatch a job inside a database transaction, the job can run on a worker **before the transaction commits**. The worker then tries to fetch the row by ID and gets nothing — `ModelNotFoundException`. The bug shows up intermittently in production and is maddening to debug.

`after_commit: true` tells Laravel to defer dispatch until the *outermost* transaction commits. Set it once in `config/queue.php` and you eliminate an entire class of race condition.

## The bug

```php
// ❌ Without after_commit — race condition

DB::transaction(function () use ($request) {
    $order = Order::create($request->validated());

    // Dispatched IMMEDIATELY — before the transaction commits.
    // The worker can pop and run this job in <1ms.
    ProcessOrder::dispatch($order->id);
});

// ProcessOrder::handle():
public function handle(): void
{
    $order = Order::findOrFail($this->orderId);   // ← may throw ModelNotFoundException
    // …
}
```

**What happens:**
1. Transaction begins
2. `Order::create(...)` runs inside the transaction (visible only within it)
3. `ProcessOrder::dispatch($order->id)` pushes to Redis with the new ID
4. Redis worker pops the job ~5ms later
5. Worker calls `findOrFail($orderId)` — the row isn't visible yet (still inside the controller's transaction)
6. `ModelNotFoundException` → job retries → may succeed by then, or burn all attempts

## Correct — configure once

```php
// ✅ config/queue.php
'connections' => [
    'redis' => [
        'driver' => 'redis',
        // …
        'after_commit' => true,   // ← every job on this connection waits for commit
    ],
    'database' => [
        'driver' => 'database',
        // …
        'after_commit' => true,
    ],
],
```

After this, the same controller code works correctly — the dispatch is queued until the transaction commits, then handed to the worker.

## Per-dispatch override

If you ever genuinely need to dispatch *before* commit (rare — usually a sign you should restructure), use:

```php
// ✅ Explicit override when you really want it
ProcessOrder::dispatch($order->id)->beforeCommit();
```

And the inverse, if `after_commit` is off globally but you want one safe dispatch:

```php
ProcessOrder::dispatch($order->id)->afterCommit();
```

## Why it matters even more with the `database` driver

The `database` queue driver writes the job row in the SAME database as your application — so it's caught in the same transaction. With `after_commit: false`, the job row is part of the rollback if the transaction fails — the dispatch silently disappears. `after_commit: true` ensures the job row is written *after* the commit, where it lives independently and is reliably picked up.

## Detection

```bash
# Check current config
grep -nE "'after_commit'" config/queue.php

# Find dispatches inside DB transactions that may rely on the row existing
grep -rEnB1 'dispatch\(' --include='*.php' app/Http/Controllers/ app/Actions/ app/Services/ \
  | grep -E 'DB::transaction|->transaction\(' | head
```

For new applications, **set `after_commit: true` from day one in every connection** in `config/queue.php`. It costs nothing and prevents a recurring class of bug.

Reference: [Laravel 13 — Queues: Jobs and Database Transactions](https://laravel.com/docs/13.x/queues#jobs-and-database-transactions)

---


## Failed-Job Storage and Retention

**Impact: HIGH (Failed jobs are your last line of evidence; lose them and you lose the incident)**

When a job has burned all `$tries`, Laravel writes a row to the `failed_jobs` table (or the configured `failed.driver`). This is the *only* persistent record of what went wrong. Without it, you're blind during incidents. Without retention/cleanup, the table grows unbounded.

Three things need to be right:

1. **Storage configured** — `failed_jobs` table exists (new apps create it in `0001_01_01_000002_create_jobs_table.php`; older apps run `php artisan make:queue-failed-table`) or DynamoDB driver is configured for Vapor/serverless
2. **Retention policy** — `queue:prune-failed` scheduled (database and file drivers), OR exported to long-term storage (Sentry, Datadog) and pruned; DynamoDB uses TTL instead
3. **Alerting** — somebody sees the failures (alert when `failed_jobs` count grows; don't rely on logs alone)

## Incorrect — common misses

```php
// ❌ The failed_jobs table doesn't exist
// (the default jobs migration was deleted, or the app predates it)
// $ grep -l "failed_jobs" database/migrations/*.php
// → nothing
// Result: recording the failure throws a database error; nothing to inspect or retry.

// ❌ DynamoDB driver configured without the table actually existing
// config/queue.php:
'failed' => [
    'driver' => env('QUEUE_FAILED_DRIVER', 'dynamodb'),
    // …
    'table' => 'failed_jobs',
],
// → DynamoDB table 'failed_jobs' was never created in the AWS account.
// Failures silently dropped.

// ❌ Table grows forever
// failed_jobs has 4.2 million rows from 18 months. Nobody noticed.
// The table now slows DB backups; nobody dares prune it manually.
```

## Correct

### Storage — database driver (default)

The default driver is `database-uuids` (`QUEUE_FAILED_DRIVER`, see `config/queue.php`). New Laravel apps already create the table in `database/migrations/0001_01_01_000002_create_jobs_table.php`, next to `jobs` and `job_batches`.

```bash
# Table missing? Generate the migration, then run it
php artisan make:queue-failed-table
php artisan migrate
```

The table it creates:
```php
Schema::create('failed_jobs', function (Blueprint $table) {
    $table->id();
    $table->string('uuid')->unique();
    $table->string('connection');
    $table->string('queue');
    $table->longText('payload');
    $table->longText('exception');
    $table->timestamp('failed_at')->useCurrent();

    $table->index(['connection', 'queue', 'failed_at']);
});
```

### Storage — DynamoDB driver (Vapor / serverless)

```php
// config/queue.php
'failed' => [
    'driver' => env('QUEUE_FAILED_DRIVER', 'dynamodb'),
    'key' => env('AWS_ACCESS_KEY_ID'),
    'secret' => env('AWS_SECRET_ACCESS_KEY'),
    'region' => env('AWS_DEFAULT_REGION', 'us-east-1'),
    'table' => 'failed_jobs',
],
```

Then create the DynamoDB table:

```bash
aws dynamodb create-table \
  --table-name failed_jobs \
  --attribute-definitions AttributeName=application,AttributeType=S AttributeName=uuid,AttributeType=S \
  --key-schema AttributeName=application,KeyType=HASH AttributeName=uuid,KeyType=RANGE \
  --provisioned-throughput ReadCapacityUnits=5,WriteCapacityUnits=5
```

### Retention — schedule pruning

```php
// routes/console.php
use Illuminate\Support\Facades\Schedule;

Schedule::command('queue:prune-failed --hours=720')  // 30 days (default without --hours: 24)
    ->daily();
```

Pruning and TTL delete failed jobs for good, with their payload and exception: keep them as long as you may need to retry or investigate, and export any you still need first.

`queue:prune-failed` works on the `database`, `database-uuids` and `file` failed-job stores. It does **not** support DynamoDB — the command exits with "does not support pruning". On DynamoDB, Laravel writes an `expires_at` attribute (failure time + 7 days) on every record — turn on DynamoDB TTL for that attribute so old records expire:

```bash
aws dynamodb update-time-to-live \
  --table-name failed_jobs \
  --time-to-live-specification "Enabled=true, AttributeName=expires_at"
```

### Alerting — surface the failures

A `failed_jobs` row sitting in the table that nobody sees is debt. Wire alerts:

```php
// app/Providers/AppServiceProvider.php
use Illuminate\Queue\Events\JobFailed;
use Illuminate\Support\Facades\Event;

public function boot(): void
{
    Event::listen(function (JobFailed $event) {
        // Send to Sentry / Bugsnag / paging system
        report($event->exception);
        // Or: Slack / email a daily digest from a scheduled command
    });
}
```

Alternatively, schedule a daily check that fails the build if `failed_jobs` grew unexpectedly:

```bash
# In a CI cron or healthcheck:
COUNT=$(php artisan tinker --execute='echo DB::table("failed_jobs")->count();')
if [ "$COUNT" -gt 100 ]; then
  echo "ALERT: failed_jobs has $COUNT rows"; exit 1
fi
```

## Detection

```bash
# Failed-jobs storage configured? (the driver only: the full block can hold DynamoDB keys)
php artisan tinker --execute='echo config("queue.failed.driver");'

# failed_jobs migration present? (default jobs migration or make:queue-failed-table)
grep -l "failed_jobs" database/migrations/*.php

# Is queue:prune-failed scheduled?
grep -rE 'queue:prune-failed' app/Console/ routes/console.php 2>/dev/null

# Current size (database driver)
php artisan tinker --execute='echo DB::table("failed_jobs")->count();'
```

Reference: [Laravel 13 — Queues: Dealing With Failed Jobs](https://laravel.com/docs/13.x/queues#dealing-with-failed-jobs) · [Laravel 13 — Queues: Pruning Failed Jobs](https://laravel.com/docs/13.x/queues#pruning-failed-jobs) · [Laravel 13 — Queues: Storing Failed Jobs in DynamoDB](https://laravel.com/docs/13.x/queues#storing-failed-jobs-in-dynamodb) · [Laravel 13 — Queues: Cleaning Up After Failed Jobs](https://laravel.com/docs/13.x/queues#cleaning-up-after-failed-jobs)

---


## implements ShouldQueue — The #1 Production Bug

**Impact: CRITICAL (Without ShouldQueue, the job runs synchronously inside the request — what was meant as 'queued' blocks HTTP)**

The single most common Laravel queue bug: a class that uses `Dispatchable` and looks like a job, but doesn't implement `ShouldQueue`. Without that one interface marker, `dispatch()` calls `handle()` **inline**, blocking whatever called it. The 800ms "queued" Stripe charge isn't queued — it's adding 800ms to the checkout request.

AI-generated job scaffolding sometimes drops the `implements ShouldQueue` or names a "service" class as if it were a job. Always verify.

## Incorrect

```php
// ❌ No ShouldQueue — looks queued, runs sync

namespace App\Jobs;

use Illuminate\Foundation\Queue\Queueable;

class SendWelcomeEmail
{
    use Queueable;   // includes Dispatchable, InteractsWithQueue, SerializesModels

    public function __construct(public readonly int $userId) {}

    public function handle(): void
    {
        $user = User::findOrFail($this->userId);
        Mail::to($user)->send(new WelcomeEmail($user));   // takes 600ms
    }
}

// Controller:
public function register(Request $request)
{
    $user = User::create($request->validated());

    SendWelcomeEmail::dispatch($user->id);   // ← runs SYNCHRONOUSLY (no ShouldQueue!)

    return response()->json(['user' => $user]);
}
```

**What happens:**
- `dispatch()` checks: does this class implement `ShouldQueue`? **No.**
- Laravel: "OK, calling `handle()` immediately."
- 600ms email send happens inside the HTTP request
- User sees a 600ms+ register endpoint

**Why this happens:**
- Job class scaffolded but `implements ShouldQueue` forgotten
- Copy-pasted from a "Dispatchable" helper trait example
- AI generated a class that looks like a job but isn't

## Correct

```php
// ✅ Implements ShouldQueue — actually queues

namespace App\Jobs;

use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Foundation\Queue\Queueable;

class SendWelcomeEmail implements ShouldQueue   // ← critical (php artisan make:job adds it)
{
    use Queueable;

    public function __construct(public readonly int $userId) {}

    public function handle(): void { /* ... */ }
}

// Controller — same code, now actually async
SendWelcomeEmail::dispatch($user->id);
```

## Sanity check during a code review

When you see `Queueable` (or `Dispatchable`) + `handle()`, immediately scan for `implements ShouldQueue`. If it's missing, that's the bug.

## The "dispatchSync intentionally" exception

Sometimes you genuinely want a job-style class to run sync — e.g., a complex orchestration you want to call from both controllers and queued contexts. Two acceptable patterns:

```php
// ✅ Always sync — don't pretend to be a job
final class CalculateInvoiceTotals  // no Dispatchable, no ShouldQueue
{
    public function __invoke(Invoice $invoice): Money { /* ... */ }
}
```

```php
// ✅ Sync OR queued, caller's choice — but the class IS a queued job
final class CalculateInvoiceTotals implements ShouldQueue { /* ... */ }

// To run sync from a controller:
CalculateInvoiceTotals::dispatchSync($invoice->id);
```

The bug is the *third* option — a class that *looks* like it queues but doesn't.

## Detection

```bash
# Find Queueable / Dispatchable classes missing ShouldQueue
for f in app/Jobs/*.php app/Jobs/**/*.php; do
  if grep -qE 'use (Dispatchable|Queueable)' "$f" && ! grep -q 'implements ShouldQueue\|implements .* ShouldQueue' "$f"; then
    echo "MISSING ShouldQueue: $f"
  fi
done

# PHPStan rule (custom): require classes in app/Jobs/ to implement ShouldQueue
# (file a custom rule in your phpstan.neon ignoreErrors → become an architectural constraint)
```

Reference: [Laravel 13 — Queues: Creating Jobs](https://laravel.com/docs/13.x/queues#creating-jobs)

---


## Models in Job Constructors — Know What SerializesModels Stores

**Impact: HIGH (Loaded relations come back unconstrained on the worker; deleted rows fail the job; unsaved changes are lost)**

Passing an Eloquent model to a queued job is the documented default — the `make:job` stub uses `Illuminate\Foundation\Queue\Queueable`, which already includes `SerializesModels`. The trait does **not** put the model's attributes on the queue. At dispatch it stores a model identifier: the **class, the primary key, the names of the loaded relations, and the connection**. On the worker it re-queries the row (on the write connection) and calls `loadMissing()` with those relation names.

What that means in practice:

- The worker sees the row **as it is in the database when the job runs** — not a stale copy. Unsaved changes made on the model before dispatch are gone.
- Every relation that was loaded at dispatch is **reloaded in full** on the worker. Constraints used when eager-loading (`load(['items' => fn ($q) => $q->where(...)])`) are **not** re-applied.
- If the row is deleted before the job runs, restoration throws `ModelNotFoundException` and the job fails (unless the job uses `#[DeleteWhenMissingModels]`).
- For a collection of models, the identifier holds the class and the list of keys; relations are **not** restored for models inside a collection.

## Incorrect

```php
// ❌ Relations loaded for the controller leak into the job

class SendOrderConfirmation implements ShouldQueue
{
    use Queueable;

    public function __construct(public Order $order) {}

    public function handle(): void
    {
        Mail::to($this->order->customer)->send(new OrderConfirmation($this->order));
    }
}

// Dispatch from a controller that had loaded a lot for its own page:
$order->load(['items', 'shipments', 'customer.addresses', 'auditLogs']);
SendOrderConfirmation::dispatch($order);
// → The worker re-queries the order AND reloads items, shipments,
//   customer.addresses and auditLogs in full — work the job never uses.
```

```php
// ❌ Relying on a constrained eager load surviving the queue

$invoice->load(['lines' => fn ($q) => $q->where('voided', false)]);
SendInvoice::dispatch($invoice);
// → On the worker `lines` is reloaded WITHOUT the where — voided lines appear.
```

```php
// ❌ Expecting unsaved changes to reach the worker

$order->status = 'confirmed';          // not saved
SendOrderConfirmation::dispatch($order);
// → The worker re-queries the row; status is whatever is in the database.
```

## Correct

```php
// ✅ Pass the model, but drop the relations; load what handle() needs

use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Foundation\Queue\Queueable;
use Illuminate\Queue\Attributes\WithoutRelations;

class SendOrderConfirmation implements ShouldQueue
{
    use Queueable;

    public function __construct(
        #[WithoutRelations]
        public Order $order,
    ) {}

    public function handle(): void
    {
        $this->order->loadMissing(['customer', 'items']);   // exactly what this job needs

        Mail::to($this->order->customer)->send(new OrderConfirmation($this->order));
    }
}

// Save first, then dispatch:
$order->update(['status' => 'confirmed']);
SendOrderConfirmation::dispatch($order);
```

```php
// ✅ #[WithoutRelations] on the class covers every model property

#[WithoutRelations]
class RebuildReport implements ShouldQueue
{
    use Queueable;

    public function __construct(
        public Report $report,
        public Customer $customer,
    ) {}
}
```

```php
// ✅ Option: pass the ID when you want the job to own the lookup
//    (e.g. the row may be deleted and that is not an error)

class ExpireQuote implements ShouldQueue
{
    use Queueable;

    public function __construct(public int $quoteId) {}

    public function handle(): void
    {
        $quote = Quote::find($this->quoteId);

        if ($quote === null) {
            return;   // already removed — nothing to do
        }

        $quote->expire();
    }
}
```

**Why it works:**
- `#[WithoutRelations]` (or `$model->withoutRelations()` in the constructor) keeps the worker from reloading relations it does not use
- `handle()` loads exactly the relations — and constraints — it needs
- Saving before dispatching means the database row, which the worker reads, already holds the change
- Passing an ID is a valid choice when the job should decide what a missing row means; it is not required for payload size, because a model is already stored as a key

## Choosing between the options

| Situation | Use |
|---|---|
| Job needs the model and nothing loaded with it | Model + `#[WithoutRelations]` |
| Job needs specific relations, possibly constrained | Model + `#[WithoutRelations]`, then `loadMissing()` / `load()` in `handle()` |
| Row may legitimately be gone when the job runs | `#[DeleteWhenMissingModels]` on the class, or pass the ID and `find()` |
| Many models | Pass a collection (keys only, no relations restored) or an array of IDs and `chunkById()` in `handle()` |

## Detection

```bash
# Job constructors that accept models (check each dispatch site for loaded relations)
grep -rEn 'public (readonly )?[A-Z][A-Za-z]+ \$[a-z]+' --include='*.php' app/Jobs/

# Job files that never use WithoutRelations
grep -rL 'WithoutRelations' --include='*.php' app/Jobs/
```

Reference: [Laravel 13 — Queues: Class Structure](https://laravel.com/docs/13.x/queues#class-structure) · [Laravel 13 — Queues: Queued Relationships](https://laravel.com/docs/13.x/queues#handling-relationships) · [Laravel 13 — Queues: Ignoring Missing Models](https://laravel.com/docs/13.x/queues#ignoring-missing-models)

---


## Idempotency — Safe to Re-run Without Duplicates

**Impact: CRITICAL (Without idempotency, retries duplicate payments, send double emails, and create phantom rows)**

A queued job CAN run more than once — not maybe, definitely. The worker process can crash mid-job (job released back to queue), the timeout can fire after the side effect succeeded (job tried again), Redis can reissue (rare but real). Every job that performs an external side effect (HTTP call to Stripe, email send, database insert with side effects) must be **idempotent**: safe to run N times with the same effect as 1.

## Three patterns for idempotency

### 1. State-check before action (cheapest)

```php
// ✅ Check before charging — if already paid, no-op

public function handle(StripeGateway $stripe): void
{
    $order = Order::findOrFail($this->orderId);

    if ($order->status === 'paid') {
        Log::info('Order already paid, skipping charge', ['order_id' => $order->id]);
        return;   // idempotent no-op
    }

    $charge = $stripe->charge($order);
    $order->markPaid($charge->id);
}
```

Works for jobs whose effect is reflected in a state field on the row.

### 2. Idempotency key sent to the upstream API

```php
// ✅ Stripe accepts Idempotency-Key headers — pass the same key for retries

public function handle(StripeGateway $stripe): void
{
    $order = Order::findOrFail($this->orderId);

    // Use a deterministic key per attempt — same value across retries of the same dispatch
    $idempotencyKey = sprintf('order:%d:charge', $order->id);

    $charge = $stripe->charges->create(
        [
            'amount'   => $order->total->cents(),
            'currency' => 'usd',
            'source'   => $order->payment_token,
        ],
        ['idempotency_key' => $idempotencyKey],     // ← critical
    );

    $order->update(['stripe_charge_id' => $charge->id, 'status' => 'paid']);
}
```

Stripe (and many APIs) deduplicate by idempotency key for 24 hours. Two retries of the same job → one real charge.

### 3. ShouldBeUnique — prevent dispatching duplicates in the first place

```php
// ✅ Reject dispatching while another instance is in flight

use Illuminate\Contracts\Queue\ShouldBeUnique;
use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Queue\Attributes\UniqueFor;

#[UniqueFor(3600)]   // lock expires after 1 hour (in case worker dies)
class UpdateSearchIndex implements ShouldQueue, ShouldBeUnique
{
    use Queueable;

    public function __construct(public readonly int $productId) {}

    public function uniqueId(): string
    {
        return (string) $this->productId;
    }

    public function handle(): void { /* … */ }
}

// Now:
UpdateSearchIndex::dispatch(123);    // queues
UpdateSearchIndex::dispatch(123);    // silently discarded (another in flight with same uniqueId)
```

Use `ShouldBeUnique` for jobs where it would be a waste (not a bug) to enqueue duplicates — search-index rebuilds, cache warmers, etc.

## Incorrect — common bugs

```php
// ❌ No idempotency on a payment job
public function handle(StripeGateway $stripe): void
{
    $order = Order::findOrFail($this->orderId);
    $charge = $stripe->charge($order);              // ← runs again on retry → duplicate charge
    $order->update(['stripe_charge_id' => $charge->id]);
}

// ❌ Idempotency key derived from time (changes per retry → no dedup)
$idempotencyKey = sprintf('order:%d:%d', $order->id, time());

// ❌ "Mark paid" before charging — looks like idempotency, but a crash mid-step corrupts state
$order->update(['status' => 'paid']);
$charge = $stripe->charge($order);   // crash here = order marked paid, never charged
```

## A practical rule of thumb

Before merging a job, ask:

> "If this job ran twice with the same constructor arguments, would the second run cause:
> (a) no extra effect ✓
> (b) a duplicate side effect ✗
> (c) a different error ✗"

If the answer is (b) or (c), the job needs an idempotency mechanism.

## What about `attempts()` checks?

```php
// ⚠️ This is a SMELL — not idempotency, just avoidance

public function handle(): void
{
    if ($this->attempts() > 1) {
        Log::warning('Skipping on retry');
        return;
    }
    $stripe->charge($order);
}
```

This makes the job give up rather than safely retry. It's worse than no retry handling at all because it masks the symptom. Use real idempotency.

## Detection

```bash
# Jobs hitting external APIs without idempotency keys
grep -rEnB1 '->charges->create|->payments->create|Stripe::|Http::post\(' --include='*.php' app/Jobs/

# Then check each for either:
#  - state-check before action (early return)
#  - idempotency_key in the request payload
#  - ShouldBeUnique on the class
```

Reference: [Laravel 13 — Queues: Unique Jobs](https://laravel.com/docs/13.x/queues#unique-jobs) · [Stripe — Idempotent Requests](https://docs.stripe.com/api/idempotent_requests) · Internal: cross-cuts with `code-slop`'s `defensive-missing-real` rule

---


## Constructor vs handle() — Keep the Constructor Pure

**Impact: HIGH (Constructor runs sync at dispatch; side effects there run inside the HTTP request)**

A common confusion: which code in a job class runs sync, and which runs on the worker?

| Method | Runs when | Runs where |
|---|---|---|
| **`__construct()`** | At `dispatch()` time | In the dispatching process (HTTP request) |
| `handle()` | When worker pops the job | In the queue worker process |
| `failed(Throwable $e)` | After all `$tries` exhausted | In the queue worker process |

Anything in `__construct()` happens **synchronously, inside the request that dispatches**. DB writes, HTTP calls, file I/O, slow computation — they all add to the request latency, defeating the point of queuing.

The constructor's job: **store primitive args for `handle()` to use.** Nothing else.

## Incorrect — DB writes in constructor

```php
// ❌ Constructor does work — adds latency to every dispatcher

class GenerateInvoicePdf implements ShouldQueue
{
    use Queueable;

    public readonly string $pdfUrl;

    public function __construct(public readonly int $invoiceId)
    {
        // ⚠️ This runs in the HTTP request, not the worker.
        $invoice = Invoice::findOrFail($invoiceId);
        $renderer = app(InvoiceRenderer::class);
        $this->pdfUrl = $renderer->render($invoice);   // ← 1.2 seconds!

        // ⚠️ Database write in the constructor — caught by transactions, etc.
        $invoice->update(['pdf_generated_at' => now()]);
    }

    public function handle(): void
    {
        // The actual "queued" work is now a one-liner; the heavy lifting already happened.
        Mail::to($invoice->user)->send(new InvoiceReady($this->pdfUrl));
    }
}
```

**Why it breaks:**
- The dispatching controller now waits 1.2 seconds for the PDF render
- If the dispatcher is in a DB transaction, the constructor's `update()` is too — race conditions and rollback weirdness
- "Why is checkout slow?" — answered 3 days later: the constructor of an "async" job

## Correct — constructor stores args, handle() does the work

```php
// ✅ Constructor: pure assignment. handle(): the actual work.

class GenerateInvoicePdf implements ShouldQueue
{
    use Queueable;

    public function __construct(public readonly int $invoiceId) {}

    public function handle(InvoiceRenderer $renderer): void
    {
        $invoice = Invoice::findOrFail($this->invoiceId);
        $pdfUrl = $renderer->render($invoice);
        $invoice->update(['pdf_generated_at' => now(), 'pdf_url' => $pdfUrl]);
        Mail::to($invoice->user)->send(new InvoiceReady($pdfUrl));
    }
}
```

**Why it works:**
- Dispatching takes microseconds (just enqueues the job ID)
- All the heavy work runs on the worker
- Dependencies (`InvoiceRenderer`) injected via `handle()` method signature — Laravel resolves from container at run time, not at dispatch

## What's OK in the constructor

- Assigning constructor arguments to properties (`public readonly` promotion in PHP 8+)
- Simple computed values from constructor arguments (e.g., calculating a string label from passed values)
- Setting `$this->onQueue('high')` for routing (rare; usually do at dispatch site instead)

What's NOT OK:
- `DB::*` queries
- `Http::*` calls
- `Mail::*`, `Storage::*`, anything that touches I/O
- `findOrFail` / Eloquent reads (defer to `handle()`)
- Heavy computation

## Dependency injection — `handle()` only

```php
// ✅ Inject services into handle(), not the constructor
public function handle(StripeGateway $stripe, OrderRepository $orders): void
{
    $order = $orders->findOrFail($this->orderId);
    $stripe->charge($order);
}
```

Laravel resolves `handle()` dependencies via the container at run time, on the worker. Injecting into the constructor doesn't work cleanly anyway — constructor args become part of the serialised payload, and you can't serialise a `StripeGateway` instance.

## Detection

```bash
# Find jobs whose constructor does more than property assignment
# (heuristic: constructor body > 3 lines is suspect)
for f in app/Jobs/*.php; do
  LINES=$(awk '/public function __construct/,/^[[:space:]]*\}/' "$f" | wc -l)
  if [ "$LINES" -gt 5 ]; then
    echo "SUSPECT (long constructor): $f"
  fi
done

# Find DB / HTTP / Mail calls inside __construct
grep -rEnB1 'public function __construct' --include='*.php' app/Jobs/ | \
  while read line; do
    f=$(echo "$line" | cut -d: -f1)
    awk '/public function __construct\(/,/^\s*\}/' "$f" | \
      grep -qE '(DB::|Http::|Mail::|Storage::|->find|->save|->update|->create)' && echo "SIDE EFFECT IN CTOR: $f"
  done
```

Reference: [Laravel 13 — Queues: Class Structure](https://laravel.com/docs/13.x/queues#class-structure) · [Laravel 13 — Queues: Dependency Injection](https://laravel.com/docs/13.x/queues#dependency-injection)

---


## #[DebounceFor] — Collapse Bursts of the Same Job

**Impact: MEDIUM (A job dispatched on every save runs once per save; a burst of 200 edits becomes 200 identical rebuilds)**

Some jobs only need the **latest** state: rebuild a search index entry, recalculate a report total, push a product to a sales channel. When they are dispatched from a model event or a busy endpoint, a burst of changes queues the same work many times. Each run is wasted except the last.

`#[DebounceFor(seconds)]` (Laravel 13) makes the job wait that many seconds after a dispatch. If the same job (same class and `debounceId()`) is dispatched again inside the window, the earlier one is removed from the queue and only the newest runs. Add `maxWait` so a job that keeps being re-dispatched still runs eventually.

## Incorrect

```php
// ❌ One rebuild per save

class Product extends Model
{
    protected static function booted(): void
    {
        static::saved(fn (Product $product) => RebuildProductIndex::dispatch($product->id));
    }
}

// A bulk price update saves the product 200 times in a minute
// → 200 RebuildProductIndex jobs, 199 of them pointless.
```

```php
// ❌ ShouldBeUnique used for "only the latest" — it keeps the FIRST dispatch
class RebuildProductIndex implements ShouldQueue, ShouldBeUnique
{
    // Later dispatches are dropped while the first is queued, so the job may
    // run before the last change is saved and index stale data.
}
```

## Correct

```php
// ✅ Only the latest dispatch per product runs, 30s after the last change

use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Foundation\Queue\Queueable;
use Illuminate\Queue\Attributes\DebounceFor;

#[DebounceFor(30, maxWait: 120)]   // run at most 120s after the first dispatch in a burst
class RebuildProductIndex implements ShouldQueue
{
    use Queueable;

    public function __construct(public int $productId) {}

    public function debounceId(): string
    {
        return (string) $this->productId;   // debounce per product, not across all products
    }

    public function handle(SearchIndex $index): void
    {
        $index->upsert(Product::findOrFail($this->productId));
    }
}
```

**Why it works:**
- Each dispatch inside the window replaces the previous one; the job runs once, with the latest data
- `debounceId()` scopes the debounce — without it, all products share one key and only one product would be rebuilt
- `maxWait` caps the delay when changes never stop

## Rules of use

- **Not with `ShouldBeUnique`.** They are mutually exclusive — dispatching a debounced job that implements `ShouldBeUnique` throws a `LogicException`.
- **Shared cache.** Debounce state lives in the cache. With several web servers or containers, all must use the same central cache store. Use `debounceVia()` to pick the store:

```php
use Illuminate\Contracts\Cache\Repository;
use Illuminate\Support\Facades\Cache;

public function debounceVia(): Repository
{
    return Cache::driver('redis');
}
```

- **Observable.** When a dispatch is superseded, Laravel fires `Illuminate\Queue\Events\JobDebounced` and removes the superseded job from the queue.
- **Choose unique vs debounce by which dispatch must win:** `ShouldBeUnique` keeps the first, `#[DebounceFor]` keeps the last.

## Detection

```bash
# Jobs dispatched from model events — candidates for debouncing
grep -rEn 'static::(saved|updated|created)\(.*::dispatch' --include='*.php' app/Models/

# Debounced jobs that also implement ShouldBeUnique (throws at dispatch)
grep -rl 'DebounceFor' --include='*.php' app/Jobs/ | xargs grep -l 'ShouldBeUnique'

# Debounced jobs without debounceId() (one key for every instance)
grep -rl 'DebounceFor' --include='*.php' app/Jobs/ | xargs grep -L 'function debounceId'
```

Reference: [Laravel 13 — Queues: Debounced Jobs](https://laravel.com/docs/13.x/queues#debounced-jobs) · [Laravel 13 — Queues: Unique Jobs](https://laravel.com/docs/13.x/queues#unique-jobs)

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

---


## failed(Throwable $e) — Handle Permanent Failures

**Impact: HIGH (Without failed(), permanent failures are silent; customers see orders stuck in 'pending')**

When a job exhausts all `$tries` (or hits `$maxExceptions`), Laravel writes the job to `failed_jobs` and stops. If you don't implement `failed(Throwable $e)`, that's the end of it — the side effect is incomplete, the row in your DB is in a half-state, the customer never finds out.

`failed()` is your hook for **terminal failure handling**: revert state, notify, refund, alert. Implement it for every job whose terminal failure has a meaningful response.

## Incorrect — no `failed()` handler

```php
// ❌ Job permanently fails; the order is left in 'pending' status forever

class ChargeOrder implements ShouldQueue
{
    use Queueable;

    public int $tries = 5;

    public function __construct(public readonly int $orderId) {}

    public function handle(StripeGateway $stripe): void
    {
        $order = Order::findOrFail($this->orderId);
        if ($order->status === 'paid') return;

        $charge = $stripe->charge($order);
        $order->markPaid($charge->id);
    }
    // No failed() method!
}

// What happens:
// 1. Stripe API down for 1 hour
// 2. All 5 attempts fail
// 3. Job written to failed_jobs
// 4. Order stays in 'pending' status indefinitely
// 5. Customer emails support 2 days later: "you charged me, why is my order still pending?"
//    (Actually you DIDN'T charge them — but no one knows because nothing surfaced)
```

## Correct — implement `failed()`

```php
// ✅ Terminal-failure handler reverts state and surfaces the problem

class ChargeOrder implements ShouldQueue
{
    use Queueable;

    public int $tries = 5;

    public function __construct(public readonly int $orderId) {}

    public function handle(StripeGateway $stripe): void { /* … as before */ }

    public function failed(Throwable $e): void
    {
        $order = Order::find($this->orderId);
        if (!$order) return;   // order deleted; nothing to do

        $order->markPaymentFailed($e->getMessage());

        // Surface to customer support / on-call
        report($e);   // → Sentry / Bugsnag

        // Notify customer of the problem (with a retry link or contact info)
        Mail::to($order->user)->send(new PaymentFailedNotification($order, $e));

        // Slack / paging — payment failures matter
        Notification::route('slack', config('app.alerts_webhook'))
            ->notify(new OrderPaymentFailed($order));
    }
}
```

**What `failed()` typically does:**

1. **Revert / update state** — mark the row as failed so downstream queries see the correct state
2. **Report the exception** — `report($e)` sends to Sentry / Bugsnag / Rollbar
3. **Notify users** — for user-facing failures (payment, signup), email or in-app notification
4. **Alert the team** — for high-stakes failures, Slack / PagerDuty / OpsGenie
5. **Optionally re-dispatch later** — for retries beyond the queue's policy (e.g., "try again tomorrow")

## What `failed()` should NOT do

- **Retry the same job** — that's what the queue's retry mechanism is for. If you need to retry differently, dispatch a *different* job (`RetryChargeOrder::dispatch(...)` next day).
- **Throw exceptions** — `failed()` shouldn't fail. Wrap in try/catch if any of its operations could throw.

## Per-job vs global failure listener

You can also wire a global `JobFailed` event listener (covered in [config-failed-storage](rules/config-failed-storage.md)) for cross-cutting concerns (Sentry reporting, metrics). The per-job `failed()` is for **job-specific** semantics (order-specific state revert).

Best practice: **both**.

- Global listener → reports to Sentry, increments a Prometheus counter, sends to Slack
- Per-job `failed()` → job-specific side-effect reversal (mark order as failed, refund the hold, etc.)

## Detection

```bash
# Jobs whose handle() touches external services but have no failed() method
for f in app/Jobs/*.php; do
  has_external=$(grep -qE 'Http::|Mail::|Stripe::|Notification::' "$f" && echo y || echo n)
  has_failed=$(grep -qE 'public function failed\b' "$f" && echo y || echo n)
  if [ "$has_external" = "y" ] && [ "$has_failed" = "n" ]; then
    echo "MISSING failed(): $f"
  fi
done
```

Reference: [Laravel 13 — Queues: Cleaning Up After Failed Jobs](https://laravel.com/docs/13.x/queues#cleaning-up-after-failed-jobs) · [Laravel 13 — Queues: Job Failed Event Listeners](https://laravel.com/docs/13.x/queues#failed-job-events)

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

Cross-references the [`code-slop`'s `defensive-missing-real`](../code-slop/rules/defensive-missing-real.md) rule.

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

---


## Supervisor Config — Don't Kill Mid-Job on Deploy

**Impact: HIGH (Wrong stopwaitsecs cuts jobs mid-execution on every deploy — corrupted state, duplicate charges)**

Laravel queue workers run forever. They need a process manager to start them, restart them if they crash, and stop them gracefully on deploy. **Supervisor** is the standard (also valid: systemd, Procfile on Heroku, Forge's UI which wraps Supervisor).

The most common production bug: **`stopwaitsecs` set too low.** When Supervisor sends SIGTERM on `php artisan queue:restart`, the worker finishes its current job before exiting. If Supervisor kills the worker (SIGKILL) before the job finishes, you get partial state — half-charged customer, half-imported CSV, exception logged but row not updated.

## Anatomy of a correct Supervisor config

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

**What each directive does:**

| Directive | Meaning | Critical to get right? |
|---|---|---|
| `command` | The worker invocation | **Yes** — see flags below |
| `numprocs` | Number of worker processes (parallel job slots) | Yes — undersized = backed-up queues |
| `autorestart=true` | If a worker crashes, restart it | Yes |
| `stopasgroup=true` + `killasgroup=true` | Stop all child processes too | Yes |
| `stopwaitsecs` | How long to wait for graceful shutdown before SIGKILL | **Critical** — must exceed your longest job's `$timeout` |
| `redirect_stderr` + `stdout_logfile` | Capture worker output | Useful for debugging |

## The `stopwaitsecs` trap

A job has `$timeout = 30`. The worker is running it. Deploy triggers `supervisorctl restart laravel-worker`. Supervisor sends SIGTERM:

- **`stopwaitsecs = 10`** ❌ — Supervisor waits 10s, then SIGKILL. Job is mid-charge. Customer charged, your DB not updated. Manual reconciliation tomorrow.
- **`stopwaitsecs = 3600`** ✅ — Supervisor waits up to an hour. Worker finishes its current 30s job, exits cleanly. Deploy proceeds.

**Rule:** `stopwaitsecs > max(jobs' $timeout values)` with healthy margin. **Default to 3600 (1 hour)** unless you have a specific reason otherwise. Idle workers exit immediately on SIGTERM; only busy ones wait.

## Worker command flags

```bash
php artisan queue:work redis \
    --queue=high,default,low \      # priority lanes (see scaling-multi-queue-priority)
    --sleep=3 \                     # how long to sleep when no jobs available
    --tries=3 \                     # default $tries unless job overrides
    --max-time=3600 \               # restart worker after 1h (combat memory leaks)
    --backoff=3                     # default backoff unless job overrides
```

The two most important flags for production:

- **`--max-time=3600`** — recycles the worker process every hour. PHP isn't great at long-running processes; recycling combats memory drift.
- **`--queue=high,default,low`** — pull from `high` first, then `default`, then `low`. Without this you have no priority lanes.

## Systemd alternative (modern servers)

If you don't want Supervisor, systemd works:

```ini
# /etc/systemd/system/laravel-worker@.service
[Unit]
Description=Laravel queue worker %i
After=redis.service mysql.service

[Service]
User=forge
Group=forge
Restart=always
RestartSec=5
ExecStart=/usr/bin/php /var/www/app/artisan queue:work redis --queue=high,default,low --sleep=3 --tries=3 --max-time=3600 --backoff=3
TimeoutStopSec=3600
KillMode=mixed

[Install]
WantedBy=multi-user.target
```

```bash
# Enable 8 workers
systemctl enable laravel-worker@{1..8}.service
systemctl start laravel-worker@{1..8}.service
```

Equivalent semantically; pick based on team familiarity.

## Avoiding the "jobs not running" mystery

Symptoms: dispatched jobs appear in `jobs` table / Redis but never run. Diagnosis order:

1. **Is the worker running?** `supervisorctl status laravel-worker:*`
2. **Is it pulling the right queue?** Check `--queue=` flag matches your `onQueue(...)` dispatches
3. **Is it pulling the right connection?** Check first arg to `queue:work` (e.g., `redis` vs `database`)
4. **Did you forget `queue:restart` after a deploy?** Workers boot the old code until restarted
5. **Did the worker crash?** Check `worker.log` and Supervisor's `autostartretries`

## Detection

```bash
# Find supervisor config files
find /etc/supervisor /etc/supervisord.d ~/supervisor 2>/dev/null -name '*laravel*' -o -name '*queue*'

# Validate stopwaitsecs is reasonable
grep -nH 'stopwaitsecs' /etc/supervisor/conf.d/*.conf 2>/dev/null \
  | awk -F= '{ if ($2 < 60) print "TOO LOW: " $0 }'

# On Forge: the worker config is in the panel under "Daemons"; verify Time Out is high enough.
```

Reference: [Laravel 13 — Queues: Supervisor Configuration](https://laravel.com/docs/13.x/queues#supervisor-configuration) · [Supervisor docs](http://supervisord.org/)

---


## Multi-Queue Priority Lanes — high/default/low

**Impact: HIGH (Without priority lanes, a flood of low-priority emails stalls SLA-critical payment jobs)**

By default, every Laravel job dispatches to the `default` queue. Every worker pulls from `default`. When a batch of 50,000 marketing emails hits at the same time as a payment-charge job, the payment waits behind the marketing emails.

**Priority lanes** fix this. Define multiple queues (`high`, `default`, `low`), tell each dispatch where to go, tell workers to drain in priority order. Payment charges land in `high`; marketing emails land in `low`; workers pull `high` first.

## The setup

### 1. Tell workers to drain in priority order

```bash
# Supervisor command
php artisan queue:work redis --queue=high,default,low --sleep=3 --tries=3 --max-time=3600
```

The `--queue=high,default,low` flag tells the worker: "always check `high` first; if empty, check `default`; if empty, check `low`." A single worker, multiple queues, strict priority.

### 2. Dispatch each job to the correct queue

```php
// SLA-critical: payments, password resets, real-time notifications
ChargeOrder::dispatch($order->id)->onQueue('high');

// Default: most user-facing async work
SendOrderConfirmation::dispatch($order->id);   // → 'default'

// Low-priority: bulk marketing, analytics, periodic recalculation
SendMarketingDigest::dispatch($user->id)->onQueue('low');
```

Or as a class default on the job:

```php
class ChargeOrder implements ShouldQueue
{
    use Queueable;

    public function __construct(public readonly int $orderId)
    {
        $this->onQueue('high');
    }
}
```

### 3. (Optional but recommended) Reserve dedicated workers for high-priority

If `high` is critical, run a dedicated set of workers that ONLY drain `high`:

```bash
# Supervisor program 1: high-priority workers (4 of them, always available for SLA work)
php artisan queue:work redis --queue=high --sleep=3 --tries=3 --max-time=3600
numprocs=4

# Supervisor program 2: general workers
php artisan queue:work redis --queue=high,default,low --sleep=3 --tries=3 --max-time=3600
numprocs=8
```

Why: even with priority order, a slow `low` job already in-flight on a worker delays the next `high` job that worker picks up. Dedicated `high`-only workers eliminate this.

## Incorrect

```php
// ❌ Everything on 'default' — no SLA differentiation

ChargeOrder::dispatch($order->id);             // default
SendMarketingDigest::dispatch($user->id);      // default
SendOrderConfirmation::dispatch($order->id);   // default
```

```bash
# ❌ Worker not pulling from priority queues
php artisan queue:work --queue=default

# All those marketing emails sitting in 'default' — they pile up alongside payment jobs.
```

## Queue naming — keep it simple

Don't over-engineer. The dominant pattern is **three lanes**:

| Lane | What goes here | Typical SLA |
|---|---|---|
| **`high`** | Payment, auth (password reset, MFA), real-time user-visible | < 5 seconds |
| **`default`** | Most async work (emails, notifications, exports) | < 30 seconds |
| **`low`** | Bulk operations (marketing emails, batch reports, periodic recalculation) | "When the queue is idle" |

Resist the urge to add `medium`, `urgent`, `payments-only`, `notifications`, `emails-marketing`, `emails-transactional`, `analytics`, etc. — five lanes is the most teams maintain without losing track. Three lanes is plenty.

## Horizon equivalent

If using Horizon (Redis only), the same three lanes are configured in `config/horizon.php`:

```php
'environments' => [
    'production' => [
        'supervisor-high' => [
            'queue' => ['high'],
            'balance' => 'simple',
            'processes' => 4,
            'timeout' => 60,
        ],
        'supervisor-rest' => [
            'queue' => ['default', 'low'],
            'balance' => false,           // strict order: default drains before low
            'minProcesses' => 2,          // with balance false: total processes
            'maxProcesses' => 12,
            'timeout' => 60,
        ],
    ],
],
```

Pick the balance strategy for what you need:

- `auto` (Horizon's default) scales processes **per queue** by load (`minProcesses` is per queue). It **ignores the queue order** — `['high', 'default', 'low']` under `auto` does not drain `high` first.
- `false` processes the queues strictly in the listed order, like `queue:work --queue=high,default,low`, and still scales the total between `minProcesses` and `maxProcesses`.
- `simple` splits a fixed `processes` count evenly across the queues, with no scaling.

For a real priority lane, give `high` its own supervisor (it always has its own workers) or use `balance => false`. See [`ops-horizon-when`](rules/ops-horizon-when.md) for when adopting Horizon makes sense.

## Detection

```bash
# Are there any onQueue() calls in the codebase?
grep -rEn "->onQueue\(" --include='*.php' app/ | head

# What queues are workers actually pulling from?
grep -nH '\--queue' /etc/supervisor/conf.d/*.conf supervisor*.conf 2>/dev/null

# Verify workers drain in priority order (high → default → low)
ps aux | grep 'queue:work'
```

If no `--queue=` flag, the worker pulls only `default`. If `onQueue()` calls exist but the worker doesn't list those queues, those jobs never run.

Reference: [Laravel 13 — Queues: Dispatching to a Particular Queue](https://laravel.com/docs/13.x/queues#customizing-the-queue-and-connection) · [Laravel 13 — Horizon: Balancing Strategies](https://laravel.com/docs/13.x/horizon#balancing-strategies) · [Laravel 13 — Horizon: Queue Priorities and Auto Balancing](https://laravel.com/docs/13.x/horizon#auto-queue-priorities)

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

---


## Bus::batch vs Bus::chain — Pick the Right One

**Impact: HIGH (Wrong choice means parallel work runs serial (slow) or sequential work runs in parallel (race conditions))**

When dispatching multiple related jobs, Laravel offers two APIs that look similar but behave very differently:

- **`Bus::chain([...])`** — strictly sequential. Each job runs only after the previous one succeeds. If any job fails, the rest are abandoned.
- **`Bus::batch([...])`** — parallel by default. All jobs queue immediately; workers pick them up concurrently. Tracks aggregate progress; offers `then`, `catch`, `finally` callbacks.

Picking the wrong one creates real bugs.

## Decision tree

| Scenario | Use |
|---|---|
| Step B depends on step A's side effects | `Bus::chain` (sequential, abort on failure) |
| Process 1000 items, order doesn't matter | `Bus::batch` (parallel) |
| Want a "done when all are done" callback | `Bus::batch` |
| Want a progress bar / status page | `Bus::batch` |
| Workflow with branching ("do A, then B and C in parallel, then D") | `Bus::chain` containing `Bus::batch` |
| One job's failure should NOT stop the others | `Bus::batch->allowFailures()` |
| One job's failure SHOULD stop everything after | `Bus::chain` |

## Bus::chain — strict sequence

```php
// ✅ Each step depends on the previous
use App\Jobs\OptimizePodcast;
use App\Jobs\ProcessPodcast;
use App\Jobs\ReleasePodcast;
use Illuminate\Support\Facades\Bus;

Bus::chain([
    new ProcessPodcast(podcastId: 42),     // step 1
    new OptimizePodcast(podcastId: 42),    // step 2 — runs only if step 1 succeeded
    new ReleasePodcast(podcastId: 42),     // step 3 — runs only if step 2 succeeded
])->dispatch();
```

If `ProcessPodcast` fails (all tries exhausted), `OptimizePodcast` and `ReleasePodcast` are never dispatched. The chain stops dead.

You can add `catch` to handle chain failure:

```php
Bus::chain([
    new ProcessPodcast(42),
    new OptimizePodcast(42),
    new ReleasePodcast(42),
])->catch(function (Throwable $e) {
    // Chain failed; clean up partial state
    Podcast::find(42)?->markProcessingFailed($e->getMessage());
})->dispatch();
```

## Bus::batch — parallel + aggregate tracking

```php
// ✅ Process 500 CSV rows in parallel, with progress callbacks
use App\Jobs\ImportCsvRow;
use Illuminate\Bus\Batch;
use Illuminate\Support\Facades\Bus;
use Throwable;

$batch = Bus::batch(
    Csv::rows($file)->map(fn ($row) => new ImportCsvRow($row))
)->name('CSV import — ' . $file->name)
 ->before(function (Batch $batch) {
    // Batch has been created, jobs not yet added
 })
 ->progress(function (Batch $batch) {
    // Called after each job completes
    broadcast(new BatchProgressUpdated($batch));
 })
 ->then(function (Batch $batch) {
    // All jobs succeeded
    Notification::send($user, new CsvImportComplete($batch->id));
 })
 ->catch(function (Batch $batch, Throwable $e) {
    // First job failure
    Log::error('CSV batch failed', ['batch_id' => $batch->id, 'error' => $e->getMessage()]);
 })
 ->finally(function (Batch $batch) {
    // Called once every job has run — succeeded or failed
    Storage::delete($file->path);
 })
 ->onQueue('imports')
 ->dispatch();

return ['batch_id' => $batch->id];   // give the user a way to poll progress
```

By default, **the first failure marks the batch as cancelled.** Jobs already queued still run unless they check `$this->batch()->cancelled()` or use the `SkipIfBatchCancelled` middleware, and `then` fires only when every job succeeded. Use `allowFailures()` to keep the batch from being cancelled (see [`bus-batch-failure-handling`](rules/bus-batch-failure-handling.md)).

## Mixing them — chain that contains batches

```php
// ✅ Step 1 (single), then step 2 (parallel batch), then step 3 (single)
Bus::chain([
    new FlushPodcastCache(42),
    Bus::batch([
        new ReleasePodcast(42, region: 'us-east'),
        new ReleasePodcast(42, region: 'eu-west'),
        new ReleasePodcast(42, region: 'ap-south'),
    ]),
    new NotifyPodcastReleased(42),
])->dispatch();
```

This runs:
1. `FlushPodcastCache` first
2. Then three `ReleasePodcast` jobs in parallel (batch waits for all to finish)
3. Then `NotifyPodcastReleased` after the batch completes

## Incorrect

```php
// ❌ Using chain when jobs are independent — slow

Bus::chain([
    new SendOrderConfirmation(1),   // independent
    new SendOrderConfirmation(2),   // independent
    new SendOrderConfirmation(3),   // independent
    // ... 100 more
])->dispatch();
// Result: 100 emails sent one at a time. The 100th waits ~5 minutes.
// Should have been Bus::batch — parallel.
```

```php
// ❌ Using batch when there's a dependency — race condition

Bus::batch([
    new CreateInvoice($orderId),   // creates invoice row
    new EmailInvoiceLink($orderId), // needs the invoice row to exist
])->dispatch();
// Race: EmailInvoiceLink may run before CreateInvoice finishes. Email links to a row
// that doesn't exist yet. Should have been Bus::chain.
```

## Detection

```bash
# Find Bus::chain with many jobs — likely should be Bus::batch
grep -rEnA20 'Bus::chain\(' --include='*.php' app/ \
  | awk '/Bus::chain/,/\)\->/{print}' | grep -c 'new '

# Find Bus::batch where dependency between jobs is implied by name
# (manual review — look at the job names in batch arrays)
grep -rEnA5 'Bus::batch\(' --include='*.php' app/ | head -30
```

Reference: [Laravel 13 — Queues: Job Chaining](https://laravel.com/docs/13.x/queues#job-chaining) · [Laravel 13 — Queues: Job Batching](https://laravel.com/docs/13.x/queues#job-batching)

---


## Batch Failure Handling — allowFailures() and Callbacks

**Impact: HIGH (A failure cancels the batch but queued jobs still run unless they check; then() never fires once any job has failed)**

`Bus::batch` has an opinion about failures: **by default, the first job failure marks the batch as cancelled.** Cancelling is only a flag. Jobs already on the queue are **still picked up and run** — they stop early only if they check `$this->batch()->cancelled()` or use the `SkipIfBatchCancelled` middleware.

`allowFailures()` turns that off: a failure no longer marks the batch cancelled. It does **not** change when the callbacks fire:

| Callback | Fires when |
|---|---|
| `then` | Every job in the batch has **succeeded** (`pendingJobs === 0`). A failed job stays counted as pending, so after any failure `then` does not fire — with or without `allowFailures()` — unless the failed job is retried and succeeds |
| `catch` | The **first** job failure — with or without `allowFailures()` |
| `allowFailures(fn)` | **Every** job failure (closure passed to `allowFailures`) |
| `finally` | Every job has run once, succeeded or failed (`pendingJobs - failedJobs === 0`) |
| `progress` | Each successful job (and each failure when `allowFailures()` is set) |

For a "process these 1000 CSV rows" batch where one row failing shouldn't stop the other 999, use `allowFailures()` and report in `finally`. For a "create these 3 resources" batch where if any fails the others are pointless, keep the default — and make the jobs skip once the batch is cancelled.

## Default: fail-fast (with jobs that actually stop)

```php
// ✅ Fail-fast: the first failure cancels the batch; the jobs skip once it is cancelled

use Illuminate\Bus\Batchable;
use Illuminate\Queue\Middleware\SkipIfBatchCancelled;

class ReserveInventory implements ShouldQueue
{
    use Batchable, Queueable;

    public function middleware(): array
    {
        return [new SkipIfBatchCancelled];   // without this, the job still runs after a cancel
    }

    public function handle(): void { /* … */ }
}

Bus::batch([
    new CreateOrderRecord($data),
    new ReserveInventory($data),
    new ChargePayment($data),
])->catch(function (Batch $batch, Throwable $e) {
    // First failure; the batch is now cancelled
    OrderFlow::rollback($data);
})->dispatch();
```

Jobs in a batch run in parallel, so `ChargePayment` may already be running when `ReserveInventory` fails. If the order matters, chain them instead (see [`bus-batch-vs-chain`](rules/bus-batch-vs-chain.md)).

## allowFailures(): keep going, report in `finally`

```php
// ✅ Resilient batch: one row failing doesn't stop the import

$batch = Bus::batch(
    $rows->map(fn ($row) => new ImportCsvRow($row))
)->name('CSV import')
 ->allowFailures(function (Batch $batch, Throwable $e) {
    Log::warning('CSV row failed', ['batch' => $batch->id, 'error' => $e->getMessage()]);
 })
 ->finally(function (Batch $batch) {
    // Runs once every row has run, even when some failed (then() would not)
    $succeeded = $batch->totalJobs - $batch->pendingJobs;
    $report = "Imported {$succeeded} / {$batch->totalJobs}; failed: {$batch->failedJobs}";
    Mail::to($user)->send(new CsvImportReport($report));
 })
 ->dispatch();
```

`allowFailures()` semantics:
- Failed jobs go to `failed_jobs` (same as a normal job failure); `queue:retry-batch {id}` retries them
- The batch is not marked cancelled, so the other jobs run normally
- `then` fires only if every job ends up succeeding; use `finally` for "the batch is done"
- `catch` still fires on the first failure; the `allowFailures(fn)` closure fires on each failure

## Querying batch state

For UI / monitoring:

```php
$batch = Bus::findBatch($batchId);

$batch->totalJobs;           // total count
$batch->pendingJobs;         // not yet succeeded (failed jobs stay counted here)
$batch->failedJobs;          // count of failures
$batch->processedJobs();     // totalJobs - pendingJobs = jobs that succeeded
$batch->progress();          // 0-100, based on processedJobs()
$batch->hasFailures();       // bool: failedJobs > 0
$batch->finished();          // bool: finished_at is set — only when every job succeeded
$batch->cancelled();         // bool: cancelled (by cancel() or a failure without allowFailures)
```

`finished()` and `progress() === 100` are never reached while any job is in `failed_jobs`. A progress page needs its own "done" test:

```php
// routes/web.php
Route::get('/batches/{id}/progress', function (string $id) {
    $batch = Bus::findBatch($id);
    abort_unless($batch, 404);

    return [
        'total' => $batch->totalJobs,
        'succeeded' => $batch->processedJobs(),
        'failed' => $batch->failedJobs,
        'progress' => $batch->progress(),
        'done' => $batch->pendingJobs - $batch->failedJobs === 0,   // every job has run once
        'cancelled' => $batch->cancelled(),
    ];
});
```

## Cancelling a batch

```php
// Marks the batch cancelled — queued jobs still run unless they check
Bus::findBatch($batchId)->cancel();

// In a job, check before starting work…
public function handle(): void
{
    if ($this->batch()->cancelled()) {
        return;
    }
    // do the work
}

// …or let the middleware do it
public function middleware(): array
{
    return [new SkipIfBatchCancelled];
}
```

Useful pattern: a user clicks "cancel import" on the progress page, you call `cancel()`, jobs see the cancelled state and exit early.

## Incorrect — common mistakes

```php
// ❌ Reporting in then() on a batch that allows failures
Bus::batch($jobs)
    ->allowFailures()
    ->then(function (Batch $batch) {
        // NEVER FIRES if even one job failed — the report is never sent
    })
    ->dispatch();
```

```php
// ❌ Expecting cancel() to stop the remaining jobs
Bus::findBatch($id)->cancel();
// Jobs without a cancelled() check or SkipIfBatchCancelled keep running to the end.
```

```php
// ❌ Forgetting allowFailures on a "best effort" batch whose jobs check cancelled()
Bus::batch($csvJobs)->dispatch();   // first failure → batch cancelled → remaining rows skip
// Customer reported one row failed, 5000 others never imported.
```

```php
// ❌ Trying to "retry the batch" by re-dispatching all jobs
// Use instead:
//   - #[Tries] / #[Backoff] on the individual jobs (each retries independently)
//   - php artisan queue:retry-batch {batch-id} to retry only the failed jobs
```

## Detection

```bash
# Batches: check each for its failure mode and which callback does the reporting
grep -rEnA10 'Bus::batch\(' --include='*.php' app/ | grep -E 'allowFailures|->then|->catch|->finally'

# Batchable jobs with no cancelled() check and no SkipIfBatchCancelled
for f in $(grep -rl 'use Batchable' --include='*.php' app/Jobs/); do
  grep -qE 'cancelled\(\)|SkipIfBatchCancelled' "$f" || echo "NO CANCEL CHECK: $f"
done
```

Reference: [Laravel 13 — Queues: Batch Failures](https://laravel.com/docs/13.x/queues#batch-failures) · [Laravel 13 — Queues: Cancelling Batches](https://laravel.com/docs/13.x/queues#cancelling-batches) · [Laravel 13 — Queues: Inspecting Batches](https://laravel.com/docs/13.x/queues#inspecting-batches)

---


## Chunking Large Datasets — Don't Dispatch One Job Per Row

**Impact: HIGH (Dispatching 100k jobs at once floods Redis, overwhelms workers, and starves SLA traffic)**

For "process 100k orders" or "send emails to all users", the naive approach is one job per record. With 100k jobs:

- Dispatch itself blocks for seconds (network round-trips to Redis)
- The queue fills with 100k entries; other jobs wait their turn
- Each job has overhead (~10-50ms even for trivial work) — totalling 16-80 minutes regardless of worker count
- Failed-jobs table can grow by tens of thousands of rows if a downstream service hiccups

**Chunk it.** Process N items per job. Dispatch fewer, larger jobs. Get a 10×-100× efficiency gain.

## Incorrect

```php
// ❌ One job per record at scale
$users = User::all();   // 100,000 rows loaded into memory
foreach ($users as $user) {
    SendMarketingEmail::dispatch($user->id);
}
// 100,000 dispatches; takes ~30s just to enqueue; queue worker overhead dominates
```

## Correct — chunk inside a Bus::batch

```php
// ✅ Chunk to 500 rows per job; ~200 batch jobs instead of 100k

use App\Jobs\SendMarketingEmailChunk;
use Illuminate\Support\Facades\Bus;

$batch = Bus::batch([])
    ->name('Marketing send — Q3 newsletter')
    ->allowFailures()
    ->then(function ($batch) use ($campaign) {
        $campaign->markComplete();
    })
    ->dispatch();

User::where('subscribed', true)
    ->select('id')
    ->chunkById(500, function ($chunkOfUsers) use ($batch) {
        $batch->add(new SendMarketingEmailChunk(
            userIds: $chunkOfUsers->pluck('id')->all()
        ));
    });
```

```php
// The chunk job processes its slice
class SendMarketingEmailChunk implements ShouldQueue
{
    use Queueable;

    /** @param int[] $userIds */
    public function __construct(public readonly array $userIds) {}

    public function handle(): void
    {
        User::whereIn('id', $this->userIds)
            ->select(['id', 'email', 'name'])
            ->chunkById(100, function ($users) {
                foreach ($users as $user) {
                    Mail::to($user)->send(new MarketingEmail($user));
                }
            });
    }
}
```

**Wins:**
- 200 batch jobs instead of 100,000 dispatches
- Each batch job processes 500 users in <30 seconds
- Total throughput: same; queue overhead: drastically reduced
- Batch progress tracking shows "180 / 200 chunks done" instead of "84,000 / 100,000"

## Chunk size — picking N

| Job characteristic | Chunk size |
|---|---|
| Lightweight (in-memory transformation) | 1000–5000 |
| External API per item (Stripe, etc.) | 50–200 |
| Email sends | 100–500 |
| DB writes per item | 200–1000 |
| Complex business logic per item | 25–100 |

Aim for **each chunk job running 10s–60s.** Shorter and queue overhead dominates; longer and you lose recoverability (a single failed item burns the whole chunk).

## chunkById vs cursor()

```php
// ✅ chunkById — most efficient for "iterate all rows"
User::query()->select('id')->chunkById(500, fn ($chunk) => /* ... */);

// ✅ cursor() — for streaming inside a chunk (one record at a time, low memory)
foreach (User::cursor() as $user) { /* ... */ }   // 100k records, ~10MB memory

// ❌ All() — loads everything into memory
foreach (User::all() as $user) { /* ... */ }      // 100k records, ~1.5GB memory
```

Pattern: use `chunkById` at the **dispatch** site to build the batch; use `chunkById` again inside the chunk job for memory efficiency processing those 500.

## Idempotency in chunk jobs

A chunk job may run twice (the queue's at-least-once guarantee). Make the chunk's effect idempotent:

```php
public function handle(): void
{
    User::whereIn('id', $this->userIds)
        ->whereDoesntHave('emailLogs', function ($q) {
            $q->where('campaign_id', $this->campaignId);
        })
        ->each(function ($user) {
            Mail::to($user)->send(new MarketingEmail($user));
            $user->emailLogs()->create([
                'campaign_id' => $this->campaignId,
                'sent_at' => now(),
            ]);
        });
}
```

The `whereDoesntHave` filter ensures the email is sent at most once per user per campaign, even if the chunk job retries.

## Pass keys for the chunk, query in `handle()`

```php
// ⚠️ Works, but the chunk job re-queries every model by key on the worker
//    (SerializesModels stores the class + keys; relations are not restored for collections)
new SendMarketingEmailChunk($users);

// ✅ Pass IDs — serialised as int[]; handle() runs one query with exactly the columns and filters it needs
new SendMarketingEmailChunk(userIds: $users->pluck('id')->all());
```

See [`design-pass-ids-not-models`](rules/design-pass-ids-not-models.md).

## Detection

```bash
# Suspicious patterns — foreach + dispatch
grep -rEnB1 -A2 'foreach\s*\(.*\$\w+\s+as\s+\$\w+\)' --include='*.php' app/ | \
  grep -B1 'dispatch\('
# Manual review: anything iterating > 100 records and dispatching one job each
```

Reference: [Laravel 13 — Queues: Adding Jobs to Batches](https://laravel.com/docs/13.x/queues#adding-jobs-to-batches) · [Laravel 13 — Eloquent: Chunking Results](https://laravel.com/docs/13.x/eloquent#chunking-results)

---


## Queue::fake / Bus::fake — Testing Dispatch Behaviour

**Impact: HIGH (Without queue faking, tests either hit real queues (slow, brittle) or skip queue assertions entirely)**

When testing code that dispatches jobs, you want to verify "this controller dispatches `ChargeOrder` with order ID 42" — not actually run the queue. Laravel provides two faking facades:

- **`Queue::fake()`** — intercepts `dispatch()` calls; assert on what was pushed
- **`Bus::fake()`** — intercepts `Bus::dispatch()`, `Bus::chain()`, `Bus::batch()`; assert on what was dispatched/chained/batched

For testing dispatched jobs from controllers/services, use `Queue::fake()`. For testing chains and batches, use `Bus::fake()`.

## Queue::fake — assert single job dispatches

```php
use App\Jobs\ChargeOrder;
use Illuminate\Support\Facades\Queue;

test('checkout dispatches the charge job', function () {
    Queue::fake();

    $order = Order::factory()->create();

    $this->postJson('/checkout', ['order_id' => $order->id])
        ->assertOk();

    // ✅ Assert ChargeOrder was dispatched at least once
    Queue::assertPushed(ChargeOrder::class);

    // ✅ Assert it was dispatched with specific args
    Queue::assertPushed(ChargeOrder::class, function (ChargeOrder $job) use ($order) {
        return $job->orderId === $order->id;
    });

    // ✅ Assert it was dispatched to the 'high' queue
    Queue::assertPushedOn('high', ChargeOrder::class);

    // ✅ Assert it was NOT pushed (negative case)
    Queue::assertNotPushed(RefundOrder::class);

    // ✅ Assert exactly N dispatches
    Queue::assertPushed(ChargeOrder::class, 1);   // exactly once
});
```

**`Queue::fake()` semantics:**
- After fake, `ChargeOrder::dispatch(...)` records a "push" event, does NOT actually queue or run
- Assertions read those records
- Job `handle()` is never called
- The controller / service code under test runs normally; only the dispatch is faked

## Bus::fake — for chains and batches

```php
use App\Jobs\ProcessPodcast;
use App\Jobs\OptimizePodcast;
use Illuminate\Support\Facades\Bus;

test('podcast workflow dispatches the right chain', function () {
    Bus::fake();

    $this->postJson('/podcasts', ['title' => 'Test'])
        ->assertOk();

    // ✅ Assert a chain was dispatched containing these jobs in order
    Bus::assertChained([
        ProcessPodcast::class,
        OptimizePodcast::class,
        ReleasePodcast::class,
    ]);

    // ✅ Assert specific batches
    Bus::assertBatched(function ($batch) {
        return $batch->jobs->count() === 3
            && $batch->name === 'CSV import';
    });

    // ✅ Single dispatches
    Bus::assertDispatched(SendNotification::class);
});
```

## When to use which

| Code under test dispatches… | Use |
|---|---|
| Plain `Job::dispatch(...)` | `Queue::fake()` |
| `dispatch(new Job(...))` (functional helper) | `Queue::fake()` OR `Bus::fake()` (both work) |
| `Bus::dispatch(...)` (facade) | `Bus::fake()` |
| `Bus::chain([...])` | `Bus::fake()` |
| `Bus::batch([...])` | `Bus::fake()` |

**Rule of thumb:** if the controller uses `Bus::*` anywhere, use `Bus::fake()`. Otherwise `Queue::fake()` is simpler.

## Fake only certain jobs

```php
// ✅ Fake some jobs, let others run normally
Queue::fake([
    ChargeOrder::class,            // intercept this one
    SendOrderConfirmation::class,  // and this one
    // Anything else dispatches normally (caution: could touch real queue in tests)
]);
```

Useful when:
- Most jobs should "actually run" via `Queue::push` in a sync driver for integration tests
- A specific job (e.g., one that hits Stripe) needs interception

## Testing the job's `handle()` directly

Sometimes you don't care about dispatch; you care about the job's logic. Test it directly:

```php
test('ChargeOrder marks the order paid', function () {
    Http::fake(['api.stripe.com/*' => Http::response(['id' => 'ch_123'])]);

    $order = Order::factory()->create(['status' => 'pending']);

    (new ChargeOrder($order->id))->handle(new StripeGateway());

    expect($order->fresh()->status)->toBe('paid');
    expect($order->fresh()->stripe_charge_id)->toBe('ch_123');
});
```

No `Queue::fake()` needed — you're calling `handle()` directly. This is the right level for testing the job's business logic.

## Testing `failed()`

```php
test('ChargeOrder marks order failed on permanent error', function () {
    Http::fake(['api.stripe.com/*' => Http::response(['error' => 'card_declined'], 402)]);

    $order = Order::factory()->create(['status' => 'pending']);
    $job = new ChargeOrder($order->id);

    // Run the failed handler with an exception
    $job->failed(new CardException('card_declined'));

    expect($order->fresh()->status)->toBe('payment_failed');
    Notification::assertSentTo($order->user, OrderPaymentFailed::class);
});
```

## Common bugs

```php
// ❌ Forgetting Queue::fake() — test actually hits the queue
test('checkout dispatches charge', function () {
    $this->postJson('/checkout', ['order_id' => 1]);
    // → ChargeOrder actually queued; the next worker picks it up; test may pass even if charge is wrong
});

// ❌ Asserting after running the test logic, but Queue::fake was set BEFORE
Queue::assertPushed(...);   // empty before any code runs

// ❌ Mixing Queue::fake and Bus::fake (only one wins; later overrides earlier)
Queue::fake();
Bus::fake();
// → Queue::fake is no longer effective; assertions on Queue::* will fail
```

## Detection

```bash
# Tests that dispatch jobs but don't fake the queue
grep -rEln 'dispatch\(' --include='*Test.php' --include='*.php' tests/ | while read f; do
  grep -qE 'Queue::fake|Bus::fake' "$f" || echo "NO FAKE: $f"
done

# Tests that fake but never assert (smoke tests, possibly OK but worth checking)
grep -rEln 'Queue::fake|Bus::fake' tests/ | while read f; do
  grep -qE 'Queue::assert|Bus::assert' "$f" || echo "FAKE WITHOUT ASSERT: $f"
done
```

Reference: [Laravel 13 — Queues: Testing](https://laravel.com/docs/13.x/queues#testing) · [Laravel 13 — Bus Mocking](https://laravel.com/docs/13.x/mocking#bus-fake)

---


## Scheduled Jobs — Schedule::job + withoutOverlapping

**Impact: HIGH (Scheduled tasks that run too long can pile up; long-running scheduled work should queue, not block scheduler)**

The Laravel scheduler is a single cron process that fires every minute and dispatches scheduled tasks. Two failure modes commonly bite:

1. **Long-running tasks run inline** — a 3-minute import scheduled `everyMinute()` overlaps itself; `withoutOverlapping()` is missing
2. **The scheduler itself blocks** — `Schedule::call(...)` runs the closure in the scheduler process, blocking the next tick

Both fix the same way: **dispatch long work to the queue, use `withoutOverlapping()` for safety.**

## Three scheduling APIs — choose carefully

```php
// app/Console/Kernel.php (Laravel 11+: routes/console.php)
use Illuminate\Support\Facades\Schedule;

// ❌ 1. Inline closure — runs in the scheduler process
Schedule::call(function () {
    Customer::all()->each(fn ($c) => recalculateLoyalty($c));   // 5 min of work
})->hourly();
// If this overruns the hour, the next tick is delayed. Bad.

// ✅ 2. Dispatch a queued job
Schedule::job(new RecalculateAllLoyalty)->hourly();
// → Job pushed to queue; worker picks it up; scheduler tick takes <1ms.

// ✅ 3. Artisan command (queued if the command queues a job)
Schedule::command('app:recalculate-loyalty')->hourly();
// Pattern: the command dispatches a job; tests both the command and the job.
```

**Use `Schedule::job(...)`** for any task that takes more than a few seconds. The scheduler hands off; the queue worker does the work.

## withoutOverlapping — prevent piled-up runs

```php
// ✅ Self-overlap prevention
Schedule::job(new GenerateDailyReport)
    ->dailyAt('02:00')
    ->withoutOverlapping(30);   // lock expires after 30 minutes (in case worker dies)
```

`withoutOverlapping()`:
- Acquires a mutex (via the configured cache) before running
- If another instance is already running, the new tick is skipped
- The mutex expires after the given minutes (default 24 hours — usually too long; set explicitly)

**Always set an explicit expiry.** If a worker dies mid-task without releasing the mutex, the next 24-hour expiry default means the task is skipped for a full day.

## Pattern: full setup for a scheduled batch

```php
// routes/console.php

use App\Jobs\NightlyOrderReconciliation;
use Illuminate\Support\Facades\Schedule;

Schedule::job(new NightlyOrderReconciliation, 'low')   // 2nd arg = queue (positional, not chained)
    ->dailyAt('03:00')
    ->withoutOverlapping(120)                          // 2-hour mutex; previous run done by then
    ->onFailure(fn () => Slack::alert('Nightly reconciliation failed to schedule'))
    ->onSuccess(fn () => Log::info('Nightly reconciliation scheduled'));
```

Each modifier:
- **`Schedule::job($job, $queue, $connection)`** — queue and connection are **positional args**, not chained methods. `Schedule::job(...)->onQueue(...)` does not exist and throws `BadMethodCallException`.
- `withoutOverlapping(120)` — prevent double-runs if one tick runs long
- `onFailure` / `onSuccess` — hooks for monitoring the *dispatch* (not the job's run)
- **Don't chain `runInBackground()` on `Schedule::job(...)`** — it's documented to apply only to `Schedule::command(...)` and `Schedule::exec(...)`. The job already queues, so backgrounding the dispatch tick is meaningless.

## Common bugs

```php
// ❌ Long closure in the scheduler — blocks subsequent ticks
Schedule::call(function () {
    Mail::to(User::all())->send(new WeeklyDigest);   // 6-min send loop
})->weekly();

// ❌ No overlap prevention on a frequently-running long job
Schedule::call(fn () => recalculateMetrics())->everyMinute();
// If recalculateMetrics() ever takes > 60s, it overlaps with itself.

// ❌ Heavy job dispatched without onQueue routing — competes with user traffic
Schedule::job(new MassivelyHeavyJob)->dailyAt('02:00');
// Goes to 'default'. Lands amid morning traffic if east-coast users wake up.

// ❌ Schedule::call() for what should be a job
Schedule::call(function () {
    foreach (Order::pending() as $order) {
        ChargeOrder::dispatch($order->id);
    }
})->everyMinute();
// Better:
Schedule::call(fn () =>
    Order::pending()->each(fn ($o) => ChargeOrder::dispatch($o->id))
)->everyMinute()->withoutOverlapping(5);
// Even better: the scheduler runs cheaply; the jobs queue and run in parallel.
```

## Running the scheduler

The scheduler needs a cron entry on the server:

```bash
# crontab -e
* * * * * cd /var/www/app && php artisan schedule:run >> /dev/null 2>&1
```

Or on Forge / Vapor: handled by the platform. Verify it's actually configured — a silent missing cron means no scheduled jobs ever run.

## Detection

```bash
# Find Schedule::call with long closures (closure-style scheduled tasks doing real work)
grep -rEnA10 'Schedule::call\(' --include='*.php' routes/console.php app/Console/

# Schedule::job without withoutOverlapping
# Note: `grep -L` doesn't work meaningfully on a pipe (operates on stdin as one stream).
# Use a per-file loop instead.
for f in routes/console.php $(find app/Console -name '*.php' 2>/dev/null); do
  [ -f "$f" ] || continue
  grep -qE 'Schedule::job\(' "$f" && ! grep -qE 'withoutOverlapping' "$f" \
    && echo "MISSING withoutOverlapping: $f"
done

# Verify cron is set on the server (manual)
crontab -l | grep schedule:run
```

Reference: [Laravel 13 — Task Scheduling: Defining Schedules](https://laravel.com/docs/13.x/scheduling#defining-schedules) · [Laravel 13 — Preventing Task Overlaps](https://laravel.com/docs/13.x/scheduling#preventing-task-overlaps)

---


## When to Adopt Horizon

**Impact: MEDIUM (Horizon helps on Redis at scale; on database queue or small apps, it adds complexity without payoff)**

[Laravel Horizon](https://laravel.com/docs/13.x/horizon) is a Redis-only queue dashboard + worker manager. It provides:

- A web dashboard showing queue throughput, wait times, recent jobs, failed jobs
- Auto-scaling workers (allocate processes between queues based on load)
- Metrics on job runtime, throughput, failure rate
- Monitoring of specific job types

Horizon **only works with Redis.** If you're on the `database` queue driver, Horizon isn't an option. If you're on `redis` but small (single worker, low throughput), Horizon is more setup than it earns back.

## When Horizon is worth adopting

Adopt Horizon when **all** of these are true:

- Queue driver is `redis` (Horizon requirement)
- Multiple worker servers OR many workers on one server (3+ workers makes the auto-balancing meaningful)
- You want a visible dashboard (current queue state, recent failures, throughput trends)
- Job-runtime metrics matter to your team
- You're comfortable maintaining a Horizon process alongside the workers

## When Horizon is overkill

Skip Horizon when:

- You're on the `database` queue driver (not supported)
- A single worker is enough (auto-balancing doesn't help)
- You don't need a dashboard (you trust Supervisor + `failed_jobs` + logs)
- The team doesn't want another moving part
- You're on Laravel Vapor (uses SQS, not Redis; Vapor has its own dashboard)

For most apps starting out: **don't adopt Horizon on day one.** Plain `queue:work` + Supervisor is enough. Adopt later when the dashboard or auto-balancing is concretely needed.

## Setup (if adopting)

```bash
composer require laravel/horizon
php artisan horizon:install
```

Configure `config/horizon.php`:

```php
'environments' => [
    'production' => [
        'supervisor-high' => [
            'queue' => ['high'],
            'balance' => 'simple',
            'processes' => 4,
            'timeout' => 60,
            'tries' => 3,
        ],
        'supervisor-default' => [
            'queue' => ['default', 'low'],
            'balance' => 'auto',          // scales per queue by load; no strict order between them
            'minProcesses' => 2,
            'maxProcesses' => 12,
            'timeout' => 60,
            'tries' => 3,
        ],
    ],
    'local' => [
        'supervisor-1' => [
            'queue' => ['high', 'default', 'low'],
            'balance' => 'simple',
            'processes' => 2,
            'timeout' => 60,
            'tries' => 1,
        ],
    ],
],
```

Run Horizon in production (replace `queue:work` Supervisor entries with a single Horizon entry):

```ini
[program:laravel-horizon]
process_name=%(program_name)s
command=php /var/www/app/artisan horizon
autostart=true
autorestart=true
user=forge
redirect_stderr=true
stdout_logfile=/var/www/app/storage/logs/horizon.log
stopwaitsecs=3600
```

Horizon spawns its own worker subprocesses based on the config. **Replace** plain `queue:work` Supervisor entries — don't run both.

## Balancing strategies

| Strategy | Behaviour | Use when |
|---|---|---|
| `auto` (default) | Scales processes per queue by workload (`autoScalingStrategy`: `time`, `size` or `log`) between `minProcesses` and `maxProcesses`. **Queue order is ignored** — `['high', 'default']` does not put `high` first | Variable load between queues |
| `simple` | Fixed `processes`, split evenly across the supervisor's queues; no scaling | Predictable load |
| `false` | Processes the queues **strictly in the order listed** (like `queue:work --queue=high,default`), still scaling the total between `minProcesses` and `maxProcesses` | Strict priority inside one supervisor |

For high/default/low lanes: give `high` its own supervisor (as above) so it always has workers, or use `balance => false` with the queues in priority order. Listing `high` first under `auto` does not prioritise it.

## Dashboard security

The dashboard lives at `/horizon`. By default it is reachable **only in the `local` environment**. In every other environment, access is decided by the `viewHorizon` gate in `app/Providers/HorizonServiceProvider.php` (published by `horizon:install`) — define who may see it there:

```php
// app/Providers/HorizonServiceProvider.php
protected function gate(): void
{
    Gate::define('viewHorizon', function (User $user) {
        return $user->is_admin;
    });
}
```

No other registration step is needed. If staging or production shows an empty "403" dashboard, the gate is doing its job — add the right users to it rather than loosening the environment check.

## Tags — for filtering in the dashboard

Tag jobs to filter them in the Horizon UI:

```php
class ChargeOrder implements ShouldQueue
{
    use Queueable;

    public function __construct(public readonly int $orderId) {}

    public function tags(): array
    {
        return ['order:' . $this->orderId, 'payment'];
    }

    public function handle(): void { /* ... */ }
}
```

Now in the Horizon dashboard, you can search for `order:42` and see every job related to that order.

## Detection

```bash
# Is Horizon installed?
grep -E 'laravel/horizon' composer.json

# If installed, is it actually running as the worker (not plain queue:work)?
grep -nH 'horizon\b' /etc/supervisor/conf.d/*.conf supervisor*.conf 2>/dev/null

# Horizon installed but never started → dashboards empty, workers don't run
# Plain queue:work running alongside Horizon → both compete; jobs run twice
```

Reference: [Laravel 13 — Horizon Introduction](https://laravel.com/docs/13.x/horizon) · [Laravel 13 — Horizon: Dashboard Authorization](https://laravel.com/docs/13.x/horizon#dashboard-authorization) · [Laravel 13 — Horizon: Balancing Strategies](https://laravel.com/docs/13.x/horizon#balancing-strategies) · [Laravel 13 — Horizon: Queue Priorities and Auto Balancing](https://laravel.com/docs/13.x/horizon#auto-queue-priorities)

---

