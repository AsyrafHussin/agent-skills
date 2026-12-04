---
title: Await Every Database Assertion, and Assert the Changed Values
impact: HIGH
impactDescription: Prevents database assertions that never run, and checks that pass whether or not the change happened
tags: laravel-rust, testing, database, assertions, await
---

## Await Every Database Assertion, and Assert the Changed Values

**Impact: HIGH (Prevents database assertions that never run, and checks that pass whether or not the change happened)**

## Why It Matters

- **They are futures**: "Each one reads the table when you await it". Without `.await` the assertion never runs, and the test passes with only a warning (``unused `DatabaseAssertion` that must be used``). Treat that warning as an error
- **Assert the new value**: `assert_database_has("posts", json!({ "id": post.id }))` passes before and after an update. Include the changed column, and check the old value is gone with `assert_database_missing`
- **Models**: `assert_model_exists(&post)` and `assert_model_missing(&post)` check by primary key
- **Timestamps**: "Write dates and times in the database's own text format". A Rust `Timestamp`'s `to_string()` does not match what SQLite stores, so compare timestamps by loading the model instead
- **Other connections**: `.connection("reporting")` checks a non-default connection; only the default connection gets an isolated copy per test
- **Tested on laravel-rust 0.2.0**: the Incorrect test below passed, and the build printed the warning for the line without `.await`

## Incorrect

```rust
use app::models::{Post, User};
use laravel::testing::prelude::*;

// ❌ The first assertion never runs; the second passes whether or not the title changed
#[laravel::test]
async fn the_title_can_be_changed(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;
    let post = Post::factory().for_(Post::user, &user).create().await?;

    app.put(format!("/posts/{}", post.id)).acting_as(&user).form([("title", "New"), ("body", "b")]).await;

    app.assert_database_has("posts", json!({ "title": "New" }));
    app.assert_database_has("posts", json!({ "id": post.id })).await;

    Ok(())
}
```

## Correct

```rust
use app::models::{Post, User};
use laravel::testing::prelude::*;

// ✅ Awaited, with the new value present and the old one gone
#[laravel::test]
async fn the_title_can_be_changed(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;
    let post = Post::factory().for_(Post::user, &user).create().await?;

    app.put(format!("/posts/{}", post.id)).acting_as(&user).form([("title", "New"), ("body", "b")]).await.assert_redirect();

    app.assert_database_has("posts", json!({ "id": post.id, "title": "New" })).await;
    app.assert_database_missing("posts", json!({ "id": post.id, "title": post.title })).await;

    Ok(())
}
```

## Why

- **Every assertion runs**, and fails when the change did not happen
- **One look at the test** says what the request changed

Reference: `<docs>/testing.md` (Database assertions) · Internal: `http-authorization-matrix`
