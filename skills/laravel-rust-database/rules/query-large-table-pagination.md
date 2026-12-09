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
- **`cursor_paginate` sought only with one order column in the tests**: the docs say it resumes "directly after that row". Ordered by `id` alone it sends `"posts"."id" < $1`, and the index scan starts at the cursor. Ordered by two columns (`created_at desc, id desc`) it sends `"posts"."created_at" < $1 or ("posts"."created_at" = $2 and "posts"."id" < $3)`, which PostgreSQL 18 applied as a filter while walking the index from the top in the tested query (no other filters), so a deep page read every row before the cursor, like an offset. Other filters can change the plan; check yours (`diag-explain-built-queries`). It still gives stable pages and needs no count (`data-pagination-order` in `laravel-rust-best-practices`)
- **Two order columns, seekable**: write the cursor condition as a row comparison, `(created_at, id) < ({at}, {id})` in `db::raw!`, whose values are bound; it matches an index on `["created_at", "id"]`. It needs both columns `NOT NULL` and both sorted in the same direction
- **A rough table total**: when a page only needs an approximate count of the whole table, read PostgreSQL's estimate (`reltuples` in `pg_class`, which `ANALYZE` updates) instead of counting. It is an estimate for the unfiltered table, not for a filtered result, and it is `-1` when PostgreSQL has no estimate (in the test, right after `TRUNCATE`)
- **Tested on laravel-rust 0.3.0 on PostgreSQL 18** (200,000 posts, index on `["created_at", "id"]`, after `ANALYZE`): the count behind `paginate` read all 200,000 rows (asserted; a `Seq Scan` or an `Index Only Scan`, depending on the run). `for_page(5000, 20)` read 100,000 index rows to return 20 (asserted). `cursor_paginate(20)` ordered by `created_at, id`, with the cursor after row 99,980, ran as an `Index Scan` that removed 99,980 rows by filter (asserted); ordered by `id` alone, the same depth read at most 21 rows of the primary key (asserted). The row comparison returned the same 20 posts as the offset page (asserted) from an `Index Scan` that read at most 21 rows with none removed (asserted; 20 observed). `reltuples` for `posts` was within 10,000 of the real count (asserted; 198,318 to 203,473 observed), and `estimated_posts` returned `None` right after `TRUNCATE`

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
use laravel::time::Timestamp;

use crate::models::Post;

// ✅ Ordered by id alone: no count, and each page can start at the cursor in the primary key
pub async fn index() -> laravel::Result<Json<CursorPaginator<Post>>> {
    let posts = Post::query().order_by(Post::id.desc()).cursor_paginate(20).await?;

    Ok(Json(posts))
}

// ✅ Two sort columns: a row comparison the index on ["created_at", "id"] can seek to
pub async fn page_before(at: Timestamp, id: i64) -> laravel::Result<Vec<Post>> {
    Post::query()
        .filter(db::raw!("(created_at, id) < ({at}, {id})"))
        .order_by(Post::created_at.desc())
        .order_by(Post::id.desc())
        .limit(20)
        .get()
        .await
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

- **Deep pages cost about as much as the first**: at the depth tested (99,980 rows in), the seekable keysets read about one page of index entries
- **A rough total costs nothing**; keep exact counts for filtered sets that are small

Reference: `<docs>/pagination.md` (Paginating query results, Cursor pagination) · `<docs>/queries.md` (Ordering, grouping, limit, and offset, Raw expressions) · Internal: `index-composite-order`, `laravel-rust-best-practices`
