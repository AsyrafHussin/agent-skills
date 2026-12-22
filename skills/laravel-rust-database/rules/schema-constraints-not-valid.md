---
title: Add Constraints to Large Tables as NOT VALID, Then Validate Separately
impact: MEDIUM
impactDescription: Prevents a new CHECK or foreign key from blocking all writes while PostgreSQL checks every existing row
tags: laravel-rust, rust, postgresql, migrations, check-constraint, not-valid
---

## Add Constraints to Large Tables as NOT VALID, Then Validate Separately

**Impact: MEDIUM (Prevents a new CHECK or foreign key from blocking all writes while PostgreSQL checks every existing row)**

## Why It Matters

- **Adding a constraint checks every row under a strong lock**: `table.check(..)` on an existing table adds the constraint and checks all existing rows in the same statement, and writes to the table wait until it finishes
- **Split it in two**: `ADD CONSTRAINT ... NOT VALID` adds the constraint without checking existing rows; rows inserted or updated from then on are checked, and `VALIDATE CONSTRAINT` later checks the existing rows under a lock that lets inserts and updates continue. Adding the `NOT VALID` constraint is quick but still needs a lock that waits behind open transactions on the table, so give both migrations a `lock_timeout` (`schema-lock-timeout-in-migrations`). The schema builder has no `NOT VALID` option, so write both statements as SQL, each in its own migration
- **A `CHECK` passes `NULL`**: `CHECK (total >= 0)` accepts a `NULL` total; `orders.total` is already `NOT NULL` here. For a nullable column, a required value needs its own `NOT NULL` (or `CHECK (... IS NOT NULL)`)
- **Validation fails on bad rows**: fix existing violations (a backfill, `schema-backfill-in-batches`) before the validating migration runs
- **Catch the violation in code**: "Check constraints enforce a condition on every row written to a table"; `db::is_check_violation(&error)` matches a "`CHECK` constraint violation" so you can answer with a validation error instead of a `500`
- **Tested on laravel-rust 0.5.0 on PostgreSQL 18** (`orders`, 1,000,000 rows; checking them took under 0.1 s, so each migration's transaction was kept open 0.5 s longer to stand in for a larger table): an insert started during the Incorrect migration waited until it committed (asserted over 0.3 s; 0.5 to 0.7 s observed). An insert during the `VALIDATE CONSTRAINT` migration waited under 100 ms (asserted; about 1 ms observed). After `NOT VALID`, an insert with a negative total failed and `db::is_check_violation` returned `true`, so did an update of the existing bad row, a `CHECK (x >= 0)` column accepted `NULL`, while an existing negative row did not stop the constraint being added; `VALIDATE CONSTRAINT` then failed with `check constraint "orders_total_check" of relation "orders" is violated by some row` until that row was fixed

## Incorrect

```rust
use laravel::db::{Transaction, col};

// ❌ Checks every existing order while writes to orders wait
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .alter("orders", |table| {
            table.check("orders_total_check", col("total").ge(0));
        })
        .await
}
```

## Correct

```rust
use laravel::db::Transaction;

// ✅ Migration 1: enforced for new rows at once, existing rows not checked yet
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.query("SET LOCAL lock_timeout = '3s'").statement().await?;

    tx.query("ALTER TABLE orders ADD CONSTRAINT orders_total_check CHECK (total >= 0) NOT VALID")
        .statement()
        .await?;

    Ok(())
}
```

```rust
use laravel::db::Transaction;

// ✅ Migration 2: checks the existing rows while writes continue
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.query("SET LOCAL lock_timeout = '3s'").statement().await?;

    tx.query("ALTER TABLE orders VALIDATE CONSTRAINT orders_total_check").statement().await?;

    Ok(())
}
```

## Why

- **Writes keep flowing** while the existing rows are checked
- **New bad data is refused from the first migration on**, so the validation has a fixed set of rows to check

Reference: `<docs>/schema.md` (Check constraints, Changing large tables) · `<docs>/database.md` (Handling errors) · Internal: `schema-lock-timeout-in-migrations`, `schema-backfill-in-batches`
