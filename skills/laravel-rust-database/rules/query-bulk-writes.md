---
title: Import Rows With insert or upsert in Chunks, Not create! in a Loop
impact: HIGH
impactDescription: Prevents imports that run one statement per row, and batch statements that fail past the parameter limit
tags: laravel-rust, rust, postgresql, bulk-insert, upsert, imports, parameters
---

## Import Rows With insert or upsert in Chunks, Not create! in a Loop

**Impact: HIGH (Prevents imports that run one statement per row, and batch statements that fail past the parameter limit)**

## Why It Matters

- **A loop of `create!`** sends one `INSERT` per row, each a round trip and, outside a transaction, a commit. "When importing a large batch of records, inserting them one by one with `create!` is slow and you rarely need every hydrated model back. " The models docs point to `insert` with the `row!` macro, or a list of fill structs, which writes all rows in one statement
- **One statement has a limit**: every column of every row is a bound parameter, and "very large batch inserts can hit your database's parameter limit (65,535 on PostgreSQL and MySQL, and 32,766 on SQLite). For large imports, iterate in chunks". Size each batch from the bindings per row: a `posts` row from `row!` binds five values (`user_id`, `title`, `body` and the two timestamps that `insert` sets), so a single statement fits at most 13,107 of them, and the example's 1,000 rows bind 5,000. A table with 70 bound columns would need batches under 936 rows
- **Rows that may exist**: `upsert` inserts new rows and updates existing ones "in a single statement"; on PostgreSQL "the identifying columns must have a unique index"
- **What bulk writes skip**: this rule builds on `data-writes-with-fill-structs` in `laravel-rust-best-practices`, which covers that `insert` and `upsert` skip hooks, events and search syncing
- **One transaction is a trade-off**: it makes the import all or nothing, and it also holds its row locks and grows its rollback work for the whole import. For very large imports, commit per chunk and make the import resumable instead (`schema-backfill-in-batches`)
- **Tested on laravel-rust 0.3.0 on PostgreSQL 18**: importing 2,000 rows with the Incorrect loop ran 2,000 `insert` statements; the Correct import ran 2 (chunks of 1,000) and inserted the same 2,000 rows. A single `Post::insert` of 14,000 rows failed with `value too large to transmit` (observed; the 70,000 parameters are over the limit); 13,000 rows in one statement succeeded

## Incorrect

```rust
use laravel::model::create;

use crate::models::Post;

pub struct ImportedPost {
    pub title: String,
    pub body: String,
}

// ❌ One INSERT (and one commit) per row
pub async fn import(user_id: u64, rows: &[ImportedPost]) -> laravel::Result<u64> {
    for row in rows {
        create!(Post { user_id: user_id, title: &row.title, body: &row.body }).await?;
    }

    Ok(rows.len() as u64)
}
```

## Correct

```rust
use laravel::db;
use laravel::model::row;

use crate::models::Post;

pub struct ImportedPost {
    pub title: String,
    pub body: String,
}

// ✅ One INSERT per 1,000 rows, all in one transaction
pub async fn import(user_id: u64, rows: &[ImportedPost]) -> laravel::Result<u64> {
    db::transaction(async |_| {
        let mut inserted = 0;

        for chunk in rows.chunks(1_000) {
            let batch = chunk.iter().map(|row| row!(Post { user_id: user_id, title: &row.title, body: &row.body }));

            inserted += Post::insert(batch).await?;
        }

        Ok(inserted)
    })
    .await
}
```

## Why

- **Far fewer round trips**: the database receives a handful of statements instead of one per row
- **Chunks sized from the bindings keep each statement under the parameter limit**, whatever the file size

Reference: `<docs>/models.md` (Inserting many rows) · `<docs>/queries.md` (Inserts, Upserts) · `<docs>/database.md` (Inserting many rows) · Internal: `diag-analyze-after-bulk-loads`, `laravel-rust-best-practices`
