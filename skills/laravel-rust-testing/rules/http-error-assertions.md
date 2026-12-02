---
title: Assert an Error's Status and Whether It Was Reported, Not Only Its Type
impact: HIGH
impactDescription: Catches expected outcomes that are really 500 server errors, and failures that go unreported
tags: laravel-rust, testing, errors, status, reporting
---

## Assert an Error's Status and Whether It Was Reported, Not Only Its Type

**Impact: HIGH (Catches expected outcomes that are really 500 server errors, and failures that go unreported)**

## Why It Matters

- **`assert_error::<T>()` checks the type only**: an error type without `#[derive(Status)]` is returned as a `500` and reported as a failure, and `assert_error::<BookingConflict>()` still passes
- **Status and reporting tell them apart**: expected outcomes have a non-5xx status, and "Laravel doesn't report them"; 5xx failures are reported. Assert both: the status (`assert_conflict()`, `assert_status(409)`) and `assert_nothing_reported()` (or `assert_reported::<T>()` for a failure you expect)
- **Messages**: tests run with `APP_DEBUG=true`, so a 500's message is visible in tests and hidden in production (`setup-app-factories-and-config`)
- **Tested on laravel-rust 0.1.4**: `assert_error::<BookingConflict>()` passed on a `500` for an error type without a status, and that error was reported; with `#[status(409)]` the response was `409` and nothing was reported

## Incorrect

```rust
use laravel::testing::prelude::*;

// ❌ Passes whether the booking conflict is a 409 or a reported 500
#[laravel::test]
async fn a_taken_slot_is_rejected(app: Application) {
    app.get("/bookings/9").header("accept", "application/json").await.assert_error::<app::errors::BookingConflict>();
}
```

## Correct

```rust
use laravel::testing::prelude::*;

// ✅ The status, the type, and that it is an expected outcome (not reported)
#[laravel::test]
async fn a_taken_slot_is_a_conflict(app: Application) {
    app.get("/bookings/9")
        .header("accept", "application/json")
        .await
        .assert_conflict()
        .assert_error::<app::errors::BookingConflict>()
        .assert_nothing_reported();
}
```

## Why

- **The test pins the contract**: the client gets a `409`, and the error tracker stays quiet
- **A regression to `500` fails the test**

Reference: `<docs>/errors.md` (Errors with their own status, Reporting errors, Testing errors) · `<docs>/testing.md` (Error assertions) · Internal: `setup-app-factories-and-config`, `http-validation-assertions`
