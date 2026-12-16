---
title: Lock Rows in One Order, and Retry Deadlocks With transaction_with_attempts
impact: HIGH
impactDescription: Prevents transfers and batch updates failing with deadlock errors under load
tags: laravel-rust, rust, postgresql, deadlocks, locking, transactions, retries
---

## Lock Rows in One Order, and Retry Deadlocks With transaction_with_attempts

**Impact: HIGH (Prevents transfers and batch updates failing with deadlock errors under load)**

## Why It Matters

- **How a deadlock happens**: a transfer from account 1 to 2 locks 1 then 2; a transfer from 2 to 1 at the same moment locks 2 then 1. Each waits for the other, and PostgreSQL aborts one of them. "Under high concurrency, two transactions can deadlock and cause the database to abort one of them"; with `?` that becomes a `500`
- **Lock in a fixed order**: lock every row the transaction needs in one query ordered by the primary key (`is_in([..])`, `order_by(id)`, `lock_for_update()`). Every transfer then locks the lower id first, so they queue instead of deadlocking
- **Retry what is left**: `transaction_with_attempts` "retries the closure automatically when a deadlock or MySQL/SQLite lock wait timeout occurs". On PostgreSQL it also retries serialization failures (`lock-serializable-retries`). "Each attempt runs a fresh copy of the closure, so the closure must be `Clone`", and "Keep side effects that can't run twice, including sending an email, out of the closure"
- **Only the outermost transaction can retry**: called inside another transaction on the same connection, the closure runs once in a savepoint (in the `laravel-rust-database` crate, `retry_policy` in `db/connection.rs` allows one attempt inside a transaction, and the doc comment on `transaction` says the callback then runs in a savepoint)
- **Validate before locking**: reject a transfer to the same account, an amount that is not positive or not in whole cents, a source account the caller does not own, and a balance that does not cover the amount, so a transfer can neither reverse direction nor overdraw
- **Tested on laravel-rust 0.4.0 on PostgreSQL 18** (asserted): running the Incorrect transfer from 1 to 2 and from 2 to 1 at the same time, 10 times, failed with `deadlock detected` in at least one round (4 to 6 of the 10 rounds in five runs, observed; the error message also names the connection, the driver and the SQL). The Correct transfer never failed in 10 rounds, and the two balances always added up to the starting total. The Correct transfer returned `false`, and changed nothing, for a negative amount, an amount above the balance, the same account on both sides, and a source account owned by another user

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
