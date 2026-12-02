---
title: Change Settings With an App Factory, and Keep a Production-Like Test
impact: HIGH
impactDescription: Avoids tests that only pass because tests run with debug on and in-memory drivers
tags: laravel-rust, testing, configuration, app-debug, with-env, env-testing
---

## Change Settings With an App Factory, and Keep a Production-Like Test

**Impact: HIGH (Avoids tests that only pass because tests run with debug on and in-memory drivers)**

## Why It Matters

- **Per-test settings**: write an app factory and name it in the attribute: `#[laravel::test(app = app_in_euros)]` with `app::testing::configure().with_env("BILLING_CURRENCY", "eur").create()`. Never set `std::env` in a test: tests run in parallel and share the process
- **What tests change**: `src/testing.rs` overrides settings for every test, including `APP_DEBUG=true`, `CACHE_STORE=memory`, `QUEUE_CONNECTION=sync`, `MAIL_MAILER=log` and `SESSION_DRIVER=memory`. `.env.testing`, when present, is read instead of `.env`, "and the overrides in `src/testing.rs` still apply on top of it"
- **What that hides**: with debug on, error responses carry the real message, file and line. "When `APP_DEBUG=false`, Laravel replaces failure messages with `"Server Error"`", so an assertion on a 500's message passes in tests and fails in production
- **Keep one production-like test** per important error path, with `APP_DEBUG=false`, asserting what users really see
- **Tested on laravel-rust 0.1.4**: a status-less error's message matched in the default test app; with `APP_DEBUG=false` the body was `"Server Error"` and the same assertion failed

## Incorrect

```rust
use laravel::testing::prelude::*;

// ❌ Passes only because tests run with APP_DEBUG=true; production users see "Server Error"
#[laravel::test]
async fn a_double_booking_explains_itself(app: Application) {
    app.get("/bookings/9")
        .header("accept", "application/json")
        .await
        .assert_json_path("message", "This time slot is already booked");
}
```

## Correct

```rust
use laravel::testing::prelude::*;

fn production_like() -> Application {
    app::testing::configure().with_env("APP_DEBUG", "false").create()
}

// ✅ Asserts the status and the message users get, with debug off
#[laravel::test(app = production_like)]
async fn a_double_booking_explains_itself(app: Application) {
    app.get("/bookings/9")
        .header("accept", "application/json")
        .await
        .assert_conflict()
        .assert_json_path("message", "This time slot is already booked");
}

#[laravel::test(app = production_like)]
async fn failures_hide_internal_messages(app: Application) {
    app.get("/reports/broken")
        .header("accept", "application/json")
        .await
        .assert_internal_server_error()
        .assert_json_path("message", "Server Error");
}
```

## Why

- **Tests describe production**, not the debug build of it
- **Per-test configuration** without races between parallel tests

Reference: `<docs>/testing.md` (Test configuration, Per-test configuration) · `<docs>/errors.md` (Debug mode) · Internal: `http-error-assertions`
