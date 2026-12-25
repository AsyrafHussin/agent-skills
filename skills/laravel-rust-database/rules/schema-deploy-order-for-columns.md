---
title: Remove a Field From the Model One Release Before Dropping Its Column
impact: HIGH
impactDescription: Prevents model-loading queries failing between the migration and the restart, and failed transactions while columns are added
tags: laravel-rust, rust, postgresql, migrations, deployment, columns, zero-downtime
---

## Remove a Field From the Model One Release Before Dropping Its Column

**Impact: HIGH (Prevents model-loading queries failing between the migration and the restart, and failed transactions while columns are added)**

## Why It Matters

- **Models read every column they declare**: "Because hydrating a model requires every column, model queries always select all columns". When a migration drops a column that the running binary's model still declares, every query that loads that model (`find`, `first`, `get`, pagination) fails until the new binary replaces it; aggregates such as `count` and `exists` do not load models and keep working. A deploy that migrates while the old binary still serves requests has that window
- **Release order for a drop**: first deploy code that no longer declares or uses the field (an extra column in the table is ignored), and let old queue workers and scheduled commands finish; drop the column in a later release. If the column is `NOT NULL` without a default, release N must also make it nullable or give it a default, or its inserts fail once the model stops writing it. A rename is a drop plus an add: add the new column, write both, backfill (`schema-backfill-in-batches`), switch reads, then drop the old one
- **Adding columns is safe for model queries, not always for `SELECT *`**: a model query names each column its struct declares (`select "widgets"."id", "widgets"."name", ...` in the test), so a column added by another process does not change its result. A raw `SELECT *` that the connection already prepared does change: PostgreSQL rejects the cached statement with `cached plan must not change result type`, and Laravel will "retry once outside a transaction when DDL invalidates a cached plan". The test covered a buffered `select()` outside a transaction, which the retry fixed; for a streamed query the driver retries only an error raised before the stream is returned, not one raised while reading rows (`postgres.rs` in the `laravel-rust-database` crate). Inside a `db::transaction` the error reaches your code and the transaction must roll back. Name the columns in raw SQL that runs in transactions, and retry work that is safe to retry. On 0.2.x, model queries inside a transaction failed this way too
- **Forward only**: "Migrations are forward-only: there is no `down` function or rollback command"; the drop is a new migration, never an edit to an old one. Rolling back a binary works only while the schema still has what that older binary reads, so keep the previous release's columns until you no longer need to roll back to it
- **Dropping a column deletes its values for good**: copy what you still need (or back up the table) before the release that drops it
- **Tested on laravel-rust 0.5.0 on PostgreSQL 18** (asserted; an app holding pooled connections while `psql` changed the table): after `legacy_note` was dropped, `Widget::find_or_fail` with the Incorrect model failed on every call with the observed error `column widgets.legacy_note does not exist`, while `Widget::query().count()` still worked; the Correct model worked before and after the drop. After a column was added, a warmed model query kept working both outside and inside a `db::transaction`. A warmed `SELECT * FROM widgets WHERE id = ..` kept working outside a transaction, failed inside one with `cached plan must not change result type`, and worked again on the next call outside. An insert that left out a `NOT NULL` column without a default failed with `null value in column`

## Incorrect

```rust
use laravel::db::Transaction;

// ❌ Release N drops the column while the running release still declares
// `pub legacy_note: Option<String>` on Widget: every query that loads a Widget fails until restart
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .alter("widgets", |table| {
            table.drop_column("legacy_note");
        })
        .await
}
```

## Correct

```rust
use laravel::model::model;
use laravel::time::Timestamp;

// ✅ Release N: the model no longer declares legacy_note; the column stays for now
#[model]
pub struct Widget {
    pub id: i64,
    pub name: String,
    pub created_at: Timestamp,
    pub updated_at: Timestamp,
}
```

```rust
use laravel::db::Transaction;

// ✅ Release N + 1: nothing reads the column any more, so it can go
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.query("SET LOCAL lock_timeout = '3s'").statement().await?;

    tx.schema()
        .alter("widgets", |table| {
            table.drop_column("legacy_note");
        })
        .await
}
```

## Why

- **No window where running code and the schema disagree**, so a deploy does not turn into a burst of `500`s
- **The previous release stays a valid rollback target** while its columns are still in the schema

Reference: `<docs>/models.md` (Retrieving models, Defining fields) · `<docs>/migrations.md` (Changing a migration that has run, Running migrations in production) · `<docs>/schema.md` (Renaming and dropping columns) · `<docs>/upgrade.md` (v0.3.0) · Internal: `schema-backfill-in-batches`, `schema-lock-timeout-in-migrations`
