---
title: Never Put User Input Inside AssertSqlSafe
impact: CRITICAL
impactDescription: Prevents SQL injection through raw expressions, most often a user-chosen sort column
tags: laravel-rust, audit, sql-injection, queries, raw-sql, sorting
---

## Never Put User Input Inside AssertSqlSafe

**Impact: CRITICAL (Prevents SQL injection through raw expressions, most often a user-chosen sort column)**

## Why It Matters

- **Risk**: The query builder and `db::raw!("... {name} ...")` bind values as parameters. `AssertSqlSafe` turns that off: the docs say Laravel "embeds the string verbatim without parameter bindings", and it is meant only for strings you built yourself. Column names cannot be bound, so a `?sort=` parameter is the usual way user input ends up inside it
- **Impact**: The attacker's SQL runs with the app's database user. A subquery in `ORDER BY` reads any table one bit at a time
- **How to find it**: Grep for `AssertSqlSafe` and for `format!` near `db::raw!`, `db::query!` or `order_by`. Trace each value back to `Query<T>`, `Valid<T>`, a route parameter or the database

## Incorrect

```rust
use laravel::db;
use laravel::db::AssertSqlSafe;
use laravel::prelude::*;

use crate::models::Post;

#[laravel::query]
pub struct PostFilters {
    #[default = "created_at".to_owned()]
    pub sort: String,
}

// ❌ ?sort= is pasted into ORDER BY
pub async fn index(Query(filters): Query<PostFilters>) -> laravel::Result<Json<Vec<Post>>> {
    let posts = Post::query()
        .order_by(db::raw!(AssertSqlSafe(filters.sort)).desc())
        .get()
        .await?;

    Ok(Json(posts))
}
```

Tested on laravel-rust 0.5.0 (PostgreSQL 18): a signed-in user read another user's data. With `?sort=(case when (select substr(email,1,1) from users where id=2) = 'v' then -id else id end)` the posts came back in one order, and with `'x'` in the other, so each request answers one yes-or-no question about any column. `?sort=(select no_such_column from users)` returned `500` with the SQL in the debug page.

## Correct

```rust
use laravel::prelude::*;
use serde::{Deserialize, Serialize};

use crate::models::{Post, User};

// ✅ The user picks a name; the code picks the column
#[derive(Serialize, Deserialize, Enum, Default)]
#[serde(rename_all = "snake_case")]
pub enum PostSort {
    #[default]
    Newest,
    Title,
}

#[laravel::query]
pub struct PostFilters {
    #[default]
    pub sort: PostSort,
}

#[derive(Serialize)]
pub struct PostListItem {
    pub id: i64,
    pub title: String,
}

pub async fn index(
    Authenticated(user): Authenticated<User>,
    Query(filters): Query<PostFilters>,
) -> laravel::Result<Json<Vec<PostListItem>>> {
    let order = match filters.sort {
        PostSort::Newest => Post::created_at.desc(),
        PostSort::Title => Post::title.asc(),
    };

    let posts = Post::query()
        .filter(Post::user_id.eq(user.id))
        .order_by(order)
        .order_by(Post::id.desc())
        .get()
        .await?;

    Ok(Json(posts.into_iter().map(|post| PostListItem { id: post.id, title: post.title }).collect()))
}
```

An unknown `?sort=` value falls back to the default, because `#[laravel::query]` is lenient for fields with a default. The injected request returns `200` with the caller's own posts, newest first. The list is limited to the caller's posts and to two columns, so fixing the sort does not leave the endpoint sending every user's rows (`data-serialize-models`).

## Why

- **Nothing to escape**: Only the typed columns `Post::created_at` and `Post::title` can reach the query
- **Deterministic pages**: The `Post::id` tie-breaker keeps pagination stable
- **`AssertSqlSafe` is still fine** for strings built only from constants in your code, as in the docs' `max`/`min` example
- **Plain column names are quoted, but still allow-list them**: passing user input to `order_by(..)` or `col(..)` is not SQL injection, because Laravel quotes every name. The docs warn it "can still expose columns users shouldn't be able to read or sort by", so report it as a lower-severity data exposure, not as injection

Reference: `<docs>/queries.md` (Raw expressions) · `<docs>/requests.md` (Query string input) · Internal: `audit-verdicts`, `data-serialize-models`
