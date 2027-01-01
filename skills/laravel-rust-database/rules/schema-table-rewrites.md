---
title: Know Which Column Changes Rewrite the Table
impact: HIGH
impactDescription: Prevents migrations that lock a large table for the whole time PostgreSQL copies every row
tags: laravel-rust, rust, postgresql, migrations, alter-table, rewrite, defaults
---

## Know Which Column Changes Rewrite the Table

**Impact: HIGH (Prevents migrations that lock a large table for the whole time PostgreSQL copies every row)**

## Why It Matters

- **Some changes copy the table**: PostgreSQL rewrites every row for some `ALTER TABLE` forms, and other queries on the table wait until the copy finishes. "A change that completes instantly on a new table can block a busy production table for minutes if the database rewrites rows or locks writes"
- **Catalog-only in the tests**: adding a nullable column without a default, or a column with a constant default (`.default(false)`, `.default(0)`); lengthening a `string` with `.length(n).change()`
- **Rewrites in the tests**: a column whose default is computed per row (`.default(db::raw!("gen_random_uuid()"))`), and a type change from `integer` to `big_integer` with `.change()`. Adding `NOT NULL` fails when any existing row is `NULL` (a `.change()` without `.nullable()` failed on the `NULL` rows in the test). For these, add a nullable column, fill it in batches (`schema-backfill-in-batches`), and switch over in later migrations
- **`.change()` restates the whole column**: "Because `.change()` replaces the column's full definition, include every modifier the column should retain. Any modifier you omit is removed", so a forgotten `.nullable()` adds `NOT NULL`, and the migration fails if any row is `NULL`
- **Check before you deploy**: compare the table's `pg_relation_filenode` before and after running the migration on a copy of production; a new file node means the table was rewritten. `to_sql()` on a schema operation shows the statements without running them
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18** (`widgets`, 100,000 rows): the Incorrect migration took about 0.1 s (observed; longer on a larger table), a `SELECT` started 30 ms in finished only after it, and the table got a new file node (rewritten), as it did for `integer` to `big_integer` with `.change()`. The Correct migration, and `.length(500).change()` on a `string`, kept the same file node. Every existing row read `false` from the new `archived` column. `table.uuid("public_id").change()` without `.nullable()` failed with `column "public_id" of relation "widgets" contains null values`

## Incorrect

```rust
use laravel::db::{self, Transaction};

// ❌ A default computed per row: PostgreSQL rewrites every row under an exclusive lock
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .alter("widgets", |table| {
            table.uuid("public_id").default(db::raw!("gen_random_uuid()"));
        })
        .await
}
```

## Correct

```rust
use laravel::db::Transaction;

// ✅ Catalog-only changes: a constant default, and a nullable column to fill in batches later
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.query("SET LOCAL lock_timeout = '3s'").statement().await?;

    tx.schema()
        .alter("widgets", |table| {
            table.boolean("archived").default(false);
            table.uuid("public_id").nullable();
        })
        .await
}
```

## Why

- **Catalog-only changes do not grow with the table**: once the migration gets its lock (bounded by `schema-lock-timeout-in-migrations`), it holds it briefly
- **Per-row values arrive in batches** that never hold the whole table

Reference: `<docs>/schema.md` (Changing large tables, Changing columns, Defaults, Column modifiers, Introduction) · Internal: `schema-backfill-in-batches`, `schema-lock-timeout-in-migrations`
