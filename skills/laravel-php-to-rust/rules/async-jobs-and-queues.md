---
title: Port Jobs to Queueable Structs, and Learn the New Failure Modes
impact: HIGH
impactDescription: Avoids jobs that are dropped silently, lost on rename, or never killed by their timeout
tags: laravel-rust, laravel-php, porting, queues, jobs, horizon, batches
---

## Port Jobs to Queueable Structs, and Learn the New Failure Modes

**Impact: HIGH (Avoids jobs that are dropped silently, lost on rename, or never killed by their timeout)**

## In Laravel PHP

```php
class ProcessPodcast implements ShouldQueue, ShouldBeUnique
{
    use Queueable;

    public $tries = 3;
    public $backoff = [10, 60];
    public $timeout = 120;

    public function __construct(public Podcast $podcast) {}

    public function handle(): void { /* ... */ }

    public function failed(Throwable $e): void { /* ... */ }
}

ProcessPodcast::dispatch($podcast)->onQueue('podcasts')->delay(now()->addMinutes(10));
Bus::chain([new A, new B])->dispatch();
```

## What Changes

- **A struct and an impl**: `#[derive(Queueable)] pub struct ProcessPodcast { .. }` and `#[job(queue = "podcasts", tries = 3, backoff = [10.seconds(), 1.minutes()], timeout = 2.minutes())] impl ProcessPodcast { async fn handle(self) -> laravel::Result<()> }`. `failed` is `async fn failed(self, error: &laravel::Error) -> laravel::Result<()>`
- **Dispatch**: `ProcessPodcast { podcast }.dispatch().await?`, with `.on_queue(..)`, `.delay(..)`, `.dispatch_sync()`. Chains and batches: `queue::chain((a, b))`, `queue::batch([..])`; their callbacks are `Queueable` structs, not closures
- **Deleted models drop the job quietly**: "If a model's row no longer exists when the job runs, the worker deletes the job without running it." It is logged at `info` level and reported as `MissingModels` on `JobProcessed`, but nothing reaches `failed_jobs`. Opt out with `fail_when_missing_models`
- **Renaming breaks queued jobs**: the payload stores the type path, so "If you rename or move the struct, jobs already sitting on the queue will fail to resolve". Pin it with `#[job(name = "..")]`
- **Transactions**: jobs dispatched inside `db::transaction` wait for the commit "and discards it if the transaction rolls back". `dispatch_sync` is the exception: "it executes immediately even inside an open database transaction"
- **Timeouts cancel only at `.await`**: blocking code keeps running and stalls the worker; move it to `task::spawn_blocking`. That frees the worker, but it does not stop the work: "Once a blocking closure starts running, it cannot be cancelled mid-flight", so after a timeout it keeps running, and a retry of the job, if it has tries left, can start while it does. Give the blocking call its own deadline, or make its side effects safe to repeat
- **No Horizon**: run `laravel queue:work --queue=high,default --concurrency=4` under systemd or Supervisor, and restart workers on every deploy ("workers keep running the binary they started with")
- **`ShouldBeUnique` is `#[job(unique)]`** (0.4.0): as in PHP, a dispatch while the same job is queued or running is ignored, and "The lock is released automatically once the job finishes or fails permanently." Since 0.5.0, awaiting the dispatch tells you: `Some(JobId)` when it was queued, `None` when it was skipped (`queue::bulk` gives `Vec<Option<JobId>>` and `queue::chain` an `Option<ChainDispatched>`), so code that stores or returns the ID handles `None`. Tested on laravel-rust 0.5.0 with `queue::fake()`: a second dispatch with the same `unique_id` returned `None`, and one for another record returned `Some`. `uniqueId()` becomes a method in the `#[job]` impl that returns any `Display` type, such as `fn unique_id(&self) -> i64 { self.post_id }`, and `$uniqueFor` becomes `#[job(unique_for = 1.hours())]`. The lock is a cache lock, so the web process and every worker need the same shared default store (`database` or `redis`), not `memory`. Jobs in a batch and `dispatch_sync` calls skip the check, and the docs show no counterpart to `ShouldBeUniqueUntilProcessing`. `#[job(debounce_for = ..)]` is the opposite choice: it keeps the **latest** dispatch
- **No `afterResponse`**: `task::background(..)` "starts immediately while your handler returns its response", so it may run before the response is sent, and it is not durable or retried. Dispatch a job when the work must survive a crash

## Incorrect

```rust
use laravel::queue::{Queueable, job};

use crate::models::Post;

// ❌ Ported from PHP: holding the model. If the post is deleted first, the job is dropped: an info log line, no failed job
#[derive(Queueable)]
pub struct NotifySubscribers {
    pub post: Post,
}

#[job]
impl NotifySubscribers {
    pub async fn handle(self) -> laravel::Result<()> {
        tracing::info!(post.id = self.post.id, "notifying subscribers");

        Ok(())
    }
}
```

## Correct

```rust
use laravel::queue::{Queueable, job};

use crate::models::Post;

// ✅ Fail loudly when the post is gone, pin the name, set retries and a timeout
#[derive(Queueable)]
pub struct NotifySubscribers {
    pub post: Post,
}

#[job(name = "notify-subscribers", tries = 3, timeout = 2.minutes(), fail_when_missing_models)]
impl NotifySubscribers {
    pub async fn handle(self) -> laravel::Result<()> {
        tracing::info!(post.id = self.post.id, "notifying subscribers");

        Ok(())
    }

    async fn failed(self, error: &laravel::Error) -> laravel::Result<()> {
        tracing::error!(%error, "notifying subscribers failed");

        Ok(())
    }
}
```

With `fail_when_missing_models`, a missing post fails the job with a `MissingModels` error, but "the failed job's `failed` hook does not run, since the worker can't load the job's models"; `failed` still runs for other errors. Dropping a job for a deleted record is often what you want (the docs' example: no reason to process a deleted podcast). Decide per job, and write the choice down.

## Why

- **Failures you can see**: a failed job lands in `failed_jobs` and `queue:failed`, instead of disappearing
- **Deploys do not orphan jobs**: a pinned name keeps queued payloads resolvable after a refactor

Reference: `<docs>/queues.md` (Unique jobs) · `<docs>/tasks.md` · `<docs>/workflows.md` · Internal: `async-events-and-scheduling`, `deploy-release-binary`
