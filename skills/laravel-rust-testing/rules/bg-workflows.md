---
title: Drive Workflows to a Final State, and Stub Steps by Their Exact Name
impact: MEDIUM
impactDescription: Prevents workflow tests that pass while the run is stuck retrying, and stubs that silently run the real step
tags: laravel-rust, testing, workflows, steps, stubs, travel
---

## Drive Workflows to a Final State, and Stub Steps by Their Exact Name

**Impact: MEDIUM (Prevents workflow tests that pass while the run is stuck retrying, and stubs that silently run the real step)**

## Why It Matters

- **`app.workflow(..)`**: "starts a run and advances it until it completes or suspends". Move time with `app.travel(..)` and continue with `run.advance().await`; assert where it ends: `assert_completed()`, `assert_completed_with(..)`, `assert_failed()`, `assert_sleeping()`
- **A failing step retries**: by default a step gets three attempts in total, waiting 10 seconds and then 1 minute between them (the docs say "retried up to three times with backoffs of 10 seconds and 1 minute"), so after one failure the run is waiting to retry, not failed. A test that checks only side effects passes while the run is stuck
- **Stubs match by exact name**: `.with_step("charge card", value)` replaces that step. A name that does not match is ignored and the real step runs. "Stubbed steps record as completed with zero attempts". A step that never ran also has zero attempts, so pair `assert_step_tries("charge card", 0)` with `assert_step_ran("charge card")`
- **Was it started?** `workflow::fake()` records starts without running them
- **Tested on laravel-rust 0.4.0**: a stub named `"charge-card"` for a step named `"charge card"` was ignored and the real step ran before `app.workflow(..)` returned; a failing step left the run retrying until the test travelled past both backoffs

## Incorrect

```rust
use app::workflows::Checkout;
use laravel::testing::prelude::*;

// ❌ The stub name does not match the step ("charge card"), so the real charge runs; and no final state is asserted
#[laravel::test]
async fn checkout_charges_the_card(app: Application) {
    app.workflow(Checkout { order_id: 1 }).with_step("charge-card", "receipt-1".to_owned()).await;
}
```

## Correct

```rust
use app::workflows::Checkout;
use laravel::testing::prelude::*;

// ✅ The step ran as the stub (zero real attempts), the run sleeps, and after the sleep it completes with the stub's value
#[laravel::test]
async fn checkout_completes_after_three_days(app: Application) {
    let run = app.workflow(Checkout { order_id: 1 }).with_step("charge card", "receipt-1".to_owned()).await;

    run.assert_step_ran("charge card").assert_step_tries("charge card", 0).assert_sleeping();

    app.travel(3.days());

    run.advance().await.assert_completed_with("receipt-1");
}
```

## Why

- **The test proves where the run ended**, not just that something happened
- **A misnamed stub fails the test**, but only after the real step has run: `app.workflow(..)` advances the run before the assertions. When the step has real side effects (a card charge), also swap the service it calls (`fake-bind-before-use`)

Reference: `<docs>/workflows.md` (Running a workflow in a test, Retries and timeouts) · Internal: `time-travel`, `fake-bind-before-use`
