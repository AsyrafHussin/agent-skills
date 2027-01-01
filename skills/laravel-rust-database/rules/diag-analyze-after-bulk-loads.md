---
title: Run ANALYZE After Loading Many Rows, Before Querying Them
impact: MEDIUM
impactDescription: Prevents plans built on row counts that are off by thousands of times after an import or backfill
tags: laravel-rust, rust, postgresql, analyze, statistics, imports, planner
---

## Run ANALYZE After Loading Many Rows, Before Querying Them

**Impact: MEDIUM (Prevents plans built on row counts that are off by thousands of times after an import or backfill)**

## Why It Matters

- **The planner works from statistics**: PostgreSQL picks a plan from its estimate of how many rows each step returns. Those estimates come from statistics that `ANALYZE` collects, and a large import changes the data before the statistics catch up
- **A wrong estimate can pick a more expensive plan**: in the test, every one of 200,000 rows had `status = 'draft'`; before `ANALYZE`, with statistics from rows that were all `published`, the planner estimated a handful and chose an index scan, after it estimated about 200,000 and chose a `Seq Scan`. Which plan is cheaper depends on the data, but a plan built on a count that far off is chosen for the wrong reason, and the code and indexes look fine in review
- **The role and the connection**: `ANALYZE` needs a role allowed to analyze the table (its owner, or one granted `MAINTAIN`); PostgreSQL skips tables it may not analyze with a warning instead of an error, per its `ANALYZE` docs, so the import still succeeds. If the importer must not have that right, run `ANALYZE` in a separate maintenance step. Run it on the writer, where the rows were loaded
- **Analyze where you load**: an import job, a seeder or a backfill migration can run `ANALYZE` on the tables it filled before it, or the code after it, queries them. Inside a transaction, `ANALYZE` sees that transaction's own rows (the test ran inside one)
- **GIN indexes can hold pending entries**: a GIN index (full text, `jsonb`, trigram) can keep newly inserted entries in a pending list that `ANALYZE` does not clear; `VACUUM` or `gin_clean_pending_list` is an option after a bulk load (`type-jsonb-with-gin` has the measurements). `VACUUM` cannot run inside a transaction
- **Check estimates against actuals**: in `EXPLAIN ANALYZE`, compare a node's estimated rows with its actual rows (`diag-explain-built-queries`); a large gap is the sign
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18** (200,000 posts inserted by the import below into an emptied table whose statistics came from earlier rows that were all `published`, with an index on `status` and autovacuum off for the table): before `ANALYZE`, `status = 'draft'` (every row) was estimated at under 1,000 rows and planned with an index scan (asserted; 1 observed); after the Correct import's `ANALYZE` it was estimated above 190,000 and planned as a `Seq Scan` (asserted; 200,000 observed)

## Incorrect

```rust
use laravel::model::row;

use crate::models::Post;

// ❌ Loads 200,000 rows and queries them with statistics from before the load
pub async fn import(user_id: u64, titles: &[String]) -> laravel::Result<u64> {
    for chunk in titles.chunks(1_000) {
        Post::insert(chunk.iter().map(|title| row!(Post { user_id: user_id, title: title, body: "", status: "draft" }))).await?;
    }

    Post::query().filter(Post::user_id.eq(user_id) & Post::status.eq("draft")).count().await
}
```

## Correct

```rust
use laravel::db;
use laravel::model::row;

use crate::models::Post;

// ✅ Analyzes before the first query on the new rows (the import's role must be allowed to
// ANALYZE posts, or PostgreSQL skips it with only a warning); one transaction, so a failed
// import leaves no rows behind to be inserted twice on a retry
pub async fn import(user_id: u64, titles: &[String]) -> laravel::Result<u64> {
    db::transaction(async |_| {
        for chunk in titles.chunks(1_000) {
            Post::insert(chunk.iter().map(|title| row!(Post { user_id: user_id, title: title, body: "", status: "draft" }))).await?;
        }

        db::query!("ANALYZE posts").statement().await?;

        Post::query().filter(Post::user_id.eq(user_id) & Post::status.eq("draft")).count().await
    })
    .await
}
```

## Why

- **Estimates follow the data** right after the load (in the test, an estimate above 190,000 for 200,000 rows, asserted), not at some later point. The test explained `status = 'draft'` on its own, the column whose distribution the load changed; the import's return query also filters by user
- **One statement per filled table**, placed where the code knows the data changed

Reference: `<docs>/models.md` (Inserting many rows) · `<docs>/database.md` (Running insert, update, and delete statements) · Internal: `query-bulk-writes`, `diag-explain-built-queries`
