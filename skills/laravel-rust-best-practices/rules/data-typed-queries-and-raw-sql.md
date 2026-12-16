---
title: Query With Typed Columns; Bind Raw SQL; Allow-List User Sort Columns
impact: CRITICAL
impactDescription: Prevents SQL injection through formatted SQL, and users sorting or filtering by columns they should not see
tags: laravel-rust, rust, queries, raw-sql, sql-injection, sorting
---

## Query With Typed Columns; Bind Raw SQL; Allow-List User Sort Columns

**Impact: CRITICAL (Prevents SQL injection through formatted SQL, and users sorting or filtering by columns they should not see)**

## Why It Matters

- **Typed columns first**: `Post::title.contains(&term)` and `Post::created_at.desc()` are checked when you compile: "comparing a column against the wrong type fails at compile time", and a misspelled column does not exist
- **Raw SQL binds its variables**: `db::query!("... WHERE id = {id}")` "binds each one as a query parameter, so a variable can never inject SQL". The macro takes only a string literal, so `db::query!(format!(..))` does not compile. Its SQL is not checked against the schema: "a misspelled column is an error when the query runs"
- **The escape hatch is the hole**: `AssertSqlSafe(format!(..))` "embeds the string verbatim". Use it only for SQL built from your own constants
- **Sorting by request input**: `order_by` also accepts a `String`, so `order_by(request_value)` compiles. The name is quoted, so it is not injection, but "passing untrusted request input as a column name can still expose columns users shouldn't be able to read or sort by" (sorting by `password` reveals its order), and an unknown name is a `500`. Map the input to typed orders with a `match`
- **Searching**: `contains`, `starts_with` and `ends_with` escape `%` and `_` in the value, so user input matches literally

## Incorrect

```rust
use laravel::prelude::*;

use crate::models::Post;

#[laravel::query]
pub struct PostFilters {
    #[default]
    pub sort: String,
}

// ❌ Any column name the user sends becomes the sort order
pub async fn index(Query(filters): Query<PostFilters>) -> laravel::Result<Json<Vec<Post>>> {
    let posts = Post::query().filter(Post::published_at.is_not_null()).order_by(filters.sort).get().await?;

    Ok(Json(posts))
}
```

## Correct

```rust
use laravel::db::{self, Order};
use laravel::prelude::*;

use crate::models::Post;

#[laravel::query]
pub struct PostFilters {
    #[default]
    pub sort: Option<String>,
    #[default]
    pub search: String,
}

// ✅ User input chooses among typed orders; the search value is matched literally
pub async fn index(Query(filters): Query<PostFilters>) -> laravel::Result<Json<Vec<(i64, String)>>> {
    let order: Order = match filters.sort.as_deref() {
        Some("title") => Post::title.asc(),
        Some("oldest") => Post::created_at.asc(),
        _ => Post::created_at.desc(),
    };

    let posts = Post::query()
        .filter(Post::published_at.is_not_null() & Post::title.contains(&filters.search))
        .order_by(order)
        .order_by(Post::id.desc())
        .limit(50)
        .get()
        .await?;

    Ok(Json(posts.into_iter().map(|post| (post.id, post.title)).collect()))
}

// ✅ Raw SQL with bound variables
pub async fn title_of(Params(id): Params<i64>) -> laravel::Result<String> {
    let row = db::query!("SELECT title FROM posts WHERE id = {id} AND published_at IS NOT NULL").select_one().await?.or_abort(404)?;

    Ok(row.try_get("title")?)
}
```

## Why

- **No injection path**: values are always bound; only constants become SQL
- **Users sort by what the UI offers**, and an unknown value falls back to a default instead of a `500`

For a security review of raw SQL across an app, use the `laravel-rust-audit` skill.

Reference: `<docs>/database.md` (Running queries) · `<docs>/queries.md` (Select statements, Ordering, grouping, limit, and offset, Raw expressions) · `<docs>/models.md` (Filtering with typed columns) · Internal: `data-pagination-order`
