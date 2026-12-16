---
title: Stream Large Tables With chunk_by_id, Not get()
impact: HIGH
impactDescription: Prevents jobs and commands loading whole tables into memory, and offset chunks that skip rows the loop changes
tags: laravel-rust, rust, chunking, streaming, memory, jobs, commands
---

## Stream Large Tables With chunk_by_id, Not get()

**Impact: HIGH (Prevents jobs and commands loading whole tables into memory, and offset chunks that skip rows the loop changes)**

## Why It Matters

- **The practice**: "When a console command or background job needs to process tens of thousands of models, loading them all into memory at once is impractical. Instead, stream models in pages with `chunk_by_id`, which paginates by primary key so it remains safe even if your loop updates or deletes rows as it goes"
- **Which method**: `chunk_by_id` (pages) and `lazy_by_id` (one model at a time) page by primary key and eager-load `with` relationships per page. On `db::table`, name the key column (`chunk_by_id::<Row>(500, "id")`); it may be any "unique, non-null key, such as an integer, UUID, ULID, or string" (a text key paged in order in a test on laravel-rust 0.4.0). `chunk` pages by limit and offset, "so the query needs an `order_by`. Use it only when the loop doesn't change which rows match." `cursor` streams one query and "cannot eager-load relationships"
- **What goes wrong**:
  - `.get()` or `Post::all()` over a large table holds every row in memory at once
  - `chunk` while the loop changes the filtered column skips rows, because the offset moves past rows that shifted
  - `chunk` without `order_by`, or `cursor` with `with`, returns an error as the stream's first item
- **Raw queries**: `db::query!(..)` with `.each(..)` or `.cursor()` instead of `.select()`, which "loads every matching row into memory at once"

## Incorrect

```rust
use laravel::model::update;

use crate::models::Post;

// ❌ Loads every draft into memory before touching the first one
pub async fn publish_all_drafts() -> laravel::Result<u64> {
    let drafts = Post::query().filter(Post::published_at.is_null()).get().await?;

    let mut published = 0;
    for mut post in drafts {
        update!(post { published_at: laravel::now() }).await?;
        published += 1;
    }

    Ok(published)
}
```

## Correct

```rust
use laravel::model::update;
use laravel::stream::TryStreamExt;

use crate::models::Post;

// ✅ 500 posts in memory at a time; safe although the loop changes published_at,
// the column the query filters on
pub async fn publish_all_drafts() -> laravel::Result<u64> {
    let mut pages = Post::query().filter(Post::published_at.is_null()).chunk_by_id(500);

    let mut published = 0;
    while let Some(posts) = pages.try_next().await? {
        for mut post in posts {
            update!(post { published_at: laravel::now() }).await?;
            published += 1;
        }
    }

    Ok(published)
}
```

## Why

- **Flat memory** whatever the table size
- **No rows skipped by the loop's own changes**: paging by id is not thrown off when the loop updates the column it filters on. It is not a lock: if another worker may process the same rows, claim them with a conditional update

Reference: `<docs>/models.md` (Chunking and streaming) · `<docs>/queries.md` (Chunking and streaming) · `<docs>/database.md` (Streaming results) · Internal: `jobs-payloads-retries-idempotency`
