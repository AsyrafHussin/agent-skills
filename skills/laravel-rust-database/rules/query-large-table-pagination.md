---
title: On Large Tables, Skip the Count and Page With an Indexed Keyset
impact: HIGH
impactDescription: Prevents list pages whose cost grows with the table size and with how deep the reader scrolls
tags: laravel-rust, rust, postgresql, pagination, count, offset, keyset, cursor-pagination
---

## On Large Tables, Skip the Count and Page With an Indexed Keyset

**Impact: HIGH (Prevents list pages whose cost grows with the table size and with how deep the reader scrolls)**

## Why It Matters

- **`paginate` counts every time**: it first counts every matching row, then fetches the page (skipping the fetch when the page is past the end). For the unfiltered query in the test, the count read the whole table. `simple_paginate` and `cursor_paginate` skip the count
- **Offsets read what they skip**: page 5,000 of 20 is `limit 20 offset 99980`, so the database reads 100,000 rows to return 20
- **`cursor_paginate` seeks from the cursor**: the docs say it resumes "directly after that row". Ordered by `created_at desc, id desc`, it sends (since 0.4.0) a row comparison, `("posts"."created_at", "posts"."id") < ($1, $2)`, which an index on `["created_at", "id"]` serves as an index condition, so a deep page reads about one page of index entries. The row comparison is used only when every ordered column sorts in the same direction. With mixed directions (`created_at desc, id asc`) it bounds the first column (`"posts"."created_at" <= $1 and (...)`), so the scan starts at the cursor's first value, and rows that share that value are checked by filter (few in the test; many if many rows share it). 0.3.x sent `created_at < $1 or (created_at = $2 and id < $3)`, which PostgreSQL applied as a filter while walking the index from the top, so a deep page read every row before the cursor (this rule's test on 0.3.0); re-check plans after upgrading (`diag-explain-built-queries`). Pages are stable and need no count (`data-pagination-order` in `laravel-rust-best-practices`), and the index should end with the same columns in the same order (`index-composite-order`). A filter compared with `=`, such as the Correct feed's `status`, goes first: `["status", "created_at", "id"]`; with an index on `["created_at", "id"]` alone, the scan reads the rows the filter drops too
- **Ordered columns must not be `NULL`**: "Ordered columns must be non-nullable". In the test, ordering a model query by an `Option` column returned an error instead of a page, and so did a `db::table` query whose page held a `NULL` in an ordered column
- **A rough table total**: when a page only needs an approximate count of the whole table, read PostgreSQL's estimate (`reltuples` in `pg_class`, which `ANALYZE` updates) instead of counting. It is an estimate for the unfiltered table, not for a filtered result, and it is `-1` when PostgreSQL has no estimate (in the test, right after `TRUNCATE`)
- **Tested on laravel-rust 0.5.0 on PostgreSQL 18** (200,000 posts, two per second of `created_at`, index on `["created_at", "id"]`, after `VACUUM ANALYZE`; asserted unless marked): the count behind `paginate` read all 200,000 rows (a `Seq Scan`, observed). `for_page(5000, 20)` read 100,000 index rows to return 20. `cursor_paginate(20)` ordered by `created_at desc, id desc`, with the cursor after row 99,980, sent the row comparison above and ran as an `Index Scan` on `posts_created_at_id_index` that read 21 rows with none removed, and returned the same 20 posts as the offset page. Through the Correct handler over HTTP (every post published), the page held the same 20 ids, and its query read at most 21 index rows with none removed. With every second post a draft, the handler's query on `["created_at", "id"]` removed 21 drafts by filter to return 21 rows (observed); with an index on `["status", "created_at", "id"]` it read 21 rows of that index with none removed. Ordered by `created_at desc, id asc`, the same depth read at most 100 rows (23 read and 1 removed by filter, then an `Incremental Sort`, observed). Ordered by `id` alone it read at most 21 rows of the primary key. Ordered by an `Option` column of the model, or by a `db::table` column that held `NULL`, `cursor_paginate` returned an error naming the column. `reltuples` for `posts` was within 10,000 of the real count (200,000 observed), and `estimated_posts` returned `None` right after `TRUNCATE`

## Incorrect

```rust
use laravel::pagination::Paginator;
use laravel::prelude::*;

use crate::models::Post;

// ❌ A count of the whole table on every page, and deep pages that read every row before them
pub async fn index() -> laravel::Result<Json<Paginator<Post>>> {
    let posts = Post::query()
        .order_by(Post::created_at.desc())
        .order_by(Post::id.desc())
        .paginate(20)
        .await?;

    Ok(Json(posts))
}
```

## Correct

```rust
use laravel::db;
use laravel::pagination::CursorPaginator;
use laravel::prelude::*;
use serde::Serialize;

use crate::models::Post;

#[derive(Serialize)]
pub struct PostSummary {
    pub id: i64,
    pub title: String,
}

// ✅ A public feed of published posts: no count, and each page seeks into the index on
// ["status", "created_at", "id"] from the cursor; only the fields the list shows are sent
pub async fn index() -> laravel::Result<Json<CursorPaginator<PostSummary>>> {
    let posts = Post::query()
        .filter(Post::status.eq("published"))
        .order_by(Post::created_at.desc())
        .order_by(Post::id.desc())
        .cursor_paginate(20)
        .await?
        .map(|post| PostSummary { id: post.id, title: post.title });

    Ok(Json(posts))
}

// ✅ An approximate count of all posts from the planner's estimate, without reading the table;
// None when PostgreSQL has no estimate yet (reltuples is -1)
pub async fn estimated_posts() -> laravel::Result<Option<i64>> {
    let estimate = db::query!("SELECT reltuples::bigint FROM pg_class WHERE oid = 'posts'::regclass")
        .scalar::<i64>()
        .await?;

    Ok(estimate.filter(|rows| *rows >= 0))
}
```

## Why

- **Deep pages cost about as much as the first**: at the depth tested (99,980 rows in), the cursor page read 21 index entries, where the offset page read 100,000
- **A rough total costs nothing**; keep exact counts for filtered sets that are small

Reference: `<docs>/pagination.md` (Paginating query results, Cursor pagination) · `<docs>/queries.md` (Ordering, grouping, limit, and offset) · Internal: `index-composite-order`, `laravel-rust-best-practices`
