---
title: Order Composite Index Columns as Equality, Then Sort or Range
impact: HIGH
impactDescription: Prevents list queries that read and sort thousands of rows to return twenty
tags: laravel-rust, rust, postgresql, indexes, composite-index, order-by, explain
---

## Order Composite Index Columns as Equality, Then Sort or Range

**Impact: HIGH (Prevents list queries that read and sort thousands of rows to return twenty)**

## Why It Matters

- **One index per query shape**: a list of one user's posts, newest first, filters on `user_id` with `=` and sorts by `created_at, id`. An index on `["user_id", "created_at", "id"]` lets PostgreSQL jump to the user's entries, already in order, and stop after the `limit`. Two separate indexes (`user_id`, `created_at`) cannot do both: the database uses one and filters or sorts the rest
- **Column order matters**: put the columns compared with `=` first, then the column you sort or compare with a range. The leading columns of an index serve queries on their own, so `["user_id", "created_at", "id"]` also serves a filter on `user_id` alone, and no separate `user_id` index is needed
- **Match the pagination order**: `data-pagination-order` in `laravel-rust-best-practices` ends every order with a unique column (`id`); put it at the end of the index too, so `paginate` and `cursor_paginate` read in index order
- **On a table that already holds data, build online**: a plain `CREATE INDEX` blocks writes to the table until it finishes, so build in a migration that takes `&Connection` (`data-indexes-and-migrations` in `laravel-rust-best-practices`). If a run fails partway, it can leave an invalid index; `schema-online-index-retries` shows how to clear it and rerun
- **Index what you filter, sort and join on** (`data-indexes-and-migrations` in `laravel-rust-best-practices`): this rule is about which columns go together, and in what order
- **Tested on laravel-rust 0.5.0 on PostgreSQL 18** (200,000 posts over 100 users, 2,000 each, after `VACUUM ANALYZE`; asserted): with the two single-column indexes, `EXPLAIN ANALYZE` of the query below walked `posts_created_at_index` and removed more than 1,000 other users' rows by filter to find 20 (2,032 observed), with an `Incremental Sort` for the `id` tie-breaker (observed); the fewer posts a user has, the more rows that walk discards. With the composite index in their place the plan was a `Limit` over an `Index Scan` on `posts_user_id_created_at_id_index` returning 20 rows, with no rows removed and no sort. A count of one user's posts used the same index (an `Index Only Scan`, observed)

## Incorrect

```rust
use laravel::db::Transaction;

// ❌ Two single-column indexes: the database picks one, then filters or sorts the rest
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .alter("posts", |table| {
            table.index("user_id");
            table.index("created_at");
        })
        .await
}
```

## Correct

```rust
use laravel::db::Connection;

// ✅ Equality column first, then the sort columns in the query's order; built online
pub async fn migrate(connection: &Connection) -> laravel::Result<()> {
    connection
        .schema()
        .alter("posts", |table| {
            table.index(["user_id", "created_at", "id"]).online();
        })
        .await
}
```

```rust
use crate::models::Post;

// The query both migrations were measured with. The owner filter decides what the user sees,
// so it reads from the writer (`ops-read-replicas`)
pub async fn recent_posts(user_id: u64) -> laravel::Result<Vec<Post>> {
    Post::query()
        .filter(Post::user_id.eq(user_id))
        .order_by(Post::created_at.desc())
        .order_by(Post::id.desc())
        .limit(20)
        .use_write_connection()
        .get()
        .await
}
```

## Why

- **The index scan returns only the rows the query needs**: in the test it returned 20 rows with none removed by filter, where the single-column plan discarded about 2,000; the planner still chooses per query
- **One index serves several queries** that share its leading columns, instead of one index each

Reference: `<docs>/schema.md` (Creating indexes) · `<docs>/models.md` (Filtering with typed columns) · Internal: `diag-explain-built-queries`, `laravel-rust-best-practices`
