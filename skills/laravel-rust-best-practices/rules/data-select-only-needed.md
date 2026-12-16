---
title: Load Only What You Use: pluck, exists, first and Projections
impact: MEDIUM
impactDescription: Avoids loading whole rows and whole tables to read one column, check existence or take one record
tags: laravel-rust, rust, queries, pluck, exists, select, performance
---

## Load Only What You Use: pluck, exists, first and Projections

**Impact: MEDIUM (Avoids loading whole rows and whole tables to read one column, check existence or take one record)**

## Why It Matters

- **Model queries select every column**: "model queries always select all columns and do not expose `select` or `add_select` ... To select only a subset of columns into a custom struct, use `db::table` instead." `Post::query().select(..)` does not compile
- **One column**: "To retrieve a single column's values without hydrating full models, pass a typed column to `pluck` ... or `value`"
- **Yes or no**: `.exists()` runs an `EXISTS` query; `.get().await?.is_empty()` fetches every matching row first
- **One row**: `.first()` adds a limit; `.get()` followed by indexing `[0]` loads every match and panics on an empty result
- **Aggregates in the database**: `Post::query().count()`, `.sum(Post::views)`, and relationship counts (`data-relationship-counts`)
- **Large text columns in lists**: project the list columns with `db::table("posts").select([..])`, and load the full model only on the detail page

## Incorrect

```rust
use laravel::prelude::*;

use crate::models::{Post, User};

// ❌ Loads every draft (all columns) to answer yes or no, and every post to list titles
pub async fn summary(Authenticated(user): Authenticated<User>) -> laravel::Result<Json<(bool, Vec<String>)>> {
    let mine = Post::user_id.eq(user.id);
    let has_drafts = !Post::query().filter(mine.clone() & Post::published_at.is_null()).get().await?.is_empty();
    let titles = Post::query().filter(mine).order_by(Post::title.asc()).get().await?.into_iter().map(|p| p.title).collect();

    Ok(Json((has_drafts, titles)))
}
```

## Correct

```rust
use laravel::db;
use laravel::prelude::*;

use crate::models::{Post, User};

// ✅ EXISTS and a single-column query, over the signed-in user's own posts
pub async fn summary(Authenticated(user): Authenticated<User>) -> laravel::Result<Json<(bool, Vec<String>)>> {
    let mine = Post::user_id.eq(user.id);
    let has_drafts = Post::query().filter(mine.clone() & Post::published_at.is_null()).exists().await?;
    let titles = Post::query().filter(mine).order_by(Post::title.asc()).pluck(Post::title).await?;

    Ok(Json((has_drafts, titles)))
}

// ✅ A public list of published posts, without the body column
pub async fn list() -> laravel::Result<Json<Vec<(i64, String)>>> {
    let rows = db::table("posts")
        .select(["id", "title"])
        .filter(db::col("published_at").is_not_null())
        .order_by("id")
        .limit(50)
        .get::<(i64, String)>()
        .await?;

    Ok(Json(rows))
}
```

## Why

- **Less memory and bandwidth** between the database and the app
- **Queries say what they need**, which also keeps private columns out of responses

Reference: `<docs>/models.md` (Retrieving models, Aggregates) · `<docs>/queries.md` (Select statements) · Internal: `data-relationship-counts`, `http-responses-send-only-needed`
