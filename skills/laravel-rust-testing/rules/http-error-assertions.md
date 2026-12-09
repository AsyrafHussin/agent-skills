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
- **Messages**: tests run with `APP_DEBUG=true`, so a 5xx failure's message is visible in tests and hidden in production. For a request that expects JSON (such as an `api` route or `Accept: application/json`), the JSON error carries `"Server Error"` unless the error was raised for clients with `abort_with` (`setup-app-factories-and-config`), and keeps the message of a non-5xx error such as a `409` either way. With debug off, any other request, an Inertia visit included, gets an error page with the status's reason (`Service Unavailable`, `Conflict`), except a `403` page, which shows the message; on routes whose `HandleInertiaRequests::error_page` names a component, that text (the reason, or a `403`'s message) is the `error.message` prop of the Inertia page. With debug on, a 5xx error shows the debug page instead ("server failures in debug mode still display the debug page"), except to a request that expects JSON, which gets JSON with the real message
- **Tested on laravel-rust 0.3.0**: `assert_error::<BookingConflict>()` passed on a `500` for an error type without a status, and that error was reported; with `#[status(409)]` the response was `409` and nothing was reported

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

Reference: `<docs>/errors.md` (Errors with their own status, Reporting errors, Testing errors) · `<docs>/testing.md` (Testing errors) · Internal: `setup-app-factories-and-config`, `http-validation-assertions`
