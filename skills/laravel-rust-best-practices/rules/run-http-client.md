---
title: Treat HTTP Error Statuses as Errors, and Bound Every Outgoing Call
impact: HIGH
impactDescription: Prevents 500 responses from other services being handled as success, and slow APIs holding requests for 30 seconds or more
tags: laravel-rust, rust, http-client, timeouts, retries, ensure-successful, testing
---

## Treat HTTP Error Statuses as Errors, and Bound Every Outgoing Call

**Impact: HIGH (Prevents 500 responses from other services being handled as success, and slow APIs holding requests for 30 seconds or more)**

## Why It Matters

- **Error statuses are `Ok`**: "HTTP error statuses such as `404` or `500` still return `Ok(response)`; `?` fails only when the request could not be sent or timed out." Call `ensure_successful()` "to convert any non-2xx status into `Error::Status`"
- **Timeouts**: the defaults are 30 seconds per request and 10 seconds to connect. Set `.timeout(..)` to what the caller can afford. With retries, "each attempt uses its own timeout", so add `.total_timeout(..)` for the whole call
- **Retry only what is safe to repeat**: "Retrying resends the same HTTP request. Only retry idempotent operations or requests protected by an idempotency key"
- **Tests**: `client::fake()` intercepts requests made through `laravel::http::client`, and `.prevent_stray_requests()` fails any request you did not fake. Bind the fake to a variable: `let _ = client::fake()` drops it at once. "Third-party SDKs that create their own internal HTTP client bypass this fake"
- **Tested on laravel-rust 0.1.4**: a faked `500` with a JSON body came back as `Ok` with status 500; with `ensure_successful` (no retries) it was `Error::Status` with status 500, and the Correct `exchange_rate` returned that status error instead of the body

## Incorrect

```rust
use laravel::http::client;
use serde_json::Value;

// ❌ A 500 from the API is Ok: json() then fails on the error page, or parses an error body as data
pub async fn exchange_rate() -> laravel::Result<Value> {
    let rate: Value = client::get("https://api.example.com/rates/usd").await?.json()?;

    Ok(rate)
}
```

## Correct

```rust
use laravel::http::client::{self, Backoff};
use laravel::prelude::*;
use serde_json::Value;

// ✅ Bounded in time, retried with backoff (a GET is safe to repeat), and non-2xx is an error
pub async fn exchange_rate() -> laravel::Result<Value> {
    let rate: Value = client::get("https://api.example.com/rates/usd")
        .timeout(2.seconds())
        .retry(3, Backoff::exponential(200.milliseconds()))
        .total_timeout(5.seconds())
        .ensure_successful()
        .await?
        .json()?;

    Ok(rate)
}
```

## Why

- **Failures are failures**: a broken dependency surfaces as an error you handle, not as wrong data
- **Bounded latency**: a slow API cannot hold your request open indefinitely

Reference: `<docs>/http-client.md` (Error handling, Timeouts, Retries, Testing) · `<docs>/testing.md` (Fakes) · Internal: `run-background-vs-queue`, `http-errors-with-status`
