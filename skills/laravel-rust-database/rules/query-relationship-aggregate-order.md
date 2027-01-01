---
title: Sort by a Relationship's avg, min or max Only Over Parents That Have Rows, With the Child Table Indexed
impact: MEDIUM
impactDescription: Prevents "top rated" lists led by users with no posts, and sorts that scan the child table once per parent row
tags: laravel-rust, rust, postgresql, relationships, aggregates, order-by, subqueries, indexes
---

## Sort by a Relationship's avg, min or max Only Over Parents That Have Rows, With the Child Table Indexed

**Impact: MEDIUM (Prevents "top rated" lists led by users with no posts, and sorts that scan the child table once per parent row)**

## Why It Matters

- **New in 0.6.0**: a relationship's `sum`, `avg`, `min` and `max` can sort and filter the parent query, as in `User::posts.avg(Post::votes).desc()`. The builder sends a correlated subquery: `order by (select cast(avg("posts"."votes") as double precision) from "posts" where "posts"."user_id" = "users"."id") desc`
- **`NULL` comes first in a descending sort on PostgreSQL**: "For models with no related rows, `sum` evaluates to `0` while `avg`, `min`, and `max` evaluate to `NULL`, so add `.has(...)` when you want to exclude them". PostgreSQL puts `NULL` before every value in a `desc` order, so without `.has(User::posts)` a list of the highest rated users starts with the users who never posted. `sum` returns `0` for them, so a `sum` sort puts them last
- **The subquery runs once per parent row**: PostgreSQL computes it for every user that passes the filters, then sorts, then applies the `limit`; a `limit 20` does not make it run 20 times. Each run looks up that user's posts, and `foreign_id` adds no index (`data-indexes-and-migrations` in `laravel-rust-best-practices`), so without one each run reads the whole `posts` table. An index on `["user_id", "votes"]` lets each run read only that user's entries (an index-only scan once the table is vacuumed)
- **Very large parent tables**: when the list must rank every user of a large table on each request, the per-user subquery still runs for all of them; keep the aggregate in a column on the parent, updated with the child rows, and index that column
- **Order ends with a unique column**: add `order_by(User::id)` so users with the same average keep a stable order between pages (`data-pagination-order` in `laravel-rust-best-practices`)
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18** (2,000 users, 1,000 of them with 100 posts each, after `VACUUM ANALYZE`; asserted): the Incorrect `top_rated` returned 20 users with no posts. Without an index on `posts.user_id`, its plan ran the subquery as a `Seq Scan` on `posts` in a loop of 2,000 runs (about 3.6 s under `EXPLAIN ANALYZE`, observed). After the Correct migration, the Correct `top_rated` returned 20 users who had posts, in descending order of their average, and each of the subquery's runs was an `Index Only Scan` on `posts_user_id_votes_index`. `User::posts.sum(Post::votes).desc()` put users without posts last (their sum was `0`)

## Incorrect

```rust
use laravel::prelude::*;

use crate::models::{Post, User};

// ❌ Users without posts have a NULL average, which PostgreSQL sorts first in a descending
// order; with no index on posts.user_id, the subquery reads all posts once per user
pub async fn top_rated() -> laravel::Result<Vec<User>> {
    User::query()
        .order_by(User::posts.avg(Post::votes).desc())
        .order_by(User::id)
        .limit(20)
        .get()
        .await
}
```

## Correct

```rust
use laravel::db::Connection;

// ✅ Each run of the subquery reads one user's entries of this index; built online
pub async fn migrate(connection: &Connection) -> laravel::Result<()> {
    connection
        .schema()
        .alter("posts", |table| {
            table.index(["user_id", "votes"]).online();
        })
        .await
}
```

```rust
use laravel::prelude::*;

use crate::models::{Post, User};

// ✅ Only users who have posts, highest average first, ties by id
pub async fn top_rated() -> laravel::Result<Vec<User>> {
    User::query()
        .has(User::posts)
        .order_by(User::posts.avg(Post::votes).desc())
        .order_by(User::id)
        .limit(20)
        .get()
        .await
}
```

## Why

- **The list ranks what it claims to rank**: users with no average are left out instead of leading it
- **Each subquery run is an index lookup**, so the cost grows with the number of users ranked, not users times posts

Reference: `<docs>/model-relationships.md` (Sums, extremes, averages, and existence, Filtering by the number of related rows) · `<docs>/schema.md` (Creating indexes) · Internal: `index-composite-order`, `diag-explain-built-queries`, `laravel-rust-best-practices`
