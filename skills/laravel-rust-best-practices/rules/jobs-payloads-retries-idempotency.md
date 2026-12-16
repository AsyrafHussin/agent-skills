---
title: Give Jobs Small Payloads, Explicit Retries and an Idempotent handle
impact: HIGH
impactDescription: Prevents jobs that fail permanently on the first error, charge twice on a retry, or break when the struct is renamed
tags: laravel-rust, rust, queues, jobs, retries, idempotency, payloads
---

## Give Jobs Small Payloads, Explicit Retries and an Idempotent handle

**Impact: HIGH (Prevents jobs that fail permanently on the first error, charge twice on a retry, or break when the struct is renamed)**

## Why It Matters

- **Retries are off by default**: "By default, a job that returns an error or panics is attempted once and not retried." Set `tries`, `backoff` and `timeout` (default 60 seconds) in `#[job(..)]`, or `retry_for` for a time window
- **Retries repeat `handle`**, and if a worker dies mid-job, "The interrupted run counts as one attempt", so `handle` must be safe to run twice: check state before acting, and pass an idempotency key to external APIs
- **Duplicate dispatches**: `#[job(unique)]` (0.4.0) ignores a dispatch while a job of that type is queued or running; add a `unique_id` method for one job per record, and use `unique_for = 1.hours()` to cap the lock. "Unique jobs rely on atomic cache locks, so all dispatchers and workers must share the same default cache store". It does not replace an idempotent `handle`: a retry still runs `handle` again, and "Jobs in batches and direct `dispatch_sync` calls bypass uniqueness"
- **Payloads**: "a job should carry plain data or models rather than database connections or open file handles". A model is stored as its primary key and reloaded before `handle`; "Relationships are not serialized". If the row is gone, "the worker deletes the job without running it" unless `fail_when_missing_models`
- **Payloads outlive deploys**: the stored name defaults to the type's path, so renaming or moving the struct breaks jobs already queued. Set `#[job(name = "..")]`, and give new fields `#[serde(default)]`
- **`failed`** runs after the last attempt for cleanup, and "receives a fresh instance deserialized from the stored payload"
- **Testing**: `queue::fake()` serializes each job, so payload problems fail the test; `app.job(job).await` runs one attempt and asserts on it
- **Tested on laravel-rust 0.4.0**: a `unique` job with a `unique_id` dispatched twice for one record and once for another was pushed twice, both with `queue::fake()` and on the `database` queue with the `database` cache store; running the Correct `PublishPost` twice left `published_at` as the first run set it

## Incorrect

```rust
use laravel::queue::{Queueable, job};

use crate::models::Post;

#[derive(Queueable)]
pub struct PublishPost {
    pub post: Post,
}

// ❌ One attempt only, a name tied to the module path, and a handle that repeats its side effect on a retry
#[job]
impl PublishPost {
    async fn handle(mut self) -> laravel::Result<()> {
        laravel::model::update!(self.post { published_at: laravel::now(), views += 1 }).await?;

        Ok(())
    }
}
```

## Correct

```rust
use laravel::queue::{Queueable, job};

use crate::models::Post;

#[derive(Queueable)]
pub struct PublishPost {
    pub post: Post,
}

// ✅ A stable name, retries with backoff, and a handle that does nothing the second time:
// one conditional UPDATE, so two runs cannot both publish (a bulk update skips model events)
#[job(name = "posts.publish", tries = 3, backoff = [10.seconds(), 1.minutes()], timeout = 30.seconds())]
impl PublishPost {
    async fn handle(self) -> laravel::Result<()> {
        let published = laravel::model::update!(
            Post::query().filter(Post::id.eq(self.post.id) & Post::published_at.is_null()) {
                published_at: laravel::now(),
            }
        )
        .await?;

        if published == 0 {
            tracing::info!(post.id = self.post.id, "already published");
        }

        Ok(())
    }

    async fn failed(self, error: &laravel::Error) -> laravel::Result<()> {
        tracing::error!(post.id = self.post.id, %error, "publishing failed");

        Ok(())
    }
}
```

## Why

- **Transient failures recover** on their own
- **Retries are harmless**, and queued jobs survive refactors and deploys

Reference: `<docs>/queues.md` (Retries and timeouts, Unique jobs, Models in jobs, Job names, Failed jobs, Testing) · Internal: `run-background-vs-queue`, `data-transactions`
