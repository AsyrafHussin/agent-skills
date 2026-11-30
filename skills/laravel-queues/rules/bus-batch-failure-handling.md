---
title: Batch Failure Handling — allowFailures() and Callbacks
impact: HIGH
impactDescription: "A failure cancels the batch but queued jobs still run unless they check; then() never fires once any job has failed"
tags: bus, batching, failure-handling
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

Jobs in a batch run in parallel, so `ChargePayment` may already be running when `ReserveInventory` fails. If the order matters, chain them instead (see [`bus-batch-vs-chain`](bus-batch-vs-chain.md)).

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
