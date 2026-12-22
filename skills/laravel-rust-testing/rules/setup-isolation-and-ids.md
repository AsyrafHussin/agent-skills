---
title: Take the Application When a Test Touches the App, and Never Hard-Code IDs
impact: HIGH
impactDescription: Avoids tests that panic outside the application, and tests that pass on SQLite and fail on PostgreSQL or MySQL
tags: laravel-rust, testing, isolation, ids, parallel, database
---

## Take the Application When a Test Touches the App, and Never Hard-Code IDs

**Impact: HIGH (Avoids tests that panic outside the application, and tests that pass on SQLite and fail on PostgreSQL or MySQL)**

## Why It Matters

- **Two kinds of test**: "a test with no parameters runs as a lightweight unit test without booting an application". A test that uses models, factories, `laravel::config()` or the cache takes `app: Application` (or `_app` when it only needs the app to exist). An `async` test without it that calls a factory panics with `` `a model factory` can only be used inside the application ``
- **Isolation**: "Each test runs with isolated services, clock, and memoized values so concurrent tests never interfere", and "Cargo runs your tests in parallel". With `refresh_database()` (in the starter's `src/testing.rs`), each test's work on the default connection runs in a transaction that is never committed. Other connections are not isolated, and a separate process (a worker you start yourself) cannot see the test's rows
- **IDs keep counting**: "Auto-increment IDs keep counting from one test to the next" on PostgreSQL and MySQL. On a fresh, unseeded SQLite test database they restart at 1 in every test, so `"/posts/1"` passes locally and fails in CI. Use the IDs of the models the test created
- **Tables come from migrations**: "Create tables in migrations, not in tests. On MySQL, a statement like `CREATE TABLE` commits the transaction"
- **Test files in subfolders are not test targets on their own**: Cargo's auto-discovery makes a target of each `tests/*.rs` and `tests/<folder>/main.rs`, nothing deeper. `tests/jobs/receipt.rs` is compiled only if a target reaches it: a module declared from a discovered target (`mod receipt;` in `tests/jobs/main.rs`, or `#[path = "jobs/receipt.rs"] mod receipt;` in a `tests/*.rs` file), or an explicit `[[test]]` entry in `Cargo.toml` with that `path`. The shipped testing skill groups tests this way (declaring each file in `tests/<folder>/main.rs`); check that every test file is reached
- **The library is `app`**: `#[laravel::test]` builds the app with `app::testing::create`, so keep `[lib] name = "app"`
- **Tested on laravel-rust 0.5.0**: an `async` test without `Application` that called `User::factory()` panicked with the message above; on SQLite, parallel tests each saw IDs starting at 1; on PostgreSQL 18, two tests run one after another on the same database copy got consecutive IDs (their values depend on earlier runs on that copy), and the second test saw only its own row

## Incorrect

```rust
use app::models::{Post, User};
use laravel::testing::prelude::*;

// ❌ Hard-coded ID: passes on a fresh SQLite database (IDs restart per test), fails where IDs keep counting
#[laravel::test]
async fn the_first_post_page_loads(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;
    Post::factory().for_(Post::user, &user).create().await?;

    app.get("/posts/1").acting_as(&user).await.assert_ok();

    Ok(())
}
```

## Correct

```rust
use app::models::{Post, User};
use laravel::testing::prelude::*;

// ✅ The test uses the ID of the post it created
#[laravel::test]
async fn the_post_page_loads(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;
    let post = Post::factory().for_(Post::user, &user).create().await?;

    app.get(format!("/posts/{}", post.id)).acting_as(&user).await.assert_ok();

    Ok(())
}

// ✅ Pure logic: no application, a plain unit test
#[laravel::test]
fn slugs_are_lowercase() {
    assert_eq!("Hello World".to_lowercase().replace(' ', "-"), "hello-world");
}
```

## Why

- **Tests pass for the right reason** on every database engine
- **Fast unit tests** where no app is needed, isolated app tests where it is

Reference: `<docs>/testing.md` (Writing tests, Refreshing the database) · Internal: `setup-app-factories-and-config`
