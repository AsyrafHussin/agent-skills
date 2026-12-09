---
title: Filter by Related Rows With a Subquery, Not a List of IDs
impact: HIGH
impactDescription: Prevents queries that fail past 65,535 IDs, and two round trips that move every ID through the app
tags: laravel-rust, rust, postgresql, subqueries, exists, is-in, queries
---

## Filter by Related Rows With a Subquery, Not a List of IDs

**Impact: HIGH (Prevents queries that fail past 65,535 IDs, and two round trips that move every ID through the app)**

## Why It Matters

- **IDs through the app**: `pluck` the matching IDs, then `is_in(&ids)`. Each ID becomes a bound parameter, and "PostgreSQL and MySQL allow 65,535 parameters in one query". The query works in development and fails once the list grows
- **Let the database join**: pass the query itself. "You may pass another query directly into `is_in` to filter against a subquery's results"; on a model query, `select_column` narrows it to one column. For a relationship, `has` and `has_where` write the `exists` subquery for you (the example assumes `User` declares `#[has_many] pub posts: HasMany<Post>`)
- **One round trip**, and the planner chooses the join strategy with the indexes it has
- **Tested on laravel-rust 0.3.0 on PostgreSQL 18** (70,000 verified users): the Incorrect function failed with `value too large to transmit` from the PostgreSQL driver (70,000 bound ids); the Correct `posts_by_verified_users` returned the post in one query built as `"posts"."user_id" in (select "users"."id" from "users" where ...)`, and `authors` returned its author in one query built with `exists (select * from "posts" where ...)`

## Incorrect

```rust
use crate::models::{Post, User};

// ❌ One parameter per verified user: fails past 65,535 IDs
pub async fn posts_by_verified_users() -> laravel::Result<Vec<Post>> {
    let ids = User::query().filter(User::email_verified_at.is_not_null()).pluck(User::id).await?;

    Post::query().filter(Post::user_id.is_in(&ids)).order_by(Post::id.desc()).limit(50).get().await
}
```

## Correct

```rust
use crate::models::{Post, User};

// ✅ The database runs the inner query; nothing is bound per user
pub async fn posts_by_verified_users() -> laravel::Result<Vec<Post>> {
    let verified = User::query().filter(User::email_verified_at.is_not_null()).select_column(User::id);

    Post::query().filter(Post::user_id.is_in(verified)).order_by(Post::id.desc()).limit(50).get().await
}

// ✅ Users with at least one published post: an exists subquery
pub async fn authors() -> laravel::Result<Vec<User>> {
    User::query()
        .has_where(User::posts, Post::published_at.is_not_null())
        .order_by(User::id)
        .limit(50)
        .get()
        .await
}
```

## Why

- **No per-ID parameter list**, and no IDs held in memory
- **The intent is in the query**, so `EXPLAIN` shows the whole plan (`diag-explain-built-queries`)

Reference: `<docs>/models.md` (Comparing with subqueries) · `<docs>/model-relationships.md` (Filtering by related rows) · `<docs>/queries.md` (Subqueries and exists) · `<docs>/database.md` (Inserting many rows) · Internal: `laravel-rust-best-practices`
