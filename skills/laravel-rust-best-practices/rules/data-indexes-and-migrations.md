---
title: Index What You Filter, Sort and Join On, and Never Edit a Migration That Ran
impact: HIGH
impactDescription: Prevents full-table scans behind every list and lookup, duplicate rows from first_or_create, and schema changes that never apply
tags: laravel-rust, rust, migrations, indexes, foreign-keys, schema
---

## Index What You Filter, Sort and Join On, and Never Edit a Migration That Ran

**Impact: HIGH (Prevents full-table scans behind every list and lookup, duplicate rows from first_or_create, and schema changes that never apply)**

## Why It Matters

- **Indexes**: "Indexes let the database locate matching rows without scanning the entire table." Add one for each column set your queries filter and sort on together, in that order, such as `["user_id", "published_at"]` for a list of one user's posts, newest first
- **A foreign key is not an index**: `foreign_id("user_id").constrained()` adds the column and the constraint; it does not add an index. MySQL (InnoDB) creates one for a foreign key itself; PostgreSQL and SQLite do not. Add `table.index([..])` (or `.index()` on the column) for the joins and lookups you run. Tested on laravel-rust 0.7.0 on PostgreSQL 18: after `foreign_id("user_id").constrained()`, `pg_indexes` listed only `posts_pkey`, beside the `posts_user_id_foreign` constraint
- **Unique indexes behind uniqueness**: for `first_or_create` and `upsert`, "Add a unique index on the lookup columns ... so concurrent requests cannot insert duplicate rows". For `upsert`, "The identifying columns must have a unique index" on every database since 0.6.0, and a row that conflicts on another unique index fails with a unique violation (MySQL and MariaDB used to update that other row). On PostgreSQL 18, `upsert` on a column without one failed with the error `there is no unique or exclusion constraint matching the ON CONFLICT specification`. Since 0.5.0, a write retried after a lost connection can apply twice; with a unique index the retry fails with the unique violation instead, so write it as a no-op on repeat (`insert_or_ignore`, or `first_or_create` with the user in the lookup), as `jobs-payloads-retries-idempotency` explains
- **Forward only**: "Migrations are forward-only: there is no `down` function or rollback command". After a migration has run anywhere, "never edit or rename it: an edited migration will not run again, and a renamed migration will run a second time." Write a new migration instead
- **Names from 0.6.0 on**: default table names follow new plural rules, so a few models read another table than before (`Feedback` reads `feedback`, not `feedbacks`; `Medium` reads `media`). It still compiles; the first query fails on a missing table. "The `constrained` method in migrations follows the same rules". Keep an existing table with `#[model(table = "feedbacks")]`, and in new migrations name it with `.references("feedbacks")`
- **IP addresses on PostgreSQL** (since 0.6.0): `table.ip_address(..)` creates an `inet` column. "A `String` field can't read an `inet` column", so read it into `std::net::IpAddr`
- **Large PostgreSQL tables**: build indexes with `.online()` in a migration that takes `&Connection` instead of `&mut Transaction<'_>` (it cannot run inside a transaction). On PostgreSQL 18, `.online()` inside `db::transaction` failed with the error `CREATE INDEX CONCURRENTLY cannot run inside a transaction block`, and on `db::default_connection()?` it built the index

## Incorrect

```rust
use laravel::db::Transaction;

// ❌ The foreign key has no index, and the list query (user's posts, newest first) has none either
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .create("articles", |table| {
            table.id();
            table.foreign_id("user_id").constrained().cascade_on_delete();
            table.string("title");
            table.timestamp("published_at").nullable();
            table.timestamps();
        })
        .await
}
```

## Correct

```rust
use laravel::db::Transaction;

// ✅ One composite index serves "this user's articles, newest first" and the user_id lookup
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .create("articles", |table| {
            table.id();
            table.foreign_id("user_id").constrained().cascade_on_delete();
            table.string("slug").unique();
            table.string("title");
            table.timestamp("published_at").nullable();
            table.timestamps();

            table.index(["user_id", "published_at"]);
        })
        .await
}
```

## Why

- **Queries stay fast as tables grow**, without rewriting them
- **The schema history is reliable**: every environment runs the same migrations in the same order

Reference: `<docs>/migrations.md` (Migration structure, Changing a migration that has run) · `<docs>/schema.md` (Indexes, Foreign keys, Changing large tables) · `<docs>/models.md` (Finding or creating models, Inserting many rows) · `<docs>/database.md` (Handling errors, IP addresses) · `<docs>/upgrade.md` (v0.6.0) · Internal: `data-pagination-order`, `jobs-payloads-retries-idempotency`
