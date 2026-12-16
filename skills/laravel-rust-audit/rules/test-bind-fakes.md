---
title: Bind Every Fake to a Variable
impact: MEDIUM
impactDescription: Stops tests from running real jobs, sending real mail and asserting nothing
tags: laravel-rust, audit, testing, fakes, queues, mail
---

## Bind Every Fake to a Variable

**Impact: MEDIUM (Stops tests from running real jobs, sending real mail and asserting nothing)**

## Why It Matters

- **Risk**: "Each `fake()` function returns a guard handle that stays active until dropped", so the docs say to bind it to a variable. In Rust, `let _ = queue::fake();` drops the guard on the same line, so the fake is gone before the code under test runs. Tests route jobs to the `sync` connection by default, so the real job runs instead
- **Impact**: Tests that hit real side effects (mail, HTTP calls, storage), pass for the wrong reason, and cannot assert what was dispatched
- **How to find it**: Grep `tests/` and `src/testing.rs` for `let _ = ` followed by `fake(`. `cargo clippy --all-targets -- -W clippy::let_underscore_must_use` flags them too

## Incorrect

```rust
use app::jobs::SendInvoice;
use laravel::{cache, queue};
use laravel::testing::prelude::*;

#[laravel::test]
async fn invoices_are_queued(_app: Application) -> laravel::Result<()> {
    // ❌ The fake is dropped here; the job below really runs
    let _ = queue::fake();

    SendInvoice { invoice_id: 1 }.dispatch().await?;

    assert_eq!(cache::get::<bool>("invoice:1:sent").await?, Some(true));

    Ok(())
}
```

Tested on laravel-rust 0.4.0: the job ran (its side effect is in the cache), and the test cannot call `assert_pushed`.

## Correct

```rust
use app::jobs::SendInvoice;
use laravel::{cache, queue};
use laravel::testing::prelude::*;

#[laravel::test]
async fn invoices_are_queued(_app: Application) -> laravel::Result<()> {
    // ✅ The guard lives until the end of the test
    let queue = queue::fake();

    SendInvoice { invoice_id: 2 }.dispatch().await?;

    queue.assert_pushed::<SendInvoice>();
    assert_eq!(cache::get::<bool>("invoice:2:sent").await?, None);

    Ok(())
}
```

## Why

- **The fake intercepts**: The job is recorded, not run, and the test asserts it
- **Same for the other fakes**: `mail::fake()`, `notification::fake()`, `event::fake()`, `client::fake()` and `workflow::fake()` all return guards. Bind each one, even when the test does not assert on it (`let _mail = mail::fake();`). Two differ: `storage::fake(..)?` stays active for the test even if its handle is dropped (call it before anything uses the disk), and `feature::fake(flag, value)` returns nothing

Reference: `<docs>/testing.md` (Fakes) · `<docs>/queues.md` (Testing) · Internal: `test-deterministic`
