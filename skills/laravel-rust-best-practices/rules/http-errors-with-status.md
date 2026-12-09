---
title: Give Expected Errors a Status, and Keep 500 for Failures
impact: HIGH
impactDescription: Stops expected outcomes such as conflicts and missing records being reported as server errors and shown as "Server Error"
tags: laravel-rust, rust, errors, status, abort, thiserror
---

## Give Expected Errors a Status, and Keep 500 for Failures

**Impact: HIGH (Stops expected outcomes such as conflicts and missing records being reported as server errors and shown as "Server Error")**

## Why It Matters

- **Default is 500**: "Unless the error specifies a status code, Laravel responds with `500 Internal Server Error`." A domain error returned with `?` without a status is logged and reported as a failure, and with `APP_DEBUG=false` "Laravel replaces failure messages with `"Server Error"`", so the user never sees "This time slot is already booked"
- **The fix**: "derive `Status` and add `#[status(..)]`". Expected outcomes, "any non-`5xx` status", are not reported, and JSON responses include the error's message
- **Missing records**: `find_or_fail` and `first_or_fail` return `ModelNotFound`, which "carries a status of `404`"; on an `Option`, use `.or_abort(404)?`
- **Panics**: `.unwrap()` on request data "catches the panic, logs the file and line where it happened, and renders a `500`". Return an error instead
- **Tests hide the difference**: the test configuration runs with `APP_DEBUG=true`, so assert the status (`assert_status(409)`), not only the message
- **Tested on laravel-rust 0.3.0**: the error without `Status` returned `500`; with `#[status(409)]`, `409`

## Incorrect

```rust
use laravel::prelude::*;

// ❌ No status: a double booking is a 500 server error, reported and logged as a failure
#[derive(Debug, thiserror::Error)]
#[error("This time slot is already booked")]
pub struct BookingConflict;

pub async fn store(Params(slot): Params<u32>) -> laravel::Result<String> {
    if slot == 9 {
        return Err(BookingConflict.into());
    }

    Ok(format!("booked {slot}"))
}
```

## Correct

```rust
use laravel::errors::Status;
use laravel::prelude::*;

use crate::models::Post;

// ✅ The status travels with the error: a 409 with its message, not reported as a failure
#[derive(Debug, thiserror::Error, Status)]
#[error("This time slot is already booked")]
#[status(409)]
pub struct BookingConflict;

pub async fn store(Params(slot): Params<u32>) -> laravel::Result<String> {
    if slot == 9 {
        return Err(BookingConflict.into());
    }

    Ok(format!("booked {slot}"))
}

// ✅ A missing record is a 404, from find_or_fail or or_abort
pub async fn show(Params(id): Params<i64>) -> laravel::Result<Json<Post>> {
    Ok(Json(Post::find_or_fail(id).await?))
}

pub async fn latest() -> laravel::Result<Json<Post>> {
    let post = Post::query().order_by(Post::id.desc()).first().await?.or_abort(404)?;

    Ok(Json(post))
}
```

## Why

- **Users see the right message**: a conflict says so, with a `409`
- **Error reports mean bugs**: only real failures reach the logs and your error tracker

Reference: `<docs>/errors.md` (Errors with their own status, Aborting when a condition holds, Panics, Debug mode) · `<docs>/models.md` (Retrieving models) · `<docs>/testing.md` (Available assertions) · Internal: `http-input-structs`
