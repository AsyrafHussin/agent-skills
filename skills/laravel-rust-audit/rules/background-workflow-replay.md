---
title: Keep Workflows Safe to Replay
impact: HIGH
impactDescription: Prevents workflows from taking different paths on replay or charging a customer twice
tags: laravel-rust, audit, workflows, idempotency, determinism, payments
---

## Keep Workflows Safe to Replay

**Impact: HIGH (Prevents workflows from taking different paths on replay or charging a customer twice)**

## Why It Matters

- **Risk**: A workflow's `handle` "replays from the top on every advance". Laravel enforces some rules, but not all of them. A database query or HTTP call outside a step fails the run, but an await that completes at once is not caught: a memory-cache write outside a step ran again on every advance (tested on laravel-rust 0.4.0). Read every await in `handle` that is not on `run`:
  - **Time and randomness outside a step**: the docs say to "read the current time and random values inside steps". `laravel::now()` in `handle` is a different value on each replay, so a branch on it can take a different path after a sleep
  - **Side effects without an idempotency key**: "If a worker crashes after a step completes external work but before Laravel records its result, the step will run again"
  - **Renamed steps**: renaming a step "executes it again under the new name" for runs already in flight
  - **Model fields**: they "reload on every advance", so a branch on a mutable column outside a step can change between advances
  - **Ignored HTTP status**: Laravel's HTTP client returns `Ok(response)` for `4xx` and `5xx`, so a step that ignores the response records a failed charge as done
- **Impact**: Double charges, double emails, or steps skipped for some runs and not others
- **How to find it**: For each `#[workflow]`, read `handle`: every value it branches on must come from the workflow's immutable fields (IDs, not model columns), a `run.step(..)` result, or a sleep or wait. Check each step that calls an external API for `ensure_successful()` and for `workflow::current_step().key()` sent as an idempotency key. In a diff, look for renamed step strings in workflows that can have runs in flight

## Incorrect

```rust
use laravel::http::client;
use laravel::queue::Queueable;
use laravel::time::ToSpan;
use laravel::workflow::{Run, workflow};
use serde_json::json;

#[derive(Queueable)]
pub struct Checkout {
    pub order_id: i64,
}

#[workflow]
impl Checkout {
    async fn handle(self, run: &Run) -> laravel::Result<()> {
        // ❌ Read on every replay, so the branch can change between advances
        if laravel::now().hour() >= 22 {
            run.sleep(10.hours()).await?;
        }

        run.step("charge card", self.charge_card()).await?;

        Ok(())
    }

    // ❌ A crash after the charge and before the result is recorded charges again
    async fn charge_card(&self) -> laravel::Result<()> {
        client::post("https://payments.example.com/charges")
            .json(json!({ "order_id": self.order_id }))
            .await?;

        Ok(())
    }
}
```

## Correct

```rust
use laravel::http::client;
use laravel::queue::Queueable;
use laravel::time::ToSpan;
use laravel::workflow::{self, Run, workflow};
use serde_json::json;

#[derive(Queueable)]
pub struct Checkout {
    pub order_id: i64,
}

#[workflow]
impl Checkout {
    async fn handle(self, run: &Run) -> laravel::Result<()> {
        // ✅ Recorded once, replayed with the same value
        let late = run.step("check hour", async { Ok(laravel::now().hour() >= 22) }).await?;

        if late {
            run.sleep(10.hours()).await?;
        }

        run.step("charge card", self.charge_card()).await?;

        Ok(())
    }

    // ✅ A failed charge fails the step; a retry sends the same key
    async fn charge_card(&self) -> laravel::Result<()> {
        let step = workflow::current_step();

        client::post("https://payments.example.com/charges")
            .header("Idempotency-Key", step.key())
            .json(json!({ "order_id": self.order_id }))
            .ensure_successful()
            .await?;

        Ok(())
    }
}
```

Both versions compile on laravel-rust 0.4.0; the difference only shows on replay and after a crash, which is why review has to catch it.

## Why

- **Same path every time**: Branches depend only on recorded values
- **One charge per run**: `step.key()` "combines the run ID and step name deterministically across retries", so a provider that honours idempotency keys charges a run once, however often the step retries. It does not protect against a second run for the same order
- **Failures are failures**: `ensure_successful()` turns a `4xx` or `5xx` into an error, so the step retries or fails instead of recording success
- **Renaming**: The docs say to avoid renaming steps with side effects. To rewrite the flow, introduce a new workflow struct and keep the old one until existing runs finish

Reference: `<docs>/workflows.md` (Rules for `handle`, Changing a workflow with runs in flight) · Internal: `background-declare-modules`
