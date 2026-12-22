---
title: Return Errors Instead of Panicking or Dropping Them
impact: MEDIUM
impactDescription: Turns bad input into a proper response and stops failed writes from being reported as success
tags: laravel-rust, audit, errors, panics, unwrap, result, clippy
---

## Return Errors Instead of Panicking or Dropping Them

**Impact: MEDIUM (Turns bad input into a proper response and stops failed writes from being reported as success)**

## Why It Matters

- **Panics**: If a handler panics, the docs say Laravel catches the panic, logs the file and line where it happened, and renders a `500` response while it keeps serving other requests. The server survives, so this is not a crash, but `unwrap()` on user input turns a typo in a URL into a server error and fills the logs
- **Dropped results**: `let _ = create!(..).await;` throws away the `Result`. If the insert fails, the handler still redirects as if it worked. The default compiler and clippy settings say nothing about it
- **Writes retried after a lost connection (0.5.0 and later)**: "If Laravel loses the connection while running a query, it reconnects and tries the query once more. This applies to both reads and writes, except for cursors and queries inside a transaction." If the first run had committed, "the retry can apply it twice": an insert stores a second row or, with a unique index, fails with the unique violation, an error for a write that happened. A write that must happen once, such as an order or a payment, needs a unique key the server trusts (a provider ID, or a client idempotency key scoped to the user that stays the same across attempts) with a unique index, written so a repeat is a no-op: `insert_or_ignore`, or `first_or_create` with the user in the lookup. Catching `db::is_unique_violation` yourself works only outside a transaction, and a plain upsert is not "already done" because it overwrites the row. A transaction stops only Laravel's own retry, not a retry by the client, a job or the user. Apps upgraded from 0.4 that called `retry_on_lost_connection` no longer compile until the call is removed
- **How to find it**: The default `cargo clippy` reports neither. These lints do:

```bash
cargo clippy --all-targets -- -W clippy::unwrap_used -W clippy::expect_used -W clippy::let_underscore_must_use
```

  Then read each hit: an `unwrap()` on a value the code itself guarantees is fine; one on request data, a database row or an environment variable read in a handler is a candidate

## Incorrect

```rust
use laravel::model::create;
use laravel::prelude::*;

use crate::models::{Post, User};

#[laravel::query]
pub struct ReportQuery {
    #[default]
    pub year: String,
}

// ❌ ?year=abc panics and becomes a 500
pub async fn report(Query(query): Query<ReportQuery>) -> String {
    let year: i32 = query.year.parse().unwrap();

    format!("{year}")
}

#[laravel::input(fills = Post)]
#[validate(authenticated)]
pub struct NewPost {
    #[validate(required, max_length(255))]
    pub title: String,
    #[validate(required)]
    pub body: String,
}

// ❌ A failed insert still redirects as a success
pub async fn store(Authenticated(user): Authenticated<User>, Valid(input): Valid<NewPost>) -> Redirect {
    let _ = create!(Post { user_id: user.id, ..input }).await;

    Redirect::to("/")
}
```

Tested on laravel-rust 0.5.0: `?year=abc` returned `500`. `cargo build` and the default `cargo clippy` gave no warning for either function; the lints above flagged both.

## Correct

```rust
use laravel::model::create;
use laravel::prelude::*;

use crate::models::{Post, User};

// ✅ Typed and lenient: a bad value falls back to the default
#[laravel::query]
pub struct ReportQuery {
    #[default = 2026]
    #[validate(min_value(2000), max_value(2100))]
    pub year: i32,
}

pub async fn report(Query(query): Query<ReportQuery>) -> String {
    format!("{}", query.year)
}

#[laravel::input(fills = Post)]
#[validate(authenticated)]
pub struct NewPost {
    #[validate(required, max_length(255))]
    pub title: String,
    #[validate(required)]
    pub body: String,
}

// ✅ The error reaches Laravel's error handling and the user sees a failure
pub async fn store(Authenticated(user): Authenticated<User>, Valid(input): Valid<NewPost>) -> laravel::Result<Redirect> {
    create!(Post { user_id: user.id, ..input }).await?;

    Ok(Redirect::to("/"))
}
```

`?year=abc` now returns `200` with the default year.

## Why

- **Errors where they belong**: `?` sends failures through Laravel's error rendering and logging; the docs say to "return `Result` errors for failures you anticipate and reserve panics for bugs"
- **Severity**: A panic on input is Low or Hardening. A dropped `Result` on a write that matters (payments, permissions, audit logs) can be Medium or higher, graded by what the user believes happened

Reference: `<docs>/errors.md` (Panics) · `<docs>/requests.md` (Query string input) · `<docs>/database.md` (Handling errors) · `<docs>/queries.md` (Inserts) · `<docs>/models.md` (Finding or creating models) · Internal: `audit-recon`, `runtime-blocking-work`
