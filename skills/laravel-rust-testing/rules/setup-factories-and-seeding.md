---
title: Build Test Data With Factories, States Before count, and for_ for Parents
impact: MEDIUM
impactDescription: Avoids states that do not compile after count, stray parent rows, and tests that depend on shared seed data
tags: laravel-rust, testing, factories, states, seeding
---

## Build Test Data With Factories, States Before count, and for_ for Parents

**Impact: MEDIUM (Avoids states that do not compile after count, stray parent rows, and tests that depend on shared seed data)**

## Why It Matters

- **States before `count`**: "Always call custom factory state methods before `count` ... (so `User::factory().count(3).unverified()` will not compile)". States apply in order: "later states overriding earlier values"
- **Parents**: `for_(Post::user, &user)` attaches to an existing user, and "the definition's default `user: User::factory()` is skipped so no extra users are created". `recycle(&user)` reuses one model for every matching relationship
- **No `make`**: factories create rows; there is no unsaved `make()` in 0.2.0
- **Hooks**: `insert` "skips model hooks, events, and `after_creating` callbacks"; use `create` when the test relies on them
- **Fake values are fixed per test**: tests "seed the application's faker from the test's name", so values repeat across runs (and change when the test is renamed). `unique()` "only tracks values generated in memory, not existing rows"
- **Seeders**: prefer factories in each test; when a test needs the seed data, `app.seed(seeders::database).await` runs inside the test's transaction (both `seed` and `seed_once` "require `refresh_database`")

## Incorrect

```rust
use app::models::{Post, User};
use laravel::testing::prelude::*;

// ❌ Three posts, each creating its own extra user; and an assertion on the users table that is now wrong
#[laravel::test]
async fn a_user_sees_their_posts(app: Application) -> laravel::Result<()> {
    let _user = User::factory().create().await?;
    Post::factory().published().count(3).create().await?;

    app.assert_database_count("users", 1).await;

    Ok(())
}
```

## Correct

```rust
use app::models::{Post, User};
use laravel::testing::prelude::*;

// ✅ The posts belong to the user and are published; no stray users
#[laravel::test]
async fn published_posts_fixture_belongs_to_one_user(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;
    let posts = Post::factory().published().count(3).for_(Post::user, &user).create().await?;

    app.assert_database_count("users", 1).await;
    assert!(posts.iter().all(|post| post.user_id == user.id && post.published_at.is_some()));

    Ok(())
}
```

## Why

- **Each test states its own data**, so it reads on its own and does not break when shared seeds change
- **Counts are exact**: no rows the test did not mean to create

Reference: `<docs>/factories.md` (Factory states, Factory relationships, Recycling models, Fake data) · `<docs>/testing.md` (Seeding the database) · Internal: `setup-isolation-and-ids`
