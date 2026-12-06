---
title: Set lock_timeout in Migrations That Alter Busy Tables
impact: HIGH
impactDescription: Prevents a quick ALTER TABLE from freezing every query on the table while it waits behind one long transaction
tags: laravel-rust, rust, postgresql, migrations, lock-timeout, alter-table, zero-downtime
---

## Set lock_timeout in Migrations That Alter Busy Tables

**Impact: HIGH (Prevents a quick ALTER TABLE from freezing every query on the table while it waits behind one long transaction)**

## Why It Matters

- **Even instant changes need the strongest lock**: adding a nullable column changes only the catalog, but `ALTER TABLE` still takes a lock that conflicts with every query on the table, plain `SELECT`s included (PostgreSQL calls it `ACCESS EXCLUSIVE`)
- **The queue is the outage**: if a long transaction (a report, a stuck job, an open `psql` session) has read the table, the `ALTER` waits for it. While it waits, every new query on the table waits behind the `ALTER`, so a change that takes milliseconds stops the app for as long as that transaction runs
- **Give up instead of waiting**: run `SET LOCAL lock_timeout` first in the migration. "When `migrate` accepts `&mut AnyTransaction<'_>`, Laravel wraps both your migration and its entry in the `migrations` table inside a single transaction", so `SET LOCAL` covers just this migration's statements (each lock it waits for), and "On PostgreSQL and SQLite, a failed migration rolls back cleanly without leaving partial schema changes behind, so you can fix the file and re-run `migrate`". A timed-out migration fails the deploy step, and nothing is recorded; run it again when the long transaction is gone
- **One table per migration** keeps each lock short and each retry simple
- **Tested on laravel-rust 0.2.0 on PostgreSQL 18**: while another transaction that had read `posts` stayed open for 5 s, the Incorrect migration waited about 4.7 s, and a plain `SELECT` on `posts` started after it waited about 4.4 s, behind the migration. With the Correct migration, the migration failed after about 3.15 s with `canceling statement due to lock timeout`, left no column behind, and the `SELECT` behind it waited about 2.85 s instead; with no other transaction open, the Correct migration added the column

## Incorrect

```rust
use laravel::db::AnyTransaction;

// ❌ Waits as long as any open transaction has touched posts, and blocks every query meanwhile
pub async fn migrate(tx: &mut AnyTransaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .alter("posts", |table| {
            table.string("subtitle").nullable();
        })
        .await
}
```

## Correct

```rust
use laravel::db::AnyTransaction;

// ✅ Gives up after 3 seconds; the transaction rolls back and migrate can run again later
pub async fn migrate(tx: &mut AnyTransaction<'_>) -> laravel::Result<()> {
    tx.query("SET LOCAL lock_timeout = '3s'").statement().await?;

    tx.schema()
        .alter("posts", |table| {
            table.string("subtitle").nullable();
        })
        .await
}
```

## Why

- **A blocked migration becomes a failed deploy step** after the timeout, not a stall that lasts as long as the other transaction
- **Queries queued behind a waiting migration are released when it gives up**: `lock_timeout` bounds how long the migration waits to acquire each lock, not how long it holds one once acquired, so keep the migration's work short (`schema-table-rewrites`)

Reference: `<docs>/migrations.md` (Migration structure, Running migrations, Running migrations in production) · `<docs>/schema.md` (Changing large tables) · Internal: `lock-bounded-waits`, `schema-table-rewrites`
