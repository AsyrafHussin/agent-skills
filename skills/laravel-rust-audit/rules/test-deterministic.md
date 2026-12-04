---
title: Do Not Hardcode IDs or Read the Real Clock
impact: MEDIUM
impactDescription: Stops tests that pass alone and fail in the full parallel run, or the other way round
tags: laravel-rust, audit, testing, factories, time, flaky-tests
---

## Do Not Hardcode IDs or Read the Real Clock

**Impact: MEDIUM (Stops tests that pass alone and fail in the full parallel run, or the other way round)**

## Why It Matters

- **IDs**: The docs warn: "Auto-increment IDs keep counting from one test to the next, because a rollback doesn't reset them." New apps default to PostgreSQL, where that holds. Tested on laravel-rust 0.2.0 with SQLite, two tests on the same database copy both got ID 1; on PostgreSQL 18, two tests on the same copy got IDs 1 and 2, so a test that requests `/posts/1` can pass locally on SQLite and fail in CI on PostgreSQL, depending on which tests ran before it
- **Time**: "Each test application maintains an isolated clock", and `app.travel(..)` moves it, but only for code that reads the time with `laravel::now()`. Code that calls `SystemTime::now()` or Jiff's `ZonedDateTime::now()` ignores travel, so its tests either sleep or never cover the expiry path
- **How to find it**: Grep `tests/` for URLs and JSON with literal IDs (`/1"`, `"id": 1`, `find(1)`), and `src/` for `SystemTime::now`, `ZonedDateTime::now`, `Instant::now` used for business rules. Grep `tests/` for `sleep`

## Incorrect

```rust
use app::models::{Post, User};
use laravel::testing::prelude::*;

#[laravel::test]
async fn the_post_page_loads(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;
    Post::factory().for_(Post::user, &user).create().await?;

    // ❌ Assumes this test's post got ID 1
    app.get("/posts/1").acting_as(&user).await.assert_ok();

    Ok(())
}
```

## Correct

```rust
use app::models::{Post, User};
use laravel::testing::prelude::*;

#[laravel::test]
async fn the_post_page_loads(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;
    let post = Post::factory().for_(Post::user, &user).create().await?;

    // ✅ Uses the ID the database actually assigned
    app.get(format!("/posts/{}", post.id)).acting_as(&user).await.assert_ok();

    Ok(())
}
```

For time, read it with `laravel::now()` in application code, then move the clock in the test with `app.travel(25.hours())`, `app.travel_to(..)` or `app.freeze_time()` instead of sleeping.

## Why

- **Order-independent**: The test passes whatever ran before it, in parallel or alone
- **Fast and complete**: Time travel covers expiry and scheduling paths without waiting

Reference: `<docs>/testing.md` (Refreshing the database, Time travel) · `<docs>/time.md` · Internal: `test-bind-fakes`
