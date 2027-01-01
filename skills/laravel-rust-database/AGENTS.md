# Laravel for Rust Database - Complete Guide

**Version:** 1.4.0
**Laravel for Rust:** 0.7.x (tested 0.7.0)
**PostgreSQL:** 18 (tested 18.7)
**Rust:** 1.99+
**Organization:** AsyrafHussin
**Date:** January 2027

## Overview

PostgreSQL practices for apps built with Laravel for Rust (the `laravel-rust` crate). Contains 31 rules across 7 categories. Each rule shows the common version and the version to write. Every Rust example compiles against `laravel-rust` 0.7.0, and each "Tested on laravel-rust 0.7.0 on PostgreSQL 18" note records what a test showed.

Laravel for Rust is in beta: check APIs against the docs bundled with the installed version (`~/.cargo/registry/src/*/laravel-rust-<version>/docs`, with the version from `Cargo.lock`), and re-check plans after an upgrade, since the SQL the builder generates can change. To upgrade from 0.5.x, follow the v0.6.0 and v0.7.0 sections of the upgrade guide (`docs/upgrade.md`, or the `upgrading-laravel-rust` skill a new app ships). Among the 0.6.0 and 0.7.0 changes these rules cover: `table.ip_address(..)` creates an `inet` column on PostgreSQL, which a `String` field cannot read (`type-ip-address-inet`); `json_contains` can use a GIN index (`type-jsonb-with-gin`); models sort and filter by a relationship's `sum`, `avg`, `min` and `max` (`query-relationship-aggregate-order`); `lock_for_no_key_update` lets inserts of child rows through a row lock (`lock-read-modify-write`); and query listeners report the app's line for model queries (`diag-explain-built-queries`). From 0.5.0, still current: when the connection drops, Laravel runs a query once more on a new connection, writes included, except inside a transaction or for a cursor, so a write that had already committed can be applied twice (`lock-read-modify-write`, `type-decimal-for-money`), and a pooled connection idle for more than one second is pinged before reuse (`ops-pool-size`). From 0.4.0: `cursor_paginate` sends a row comparison that seeks a composite index when two or more order columns all sort in the same direction, `Decimal::round` rounds halfway values away from zero, `fresh` and `refresh` read from the writer, and `db::in_transaction()` reports an open transaction. Topics already covered elsewhere are not repeated: eager loading, transactions, chunking, pagination order, foreign-key and online indexes and atomic increments are in `laravel-rust-best-practices`; raw SQL injection is in `laravel-rust-audit`; database assertions are in `laravel-rust-testing`.

## Categories

This guide is organized into 7 categories:

1. **Locking and Concurrency** (CRITICAL) — Row locks for read-modify-write (no-key locks), skip_locked claims, lock order and deadlocks, bounded lock waits, SERIALIZABLE with retries
2. **Queries** (HIGH) — Date ranges, subqueries instead of ID lists, bulk writes in chunks, pagination on large tables, full-text search, sorting by relationship aggregates
3. **Indexes** (HIGH) — Composite column order, partial indexes, lower(email) expression indexes, trigram indexes
4. **Schema Changes** (HIGH) — lock_timeout, table rewrites, batched backfills, NOT VALID constraints, deploy order for columns, invalid leftovers from online index builds
5. **Diagnosing** (HIGH) — db::listen for slow queries, EXPLAIN of the builder's SQL, ANALYZE after bulk loads
6. **Column Types** (MEDIUM) — decimal for money, jsonb with GIN, string lengths and validation, inet for IP addresses
7. **Connections and Operations** (MEDIUM) — Pool size, statement timeouts, read replicas, cache invalidation after commit

## Reviewing Database Code

1. **Explain the hot queries**: for each list, search and dashboard query on a large table, run the `explain` helper from `diag-explain-built-queries` on a copy of production data after `ANALYZE` (for builder queries `to_sql()` represents; a paginator adds its own conditions when it runs)
2. **Search for these patterns.** A match is a place to read, not a finding

| Search for | What to confirm | Rule |
|---|---|---|
| A read, an `if` on its value, then `update!` of the same row | `lock_for_no_key_update` or `lock_for_update` in the transaction, or the condition in a single `update!` in a transaction | `lock-read-modify-write` |
| A write that must happen once (`-=`, `+=`, an insert of a payment or order) | A unique key the server trusts under a unique index, written so a repeat is a no-op (`insert_or_ignore`, or `first_or_create` with the user in the lookup); a transaction only stops Laravel's own retry | `lock-read-modify-write`, `type-decimal-for-money` |
| `skip_locked()` | The query and the write that claims the row are in one `db::transaction` | `lock-skip-locked-claims` |
| Two or more `lock_for_update` reads in one transaction | One query ordered by id, and `transaction_with_attempts` | `lock-order-and-deadlocks` |
| `lock_for_update` in request handlers; HTTP calls, mail or sleeps inside `db::transaction` | `no_wait` or `lock_timeout`; slow work after the commit | `lock-bounded-waits`, `ops-pool-size` |
| `count()` followed by `create!` to enforce a limit | `SERIALIZABLE` with `transaction_with_attempts`, or a parent-row lock | `lock-serializable-retries` |
| `is_today`, `is_before_today`, `is_after_today`, `.date()`, `.year()` in filters on large tables | A `ge`/`lt` range on the column | `query-dates-as-ranges` |
| `pluck(..)` whose result goes into `is_in(..)` | `select_column` subquery or `has_where` | `query-subqueries-not-id-lists` |
| `create!` inside a loop over imported rows; one `insert` of a whole file | `insert` in chunks sized from the bindings per row | `query-bulk-writes` |
| `paginate` on large tables; deep `for_page` pages | `simple_paginate` to skip the count; `cursor_paginate` with an index on its order columns for deep pages; `reltuples` for rough totals | `query-large-table-pagination` |
| `contains`, `starts_with`, `like` on large text columns | A trigram index, or `db::search` with a matching `full_text` index | `index-trigram-for-contains`, `query-full-text-search` |
| New list queries; single-column indexes beside multi-column filters | A composite index in equality-then-sort order | `index-composite-order` |
| Email or username lookups and uniqueness | A `lower(..)` unique index and the same expression in the query | `index-expression-lower` |
| `json_contains` and `->` paths in filters; `table.json(..)` | `jsonb`, a GIN index, and `json_contains` on the whole column | `type-jsonb-with-gin` |
| `.avg(`, `.min(`, `.max(` of a relationship in `order_by` | `.has(..)` on the relationship; an index on the child's foreign key and column | `query-relationship-aggregate-order` |
| `ip_address` in migrations; `String` fields for IP addresses | `IpAddr` fields; `<<=` and a GiST index for network checks | `type-ip-address-inet` |
| `alter(` in a migration on an existing large table | `SET LOCAL lock_timeout`; no rewrite; a nullable column plus batches | `schema-lock-timeout-in-migrations`, `schema-table-rewrites` |
| `UPDATE` of a whole table in a migration | A non-transactional migration with batches | `schema-backfill-in-batches` |
| `table.check(..)` or new foreign keys on existing tables | `NOT VALID`, then `VALIDATE CONSTRAINT` | `schema-constraints-not-valid` |
| `drop_column`, `rename_column` | The running release no longer declares or reads the column | `schema-deploy-order-for-columns` |
| `CREATE INDEX` and standalone `index(..).online()` on tables with data | An `&Connection` migration that drops an invalid leftover index first | `schema-online-index-retries`, `index-composite-order` |
| `double`, `float` and `f64` for amounts | `decimal` and `Decimal` | `type-decimal-for-money` |
| `string(..)` columns filled from input | `max_length` that fits the column | `type-string-length` |
| `DB_MAX_CONNECTIONS`, `max_connections(..)`; `SET statement_timeout` | All pools of all processes under each server's limit; `initialize` on each pool | `ops-pool-size`, `ops-statement-timeout` |
| `DB_READ_HOSTS` | `PreventStaleDatabaseReads`; writer reads for decisions | `ops-read-replicas` |
| `cache::forget` next to writes | Called through `db::after_commit` | `ops-cache-invalidate-after-commit` |
| Imports, seeders and backfills followed by queries | `ANALYZE` on the filled tables (statistics); GIN pending-list cleanup only if it affects queries | `diag-analyze-after-bulk-loads` |

3. **Report each finding** with the file and line, what happens (the plan node, the error, or the data affected), the rule, and the fix from the rule's Correct example.

---

## Lock or Condition the Row When a Write Depends on What You Read

**Impact: CRITICAL (Prevents overdrafts, oversold stock and lost updates when two requests change the same row at once)**

## Why It Matters

- **The race**: "When two concurrent requests read and update the same row, such as an account balance, one write can silently overwrite the other." A transaction alone does not stop it: at PostgreSQL's default isolation level a plain `SELECT` takes no row lock, so two transactions can read the same balance, both pass the check, and both write
- **Lock the row you are about to change**: inside `db::transaction`, add `lock_for_update()` to the read, "which blocks other transactions from modifying or locking the selected rows until your transaction ends". The second request then reads the balance the first one committed
- **Let child rows through (since 0.6.0)**: "On PostgreSQL, `lock_for_update` also makes other transactions wait before they insert a row whose foreign key references the locked row, such as a new order for a locked customer. If you won't change the locked row's key or delete the row, use `lock_for_no_key_update` to let those inserts through". A withdrawal changes the balance, not the key, so the Correct `withdraw` uses it; two withdrawals still take turns, because the lock conflicts with itself
- **Or put the check in the write**: when the decision is a simple comparison, one `update!` on a query whose filter holds the condition (`balance >= amount`) and `-=` changes the row only if the condition still holds, and returns how many rows it changed. PostgreSQL still locks the row for the update itself; what goes away is the separate locking read
- **Run that write in a transaction, and make it idempotent if callers retry**: since 0.5.0, outside a transaction Laravel reruns a statement once on a new connection if the connection drops, so a decrement that had already committed applies twice ("If the database commits a write before the connection drops, the retry can apply it twice"). Inside `db::transaction` there is no retry, but a drop during the commit leaves the outcome unknown (a transaction observer reports `Unknown` "if the connection drops before the database replies"), and the balance cannot tell you which: a transaction only stops Laravel's own retry. When a client or a queued job may retry, give the withdrawal a unique key the server trusts (a client idempotency key that stays the same across attempts), record it in the same transaction with `insert_or_ignore` under a unique index scoped to the user, and treat 0 rows inserted as already done. The locking `withdraw` already runs in a transaction
- **`-=` alone is not a check**: an atomic decrement (`data-writes-with-fill-structs` in `laravel-rust-best-practices`) never loses an update, but it takes the balance below zero; the condition has to be part of the same statement
- **Validate the input and the owner**: a negative amount turns a withdrawal into a deposit, so reject amounts that are not positive (and, for money, have more than two decimal places). Scope the row to its owner in the same query (`Account::user_id.eq(user_id)`), so a handler that passes a user's ID cannot move another user's money (`auth-authorize-records` in `laravel-rust-best-practices`)
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18** (asserted): with a balance of 100.00 and two concurrent withdrawals of 80.00 (a third transaction held the row for 400 ms so both read before either wrote), the Incorrect function returned `true` for both and left a balance of 20.00, so two withdrawals were accepted and only one was reflected in the balance. Both Correct functions returned `true` once and `false` once and left 20.00. Both Correct functions returned `false` for an amount of `-5.00`, for `0.001`, and for another user's account, and left the balance unchanged. Through a proxy that closed the connection after PostgreSQL answered (so the app never saw the answer), the 0.4.0 form of `withdraw_if_covered`, the same `update!` outside a transaction, returned `true` and took a withdrawal of 30.00 from 100.00 twice, leaving 40.00; the Correct `withdraw_if_covered`, with the answer to its commit dropped, returned an error for which `db::is_lost_connection` was `true` (observed message `connection closed`) and took 30.00 once. While a transaction held an account with `lock_for_update` for 300 ms, an insert into a table with a foreign key to `accounts` waited until it ended (about 250 ms, observed); with `lock_for_no_key_update` it waited under 50 ms (about 2 ms, observed)

## Incorrect

```rust
use laravel::db;
use laravel::model::update;
use laravel::numeric::Decimal;

use crate::models::Account;

// ❌ Two concurrent calls both read the old balance, both pass the check, and the second write
// overwrites the first: two withdrawals succeed against money that was there once
pub async fn withdraw(user_id: u64, account_id: i64, amount: &Decimal) -> laravel::Result<bool> {
    db::transaction(async |_| {
        let mut account = Account::query()
            .filter(Account::id.eq(account_id) & Account::user_id.eq(user_id))
            .first_or_fail()
            .await?;

        if &account.balance < amount {
            return Ok(false);
        }

        let balance = &account.balance - amount;
        update!(account { balance: balance }).await?;

        Ok(true)
    })
    .await
}
```

## Correct

```rust
use laravel::db;
use laravel::model::update;
use laravel::numeric::Decimal;

use crate::models::Account;

/// A withdrawal amount must be positive and in whole cents.
fn valid_amount(amount: &Decimal) -> bool {
    amount > &Decimal::from(0) && amount.round(2) == *amount
}

// ✅ The second call waits at the locked read until the first commits, then sees the new balance;
// inserts of rows that reference the account (a ledger entry) do not wait for the lock
pub async fn withdraw(user_id: u64, account_id: i64, amount: &Decimal) -> laravel::Result<bool> {
    if !valid_amount(amount) {
        return Ok(false);
    }

    db::transaction(async |_| {
        let Some(mut account) = Account::query()
            .filter(Account::id.eq(account_id) & Account::user_id.eq(user_id))
            .lock_for_no_key_update()
            .first()
            .await?
        else {
            return Ok(false);
        };

        if &account.balance < amount {
            return Ok(false);
        }

        update!(account { balance -= amount.clone() }).await?;

        Ok(true)
    })
    .await
}

// ✅ One statement: the row changes only if it is the user's and the balance still covers the amount.
// In a transaction, so Laravel does not run it a second time after a lost connection
pub async fn withdraw_if_covered(user_id: u64, account_id: i64, amount: &Decimal) -> laravel::Result<bool> {
    if !valid_amount(amount) {
        return Ok(false);
    }

    let changed = db::transaction(async |_| {
        update!(Account::query().filter(
            Account::id.eq(account_id) & Account::user_id.eq(user_id) & Account::balance.ge(amount)
        ) {
            balance -= amount.clone(),
        })
        .await
    })
    .await?;

    Ok(changed == 1)
}
```

## Why

- **The check and the write see the same row**: a lock makes the requests for one row take turns, and leaves other rows alone
- **The conditional update needs no separate locking read**, and its affected-row count tells you whether it applied; in a transaction, Laravel's own retry after a lost connection cannot apply it twice

Reference: `<docs>/queries.md` (Pessimistic locking, Non-key updates) · `<docs>/models.md` (Incrementing a column, Updating many rows) · `<docs>/database.md` (Transactions, Handling errors, Observing a transaction) · Internal: `lock-order-and-deadlocks`, `lock-bounded-waits`, `laravel-rust-best-practices`

---

## Claim Work Rows With skip_locked Inside the Transaction That Marks Them

**Impact: CRITICAL (Prevents two workers processing the same row, which sends duplicate exports, emails or charges)**

## Why It Matters

- **The pattern**: "Call `skip_locked()` to omit rows locked by other transactions, which is useful when multiple workers claim jobs from a shared table". Each worker locks the next free row, marks it as taken, and commits; the others skip the locked row instead of waiting for it
- **The lock lasts as long as the transaction**: row locks are held "until your transaction ends". Outside `db::transaction`, the `SELECT ... FOR UPDATE SKIP LOCKED` is its own transaction, so the lock is gone by the time your code runs the `update!`, and a second worker can select the same row. The queries docs' own `skip_locked` snippet runs a bare query; put it in a transaction with the write that claims the row
- **What `skip_locked` adds**: on a query without a lock, it adds `for update skip locked` (the doc comment on `skip_locked` in the `laravel-rust-database` crate says so, and `to_sql()` showed `for update skip locked`)
- **Filter and order on an index**: the claim query runs on every poll; index the filter, such as a partial index on unclaimed rows (`index-partial`)
- **Queue jobs instead when you can**: for background work in general, dispatch queued jobs (`run-background-vs-queue` in `laravel-rust-best-practices`). On PostgreSQL, the `database` queue driver (0.4.0 to 0.7.0) claims each job in a single `UPDATE` whose filter picks the next job's id with `skip_locked` (in the `laravel-rust-queue` crate's `queue/database.rs`), so queued jobs need none of this code. Use this pattern for rows that are your own domain data, such as exports or payouts
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18**: two workers running the Incorrect claim at the same moment claimed the same export in most rounds (observed, timing dependent: 16 to 18 of 20 rounds in six runs). When a third transaction held writes to the table back for 300 ms (`LOCK TABLE ... IN SHARE MODE`, which lets `FOR UPDATE` reads through), as a slow server can, and the second worker polled once the first one's update was waiting, both workers claimed the same export in 20 of 20 rounds (asserted). Under the same hold, the Correct claim gave the two workers different exports in all 20 rounds (asserted). `to_sql()` of a query with `skip_locked()` showed `for update skip locked`

## Incorrect

```rust
use laravel::model::update;

use crate::models::Export;

// ❌ The SELECT ... FOR UPDATE SKIP LOCKED commits on its own, so its lock is released before
// the update; another worker can claim the same export in between
pub async fn claim_next(worker: &str) -> laravel::Result<Option<Export>> {
    let Some(mut export) = Export::query()
        .filter(Export::started_at.is_null())
        .order_by(Export::id)
        .skip_locked()
        .first()
        .await?
    else {
        return Ok(None);
    };

    update!(export { started_at: laravel::now(), worker: worker }).await?;

    Ok(Some(export))
}
```

## Correct

```rust
use laravel::db;
use laravel::model::update;

use crate::models::Export;

// ✅ The lock is held until the claim commits; other workers skip this row and take the next
pub async fn claim_next(worker: &str) -> laravel::Result<Option<Export>> {
    db::transaction(async |_| {
        let Some(mut export) = Export::query()
            .filter(Export::started_at.is_null())
            .order_by(Export::id)
            .skip_locked()
            .first()
            .await?
        else {
            return Ok(None);
        };

        update!(export { started_at: laravel::now(), worker: worker }).await?;

        Ok(Some(export))
    })
    .await
}
```

## Why

- **Each row is claimed once**: the lock and the mark that claims the row commit together
- **Workers do not queue behind each other's claimed rows**: a row another worker has locked is skipped. `skip_locked` applies to row locks only; a table-level lock (a migration's `ALTER TABLE`, for example) still makes the query wait
- **Do the slow work after the claim commits**, not inside the claiming transaction, so the lock is short (`lock-bounded-waits`)

Reference: `<docs>/queries.md` (Pessimistic locking) · `<docs>/database.md` (Transactions) · Internal: `index-partial`, `lock-bounded-waits`

---

## Bound How Long a Request Waits for a Lock, and Hold Locks Briefly

**Impact: HIGH (Prevents requests piling up behind one slow transaction until the pool and the server run out of workers)**

## Why It Matters

- **Row locks wait without limit by default**: "By default, a locking query waits until conflicting locks are released." If the holder is a slow job, or a transaction that makes an HTTP call, every request for that row waits as long, each one holding a pooled connection (`ops-pool-size`)
- **Fail fast**: `no_wait()` makes the query "fail immediately when a row is locked". It covers row locks only: a conflicting table lock still makes the query wait (bound that with `lock_timeout`). Turn that error into an answer that the row is busy, instead of a `500`. PostgreSQL reports it with SQLSTATE `55P03`; Laravel has no helper for it (the helpers are `is_unique_violation`, `is_foreign_key_violation`, `is_check_violation` and `is_lost_connection`), so check the code on `db::DatabaseError` with `as_server_error()`
- **Or wait a little**: `SET LOCAL lock_timeout` as the first statement of a `db::transaction` limits every lock wait in that transaction and ends with the transaction; call such code outside any other transaction. It fails with the same `55P03`
- **Keep the holder short**: lock, write and commit; send mail, call APIs and render after the commit (`db::after_commit`, or a queued job). A transaction stays open, and its locks held, for as long as its closure runs
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18**: while another transaction held the export row for 1.5 s, the Incorrect function waited about 1.4 s; `start_export_now` returned `None` after a few milliseconds (under 200 ms asserted; 1 to 6 ms in most runs and 102 ms in one, observed) with the error `could not obtain lock on row in relation "exports"`, and `start_export_within` returned `None` after 200 to 600 ms (the 200 ms timeout plus the round trips; 0.28 to 0.43 s observed) with `canceling statement due to lock timeout`. Afterwards, `SHOW lock_timeout` on five pooled connections returned `0` on each, so the `SET LOCAL` had ended with its transaction. With no other holder, `start_export_now` started the export, and a second call for the same export returned `None` instead of overwriting `started_at` and `worker`; `start_export_within` did the same on a fresh export

## Incorrect

```rust
use laravel::db;
use laravel::model::update;

use crate::models::Export;

// ❌ Waits for as long as any other transaction holds the row
pub async fn start_export(export_id: i64, worker: &str) -> laravel::Result<Export> {
    db::transaction(async |_| {
        let mut export = Export::query().lock_for_update().find_or_fail(export_id).await?;

        update!(export { started_at: laravel::now(), worker: worker }).await?;

        Ok(export)
    })
    .await
}
```

## Correct

```rust
use laravel::db;
use laravel::model::update;

use crate::models::Export;

/// PostgreSQL's SQLSTATE for "lock not available", from `no_wait` and `lock_timeout`.
fn is_lock_not_available(error: &laravel::Error) -> bool {
    error
        .downcast_ref::<db::DatabaseError>()
        .and_then(|error| error.as_server_error())
        .is_some_and(|server| server.code.as_deref() == Some("55P03"))
}

// ✅ Fails at once when the row is locked. None: busy, already started, or no such export
pub async fn start_export_now(export_id: i64, worker: &str) -> laravel::Result<Option<Export>> {
    let result = db::transaction(async |_| {
        let Some(mut export) = Export::query()
            .filter(Export::id.eq(export_id) & Export::started_at.is_null())
            .lock_for_update()
            .no_wait()
            .first()
            .await?
        else {
            return Ok(None);
        };

        update!(export { started_at: laravel::now(), worker: worker }).await?;

        Ok(Some(export))
    })
    .await;

    match result {
        Ok(export) => Ok(export),
        Err(error) if is_lock_not_available(&error) => Ok(None),
        Err(error) => Err(error),
    }
}

// ✅ Waits at most 200 ms for any lock in this transaction. Call it outside any other
// transaction
pub async fn start_export_within(export_id: i64, worker: &str) -> laravel::Result<Option<Export>> {
    let result = db::transaction(async |_| {
        db::query!("SET LOCAL lock_timeout = '200ms'").statement().await?;

        let Some(mut export) = Export::query()
            .filter(Export::id.eq(export_id) & Export::started_at.is_null())
            .lock_for_update()
            .first()
            .await?
        else {
            return Ok(None);
        };

        update!(export { started_at: laravel::now(), worker: worker }).await?;

        Ok(Some(export))
    })
    .await;

    match result {
        Ok(export) => Ok(export),
        Err(error) if is_lock_not_available(&error) => Ok(None),
        Err(error) => Err(error),
    }
}
```

## Why

- **One slow holder no longer stalls every request** for the same row: with `no_wait` the request does not wait for the row lock, and `lock_timeout` caps each lock wait in the transaction (other work in the transaction, and a table lock under `no_wait`, can still keep the connection longer)
- **The caller decides**: answer that the export is busy, or retry later from a job

Reference: `<docs>/queries.md` (Pessimistic locking) · `<docs>/database.md` (Handling errors, After-commit work) · Internal: `lock-read-modify-write`, `ops-pool-size`, `schema-lock-timeout-in-migrations`

---

## Lock Rows in One Order, and Retry Deadlocks With transaction_with_attempts

**Impact: HIGH (Prevents transfers and batch updates failing with deadlock errors under load)**

## Why It Matters

- **How a deadlock happens**: a transfer from account 1 to 2 locks 1 then 2; a transfer from 2 to 1 at the same moment locks 2 then 1. Each waits for the other, and PostgreSQL aborts one of them. "Under high concurrency, two transactions can deadlock and cause the database to abort one of them"; with `?` that becomes a `500`
- **Lock in a fixed order**: lock every row the transaction needs in one query ordered by the primary key (`is_in([..])`, `order_by(id)`, `lock_for_update()`). Every transfer then locks the lower id first, so they queue instead of deadlocking
- **Retry what is left**: `transaction_with_attempts` "retries the closure automatically when a deadlock or MySQL/SQLite lock wait timeout occurs". On PostgreSQL it also retries serialization failures (`lock-serializable-retries`). "Each attempt runs a fresh copy of the closure, so the closure must be `Clone`", and "Keep side effects that can't run twice, including sending an email, out of the closure"
- **Only the outermost transaction can retry**: called inside another transaction on the same connection, the closure runs once in a savepoint (in the `laravel-rust-database` crate, `retry_policy` in `db/connection.rs` allows one attempt inside a transaction, and the doc comment on `transaction` says the callback then runs in a savepoint)
- **Validate before locking**: reject a transfer to the same account, an amount that is not positive or not in whole cents, a source account the caller does not own, and a balance that does not cover the amount, so a transfer can neither reverse direction nor overdraw
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18** (asserted): running the Incorrect transfer from 1 to 2 and from 2 to 1 at the same time, 10 times, failed with `deadlock detected` in at least one round (4 to 7 of the 10 rounds in six runs, observed; the error message also names the connection, the driver and the SQL). The Correct transfer never failed in 10 rounds, and the two balances always added up to the starting total. The Correct transfer returned `false`, and changed nothing, for a negative amount, an amount above the balance, the same account on both sides, and a source account owned by another user

## Incorrect

```rust
use laravel::db;
use laravel::model::update;
use laravel::numeric::Decimal;

use crate::models::Account;

// ❌ Locks the source first: transfers in opposite directions lock the same two rows in
// opposite orders and deadlock
pub async fn transfer(user_id: u64, from: i64, to: i64, amount: &Decimal) -> laravel::Result<bool> {
    db::transaction(async |_| {
        let mut source = Account::query()
            .filter(Account::id.eq(from) & Account::user_id.eq(user_id))
            .lock_for_update()
            .first_or_fail()
            .await?;
        let mut target = Account::query().lock_for_update().find_or_fail(to).await?;

        if source.balance < *amount {
            return Ok(false);
        }

        update!(source { balance -= amount.clone() }).await?;
        update!(target { balance += amount.clone() }).await?;

        Ok(true)
    })
    .await
}
```

## Correct

```rust
use laravel::db;
use laravel::model::update;
use laravel::numeric::Decimal;

use crate::models::Account;

// ✅ Both rows locked in one query, lowest id first; the caller must own the source account;
// a deadlock that still happens is retried
pub async fn transfer(user_id: u64, from: i64, to: i64, amount: &Decimal) -> laravel::Result<bool> {
    if from == to || amount <= &Decimal::from(0) || amount.round(2) != *amount {
        return Ok(false);
    }

    db::transaction_with_attempts(3, async |_| {
        let accounts = Account::query()
            .filter(Account::id.is_in([from, to]))
            .order_by(Account::id)
            .lock_for_update()
            .get()
            .await?;

        let source = accounts.iter().find(|a| a.id == from && a.user_id == user_id).cloned();
        let target = accounts.iter().find(|a| a.id == to).cloned();

        let (Some(mut source), Some(mut target)) = (source, target) else {
            return Ok(false);
        };

        if source.balance < *amount {
            return Ok(false);
        }

        update!(source { balance -= amount.clone() }).await?;
        update!(target { balance += amount.clone() }).await?;

        Ok(true)
    })
    .await
}
```

## Why

- **No cycle, no deadlock**: transactions that want the same rows wait in line
- **The retry covers the rest**, such as a batch that touches rows in an order you do not control, without retrying constraint violations or your own errors

Reference: `<docs>/database.md` (Handling deadlocks, Transactions) · `<docs>/queries.md` (Pessimistic locking) · Internal: `lock-read-modify-write`, `lock-serializable-retries`

---

## Use SERIALIZABLE With transaction_with_attempts When a Rule Spans Several Rows

**Impact: HIGH (Prevents limits such as at most three drafts per user, or one booking per slot, being broken by concurrent requests)**

## Why It Matters

- **Count, then insert is a race**: two requests both count two drafts, both insert, and the user has four. There is no single row to lock with `lock_for_update` (the rows that matter are the ones being inserted), and a unique index cannot express a limit of three
- **SERIALIZABLE makes PostgreSQL detect it**: run `SET TRANSACTION ISOLATION LEVEL SERIALIZABLE` as the first statement inside the transaction. When two serializable transactions read and write in a way no one-at-a-time order could produce, PostgreSQL aborts one with a serialization failure (SQLSTATE `40001`)
- **Retry the aborted one**: `db::transaction_with_attempts` runs the closure again on a deadlock and, on PostgreSQL, on a serialization failure (SQLSTATE `40001` and `40P01`; `is_retryable` in the `laravel-rust-database` crate's `db/driver/error.rs` retries exactly these two on PostgreSQL, and the test below showed the retry). The retry sees the other request's committed row and refuses. "Each attempt runs a fresh copy of the closure, so the closure must be `Clone`"
- **Laravel has no isolation-level setting**: the `SET TRANSACTION` statement must come before any other query in the transaction, so make it the closure's first line, and call the function outside any other transaction: inside one, `transaction_with_attempts` runs the closure once in a savepoint (`lock-order-and-deadlocks`), where `SET TRANSACTION` fails (`must not be called in a subtransaction` in the test) and nothing is retried. Since 0.4.0, "To check whether a transaction is open on the default connection, call `db::in_transaction()`"; the Correct function uses it to refuse that case before it queries
- **Every path must follow the same protocol**: the database detects conflicts only among serializable transactions. Every write that can change a user's draft count is part of the protocol: creating a draft, moving a post into or out of `draft`, and moving a post to another owner. Each must run as a serializable transaction (`SET TRANSACTION ISOLATION LEVEL SERIALIZABLE` first, inside `transaction_with_attempts`) that re-counts the affected users' drafts before it writes; one that runs in a plain transaction bypasses the check. When all attempts fail, `transaction_with_attempts` returns the last error; report that the request could not be completed and let the caller retry, never treat it as success
- **The simpler alternative** when the rule belongs to one parent row: lock that row first (`User::query().lock_for_update().find_or_fail(user_id)`), so requests for the same user run one at a time (`lock-read-modify-write`). It works only if every path that adds or moves a draft locks the same user row (both users' rows, in id order, for a move) and re-counts before writing
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18**: a user had two drafts and two requests created a draft at the same time (a third transaction held inserts back for 300 ms so both counted first). The Incorrect function returned `true` twice and left four drafts. The Correct function returned `true` once and `false` once and left three. The same race with a single attempt (no retry) failed with `could not serialize access due to read/write dependencies among transactions`. `SET TRANSACTION` after another query in the same transaction failed with `SET TRANSACTION ISOLATION LEVEL must be called before any query`. Called inside `db::transaction`, the Correct function returned its error and created no draft

## Incorrect

```rust
use laravel::db;
use laravel::model::create;

use crate::models::Post;

// ❌ Both requests count 2 drafts and both insert: the limit of 3 is broken
pub async fn create_draft(user_id: u64, title: &str) -> laravel::Result<bool> {
    db::transaction(async |_| {
        let drafts = Post::query().filter(Post::user_id.eq(user_id) & Post::status.eq("draft")).count().await?;

        if drafts >= 3 {
            return Ok(false);
        }

        create!(Post { user_id: user_id, title: title, body: "", status: "draft" }).await?;

        Ok(true)
    })
    .await
}
```

## Correct

```rust
use laravel::db;
use laravel::model::create;

use crate::models::Post;

// ✅ PostgreSQL aborts one of two conflicting transactions; the retry sees the other's draft
pub async fn create_draft(user_id: u64, title: &str) -> laravel::Result<bool> {
    // Inside another transaction the closure would run once, in a savepoint, where SET TRANSACTION fails
    if db::in_transaction()? {
        return Err(laravel::Error::msg("create_draft must run outside a transaction"));
    }

    db::transaction_with_attempts(5, async |_| {
        db::query!("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE").statement().await?;

        let drafts = Post::query().filter(Post::user_id.eq(user_id) & Post::status.eq("draft")).count().await?;

        if drafts >= 3 {
            return Ok(false);
        }

        create!(Post { user_id: user_id, title: title, body: "", status: "draft" }).await?;

        Ok(true)
    })
    .await
}
```

## Why

- **The limit holds between callers that use this function**, without a lock you would have to find a row for
- **Retries are automatic and bounded**; keep side effects that cannot run twice out of the closure (`db::after_commit` or a queued job)

Reference: `<docs>/database.md` (Handling deadlocks, After-commit work) · Internal: `lock-read-modify-write`, `lock-order-and-deadlocks`

---

## Import Rows With insert or upsert in Chunks, Not create! in a Loop

**Impact: HIGH (Prevents imports that run one statement per row, and batch statements that fail past the parameter limit)**

## Why It Matters

- **A loop of `create!`** sends one `INSERT` per row, each a round trip and, outside a transaction, a commit. "When importing a large batch of records, inserting them one by one with `create!` is slow and you rarely need every hydrated model back. " The models docs point to `insert` with the `row!` macro, or a list of fill structs, which writes all rows in one statement
- **One statement has a limit**: every column of every row is a bound parameter, and "very large batch inserts can hit your database's parameter limit (65,535 on PostgreSQL and MySQL, and 32,766 on SQLite). For large imports, iterate in chunks". Size each batch from the bindings per row: a `posts` row from `row!` binds five values (`user_id`, `title`, `body` and the two timestamps that `insert` sets), so a single statement fits at most 13,107 of them, and the example's 1,000 rows bind 5,000. A table with 70 bound columns would need batches under 936 rows
- **Rows that may exist**: `upsert` inserts new rows and updates existing ones "in a single statement", and "The identifying columns must have a unique index"
- **What bulk writes skip**: this rule builds on `data-writes-with-fill-structs` in `laravel-rust-best-practices`, which covers that `insert` and `upsert` skip hooks, events and search syncing
- **One transaction is a trade-off**: it makes the import all or nothing, and it also holds its row locks and grows its rollback work for the whole import. For very large imports, commit per chunk and make the import resumable instead (`schema-backfill-in-batches`)
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18**: importing 2,000 rows with the Incorrect loop ran 2,000 `insert` statements; the Correct import ran 2 (chunks of 1,000) and inserted the same 2,000 rows. A single `Post::insert` of 14,000 rows failed with `value too large to transmit` (observed; the 70,000 parameters are over the limit); 13,000 rows in one statement succeeded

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

---

## Filter Days With a Timestamp Range, Not is_today or date()

**Impact: HIGH (Prevents day filters and date pickers from scanning the whole table despite an index)**

## Why It Matters

- **What the helpers send**: on PostgreSQL, `Order::placed_at.is_today()` compiles to `"orders"."placed_at"::date = $1` and `col("placed_at").date().eq(day)` to `"placed_at"::date = $1`. The cast is applied to each row's value, so a plain index on `placed_at` cannot serve it as a range (for this `timestamp without time zone` column an expression index on `(placed_at::date)` could, but the range below needs no extra index)
- **Compare the column itself**: `ge(start)` and `lt(end)` on the timestamp leave the column bare, so the index can serve the range as an index condition. The docs build exactly this range for a user's day: "When you need "today" in a specific user's timezone, query the range between the start and end of their day instead"
- **Same result in UTC**: `is_today` compares with "today's date in UTC". The schema builder's `timestamp` columns are `timestamp without time zone` holding UTC, and the app's sessions reported `TimeZone` `UTC` (Laravel sets it on each new connection; do not change it in `initialize`, see `ops-statement-timeout`), so the range from UTC midnight to the next UTC midnight matched the same rows. On a `timestamp with time zone` column, which `timestamp_tz` and `timestamps_tz()` create (since 0.4.0), `is_today()` and the UTC range also matched the same rows in the test. Compute each boundary as the start of its own day (`tomorrow()` then `start_of_day()`), not start plus 24 hours, so a day that is 23 or 25 hours long in the user's zone is still one calendar day
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18** (200,000 orders over 200 days, an index on `placed_at`, after `VACUUM ANALYZE`; asserted): the Incorrect count applied `::date` as a `Filter`, never as an index condition, so it read every row (a parallel `Seq Scan`, observed); the range count returned the same 1,000 orders using `orders_placed_at_index` as an index condition (an `Index Only Scan`, observed). `to_sql()` showed the two SQL forms above

## Incorrect

```rust
use crate::models::Order;

// ❌ "orders"."placed_at"::date = $1 on PostgreSQL: the cast is applied row by row, so the
// index on placed_at cannot narrow the rows to one day
pub async fn todays_orders() -> laravel::Result<u64> {
    Order::query().filter(Order::placed_at.is_today()).count().await
}
```

## Correct

```rust
use crate::models::Order;

// ✅ A range on the bare column, from the start of the user's day to the start of the next
pub async fn todays_orders(timezone: &str) -> laravel::Result<u64> {
    let today = laravel::now().in_tz(timezone)?;
    let start = today.start_of_day()?;
    let end = today.tomorrow()?.start_of_day()?;

    Order::query()
        .filter(Order::placed_at.ge(start.timestamp()) & Order::placed_at.lt(end.timestamp()))
        .count()
        .await
}
```

## Why

- **The index can do the work**: in the test the range read one day's rows, not every row
- **The day is the user's day**, not the server's

Reference: `<docs>/queries.md` (Dates) · `<docs>/models.md` (Filtering with typed columns) · `<docs>/time.md` · Internal: `index-composite-order`, `diag-explain-built-queries`, `ops-statement-timeout`

---

## Search Text With db::search and a Matching full_text Index

**Impact: HIGH (Prevents article search that scans every row, misses word forms, and cannot rank results)**

## Why It Matters

- **`contains` on long text**: "A `like` condition gets slow on large text columns and can't rank its matches." `db::search(columns, terms)` "matches rows whose columns contain the search terms as words", and PostgreSQL "stems words, so "running" finds "run""
- **The index must match the search exactly**: "The columns need a full-text index on exactly the searched columns", created with `table.full_text([..])`. Both sides build the same expression, `to_tsvector('english', coalesce("title", '')) || to_tsvector('english', coalesce("body", ''))`. Search different columns, or another language than the index's (the schema docs say to chain `.language("simple")` on the index and pass the same language to `db::search`), and the search cannot use that index (in the test, the plan was a `Seq Scan`)
- **Build it online on a table with data**: `.online()` in a migration that takes `&Connection` (`data-indexes-and-migrations` in `laravel-rust-best-practices`; if a run fails, `schema-online-index-retries`). After a bulk load, a GIN index can hold new entries in a pending list; see `type-jsonb-with-gin` for what the tests measured and the options
- **Input from a search box**: use `.websearch()` ("Search engine syntax: quotes for a phrase, `or`, and `-` to exclude a word"); the terms are bound as a parameter
- **Ranking**: "Filtering by a search does not sort the results, so pass the same search to `order_by` if you want the most relevant matches first"
- **Model search**: on the `database` engine, a `#[search(full_text)]` field "runs a word-based full-text search ranked by relevance", and "A `full_text` field requires a full-text index on PostgreSQL, MySQL, and MariaDB". When a model mixes a bare `#[search]` field with a `full_text` one, 0.7.0 (like 0.3.0 to 0.5.0) on PostgreSQL sends the two as subqueries joined with `union` (`"articles"."id" in ((select .. "title"::text ilike $1) union (select .. @@ plainto_tsquery('english', $2)))`), so the full-text index can serve its branch; 0.2.x joined them with `or` in one condition (in the `laravel-rust-search` crate source). The `ilike` branch still reads every row unless a trigram index covers it (`index-trigram-for-contains`)
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18** (100,000 articles, after `VACUUM ANALYZE`; asserted unless marked): `Article::body.contains("rust")` read the whole table (a `Seq Scan` that removed every row but one, observed). `db::search(["title", "body"], ..)` with the Correct migration's index ran as a `Bitmap Index Scan` on `articles_title_body_fulltext`; with an index created with `.language("simple")` and a search without `.language("simple")`, it used no bitmap index scan (a `Seq Scan`, observed). A search for `running` found the one article whose body said `run`. With `#[search] title` and `#[search(full_text)] body` on `Article` and a full-text index on `body` only, `Article::search("running")` found the same article; its plan used a `Bitmap Index Scan` on that index for the `body` branch (asserted) and a `Seq Scan` for the `title` branch (observed), while the same two conditions joined with `or` in one query used no index (a `Seq Scan`, asserted)

## Incorrect

```rust
use crate::models::Article;

// ❌ ilike '%term%' over every body: no index, no word matching, no ranking
pub async fn search(term: &str) -> laravel::Result<Vec<Article>> {
    Article::query()
        .filter(Article::body.contains(term))
        .order_by(Article::id.desc())
        .limit(20)
        .get()
        .await
}
```

## Correct

```rust
use laravel::db::Connection;

// ✅ A full-text index on exactly the columns the search reads; built online
pub async fn migrate(connection: &Connection) -> laravel::Result<()> {
    connection
        .schema()
        .alter("articles", |table| {
            table.full_text(["title", "body"]).online();
        })
        .await
}
```

```rust
use laravel::db;

use crate::models::Article;

// ✅ Words, stemmed, ranked by relevance, with the user's terms bound
pub async fn search(term: &str) -> laravel::Result<Vec<Article>> {
    let search = db::search(["title", "body"], term).websearch();

    Article::query().filter(search.clone()).order_by(search).limit(20).get().await
}
```

## Why

- **Search can use the index** (the planner still chooses per query) and returns the best matches first
- **Readers find word forms** ("running" finds "run") without wildcards

Reference: `<docs>/queries.md` (Full-text search) · `<docs>/schema.md` (Creating indexes) · `<docs>/search.md` (Database) · Internal: `index-trigram-for-contains`

---

## On Large Tables, Skip the Count and Page With an Indexed Keyset

**Impact: HIGH (Prevents list pages whose cost grows with the table size and with how deep the reader scrolls)**

## Why It Matters

- **`paginate` counts every time**: it first counts every matching row, then fetches the page (skipping the fetch when the page is past the end). For the unfiltered query in the test, the count read the whole table. `simple_paginate` and `cursor_paginate` skip the count
- **Offsets read what they skip**: page 5,000 of 20 is `limit 20 offset 99980`, so the database reads 100,000 rows to return 20
- **`cursor_paginate` seeks from the cursor**: the docs say it resumes "directly after that row". Ordered by `created_at desc, id desc`, it sends (since 0.4.0) a row comparison, `("posts"."created_at", "posts"."id") < ($1, $2)`, which an index on `["created_at", "id"]` serves as an index condition, so a deep page reads about one page of index entries. The row comparison is used only when every ordered column sorts in the same direction. With mixed directions (`created_at desc, id asc`) it bounds the first column (`"posts"."created_at" <= $1 and (...)`), so the scan starts at the cursor's first value, and rows that share that value are checked by filter (few in the test; many if many rows share it). 0.3.x sent `created_at < $1 or (created_at = $2 and id < $3)`, which PostgreSQL applied as a filter while walking the index from the top, so a deep page read every row before the cursor (this rule's test on 0.3.0); re-check plans after upgrading (`diag-explain-built-queries`). Pages are stable and need no count (`data-pagination-order` in `laravel-rust-best-practices`), and the index should end with the same columns in the same order (`index-composite-order`). A filter compared with `=`, such as the Correct feed's `status`, goes first: `["status", "created_at", "id"]`; with an index on `["created_at", "id"]` alone, the scan reads the rows the filter drops too
- **Ordered columns must not be `NULL`**: "Ordered columns must be non-nullable". In the test, ordering a model query by an `Option` column returned an error instead of a page, and so did a `db::table` query whose page held a `NULL` in an ordered column
- **A rough table total**: when a page only needs an approximate count of the whole table, read PostgreSQL's estimate (`reltuples` in `pg_class`, which `ANALYZE` updates) instead of counting. It is an estimate for the unfiltered table, not for a filtered result, and it is `-1` when PostgreSQL has no estimate (in the test, right after `TRUNCATE`)
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18** (200,000 posts, two per second of `created_at`, index on `["created_at", "id"]`, after `VACUUM ANALYZE`; asserted unless marked): the count behind `paginate` read all 200,000 rows (a `Seq Scan`, observed). `for_page(5000, 20)` read 100,000 index rows to return 20. `cursor_paginate(20)` ordered by `created_at desc, id desc`, with the cursor after row 99,980, sent the row comparison above and ran as an `Index Scan` on `posts_created_at_id_index` that read 21 rows with none removed, and returned the same 20 posts as the offset page. With every second post a draft, the Correct handler's query (captured with `db::listen` and explained with its cursor values) on `["created_at", "id"]` removed 21 drafts by filter to return 21 rows (observed); with an index on `["status", "created_at", "id"]` it read 21 rows of that index with none removed. Ordered by `created_at desc, id asc`, the same depth read at most 100 rows (23 read and 2 removed by filter, then an `Incremental Sort`, observed). Ordered by `id` alone it read at most 21 rows of the primary key. Ordered by an `Option` column of the model, or by a `db::table` column that held `NULL`, `cursor_paginate` returned an error naming the column. `reltuples` for `posts` was within 10,000 of the real count (200,000 observed), and `estimated_posts` returned `None` right after `TRUNCATE`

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
use serde::Serialize;

use crate::models::Post;

#[derive(Serialize)]
pub struct PostSummary {
    pub id: i64,
    pub title: String,
}

// ✅ A public feed of published posts: no count, and each page seeks into the index on
// ["status", "created_at", "id"] from the cursor; only the fields the list shows are sent
pub async fn index() -> laravel::Result<Json<CursorPaginator<PostSummary>>> {
    let posts = Post::query()
        .filter(Post::status.eq("published"))
        .order_by(Post::created_at.desc())
        .order_by(Post::id.desc())
        .cursor_paginate(20)
        .await?
        .map(|post| PostSummary { id: post.id, title: post.title });

    Ok(Json(posts))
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

- **Deep pages cost about as much as the first**: at the depth tested (99,980 rows in), the cursor page read 21 index entries, where the offset page read 100,000
- **A rough total costs nothing**; keep exact counts for filtered sets that are small

Reference: `<docs>/pagination.md` (Paginating query results, Cursor pagination) · `<docs>/queries.md` (Ordering, grouping, limit, and offset) · Internal: `index-composite-order`, `laravel-rust-best-practices`

---

## Filter by Related Rows With a Subquery, Not a List of IDs

**Impact: HIGH (Prevents queries that fail past 65,535 IDs, and two round trips that move every ID through the app)**

## Why It Matters

- **IDs through the app**: `pluck` the matching IDs, then `is_in(&ids)`. Each ID becomes a bound parameter, and "PostgreSQL and MySQL allow 65,535 parameters in one query". The query works in development and fails once the list grows
- **Let the database join**: pass the query itself. "You may pass another query directly into `is_in` to filter against a subquery's results"; on a model query, `select_column` narrows it to one column. For a relationship, `has` and `has_where` write the `exists` subquery for you (the example assumes `User` declares `#[has_many] pub posts: HasMany<Post>`)
- **One round trip**, and the planner chooses the join strategy with the indexes it has
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18** (70,000 verified users): the Incorrect function failed with `value too large to transmit` from the PostgreSQL driver (70,000 bound ids); the Correct `posts_by_verified_users` returned the post in one query built as `"posts"."user_id" in (select "users"."id" from "users" where ...)`, and `authors` returned its author in one query built with `exists (select * from "posts" where ...)`

## Incorrect

```rust
use crate::models::{Post, User};

// ❌ One parameter per verified user: fails past 65,535 IDs
pub async fn posts_by_verified_users() -> laravel::Result<Vec<Post>> {
    let ids = User::query().filter(User::email_verified_at.is_not_null()).pluck(User::id).await?;

    Post::query().filter(Post::user_id.is_in(&ids)).order_by(Post::id.desc()).limit(50).get().await
}
```

## Correct

```rust
use crate::models::{Post, User};

// ✅ The database runs the inner query; nothing is bound per user
pub async fn posts_by_verified_users() -> laravel::Result<Vec<Post>> {
    let verified = User::query().filter(User::email_verified_at.is_not_null()).select_column(User::id);

    Post::query().filter(Post::user_id.is_in(verified)).order_by(Post::id.desc()).limit(50).get().await
}

// ✅ Users with at least one published post: an exists subquery
pub async fn authors() -> laravel::Result<Vec<User>> {
    User::query()
        .has_where(User::posts, Post::status.eq("published"))
        .order_by(User::id)
        .limit(50)
        .get()
        .await
}
```

## Why

- **No per-ID parameter list**, and no IDs held in memory
- **The intent is in the query**, so `EXPLAIN` shows the whole plan (`diag-explain-built-queries`)

Reference: `<docs>/models.md` (Comparing with subqueries) · `<docs>/model-relationships.md` (Filtering by related rows) · `<docs>/queries.md` (Subqueries and exists) · `<docs>/database.md` (Inserting many rows) · Internal: `laravel-rust-best-practices`

---

## Sort by a Relationship's avg, min or max Only Over Parents That Have Rows, With the Child Table Indexed

**Impact: MEDIUM (Prevents "top rated" lists led by users with no posts, and sorts that scan the child table once per parent row)**

## Why It Matters

- **New in 0.6.0**: a relationship's `sum`, `avg`, `min` and `max` can sort and filter the parent query, as in `User::posts.avg(Post::votes).desc()`. The builder sends a correlated subquery: `order by (select cast(avg("posts"."votes") as double precision) from "posts" where "posts"."user_id" = "users"."id") desc`
- **`NULL` comes first in a descending sort on PostgreSQL**: "For models with no related rows, `sum` evaluates to `0` while `avg`, `min`, and `max` evaluate to `NULL`, so add `.has(...)` when you want to exclude them". PostgreSQL puts `NULL` before every value in a `desc` order, so without `.has(User::posts)` a list of the highest rated users starts with the users who never posted. `sum` returns `0` for them, so a `sum` sort puts them last
- **The subquery runs once per parent row**: PostgreSQL computes it for every user that passes the filters, then sorts, then applies the `limit`; a `limit 20` does not make it run 20 times. Each run looks up that user's posts, and `foreign_id` adds no index (`data-indexes-and-migrations` in `laravel-rust-best-practices`), so without one each run reads the whole `posts` table. An index on `["user_id", "votes"]` lets each run read only that user's entries (an index-only scan once the table is vacuumed)
- **Very large parent tables**: when the list must rank every user of a large table on each request, the per-user subquery still runs for all of them; keep the aggregate in a column on the parent, updated with the child rows, and index that column
- **Order ends with a unique column**: add `order_by(User::id)` so users with the same average keep a stable order between pages (`data-pagination-order` in `laravel-rust-best-practices`)
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18** (2,000 users, 1,000 of them with 100 posts each, after `VACUUM ANALYZE`; asserted): the Incorrect `top_rated` returned 20 users with no posts. Without an index on `posts.user_id`, its plan ran the subquery as a `Seq Scan` on `posts` in a loop of 2,000 runs (about 3.6 s under `EXPLAIN ANALYZE`, observed). After the Correct migration, the Correct `top_rated` returned 20 users who had posts, in descending order of their average, and each of the subquery's runs was an `Index Only Scan` on `posts_user_id_votes_index`. `User::posts.sum(Post::votes).desc()` put users without posts last (their sum was `0`)

## Incorrect

```rust
use laravel::prelude::*;

use crate::models::{Post, User};

// ❌ Users without posts have a NULL average, which PostgreSQL sorts first in a descending
// order; with no index on posts.user_id, the subquery reads all posts once per user
pub async fn top_rated() -> laravel::Result<Vec<User>> {
    User::query()
        .order_by(User::posts.avg(Post::votes).desc())
        .order_by(User::id)
        .limit(20)
        .get()
        .await
}
```

## Correct

```rust
use laravel::db::Connection;

// ✅ Each run of the subquery reads one user's entries of this index; built online
pub async fn migrate(connection: &Connection) -> laravel::Result<()> {
    connection
        .schema()
        .alter("posts", |table| {
            table.index(["user_id", "votes"]).online();
        })
        .await
}
```

```rust
use laravel::prelude::*;

use crate::models::{Post, User};

// ✅ Only users who have posts, highest average first, ties by id
pub async fn top_rated() -> laravel::Result<Vec<User>> {
    User::query()
        .has(User::posts)
        .order_by(User::posts.avg(Post::votes).desc())
        .order_by(User::id)
        .limit(20)
        .get()
        .await
}
```

## Why

- **The list ranks what it claims to rank**: users with no average are left out instead of leading it
- **Each subquery run is an index lookup**, so the cost grows with the number of users ranked, not users times posts

Reference: `<docs>/model-relationships.md` (Sums, extremes, averages, and existence, Filtering by the number of related rows) · `<docs>/schema.md` (Creating indexes) · Internal: `index-composite-order`, `diag-explain-built-queries`, `laravel-rust-best-practices`

---

## Order Composite Index Columns as Equality, Then Sort or Range

**Impact: HIGH (Prevents list queries that read and sort thousands of rows to return twenty)**

## Why It Matters

- **One index per query shape**: a list of one user's posts, newest first, filters on `user_id` with `=` and sorts by `created_at, id`. An index on `["user_id", "created_at", "id"]` lets PostgreSQL jump to the user's entries, already in order, and stop after the `limit`. Two separate indexes (`user_id`, `created_at`) cannot do both: the database uses one and filters or sorts the rest
- **Column order matters**: put the columns compared with `=` first, then the column you sort or compare with a range. The leading columns of an index serve queries on their own, so `["user_id", "created_at", "id"]` also serves a filter on `user_id` alone, and no separate `user_id` index is needed
- **Match the pagination order**: `data-pagination-order` in `laravel-rust-best-practices` ends every order with a unique column (`id`); put it at the end of the index too, so `paginate` and `cursor_paginate` read in index order
- **On a table that already holds data, build online**: a plain `CREATE INDEX` blocks writes to the table until it finishes, so build in a migration that takes `&Connection` (`data-indexes-and-migrations` in `laravel-rust-best-practices`). If a run fails partway, it can leave an invalid index; `schema-online-index-retries` shows how to clear it and rerun
- **Index what you filter, sort and join on** (`data-indexes-and-migrations` in `laravel-rust-best-practices`): this rule is about which columns go together, and in what order
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18** (200,000 posts over 100 users, 2,000 each, after `VACUUM ANALYZE`; asserted): with the two single-column indexes, `EXPLAIN ANALYZE` of the query below walked `posts_created_at_index` and removed more than 1,000 other users' rows by filter to find 20 (2,032 observed), with an `Incremental Sort` for the `id` tie-breaker (observed); the fewer posts a user has, the more rows that walk discards. With the composite index in their place the plan was a `Limit` over an `Index Scan` on `posts_user_id_created_at_id_index` returning 20 rows, with no rows removed and no sort. A count of one user's posts used the same index (an `Index Only Scan`, observed)

## Incorrect

```rust
use laravel::db::Transaction;

// ❌ Two single-column indexes: the database picks one, then filters or sorts the rest
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .alter("posts", |table| {
            table.index("user_id");
            table.index("created_at");
        })
        .await
}
```

## Correct

```rust
use laravel::db::Connection;

// ✅ Equality column first, then the sort columns in the query's order; built online
pub async fn migrate(connection: &Connection) -> laravel::Result<()> {
    connection
        .schema()
        .alter("posts", |table| {
            table.index(["user_id", "created_at", "id"]).online();
        })
        .await
}
```

```rust
use crate::models::Post;

// The query both migrations were measured with. The owner filter decides what the user sees,
// so it reads from the writer (`ops-read-replicas`)
pub async fn recent_posts(user_id: u64) -> laravel::Result<Vec<Post>> {
    Post::query()
        .filter(Post::user_id.eq(user_id))
        .order_by(Post::created_at.desc())
        .order_by(Post::id.desc())
        .limit(20)
        .use_write_connection()
        .get()
        .await
}
```

## Why

- **The index scan returns only the rows the query needs**: in the test it returned 20 rows with none removed by filter, where the single-column plan discarded about 2,000; the planner still chooses per query
- **One index serves several queries** that share its leading columns, instead of one index each

Reference: `<docs>/schema.md` (Creating indexes) · `<docs>/models.md` (Filtering with typed columns) · Internal: `diag-explain-built-queries`, `laravel-rust-best-practices`

---

## Index lower(email) for Case-Insensitive Lookups and Uniqueness

**Impact: HIGH (Prevents duplicate accounts that differ only in letter case, and login lookups that scan the users table)**

## Why It Matters

- **`unique()` is case-sensitive here**: with the starter's `varchar` column and the database's default collation, `table.string("email").unique()` accepted `Taylor@Example.com` and `taylor@example.com` as two users
- **`like` is no fix**: on PostgreSQL, `like`, `starts_with`, `contains` and `ends_with` compile to `ilike` ("`like` | `like`, or `ilike` on PostgreSQL"), which the plain unique index on `email` did not serve in the test (a `Seq Scan`), and `like(..)` treats `%` (any run of characters) and `_` (one character) in the input as wildcards
- **An expression index serves an expression query**: a unique index on `lower(email)` rejects the second spelling (the stored value keeps its case), and a filter written as the same expression, `lower(email) = lower({email})` with `db::raw!` (which binds the value), uses it. The schema builder indexes columns only, so create it with SQL in the migration
- **On a table that already holds data, build online**: a plain `CREATE INDEX` blocks writes to the table until it finishes, so build in a migration that takes `&Connection` (`data-indexes-and-migrations` in `laravel-rust-best-practices`). If a run fails partway, it can leave an invalid index; `schema-online-index-retries` shows how to clear it and rerun
- **Or normalize on write**: lowercasing emails before every insert and lookup works too, if every path does it; the index enforces it for paths that forget
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18** (50,000 users, after `ANALYZE`): with the starter's `users_email_unique` only, inserting `Taylor@Example.com` after `taylor@example.com` succeeded, and the `like` lookup below was a `Seq Scan` that removed 50,000 rows by filter. With `users_email_lower_unique`, the second insert failed with `duplicate key value violates unique constraint "users_email_lower_unique"` and `db::is_unique_violation` returned `true`, and the Correct lookup was an `Index Scan` on `users_email_lower_unique` that found the user from three spellings

## Incorrect

```rust
use crate::models::User;

// ❌ ilike on PostgreSQL: the email index is not used, and `%` (any run of characters) or `_`
// (any one character) in the input act as wildcards
pub async fn find_by_email(email: &str) -> laravel::Result<Option<User>> {
    User::query().filter(User::email.like(email)).first().await
}
```

## Correct

```rust
use laravel::db::Connection;

// ✅ One account per address in any letter case; built online.
// Merge or fix accounts whose emails differ only in case first, or the build fails.
pub async fn migrate(connection: &Connection) -> laravel::Result<()> {
    connection
        .query("CREATE UNIQUE INDEX CONCURRENTLY users_email_lower_unique ON users (lower(email))")
        .statement()
        .await?;

    Ok(())
}
```

```rust
use laravel::db;

use crate::models::User;

// ✅ The same expression as the index, with the value bound
pub async fn find_by_email(email: &str) -> laravel::Result<Option<User>> {
    User::query().filter(db::raw!("lower(email) = lower({email})")).first().await
}
```

## Why

- **The database enforces the rule**, so a sign-up form, an import and an admin tool cannot create the duplicate between them
- **Login and password-reset lookups can use the index** as the users table grows (an `Index Scan` in the test; the planner still chooses per query)

Reference: `<docs>/queries.md` (Comparing columns and values, Raw expressions) · `<docs>/migrations.md` (Supporting several databases) · `<docs>/database.md` (Handling errors) · Internal: `index-trigram-for-contains`

---

## Back contains and starts_with With a Trigram Index on PostgreSQL

**Impact: HIGH (Prevents every search-box keystroke from scanning the whole table)**

## Why It Matters

- **What the builder sends**: on PostgreSQL, `contains`, `starts_with`, `ends_with` and `like` compile to `"posts"."title"::text ilike $1` ("`like` | `like`, or `ilike` on PostgreSQL"). In the tests, a B-tree index on `title` served neither `contains("abc12")` nor `starts_with("Post 123")`
- **A trigram index can**: `pg_trgm` provides GIN (`gin_trgm_ops`) and GiST (`gist_trgm_ops`) operator classes; the GIN one, tested here, served both `ilike '%term%'` and `ilike 'term%'` in the tests. Install the extension (`CREATE EXTENSION pg_trgm`) in an earlier migration and create the index with SQL (the schema builder's `algorithm("gin")` has no operator class option)
- **On a table that already holds data, build online**: a plain `CREATE INDEX` blocks writes to the table until it finishes, so build in a migration that takes `&Connection` (`data-indexes-and-migrations` in `laravel-rust-best-practices`). If a run fails partway, it can leave an invalid index; `schema-online-index-retries` shows how to clear it and rerun. The example assumes `pg_trgm` is already installed in a schema on the search path
- **Short terms still scan**: trigrams are three-character fragments, and a two-letter search did not use the index in the test (observed), so the example requires at least three characters before it filters. That is a product choice, not a guarantee: three characters of punctuation may still give no usable trigram, so check the plans for the terms your users type
- **Whole words, ranked**: for article bodies, full-text search fits better (`query-full-text-search`). Trigrams fit names, titles, codes and email addresses, where users type part of a word
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18** (200,000 posts, after `VACUUM ANALYZE`; asserted unless marked): with a B-tree index on `title`, neither `Post::title.contains("abc12")` nor `Post::title.starts_with("Post 123")` used it (a parallel `Seq Scan` and a walk of the primary key, observed). After the Correct migration, the `contains` query ran as a `Bitmap Index Scan` on `posts_title_trgm_index`, and so did a count of `starts_with("Post 123")`; the same `starts_with` ordered by `id desc` with `limit 20` walked the primary key instead in most runs and removed 76,001 rows by filter, because its matches sat together in id order (observed; a `Bitmap Index Scan` in one run), so check the plan of each query shape. `search_titles("abc12")` returned the same post ids as before the index. `contains("ab")` (two letters) still did not use the index (a parallel `Seq Scan`, observed)

## Incorrect

```rust
use laravel::db::Transaction;

// ❌ A B-tree index: in the tests, `contains` and `starts_with` (ilike on PostgreSQL) did not use it
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .alter("posts", |table| {
            table.index("title");
        })
        .await
}
```

## Correct

```rust
use laravel::db::Connection;

// ✅ A trigram index for ilike '%term%' and 'term%'; built online.
// Needs pg_trgm installed (by an earlier migration) in a schema on the search path.
pub async fn migrate(connection: &Connection) -> laravel::Result<()> {
    connection
        .query("CREATE INDEX CONCURRENTLY posts_title_trgm_index ON posts USING gin (title gin_trgm_ops)")
        .statement()
        .await?;

    Ok(())
}
```

```rust
use crate::models::Post;

// ✅ The search: published posts only, at least three characters, a bounded result, a stable
// order. A handler sends only the fields the results show
pub async fn search_titles(term: &str) -> laravel::Result<Vec<Post>> {
    if term.chars().count() < 3 {
        return Ok(Vec::new());
    }

    Post::query()
        .filter(Post::status.eq("published") & Post::title.contains(term))
        .order_by(Post::id.desc())
        .limit(20)
        .get()
        .await
}
```

## Why

- **Search can stay an index lookup** as the table grows, with the same builder call; the planner still chooses per query, so check the plans (`diag-explain-built-queries`)
- **`contains` keeps escaping user input** (`%` and `_` match literally), so nothing changes in the handler

Reference: `<docs>/queries.md` (Comparing columns and values, Full-text search) · `<docs>/migrations.md` (Supporting several databases) · Internal: `query-full-text-search`, `index-expression-lower`

---

## Use a Partial Index for the Small Set of Rows a Hot Query Reads

**Impact: MEDIUM (Keeps polling and queue-style queries on a tiny index instead of an index over every row)**

## Why It Matters

- **The shape**: a query that always reads the same small subset (unclaimed exports, unpaid invoices, unverified users) and runs often. A partial index holds entries only for the rows matching its `WHERE`, and its column can be the one you sort by
- **The schema builder has no partial index method**: write the statement in the migration. The migrations docs show this exact case: "MySQL and MariaDB have no partial indexes, so they index every row", and branch on `tx.driver()` when the app supports several databases
- **On a table that already holds data, build online**: a plain `CREATE INDEX` blocks writes to the table until it finishes, so build in a migration that takes `&Connection` (`data-indexes-and-migrations` in `laravel-rust-best-practices`). If a run fails partway, it can leave an invalid index; `schema-online-index-retries` shows how to clear it and rerun
- **The query's filter must imply the index's `WHERE`**: here the query filters on `started_at IS NULL`, the index's own condition; the same order and limit without that filter did not use it
- **Repeated runs can switch to a generic plan**: Laravel keeps a bounded cache of named prepared statements on each connection (keyed by the SQL and the kinds of its bound values), reuses one while its entry stays in that cache, and keeps PostgreSQL's default `plan_cache_mode`, "which uses custom plans for the first five runs of a prepared statement and switches to a generic plan when PostgreSQL estimates it is as cheap". The filter here, `started_at IS NULL`, binds no value. For a partial index whose condition the query matches with a bound value: "If a query on a heavily skewed column, a partial index, or a `LIKE` prefix degrades after repeated executions, you may force custom plans per connection" with an `initialize` that runs `SET plan_cache_mode = 'force_custom_plan'` (`ops-statement-timeout`). In a test on a pool of one connection, one builder query run 8 times stayed one prepared statement (`pg_prepared_statements`) and switched to a generic plan after the first runs (5 custom and 3 generic observed); with `force_custom_plan` all 8 runs used custom plans (asserted)
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18** (200,000 claimed exports and 100 unclaimed, after `VACUUM ANALYZE`): the claim query below (`started_at IS NULL`, ordered by `id`, `limit 1`) ran as an `Index Scan` on the partial index (asserted). The partial index was under a fiftieth of the size of the full `started_at` index of the Incorrect migration (asserted; 16 kB against 1,368 kB observed). The same order and limit without the `started_at IS NULL` filter did not use the partial index (asserted; it used `exports_pkey`, observed). Without either index, the claim query removed 200,000 claimed rows by filter before it found one (asserted)

## Incorrect

```rust
use laravel::db::Transaction;

// ❌ Indexes all 200,000 claimed rows to find the few unclaimed ones
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .alter("exports", |table| {
            table.index("started_at");
        })
        .await
}
```

## Correct

```rust
use laravel::db::Connection;

// ✅ Only unclaimed rows, ordered by id; built online
pub async fn migrate(connection: &Connection) -> laravel::Result<()> {
    connection
        .query("CREATE INDEX CONCURRENTLY exports_unclaimed_index ON exports (id) WHERE started_at IS NULL")
        .statement()
        .await?;

    Ok(())
}
```

```rust
use crate::models::Export;

// The candidate lookup: its filter includes the index's WHERE (claiming it is `lock-skip-locked-claims`)
pub async fn next_unclaimed() -> laravel::Result<Option<Export>> {
    Export::query().filter(Export::started_at.is_null()).order_by(Export::id).first().await
}
```

## Why

- **Small**: it indexes only the rows still to be claimed (16 kB against 1,368 kB, observed in the test)

Reference: `<docs>/migrations.md` (Supporting several databases, Migration structure) · `<docs>/schema.md` (Creating indexes) · `<docs>/database.md` (Connection options and session initialization) · Internal: `lock-skip-locked-claims`, `diag-explain-built-queries`, `ops-statement-timeout`

---

## Backfill Large Tables in Batches From a Migration Without a Transaction

**Impact: HIGH (Prevents a backfill that locks every row of the table until it finishes, and one that cannot resume after a failure)**

## Why It Matters

- **One `UPDATE` holds every row**: an `UPDATE` of the whole table inside the migration's transaction locks each row it changes until the migration commits. Any request that updates one of those rows (a user saving a widget) waits for the entire backfill
- **Commit in batches**: "large data backfills often need to commit in batches rather than holding a single long-running transaction. To opt out of the automatic transaction, accept `&Connection` instead of `&mut Transaction<'_>`". "Each statement commits immediately", so a request that updates one row waits for at most the one batch holding that row
- **Make it safe to run again**: "If a non-transactional migration fails partway through, statements that already ran remain applied and the next `migrate` run will execute the file from the top, so write these migrations to be idempotent". The loop below walks every id from the lowest on every run: it reads each batch of ids again and sends an `UPDATE` for each batch, which changes only the selected rows still missing the value (`public_id IS NULL`). A rerun therefore costs a full pass over the ids, with no writes for finished batches; it does not resume from a saved position
- **Stop new gaps first**: rows inserted behind the loop's position while it runs are not revisited. Before the backfill, deploy code in which every insert sets `public_id` and no update clears or replaces one already set. Keep the final check below: it fails the migration (so it is not recorded and runs again) if it finds a `NULL`
- **Read from the writer**: on a connection with read replicas, `select` goes to a replica that may lag; `use_write_connection()` keeps batch discovery on the writer
- **The column comes first**: add it as nullable in an earlier migration (`schema-table-rewrites`)
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18** (`widgets`, 300,000 rows): an update of the first widget, started 300 ms into the Incorrect backfill, waited until the backfill committed (asserted; about 0.5 s observed). With the Correct migration the same update waited under 100 ms (asserted; under 1 ms observed). The Correct migration filled every row, and running it a second time left the values unchanged. A row with id `i64::MIN` was filled like any other. A `NULL` row inserted with id `-1` while the migration ran (behind the loop, since the first batch had already started at id 1) made the Correct migration return its error, and the next run filled it

## Incorrect

```rust
use laravel::db::Transaction;

// ❌ One statement in the migration's transaction: every row stays locked until it commits
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.query("UPDATE widgets SET public_id = gen_random_uuid() WHERE public_id IS NULL")
        .update()
        .await?;

    Ok(())
}
```

## Correct

```rust
use laravel::db::{self, Connection};

// ✅ Updates the 1,000 ids it selected (only those still NULL), each batch committed on its own.
// Deploy the code that sets public_id on every insert (and never clears it) before this runs.
pub async fn migrate(connection: &Connection) -> laravel::Result<()> {
    let mut last_id: Option<i64> = None;

    loop {
        let ids = match last_id {
            None => db::query!(connection, "SELECT id FROM widgets ORDER BY id LIMIT 1000"),
            Some(last_id) => db::query!(connection, "SELECT id FROM widgets WHERE id > {last_id} ORDER BY id LIMIT 1000"),
        }
        .use_write_connection()
        .select_as::<i64>()
        .await?;

        let Some(&max_id) = ids.last() else {
            break;
        };

        db::query!(
            connection,
            "UPDATE widgets SET public_id = gen_random_uuid() WHERE id IN ({...ids}) AND public_id IS NULL"
        )
        .update()
        .await?;

        last_id = Some(max_id);
    }

    let missing = db::query!(connection, "SELECT count(*) FROM widgets WHERE public_id IS NULL")
        .use_write_connection()
        .scalar::<i64>()
        .await?
        .unwrap_or(0);

    if missing > 0 {
        return Err(laravel::Error::msg(format!("{missing} widgets still have no public_id; run migrate again")));
    }

    Ok(())
}
```

## Why

- **Requests keep working during the backfill**: each lock lasts one batch
- **A failure leaves finished batches in place**, and the next `migrate` reads all ids again and fills what is left
- **The migration is recorded only if its final count found no `NULL`**

Reference: `<docs>/migrations.md` (Running a migration without a transaction, Running migrations) · `<docs>/database.md` (Read and write connections) · Internal: `schema-table-rewrites`, `schema-deploy-order-for-columns`

---

## Remove a Field From the Model One Release Before Dropping Its Column

**Impact: HIGH (Prevents model-loading queries failing between the migration and the restart, and failed transactions while columns are added)**

## Why It Matters

- **Models read every column they declare**: "Because hydrating a model requires every column, model queries always select all columns". When a migration drops a column that the running binary's model still declares, every query that loads that model (`find`, `first`, `get`, pagination) fails until the new binary replaces it; aggregates such as `count` and `exists` do not load models and keep working. A deploy that migrates while the old binary still serves requests has that window
- **Release order for a drop**: first deploy code that no longer declares or uses the field (an extra column in the table is ignored), and let old queue workers and scheduled commands finish; drop the column in a later release. If the column is `NOT NULL` without a default, release N must also make it nullable or give it a default, or its inserts fail once the model stops writing it. A rename is a drop plus an add: add the new column, write both, backfill (`schema-backfill-in-batches`), switch reads, then drop the old one
- **Adding columns is safe for model queries, not always for `SELECT *`**: a model query names each column its struct declares (`select "widgets"."id", "widgets"."name", ...` in the test), so a column added by another process does not change its result. A raw `SELECT *` that the connection already prepared does change: PostgreSQL rejects the cached statement with `cached plan must not change result type`, and Laravel will "retry once outside a transaction when DDL invalidates a cached plan". The test covered a buffered `select()` outside a transaction, which the retry fixed; for a streamed query the driver retries only an error raised before the stream is returned, not one raised while reading rows (`postgres.rs` in the `laravel-rust-database` crate). Inside a `db::transaction` the error reaches your code and the transaction must roll back. Name the columns in raw SQL that runs in transactions, and retry work that is safe to retry. On 0.2.x, model queries inside a transaction failed this way too
- **Forward only**: "Migrations are forward-only: there is no `down` function or rollback command"; the drop is a new migration, never an edit to an old one. Rolling back a binary works only while the schema still has what that older binary reads, so keep the previous release's columns until you no longer need to roll back to it
- **Dropping a column deletes its values for good**: copy what you still need (or back up the table) before the release that drops it
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18** (asserted; an app holding pooled connections while `psql` changed the table): after `legacy_note` was dropped, `Widget::find_or_fail` with the Incorrect model failed on every call with the observed error `column widgets.legacy_note does not exist`, while `Widget::query().count()` still worked; the Correct model worked before and after the drop. After a column was added, a warmed model query kept working both outside and inside a `db::transaction`. A warmed `SELECT * FROM widgets WHERE id = ..` kept working outside a transaction, failed inside one with `cached plan must not change result type`, and worked again on the next call outside. An insert that left out a `NOT NULL` column without a default failed with `null value in column`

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

---

## Set lock_timeout in Migrations That Alter Busy Tables

**Impact: HIGH (Prevents a quick ALTER TABLE from freezing every query on the table while it waits behind one long transaction)**

## Why It Matters

- **Even instant changes need the strongest lock**: adding a nullable column changes only the catalog, but `ALTER TABLE` still takes a lock that conflicts with every query on the table, plain `SELECT`s included (PostgreSQL calls it `ACCESS EXCLUSIVE`)
- **The queue is the outage**: if a long transaction (a report, a stuck job, an open `psql` session) has read the table, the `ALTER` waits for it. While it waits, every new query on the table waits behind the `ALTER`, so a change that takes milliseconds stops the app for as long as that transaction runs
- **Give up instead of waiting**: run `SET LOCAL lock_timeout` first in the migration. "When `migrate` accepts `&mut Transaction<'_>`, Laravel wraps both your migration and its entry in the `migrations` table inside a single transaction", so `SET LOCAL` covers just this migration's statements (each lock it waits for), and "On PostgreSQL and SQLite, a failed migration rolls back cleanly without leaving partial schema changes behind, so you can fix the file and re-run `migrate`". A timed-out migration fails the deploy step, and nothing is recorded; run it again when the long transaction is gone
- **One table per migration** keeps each lock short and each retry simple
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18**: while another transaction that had read `posts` stayed open for 5 s, the Incorrect migration waited about 4.8 s, and a plain `SELECT` on `posts` started after it waited about 4.5 s, behind the migration. With the Correct migration, the migration failed after about 3.1 s with `canceling statement due to lock timeout`, left no column behind, and the `SELECT` behind it waited about 2.8 s instead; with no other transaction open, the Correct migration added the column

## Incorrect

```rust
use laravel::db::Transaction;

// ❌ Waits as long as any open transaction has touched posts, and blocks every query meanwhile
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .alter("posts", |table| {
            table.string("subtitle").nullable();
        })
        .await
}
```

## Correct

```rust
use laravel::db::Transaction;

// ✅ Gives up after 3 seconds; the transaction rolls back and migrate can run again later
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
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

---

## Add Constraints to Large Tables as NOT VALID, Then Validate Separately

**Impact: MEDIUM (Prevents a new CHECK or foreign key from blocking all writes while PostgreSQL checks every existing row)**

## Why It Matters

- **Adding a constraint checks every row under a strong lock**: `table.check(..)` on an existing table adds the constraint and checks all existing rows in the same statement, and writes to the table wait until it finishes
- **Split it in two**: `ADD CONSTRAINT ... NOT VALID` adds the constraint without checking existing rows; rows inserted or updated from then on are checked, and `VALIDATE CONSTRAINT` later checks the existing rows under a lock that lets inserts and updates continue. Adding the `NOT VALID` constraint is quick but still needs a lock that waits behind open transactions on the table, so give both migrations a `lock_timeout` (`schema-lock-timeout-in-migrations`). The schema builder has no `NOT VALID` option, so write both statements as SQL, each in its own migration
- **A `CHECK` passes `NULL`**: `CHECK (total >= 0)` accepts a `NULL` total; `orders.total` is already `NOT NULL` here. For a nullable column, a required value needs its own `NOT NULL` (or `CHECK (... IS NOT NULL)`)
- **Validation fails on bad rows**: fix existing violations (a backfill, `schema-backfill-in-batches`) before the validating migration runs
- **Catch the violation in code**: "Check constraints enforce a condition on every row written to a table"; `db::is_check_violation(&error)` matches a "`CHECK` constraint violation" so you can answer with a validation error instead of a `500`
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18** (`orders`, 1,000,000 rows; checking them took under 0.1 s, so each migration's transaction was kept open 0.5 s longer to stand in for a larger table): an insert started during the Incorrect migration waited until it committed (asserted over 0.3 s; 0.5 to 0.7 s observed). An insert during the `VALIDATE CONSTRAINT` migration waited under 100 ms (asserted; about 1 ms observed). After `NOT VALID`, an insert with a negative total failed and `db::is_check_violation` returned `true`, so did an update of the existing bad row, a `CHECK (x >= 0)` column accepted `NULL`, while an existing negative row did not stop the constraint being added; `VALIDATE CONSTRAINT` then failed with `check constraint "orders_total_check" of relation "orders" is violated by some row` until that row was fixed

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

---

## Clear the Invalid Index a Failed Online Build Leaves Behind

**Impact: MEDIUM (Prevents a failed concurrent index build from blocking every later deploy)**

## Why It Matters

- **Online builds run outside a transaction**: `.online()` and `CREATE INDEX CONCURRENTLY` need a migration that takes `&Connection` (this rule builds on `data-indexes-and-migrations` in `laravel-rust-best-practices`). Without the migration's transaction, a failure is not rolled back: "statements that already ran remain applied and the next `migrate` run will execute the file from the top"
- **A failed build can leave an index behind**: "A failed concurrent build leaves an invalid index behind, so drop it before trying again." In the test, the rerun then failed on that leftover. A build that fails before it starts (a typo, an unknown operator class) leaves nothing; fix the cause first
- **The recipe, for a standalone index**: before building, look the index up in `pg_index` by name and table. If it is invalid, drop it with `DROP INDEX CONCURRENTLY`, then build. The check does not compare definitions, so it would also drop a different invalid index with that name on that table. If a valid one exists (built by an earlier run, including one that stopped before the migration was recorded, or by something else), the build fails with `already exists`; inspect it by hand. The builder's `unique(..).online()` also attaches a constraint in a second statement, which this recipe does not cover
- **Statement timeouts apply to the build**: the concurrent build uses the connection's `statement_timeout`. "Migrations run against your default connection unless you pass `--database`", so a limit set with `initialize` on the default connection (`ops-statement-timeout`) applies to the build too and can cancel it partway
- **Unique builds fail on existing duplicates**: clean them up in an earlier migration
- **One runner at a time**: "When deploying across multiple servers, run `migrate` from a single server or deployment step"
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18** (asserted; `widgets` with two rows named the same): the Incorrect migration failed (observed error `could not create unique index "widgets_name_unique"`) and left `widgets_name_unique` with `indisvalid = false`; after the duplicate was removed, running it again failed (observed: `relation "widgets_name_unique" already exists`). From that state the Correct migration dropped the invalid index and built a valid one; running it again then failed with `already exists` (observed) and left that index in place

## Incorrect

```rust
use laravel::db::Connection;

// ❌ If a failed build leaves an invalid index, every rerun fails on it
pub async fn migrate(connection: &Connection) -> laravel::Result<()> {
    connection
        .query("CREATE UNIQUE INDEX CONCURRENTLY widgets_name_unique ON public.widgets (name)")
        .statement()
        .await?;

    Ok(())
}
```

## Correct

```rust
use laravel::db::{self, Connection};

// ✅ Drops an invalid leftover from a failed run on this table, then builds online
pub async fn migrate(connection: &Connection) -> laravel::Result<()> {
    let invalid = db::query!(
        connection,
        "SELECT NOT indisvalid FROM pg_index
         WHERE indexrelid = to_regclass('public.widgets_name_unique') AND indrelid = 'public.widgets'::regclass"
    )
    .use_write_connection()
    .scalar::<bool>()
    .await?;

    if invalid == Some(true) {
        connection.query("DROP INDEX CONCURRENTLY public.widgets_name_unique").statement().await?;
    }

    connection
        .query("CREATE UNIQUE INDEX CONCURRENTLY widgets_name_unique ON public.widgets (name)")
        .statement()
        .await?;

    Ok(())
}
```

## Why

- **An invalid leftover from a failed build is cleared** on the next run, once the cause (duplicates, a timeout) is fixed

Reference: `<docs>/migrations.md` (Running a migration without a transaction, Choosing a connection, Running migrations in production) · `<docs>/schema.md` (Changing large tables, Introduction) · Internal: `ops-statement-timeout`, `laravel-rust-best-practices`

---

## Find Slow Queries With db::listen, Then EXPLAIN the SQL the Builder Sends

**Impact: HIGH (Prevents tuning a hand-written query that differs from what the app actually runs)**

## Why It Matters

- **Find them**: "To see each query your application runs (for example, to log slow ones), register a listener with `db::listen`. Do it in a `booted` callback in `src/app.rs`". The listener gets `sql`, `elapsed` and `location` (where the query was built: since 0.6.0 the app's line for model queries too, as the test showed), and "leaving `value` as `None` by default so passwords and tokens stay out of your logs"
- **What the listener does not see**: it receives "every successful query", so a query that fails (a statement timeout, a lock timeout) is not reported; log errors separately. `elapsed` does not include the wait for a pooled connection (the doc comment on `QueryInfo::elapsed` in the `laravel-rust-database` crate says so, and the `ops-pool-size` test showed it), so a slow request with fast queries may be waiting for the pool (`ops-pool-size`)
- **Explain what the builder sends, not a rewrite of it**: the builder's SQL is often not what you would type. On PostgreSQL `Order::placed_at.is_today()` sends `"orders"."placed_at"::date = $1`, and `Post::title.contains(..)` sends `"posts"."title"::text ilike $1`. `cursor_paginate` adds its cursor condition (since 0.4.0 a row comparison when two or more order columns all sort in the same direction, or a bound on the first column plus an `or` when directions are mixed; an `or` before) when it runs, so `to_sql()` on the query you built does not show it, and this helper does not explain it; the listener's `sql` shows it, without the values.
- **Read the plan**: it shows the plan PostgreSQL chose for this query and these values, not every plan it could use. A `Seq Scan` with a large `Rows Removed by Filter` means the chosen plan read rows the filter then discarded; an `Index Scan` that removes many rows means the index served only part of the filter (`index-composite-order`); a condition listed under `Filter` rather than `Index Cond` was checked row by row; a `Sort` above a scan means the chosen plan did not read in index order. `EXPLAIN ANALYZE` runs the query, so the helper only adds `ANALYZE` when asked
- **Same connection, same context**: the helper explains on the default connection's writer (`use_write_connection()`). A query that runs on a named connection, or on a replica, may get another plan there; explain it on that connection
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18** (200,000 orders, an index on `placed_at`): the Incorrect hand-written range query showed an `Index Only Scan` on `orders_placed_at_index`, while the app's `is_today()` query, explained with the Correct helper, applied `(placed_at)::date = ...` as a `Filter` and read every row. A listener registered with `db::listen` received the `SELECT` with `elapsed` and `location`, and binding values of `None`; a query cancelled by `statement_timeout` did not reach it. The listener's `location` for a model query was the test file's line

## Incorrect

```rust
use laravel::db;

// ❌ Explains a query typed by hand: the app sends "orders"."placed_at"::date = $1, which plans differently
pub async fn explain_todays_orders() -> laravel::Result<Vec<String>> {
    db::query!(
        "EXPLAIN ANALYZE SELECT count(*) FROM orders WHERE placed_at >= current_date AND placed_at < current_date + 1"
    )
    .select_as::<String>()
    .await
}
```

## Correct

```rust
use laravel::db::{self, Builder, col};
use laravel::db::AssertSqlSafe;
use laravel::time::ToSpan;

use crate::models::Order;

/// EXPLAIN of a SELECT builder query's SQL and bindings, on the default connection's writer.
/// For builder queries written in code only: `to_sql()` text holds placeholders, but any
/// `db::raw!` fragment in the builder is embedded as written. `to_sql()` compiles a SELECT;
/// builder updates and deletes are not covered. `analyze` runs the query (EXPLAIN ANALYZE),
/// which can take locks and run functions it calls: use it only where running the query is safe.
pub async fn explain<M>(query: &Builder<M>, analyze: bool) -> laravel::Result<Vec<String>> {
    let sql = query.to_sql()?;
    let options = if analyze { "ANALYZE, BUFFERS" } else { "COSTS" };

    let mut explain = db::default_connection()?.query(AssertSqlSafe(format!("EXPLAIN ({options}) {}", sql.text())));

    for binding in sql.bindings() {
        explain = explain.bind(binding.clone());
    }

    explain.use_write_connection().select_as::<String>().await
}

/// The plan for the query the handler builds, replayed on the writer.
pub async fn explain_todays_orders() -> laravel::Result<Vec<String>> {
    explain(&Order::query().filter(Order::placed_at.is_today()).select_column(col("*").count()), true).await
}

/// Called once from a `booted` callback in src/app.rs.
pub fn log_slow_queries() {
    db::listen(|query| {
        if query.elapsed > 500.milliseconds() {
            tracing::warn!(
                connection = %query.connection,
                sql = %query.sql,
                elapsed = %query.elapsed,
                location = %query.location,
                "Slow query",
            );
        }
    });
}
```

## Why

- **You look at the plan PostgreSQL chooses for the SQL the app sends**, with those values, in your diagnostic session
- **No values are pasted into SQL**: the helper binds them; keep its input to builder queries written in code (`input-raw-sql` in `laravel-rust-audit`)

Reference: `<docs>/database.md` (Listening for queries) · `<docs>/queries.md` (Debugging, Raw expressions) · Internal: `index-composite-order`, `query-dates-as-ranges`, `ops-pool-size`, `laravel-rust-audit`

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

---

## Store Money in decimal Columns and Read It as Decimal

**Impact: HIGH (Prevents totals like 0.9999999999999999 and balances that drift by fractions of a cent)**

## Why It Matters

- **Floats cannot hold most cents exactly**: `float` and `double` columns decode to `f64`, a binary fraction. Ten payments of 0.10 do not add up to exactly 1.00
- **Use `decimal` and `Decimal`**: "For exact decimals such as prices or account balances, use `laravel::numeric::Decimal` rather than floating-point numbers". `table.decimal(name, total, places)` creates "An exact decimal with `total` digits, `places` of them after the decimal point", and it decodes to `laravel::numeric::Decimal`; "`Decimal` maps to `NUMERIC` on PostgreSQL"
- **Parse, do not convert from floats**: "Parse decimals from strings rather than floats so they preserve every digit". Exact arithmetic does not validate anything: check the sign, the range the column holds (`decimal(12, 2)` holds values up to 9999999999.99) and the number of decimal places the currency allows. Since 0.4.0, `.round(2)` rounds halfway values away from zero (0.3.x rounded half to even), so a value's rounding can change with the release; reject extra places, as the example does, unless your rules name a rounding mode. The comparison `amount.round(2) != amount` is true for any nonzero digit past the second place, whichever way `round` breaks ties; trailing zeros such as `1.230` compare equal to `1.23` and pass, which is the same amount
- **Record each payment once**: since 0.5.0, outside a transaction Laravel reruns a statement once on a new connection if the connection drops, so an insert that had already committed stores a second row, or with a unique index fails with the unique violation for a write that happened (`lock-read-modify-write`). Give each payment a unique key the server trusts and write it so a repeat is a no-op: the Correct `record_payment` uses `insert_or_ignore` ("To skip rows that would violate a unique constraint"), then reads the stored row and refuses a different amount under the same reference. Unlike calling `insert` and catching `db::is_unique_violation` yourself, it also works inside a caller's transaction, which PostgreSQL aborts on any failed statement. The reference must come from the payment provider (a verified webhook), never from the client
- **Sums stay exact in SQL too**: "A `sum` of integers decodes into `i64` or `Decimal`, and a sum of decimals into `Decimal`"
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18**: ten rows of 0.10 summed to `0.9999999999999999` as `f64` from the Incorrect `double` column, and to `1.00` as `Decimal` from the Correct `decimal(12, 2)` column. `record_payment` refused `-1.00`, `0`, `0.105` and `10000000000.00`, and accepted `9999999999.99` and `1.230`; recording `1.230` again under the same reference returned `true` and left one row, and the same reference with `999.00` returned an error and left `1.23` stored; inside a `db::transaction`, recording an existing reference returned `true` and the next statement in that transaction ran. Through a proxy that closed the connection after PostgreSQL answered the insert, an insert without a reference (the 0.4.0 `record_payment`) returned `true` and left two rows for one payment; the Correct `record_payment` returned `true` and left one. `round(2)` turned `0.125` into `0.13`, `0.135` into `0.14` and `-0.125` into `-0.13`. The `double` column's SQL type was `double precision`, the `decimal` column's `numeric(12,2)`

## Incorrect

```rust
use laravel::db::{self, Transaction};

// ❌ A binary floating-point column for money
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .create("payments", |table| {
            table.id();
            table.double("amount");
            table.timestamps();
        })
        .await
}

pub async fn total_paid() -> laravel::Result<f64> {
    Ok(db::table("payments").sum("amount").await?.unwrap_or(0.0))
}
```

## Correct

```rust
use laravel::db::{self, Transaction, col, values};
use laravel::numeric::Decimal;

// ✅ An exact decimal column: 12 digits, 2 after the point
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .create("payments", |table| {
            table.id();
            table.string("reference").unique();
            table.decimal("amount", 12, 2);
            table.timestamps();
        })
        .await
}

/// Amounts in a two-decimal currency: positive, at most two decimal places (no silent rounding),
/// and below 10^10, the exclusive upper bound of decimal(12, 2) (its largest value is 9999999999.99).
/// `reference` is the payment provider's id from its verified webhook, never a value the client
/// sends. Recording it again, as Laravel's retry after a lost connection can, keeps one row.
pub async fn record_payment(reference: &str, amount: &str) -> laravel::Result<bool> {
    let amount: Decimal = amount.parse()?;

    if amount <= Decimal::from(0) || amount.round(2) != amount || amount >= Decimal::from(10_000_000_000_i64) {
        return Ok(false);
    }

    db::table("payments").insert_or_ignore([values! { reference: reference, amount: amount.clone() }]).await?;

    let stored: Option<Decimal> =
        db::table("payments").filter(col("reference").eq(reference)).use_write_connection().value("amount").await?;

    if stored != Some(amount) {
        return Err(laravel::Error::msg("payment reference already recorded with another amount"));
    }

    Ok(true)
}

pub async fn total_paid() -> laravel::Result<Decimal> {
    Ok(db::table("payments").sum("amount").await?.unwrap_or_default())
}
```

## Why

- **Totals, refunds and balances add up to the cent**, in the database and in Rust
- **The column's scale documents the unit**: two places for a currency with two decimal places; use the scale your currencies need

Reference: `<docs>/database.md` (Decimals, Handling errors) · `<docs>/schema.md` (Column types) · `<docs>/queries.md` (Aggregates, Inserts) · Internal: `lock-read-modify-write`

---

## Read ip_address Columns as IpAddr, and Query Networks With inet Operators

**Impact: MEDIUM (Prevents models that fail to load after 0.6.0 made ip_address an inet column, and subnet checks done with text matching)**

## Why It Matters

- **The column type changed in 0.6.0**: "On PostgreSQL, `table.ip_address(..)` now creates an `inet` column instead of `varchar(45)`. Your existing columns don't change, and `IpAddr` fields read both types. A `String` field can't read an `inet` column, though, so it fails on any database you migrate from scratch, such as your test database". Production keeps working while tests and new environments fail, or the other way round
- **Use `IpAddr` on the model**: "Use `std::net::IpAddr` (or `Ipv4Addr` and `Ipv6Addr`) to read and write `ip_address` columns, whether your database stores them as PostgreSQL's native `inet` type or as text". Parsing also rejects a value that is not an address before it reaches the database. If you must keep a `String` field, create the column with `table.string("ip_address").length(45)` instead (the upgrade guide's other option)
- **Networks are values, not prefixes**: a network whose prefix length is not a multiple of eight, such as `10.1.16.0/20`, has no text prefix to match, and IPv6 addresses have several text forms. With `inet`, PostgreSQL's `<<=` operator (contained by or equal to) checks membership of a network such as `10.1.0.0/16`; write it with `db::raw!`, which binds the network (`{network}::inet`). Check that the network parses before the query: a malformed value makes the `::inet` cast fail, and the request answers `500`
- **Index for network lookups**: a B-tree index on an `inet` column serves `<<=` only while the planner sees the network (a literal, or a custom plan for a prepared statement); once a prepared statement switches to a generic plan it filters every row. A GiST index with the `inet_ops` operator class serves it either way. The schema builder has no operator class option, so create it with SQL, online on a table with data
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18** (asserted): on a table created with `table.ip_address("ip_address")`, the column's type was `inet`; loading a row through the Incorrect model returned an error instead of the model (observed: ``mismatched types; Rust type `String` is not compatible with PostgreSQL type `inet` ``), and the Correct model loaded it. The Correct model also read the same address from a `varchar(45)` column. With 100,000 devices after `VACUUM ANALYZE`, `in_network("10.1.16.0/20")` returned only devices from `10.1.16.0` to `10.1.31.255`, and its query used `devices_ip_address_gist` (a `Bitmap Index Scan`)

## Incorrect

```rust
use laravel::model::model;
use laravel::time::Timestamp;

// ❌ The migration used table.ip_address("ip_address"): an inet column since 0.6.0, which a
// String field cannot read, so every query that loads a Device fails
#[model]
pub struct Device {
    pub id: i64,
    pub user_id: u64,
    pub ip_address: String,
    pub created_at: Timestamp,
    pub updated_at: Timestamp,
}
```

## Correct

```rust
use std::net::IpAddr;

use laravel::db::Connection;
use laravel::model::model;
use laravel::time::Timestamp;

// ✅ IpAddr reads inet (and older varchar(45)) columns
#[model]
pub struct Device {
    pub id: i64,
    pub user_id: u64,
    pub ip_address: IpAddr,
    pub created_at: Timestamp,
    pub updated_at: Timestamp,
}

// ✅ A GiST index with inet_ops serves <<= network lookups; built online
pub async fn migrate(connection: &Connection) -> laravel::Result<()> {
    connection
        .query("CREATE INDEX CONCURRENTLY devices_ip_address_gist ON devices USING gist (ip_address inet_ops)")
        .statement()
        .await?;

    Ok(())
}
```

```rust
use laravel::db;

use crate::models::Device;

// ✅ Devices inside a network such as 10.1.16.0/20; the network is a bound value
pub async fn in_network(network: &str) -> laravel::Result<Vec<Device>> {
    Device::query()
        .filter(db::raw!("ip_address <<= {network}::inet"))
        .order_by(Device::id)
        .limit(100)
        .get()
        .await
}
```

## Why

- **The model loads on every database**, new or old, because `IpAddr` reads both column types
- **Network checks are exact and can use an index**, instead of text prefixes that match the wrong addresses

Reference: `<docs>/database.md` (IP addresses) · `<docs>/schema.md` (Column types) · `<docs>/upgrade.md` (v0.6.0) · Internal: `type-string-length`, `diag-explain-built-queries`

---

## Store Queried JSON as jsonb, and Index It With GIN

**Impact: MEDIUM (Prevents JSON filters that scan every row, and GIN migrations that fail on json columns)**

## Why It Matters

- **Two column types**: "`json`, `jsonb` | A JSON document. Only PostgreSQL distinguishes `jsonb`". A GIN index can be built on a `jsonb` column, not on a `json` one
- **GIN for containment**: "To choose a specific index algorithm, such as `gin` for a PostgreSQL `jsonb` column, chain `.algorithm(..)`". The index serves the containment operator on the bare column, `attributes @> '{"color": "red"}'`
- **`json_contains` reaches the index since 0.7.0**: on PostgreSQL it now compiles to `("attributes")::jsonb @> $1 and ("attributes") is not null` ("`json_contains` can use a GIN index on PostgreSQL and a multi-valued index on MySQL", in the v0.7.0 changelog). 0.2.x to 0.6.x wrapped it in `coalesce(..)`, which the index did not serve, so code written for those versions may still use `db::raw!("attributes @> {filter}::jsonb")`; that form still works and uses the index too.
- **A new table can take the index in its create migration**, as below; adding it to a table that already holds data is an online build (`.online()` in a migration that takes `&Connection`)
- **Pending entries after a bulk load**: a GIN index can keep newly inserted entries in a pending list that `ANALYZE` does not clear. In the test, after inserting 100,000 products and running `ANALYZE`, the index reported pending pages (`pgstatginindex`; 467 observed); `VACUUM` emptied the list. After 50,000 more rows the index had pending pages again, which `SELECT gin_clean_pending_list('products_attributes_index')` emptied, while a second GIN index on the column created `WITH (fastupdate = off)` had none. The plans below were measured after `VACUUM ANALYZE`. When a workload queries a GIN-indexed table right after a bulk load, `VACUUM` or `gin_clean_pending_list` is an option to run after the load
- **Path comparisons are not covered**: `col("attributes->color").eq("red")` compiles to `"attributes"->>'color' = $1`, an expression the index on the whole column does not cover; write the same filter as containment on the whole column (`json_contains(json!({ "color": "red" }))`)
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18** (100,000 products, 50 of them red, after `VACUUM ANALYZE`): the Incorrect migration failed with `data type json has no default operator class for access method "gin"`. With the Correct migration, the Incorrect query (a `->>` path comparison) did not use the GIN index (asserted; it walked the primary key and removed 99,950 rows by filter, observed); the Correct query (`json_contains` on the whole column) was a `Bitmap Index Scan` on `products_attributes_index` (asserted), as was `db::raw!("attributes @> {filter}::jsonb")`, and both returned the same 50 products. `to_sql()` of the Correct query showed the SQL above

## Incorrect

```rust
use laravel::db::Transaction;

// ❌ A json column: the GIN index cannot be created, so the migration fails
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .create("products", |table| {
            table.id();
            table.string("name");
            table.json("attributes");
            table.timestamps();

            table.index("attributes").algorithm("gin");
        })
        .await
}
```

```rust
use laravel::db::col;

use crate::models::Product;

// ❌ Compiles to "attributes"->>'color' = $1: the GIN index on the whole column is not used
pub async fn red_products() -> laravel::Result<Vec<Product>> {
    Product::query()
        .filter(col("attributes->color").eq("red"))
        .order_by(Product::id)
        .limit(50)
        .get()
        .await
}
```

## Correct

```rust
use laravel::db::Transaction;

// ✅ jsonb with a GIN index
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .create("products", |table| {
            table.id();
            table.string("name");
            table.jsonb("attributes");
            table.timestamps();

            table.index("attributes").algorithm("gin");
        })
        .await
}
```

```rust
use laravel::db::col;
use serde_json::json;

use crate::models::Product;

// ✅ Containment on the whole jsonb column, which the GIN index serves (since 0.7.0)
pub async fn red_products() -> laravel::Result<Vec<Product>> {
    Product::query()
        .filter(col("attributes").json_contains(json!({ "color": "red" })))
        .order_by(Product::id)
        .limit(50)
        .get()
        .await
}
```

## Why

- **Containment filters can use one index for any key**, without one index per key; the planner still chooses per query, so check the plan
- **The migration runs**: `json` columns have no GIN operator class

Reference: `<docs>/schema.md` (Column types, Creating indexes) · `<docs>/queries.md` (JSON columns) · Internal: `diag-explain-built-queries`

---

## Validate String Lengths to Match the Column, or Use text

**Impact: MEDIUM (Prevents a too-long value from turning a form submission into a 500)**

## Why It Matters

- **`string` has a limit**: "`char`, `string` | Text of up to 255 characters. Set another length with `.length(n)`". On PostgreSQL it is `varchar(255)`, and an ordinary insert of the 300-character test value was rejected
- **The database error is a `500`**: "Query failures return standard `laravel::Error` values, so propagating them with `?` from a handler produces a `500` response". Validate the length first, so the user gets a validation error instead
- **Keep the two numbers together**: the input struct's `max_length` should not exceed the column's length. `max_length` counts characters (the validation crate compares `chars().count()`). For free text with no natural limit (bios, comments, notes), use `text`, which has no declared length (PostgreSQL still limits the size of one value), and still cap input length in validation. Length is not the only check: PostgreSQL rejected a value containing a NUL character in both column types, so the Correct struct refuses it with `not_regex(r"\x00")`
- **Native enum columns take plain strings (since 0.3.0)**: "Native PostgreSQL `ENUM` columns bind and cursor-paginate from Rust string and `#[derive(Enum)]` values without manual casts". The other side of that change: "raw SQL expressions that give no type hint for those parameters, such as `concat('%', $1, '%')` or `($1 IS NULL OR status = $2)`, need an explicit cast like `$1::text`". In a test, a `&str` matched a row of an `ENUM` column through `db::query!` and through a builder `eq` with no cast, and `concat('%', {search}, '%')` failed with `could not determine data type of parameter $1` until written `{search}::text` (asserted)
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18**: a 300-character title in a `string` column failed with `value too long for type character varying(255)`; the same title went into a `text` column. A JSON handler that took `Valid<NewPost>` and created the post answered a 300-character title with `500` using the Incorrect struct, and `422` using the Correct one. A value containing a NUL character failed in both a `text` and a `varchar` column (observed error `invalid byte sequence for encoding "UTF8": 0x00`), and the Correct struct answered a title containing NUL with `422`

## Incorrect

```rust
use laravel::prelude::*;

// ❌ No length rule: a 300-character title reaches the varchar(255) column and fails as a 500
#[laravel::input]
#[validate(authenticated)]
pub struct NewPost {
    #[validate(required)]
    pub title: String,
}
```

## Correct

```rust
use laravel::prelude::*;

// ✅ The rule matches the column (string("title") is varchar(255)), and NUL is refused,
// which PostgreSQL rejects in any text value
#[laravel::input]
#[validate(authenticated)]
pub struct NewPost {
    #[validate(required, max_length(255), not_regex(r"\x00"))]
    pub title: String,
}
```

## Why

- **Bad input is a validation error** (a `422` from the tested JSON endpoint), not a server error in your logs
- **The schema and the rules agree**, so neither surprises the other

Reference: `<docs>/schema.md` (Column types) · `<docs>/database.md` (Handling errors, Running queries) · `<docs>/upgrade.md` (v0.3.0) · `<docs>/validation.md` · Internal: `schema-table-rewrites`

---

## Size the Pool for Every Process, and Never Hold a Connection Across Slow Work

**Impact: HIGH (Prevents requests stalling for a pooled connection, and processes that together exceed max_connections)**

## Why It Matters

- **Each pool is separate**: "By default, each connection maintains a pool of up to 10 open connections." Raise it with `DB_MAX_CONNECTIONS` (or `max_connections` on a `ConnectionConfig`), "keeping the combined total across all application instances below your database server's connection limit". Budget per PostgreSQL server: add up every process (web servers, queue workers, the scheduler, one-off commands) times every pool that reaches that server (the default connection, named connections, and the read endpoints when a replica runs on the same server), and leave headroom for migrations, consoles and other clients. Four processes with one pool of 30 is already 120, more than the `max_connections` of 100 that the test server reported
- **A transaction holds its connection until it ends**: a closure that calls an API, sends mail or sleeps keeps one of the pool's connections the whole time. When every connection is held, other queries wait: "Queries wait up to 30 seconds to acquire a connection from the pool before returning an error". Shorten that with `.acquire_timeout(5.seconds())` on the `ConnectionConfig`, so a starved pool fails fast
- **Slow requests with fast queries**: the wait for a connection is not part of `elapsed` in `db::listen` (`diag-explain-built-queries`), so pool starvation does not show up as slow queries
- **Move the slow call out, and keep it recoverable**: in the transaction, mark the order with a conditional update and dispatch a queued job; "Jobs dispatched inside a transaction automatically wait for the commit". The job makes the call with the order id as its idempotency key (so a retry does not ship twice) and records the result only if the order is still `shipping`. If the call fails, the queue retries the job. The job is pushed after the commit, so a crash between the commit and the push, a failed push, a commit whose outcome is unknown after a lost connection (the job is then discarded), or a job that used up its tries leaves the order in `shipping` with no job; a scheduled reconciler re-queues orders that have sat in `shipping` for 15 minutes, re-claiming each one first so the next run skips it (the job is idempotent, so a duplicate is harmless). The queue must be durable for any of this to survive a restart: `QUEUE_CONNECTION=database` (or another durable driver) with a worker running, and the scheduler must be running for the reconciler to fire. The candidate query reads from the writer, since a lagging replica could leave stuck orders out. The example uses `updated_at` as the claim time, so any other write to a shipping order also postpones its re-queue (`run-background-vs-queue` in `laravel-rust-best-practices`)
- **Dropped connections (since 0.5.0)**: Laravel pings a pooled connection that has been idle for more than one second before reusing it (one minute before 0.5.0), and sends no pings while the pool is idle (the v0.5.0 changelog). Outside a transaction, a statement whose connection drops is rerun once on a new one, so a write that had committed can apply twice (`lock-read-modify-write`). The Correct code's writes outside a transaction are conditional, so a rerun changes nothing; a re-claim that returns 0 may be its own retried write, and that order is re-queued about 15 minutes later, since the first run moved `updated_at`. A second job for the same order is harmless
- **Behind PgBouncer in transaction mode**: Laravel caches prepared statements on each connection. "When connecting through a transaction-mode pooler such as PgBouncer, add `statement_cache_capacity=0` to the connection URL". In a test, 8 runs of one query left one named statement in `pg_prepared_statements` by default and none with `?statement_cache_capacity=0` (asserted)
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18** (`DB_MAX_CONNECTIONS=2`, `QUEUE_CONNECTION=sync`): while two Incorrect `ship` calls held both connections for about 1 s, a simple query started 200 ms in waited more than 0.6 s (asserted; about 0.8 s observed), and `db::listen` reported its `elapsed` as under 100 ms (asserted; under 1 ms observed). With the Correct `ship`, the same query waited under 50 ms for a connection (asserted; the whole query took under 1 ms, observed), both orders ended `shipped`, and a second `ship` of a shipped order changed nothing. An order left in `shipping` with an `updated_at` 20 minutes old was re-queued by `requeue_stuck_shipments` and ended `shipped`, an order claimed just now stayed in `shipping`, and with `queue::fake()` (so the job did not run and the order stayed in `shipping`) the first run pushed one job and a second run straight after pushed none. The tests used the `sync` queue and called the function directly, not through the scheduler. On a named connection `tiny` configured with `max_connections(1)` and `acquire_timeout(1.seconds())`, a second concurrent query failed after about 1 s; the observed error was ``couldn't acquire a connection to database `tiny`: timed out waiting for a database connection``. Through a proxy that left a pool-of-one connection looking open and closed it when the app next wrote to it (a connection that died while idle): after 1.5 s idle, a cursor got a new connection and returned its rows (the ping found the dead one); within 0.1 s, a cursor failed with `connection closed`, and a plain `SELECT` returned its value (retried on a new connection). With the answer to the reconciler's re-claim dropped after it committed, Laravel's retry re-claimed nothing: `requeue_stuck_shipments` returned 0 and pushed no job, the order stayed in `shipping` with `updated_at` moved to the current time, and an immediate second run re-queued nothing

## Incorrect

```rust
use laravel::db;
use laravel::model::update;

use crate::models::Order;

async fn notify_warehouse(_order_id: i64) -> laravel::Result<()> {
    // Stands in for an HTTP call that takes about a second
    tokio::time::sleep(std::time::Duration::from_secs(1)).await;
    Ok(())
}

// ❌ Holds a pooled connection (and the row lock) for the whole HTTP call
pub async fn ship(order_id: i64) -> laravel::Result<()> {
    db::transaction(async |_| {
        let mut order = Order::query().lock_for_update().find_or_fail(order_id).await?;

        notify_warehouse(order.id).await?;

        update!(order { status: "shipped" }).await?;

        Ok(())
    })
    .await
}
```

## Correct

```rust
use laravel::db;
use laravel::model::update;
use laravel::prelude::*;
use laravel::queue::{Queueable, job};
use laravel::schedule::{self, Schedule};

use crate::models::Order;

async fn notify_warehouse(_order_id: i64) -> laravel::Result<()> {
    // Stands in for an HTTP call that takes about a second; the warehouse treats the
    // order id as an idempotency key, so a retried call does not ship twice
    tokio::time::sleep(std::time::Duration::from_secs(1)).await;
    Ok(())
}

#[derive(Queueable)]
pub struct NotifyWarehouse {
    pub order_id: i64,
}

#[job(name = "orders.notify-warehouse", tries = 5)]
impl NotifyWarehouse {
    async fn handle(self) -> laravel::Result<()> {
        notify_warehouse(self.order_id).await?;

        update!(Order::query().filter(Order::id.eq(self.order_id) & Order::status.eq("shipping")) {
            status: "shipped",
        })
        .await?;

        Ok(())
    }
}

#[schedule::tasks]
fn schedule(schedule: &mut Schedule) {
    schedule.call(reconcile_shipments).every_five_minutes();
}

async fn reconcile_shipments() -> laravel::Result<()> {
    requeue_stuck_shipments().await?;

    Ok(())
}

// ✅ Re-queues up to 100 orders whose job was lost or gave up. Each order is re-claimed first
// (its updated_at moves to now), so the next run skips it for another 15 minutes, and a
// failed dispatch is logged without stopping the batch.
pub async fn requeue_stuck_shipments() -> laravel::Result<usize> {
    let cutoff = laravel::now().minus(15.minutes()).timestamp();
    let stuck = Order::query()
        .filter(Order::status.eq("shipping") & Order::updated_at.lt(cutoff))
        .order_by(Order::id)
        .limit(100)
        .use_write_connection()
        .pluck(Order::id)
        .await?;

    let mut requeued = 0;

    for order_id in stuck {
        let reclaimed = update!(Order::query().filter(
            Order::id.eq(order_id) & Order::status.eq("shipping") & Order::updated_at.lt(cutoff)
        ) {
            status: "shipping",
        })
        .await?;

        if reclaimed == 0 {
            continue;
        }

        match (NotifyWarehouse { order_id }).dispatch().await {
            Ok(_) => requeued += 1,
            Err(error) => tracing::warn!(order_id, %error, "could not re-queue the shipment"),
        }
    }

    Ok(requeued)
}

// ✅ A short transaction: claim the order and queue the call; no connection is held during it
pub async fn ship(order_id: i64) -> laravel::Result<()> {
    db::transaction(async |_| {
        let claimed = update!(Order::query().filter(Order::id.eq(order_id) & Order::status.eq("paid")) {
            status: "shipping",
        })
        .await?;

        if claimed == 1 {
            NotifyWarehouse { order_id }.dispatch().await?;
        }

        Ok(())
    })
    .await
}
```

## Why

- **Connections are used for milliseconds**, so a pool of 10 serves many concurrent requests
- **A failed call is retried**, by the queue and then by the reconciler, and the order's status says where it stands
- **The total stays under the server's limit** when every process and every pool is counted

Reference: `<docs>/database.md` (Defining more connections, Connection options and session initialization, Read and write connections, Listening for queries, Handling errors, After-commit work) · `<docs>/queues.md` (Database transactions) · `<docs>/scheduling.md` (Defining schedules, Running the scheduler) · Internal: `lock-bounded-waits`, `diag-explain-built-queries`

---

## Forget Cached Query Results After the Commit, Not Before It

**Impact: MEDIUM (Narrows the window in which a concurrent read can cache the old value for the whole TTL right after a change)**

## Why It Matters

- **Cache the expensive reads**: `cache::remember(key, ttl, async || ..)` "returns the cached value if present, or runs your closure and stores the returned value for the given duration" (`ops-cache-and-locks` in `laravel-rust-best-practices` covers stampedes and locks). Cache data whose visibility never changes, such as a public product name. Data whose visibility or ownership can change is read on the writer with the check in the same query, not cached (`ops-read-replicas`)
- **The race**: if the key is forgotten before the new value is committed, a request that misses the cache in between reads the old row from the database and caches it again. The change commits, and the cache serves the old value until the TTL ends
- **Forget after the commit**: `db::after_commit` runs its callback once the outermost transaction commits ("If the transaction rolls back, Laravel discards it"), so a miss after the forget that reads from the writer gets the committed value (the Correct `cached_product_name` reads with `use_write_connection()`; a replica may still return the old row). "When no transaction is active, the callback runs immediately". If the callback fails, the data stays committed and `db::transaction` returns an `AfterCommitError` (`data-transactions` in `laravel-rust-best-practices`); the old entry then stays until its TTL
- **What it does not close**: `remember` reads, runs the closure, then stores. A request that misses the cache, reads the old row before the commit, and stores it after the forget still caches the old value for the whole TTL. Reads routed to a lagging replica can do the same (`ops-read-replicas`). Where a stale value matters, keep the TTL short or skip the cache
- **Which stores this concerns**: a `database` cache store on the same connection joins the transaction ("cache writes participate in the transaction and roll back if the transaction fails"); the `memory` store does not, and neither does a store on another connection or service. The `memory` store is also per process: a forget in one process leaves the entry in every other process, so share a `database` or `redis` store when more than one process caches
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18** (`memory` cache store): while another transaction held the product's row so the update waited, a `cached_product_name` call returned and cached the old name. With the Incorrect `rename_product`, `cached_product_name` still returned the old name after the update committed; with the Correct one it returned the new name.

## Incorrect

```rust
use laravel::cache;
use laravel::db;
use laravel::model::update;
use laravel::prelude::*;

use crate::models::Product;

// Product names in this app are public and never hidden, so a cached name needs no per-user check
pub async fn cached_product_name(product_id: i64) -> laravel::Result<String> {
    cache::remember(&format!("products:{product_id}:name"), 10.minutes(), async || {
        Ok(Product::query().filter(Product::id.eq(product_id)).use_write_connection().first_or_fail().await?.name)
    })
    .await
}

// ❌ Forgets first: a read between the forget and the commit caches the old name for 10 minutes.
// Called from an admin-only handler.
pub async fn rename_product(product_id: i64, name: &str) -> laravel::Result<()> {
    cache::forget(&format!("products:{product_id}:name")).await?;

    db::transaction(async |_| {
        let mut product = Product::find_or_fail(product_id).await?;

        update!(product { name: name }).await?;

        Ok(())
    })
    .await
}
```

## Correct

```rust
use laravel::cache;
use laravel::db;
use laravel::model::update;
use laravel::prelude::*;

use crate::models::Product;

// Product names in this app are public and never hidden, so a cached name needs no per-user check
pub async fn cached_product_name(product_id: i64) -> laravel::Result<String> {
    cache::remember(&format!("products:{product_id}:name"), 10.minutes(), async || {
        Ok(Product::query().filter(Product::id.eq(product_id)).use_write_connection().first_or_fail().await?.name)
    })
    .await
}

// ✅ The key is forgotten once the new name is committed. Called from an admin-only handler.
pub async fn rename_product(product_id: i64, name: &str) -> laravel::Result<()> {
    db::transaction(async |_| {
        let mut product = Product::find_or_fail(product_id).await?;

        update!(product { name: name }).await?;

        db::after_commit(async move || {
            cache::forget(&format!("products:{product_id}:name")).await?;

            Ok(())
        })
        .await
    })
    .await
}
```

## Why

- **The common case is covered**: a writer read that misses between the forget and the commit no longer re-caches the old value. Still open: a read that started before the commit and stores after the forget, a callback lost because the process stopped first ("After-commit callbacks are held in memory, so they are lost if the process stops before they run"), and a failed callback; the TTL bounds all three
- **Rolled-back changes keep their cache**, since the callback is discarded with them

Reference: `<docs>/cache.md` (Configuration, Retrieve and store, Removing items, The database store) · `<docs>/database.md` (After-commit work) · Internal: `ops-read-replicas`, `laravel-rust-best-practices`

---

## With Read Replicas, Read Your Own Writes From the Writer

**Impact: MEDIUM (Prevents users seeing their old data right after saving, and decisions made on a lagging replica)**

## Why It Matters

- **Where queries go**: with `DB_READ_HOSTS` set, "`select`, `select_one`, `scalar`, and cursors read from a replica. Writes, the returning methods, and every query in a transaction use the writer". "Locking queries always run against the primary writer connection"
- **Within one request, job or command it is handled**: "once a request, queued job, or console command writes to the connection, subsequent reads use the writer for the remainder of that request, job, or command" (`DB_STICKY`, on by default)
- **Across requests it is not**: "If a user updates a post and then reloads the page, a read replica may still show the old title. The `sticky` option ends when the update request ends." Append `PreventStaleDatabaseReads` to the `web` group: "For two seconds after a write to the default connection, the middleware sends reads on that connection to the writer for requests in the same session." It is temporary routing: after two seconds (or the duration passed to `PreventStaleDatabaseReads::new(..)`), in another session, or on another connection, reads go to the replicas again. The docs say it "must run after `StartSession`", which the `web` group already has
- **Reloading a model reads the writer**: since 0.4.0, `fresh` and `refresh` read from the write connection, so a model reloaded after a write does not come back stale from a replica (the v0.4.0 changelog)
- **Reads that decide something**: an ownership check (for a write or for what a user may see), a balance before a charge, or a row written by another request belongs on the writer. Put the owner check in the write itself (a query `update!` filtered by `user_id` runs on the writer and changes nothing if the post is not the user's), or read with `use_write_connection()` or inside the transaction that acts on it, with a lock where needed (`lock-read-modify-write`). In the Incorrect handler, the ownership check is a read on a replica that may still list the old owner
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18**, with `DB_READ_HOSTS` pointing at a second database that never received the writes (so a read that saw a new row went to the writer): a plain `find` of a row written by another process returned `None`; `use_write_connection()`, a read inside `db::transaction` and a `lock_for_update` read returned it. After another process changed a post's title, a plain `find` still returned the old title, while `fresh` and `refresh` on the loaded post returned the new one. After the app wrote any row, a plain `find` in the same test returned the new row too. Over HTTP, with the same Incorrect handlers (replica reads), a `GET` right after the session's `PUT` changed a title returned the old title without the middleware and the new title with `PreventStaleDatabaseReads`. The Correct handlers also returned the new title. The Correct `update` returned `404` for another user's post and left it unchanged. With the post's owner changed on the writer only, the Correct `show` returned `404` to the old owner, and `current_balance` returned `None` for another user's account; the Incorrect `show`, reading the replica, still returned `200` to the old owner (observed)

## Incorrect

```rust
use laravel::auth::Authenticated;
use laravel::model::update;
use laravel::prelude::*;

use crate::models::{Post, User};

#[laravel::input]
#[validate(authenticated)]
pub struct Retitle {
    #[validate(required, max_length(255))]
    pub title: String,
}

// ❌ No middleware: the next request's read of this post goes to a replica that may not have
// the new title yet
pub async fn update(
    Authenticated(user): Authenticated<User>,
    Params(id): Params<i64>,
    Valid(input): Valid<Retitle>,
) -> laravel::Result<Json<String>> {
    let mut post = Post::query().filter(Post::id.eq(id) & Post::user_id.eq(user.id)).first_or_fail().await?;

    update!(post { title: input.title }).await?;

    Ok(Json(post.title))
}

pub async fn show(Authenticated(user): Authenticated<User>, Params(id): Params<i64>) -> laravel::Result<Json<String>> {
    let post = Post::query().filter(Post::id.eq(id) & Post::user_id.eq(user.id)).first_or_fail().await?;

    Ok(Json(post.title))
}
```

## Correct

```rust
use laravel::auth::Authenticated;
use laravel::foundation::ApplicationBuilder;
use laravel::http::middleware::PreventStaleDatabaseReads;
use laravel::model::update;
use laravel::prelude::*;

use crate::models::{Post, User};

// ✅ In src/app.rs: for two seconds after a write, this session's reads go to the writer
pub fn prevent_stale_reads(app: ApplicationBuilder) -> ApplicationBuilder {
    app.with_middleware(|middleware, _| {
        middleware.web(|web| {
            web.append(PreventStaleDatabaseReads::default());
        });
    })
}

#[laravel::input]
#[validate(authenticated)]
pub struct Retitle {
    #[validate(required, max_length(255), not_regex(r"\x00"))]
    pub title: String,
}

// ✅ The owner check is part of the write, which runs on the writer
pub async fn update(
    Authenticated(user): Authenticated<User>,
    Params(id): Params<i64>,
    Valid(input): Valid<Retitle>,
) -> laravel::Result<Json<String>> {
    let changed = update!(Post::query().filter(Post::id.eq(id) & Post::user_id.eq(user.id)) {
        title: &input.title,
    })
    .await?;

    (changed == 1).then_some(()).or_abort(404)?;

    Ok(Json(input.title))
}

// ✅ The owner check decides what the user may see, so it reads from the writer too
pub async fn show(Authenticated(user): Authenticated<User>, Params(id): Params<i64>) -> laravel::Result<Json<String>> {
    let post = Post::query()
        .filter(Post::id.eq(id) & Post::user_id.eq(user.id))
        .use_write_connection()
        .first_or_fail()
        .await?;

    Ok(Json(post.title))
}
```

```rust
use crate::models::Account;

// ✅ A read that decides something goes to the writer, scoped to its owner there
pub async fn current_balance(user_id: u64, account_id: i64) -> laravel::Result<Option<Account>> {
    Account::query()
        .filter(Account::id.eq(account_id) & Account::user_id.eq(user_id))
        .use_write_connection()
        .first()
        .await
}
```

## Why

- **For two seconds after a save, the same session reads what it saved**, while other reads keep going to the replicas
- **Decisions use current data**, not whatever the replica has applied so far. A query `update!` skips model events (`data-writes-with-fill-structs` in `laravel-rust-best-practices`); load and save the model on the writer when listeners depend on it

Reference: `<docs>/database.md` (Read and write connections, Preventing stale reads across requests) · `<docs>/queries.md` (Pessimistic locking, Connections and transactions) · Internal: `lock-read-modify-write`, `laravel-rust-best-practices`

---

## Set statement_timeout With initialize, Not With a One-Off SET

**Impact: MEDIUM (Prevents runaway queries holding connections and locks indefinitely, and timeouts that apply to one pooled connection only)**

## Why It Matters

- **No limit by default**: a query with a bad plan, or one waiting on a lock, runs until it finishes, holding a pooled connection (`ops-pool-size`) and whatever it has locked
- **A plain `SET` reaches one connection**: `db::query!("SET statement_timeout = ..")` runs on whichever pooled connection the query gets; the other connections in the pool keep the server's default
- **Set it on every pool**: "When you need to run SQL statements each time the pool opens a new physical connection, call `initialize` in `src/config/database.rs`". Chain it on each connection in `src/config/database.rs` that runs app queries (the starter's default connection is named `postgres`; add it to named connections such as `reporting` too). `apply_env` keeps it on the default connection ("the connection keeps the settings whose variables aren't set")
- **Raise it where work is meant to be long, to another finite value**: a report or a migration can run `SET LOCAL statement_timeout = '10min'` as the first statement in its transaction; `SET LOCAL` ends with the transaction; call such code outside any other transaction. In a migration that takes `&Connection`, each statement commits on its own, so a `SET LOCAL` there has no effect on the next statement: run the long statement inside `connection.transaction(..)` with its own `SET LOCAL`, or keep each batch under the limit. A concurrent index build runs outside any transaction, so it gets the connection's limit (`schema-online-index-retries`)
- **Session settings only, not the time zone**: Laravel sets each new PostgreSQL connection to UTC (`SET TIME ZONE 'UTC'` in the `laravel-rust-database` driver), and `initialize` runs after that. A `SET TIME ZONE` in `initialize` therefore changes the zone used to store times in `timestamp` columns (see the test below). A `timezone=` or `options=-c TimeZone=..` in `DATABASE_URL` did not change it on 0.5.0 (not retested on 0.7.0)
- **Failed queries do not reach `db::listen`**, which receives "every successful query", so log the error itself (`diag-explain-built-queries`)
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18**: on a connection configured without `initialize` and a pool of 5, after the Incorrect one-off `SET` of 200 ms, 5 concurrent `SHOW statement_timeout` queries reported `200ms` on one connection and `0` on the others. With the Correct section, every connection reported `5s`, a `pg_sleep(6)` failed after about 5 s with `canceling statement due to statement timeout`, and a `pg_sleep(6)` after `SET LOCAL statement_timeout = '10s'` in a transaction completed; afterwards every connection showed `5s` again. `rebuild_report` refreshed the view with `CONCURRENTLY` (the view had a unique index on `month`). With `?timezone=Asia/Kuala_Lumpur` or `?options=-c%20TimeZone%3DAsia%2FKuala_Lumpur` in the URL, `SHOW TimeZone` returned `UTC` and the time `2026-01-01T12:00:00Z` was stored as `2026-01-01 12:00:00` and read back unchanged; with an `initialize` that ran `SET TIME ZONE 'Asia/Kuala_Lumpur'` it was stored as `2026-01-01 20:00:00` and read back as `2026-01-01T20:00:00Z`, eight hours off

## Incorrect

```rust
use laravel::db;

// ❌ Runs on one pooled connection; the others never get the timeout
pub async fn limit_query_time() -> laravel::Result<()> {
    db::query!("SET statement_timeout = '200ms'").statement().await?;

    Ok(())
}
```

## Correct

```rust
use laravel::config::database::{ConnectionConfig, Database};
use laravel::config::{self, Env};

// ✅ src/config/database.rs: each new connection of the `postgres` pool (the starter's default,
// selected by DB_CONNECTION=postgres) starts with a 5-second limit; give other pools the same
#[config::section]
fn database(env: &Env) -> Database {
    let mut database = Database::from_env(env);

    database
        .add_connection(
            "postgres",
            ConnectionConfig::new("postgres://postgres@127.0.0.1/laravel").initialize("SET statement_timeout = '5s'"),
        )
        .apply_env(env);

    database
}
```

```rust
use laravel::db;

// ✅ A job that is meant to run long raises the limit, to another finite value, for its own
// transaction. Call it outside any other transaction
pub async fn rebuild_report() -> laravel::Result<()> {
    db::transaction(async |_| {
        db::query!("SET LOCAL statement_timeout = '10min'").statement().await?;

        // CONCURRENTLY keeps the view readable. The view must already be populated and have a
        // unique index on plain columns covering every row (here: monthly_sales (month)), and the
        // job's role needs the MAINTAIN privilege on it (PostgreSQL's REFRESH MATERIALIZED VIEW docs)
        db::query!("REFRESH MATERIALIZED VIEW CONCURRENTLY monthly_sales").statement().await?;

        Ok(())
    })
    .await
}
```

## Why

- **Every connection of a configured pool has the same limit**, whichever one a query gets
- **Long work is an explicit exception**, visible in the code that needs it

Reference: `<docs>/database.md` (Connection options and session initialization, Read and write connections, Listening for queries) · `<docs>/configuration.md` · Internal: `schema-online-index-retries`, `ops-pool-size`, `lock-bounded-waits`
