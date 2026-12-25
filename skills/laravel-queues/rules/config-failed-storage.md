---
title: Failed-Job Storage and Retention
impact: HIGH
impactDescription: "Failed jobs are your last line of evidence; lose them and you lose the incident"
tags: config, failed-jobs, retention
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
