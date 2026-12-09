---
title: Paginate With a Unique, Deterministic Order
impact: HIGH
impactDescription: Prevents rows that repeat or vanish between pages, and slow deep pages
tags: laravel-rust, rust, pagination, cursor-pagination, order-by
---

## Paginate With a Unique, Deterministic Order

**Impact: HIGH (Prevents rows that repeat or vanish between pages, and slow deep pages)**

## Why It Matters

- **Always order**: "Always include an explicit `order_by` clause so rows stay on consistent pages across requests." `paginate` and `simple_paginate` add no order of their own (only `cursor_paginate` falls back to the primary key), so without `order_by` the database may return rows in any order on each page
- **Make the order unique**: ordering only by `created_at` leaves ties in an undefined order. "Order by a combination of columns that uniquely identifies every row, such as a timestamp followed by the primary key"
- **Pick the paginator**: `paginate` first counts all matching rows, then fetches the page unless it is past the end; `simple_paginate` skips the count (next and previous only); `cursor_paginate` "We recommend cursor pagination for feeds, infinite scroll, and large tables", because offset pages scan and discard every skipped row, and rows inserted meanwhile shift and "may appear twice"
- **Cursor columns cannot be NULL**: ordering a cursor page by an `Option` column returns an error before any query runs
- **Keep filters in links**: call `.with_query_string()` (or `.appends(..)`) so page 2 keeps the search and sort

## Incorrect

```rust
use laravel::prelude::*;
use laravel::pagination::Paginator;

use crate::models::Post;

// ❌ No order: pages are whatever order the database picks, so rows repeat or go missing
pub async fn index() -> laravel::Result<Json<Paginator<Post>>> {
    Ok(Json(Post::query().paginate(15).await?))
}
```

## Correct

```rust
use laravel::prelude::*;
use laravel::pagination::{CursorPaginator, Paginator};
use serde::Serialize;

use crate::models::Post;

#[derive(Serialize)]
pub struct PostRow {
    pub id: i64,
    pub title: String,
    pub author: String,
}

// ✅ Newest first, with the id as the tie-breaker; each row mapped to what the page shows
pub async fn index() -> laravel::Result<Json<Paginator<PostRow>>> {
    let posts = Post::query()
        .with(Post::user)
        .order_by(Post::created_at.desc())
        .order_by(Post::id.desc())
        .paginate(15)
        .await?
        .map(|post| PostRow { id: post.id, author: post.user.name.clone(), title: post.title });

    Ok(Json(posts))
}

// ✅ A feed: cursor pagination ordered by id alone, no count query, and the cursor condition can use the primary key
pub async fn feed() -> laravel::Result<Json<CursorPaginator<Post>>> {
    let posts = Post::query()
        .order_by(Post::id.desc())
        .cursor_paginate(15)
        .await?;

    Ok(Json(posts))
}
```

## Why

- **Stable pages**: ties no longer reorder between requests (offset pages can still shift when rows are inserted or deleted meanwhile, which cursor pagination avoids)
- **Fast deep pages**: ordered by one indexed column, a cursor page can start at the last row through the index instead of skipping thousands. Ordered by two columns, `cursor_paginate` sends an `or` condition (`created_at < $1 or (created_at = $2 and id < $3)`) that PostgreSQL applied as a filter in a test, reading every earlier row; see `query-large-table-pagination` in `laravel-rust-database`. Tested on laravel-rust 0.3.0 on PostgreSQL 18 (200,000 posts, a cursor 99,980 rows deep, an index on `created_at, id`): ordered by `id` alone, the index scan read 21 rows; ordered by `created_at` and `id`, it removed 99,980 rows by filter, both as a one-off plan and as a generic prepared plan

Reference: `<docs>/pagination.md` (Paginating query results, Cursor pagination, Customizing pagination URLs) · Internal: `data-eager-load`, `data-indexes-and-migrations`
