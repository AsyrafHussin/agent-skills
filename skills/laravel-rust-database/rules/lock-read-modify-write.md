---
title: Lock or Condition the Row When a Write Depends on What You Read
impact: CRITICAL
impactDescription: Prevents overdrafts, oversold stock and lost updates when two requests change the same row at once
tags: laravel-rust, rust, postgresql, locking, lock-for-update, concurrency, transactions
---

## Lock or Condition the Row When a Write Depends on What You Read

**Impact: CRITICAL (Prevents overdrafts, oversold stock and lost updates when two requests change the same row at once)**

## Why It Matters

- **The race**: "When two concurrent requests read and update the same row, such as an account balance, one write can silently overwrite the other." A transaction alone does not stop it: at PostgreSQL's default isolation level a plain `SELECT` takes no row lock, so two transactions can read the same balance, both pass the check, and both write
- **Lock the row you are about to change**: inside `db::transaction`, add `lock_for_update()` to the read, "which blocks other transactions from modifying or locking the selected rows until your transaction ends". The second request then reads the balance the first one committed
- **Or put the check in the write**: when the decision is a simple comparison, one `update!` on a query whose filter holds the condition (`balance >= amount`) and `-=` changes the row only if the condition still holds, and returns how many rows it changed. PostgreSQL still locks the row for the update itself; what goes away is the separate locking read
- **`-=` alone is not a check**: an atomic decrement (`data-writes-with-fill-structs` in `laravel-rust-best-practices`) never loses an update, but it takes the balance below zero; the condition has to be part of the same statement
- **Validate the input and the owner**: a negative amount turns a withdrawal into a deposit, so reject amounts that are not positive (and, for money, have more than two decimal places). Scope the row to its owner in the same query (`Account::user_id.eq(user_id)`), so a handler that passes a user's ID cannot move another user's money (`auth-authorize-records` in `laravel-rust-best-practices`)
- **Tested on laravel-rust 0.2.0 on PostgreSQL 18** (asserted): with a balance of 100.00 and two concurrent withdrawals of 80.00 (a third transaction held the row for 400 ms so both read before either wrote), the Incorrect function returned `true` for both and left a balance of 20.00, so two withdrawals were accepted and only one was reflected in the balance. Both Correct functions returned `true` once and `false` once and left 20.00. Both Correct functions returned `false` for an amount of `-5.00`, for `0.001`, and for another user's account, and left the balance unchanged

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

// ✅ The second call waits at the locked read until the first commits, then sees the new balance
pub async fn withdraw(user_id: u64, account_id: i64, amount: &Decimal) -> laravel::Result<bool> {
    if !valid_amount(amount) {
        return Ok(false);
    }

    db::transaction(async |_| {
        let Some(mut account) = Account::query()
            .filter(Account::id.eq(account_id) & Account::user_id.eq(user_id))
            .lock_for_update()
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

// ✅ One statement: the row changes only if it is the user's and the balance still covers the amount
pub async fn withdraw_if_covered(user_id: u64, account_id: i64, amount: &Decimal) -> laravel::Result<bool> {
    if !valid_amount(amount) {
        return Ok(false);
    }

    let changed = update!(Account::query().filter(
        Account::id.eq(account_id) & Account::user_id.eq(user_id) & Account::balance.ge(amount)
    ) {
        balance -= amount.clone(),
    })
    .await?;

    Ok(changed == 1)
}
```

## Why

- **The check and the write see the same row**: a lock makes the requests for one row take turns, and leaves other rows alone
- **The conditional update needs no separate locking read**, and its affected-row count tells you whether it applied

Reference: `<docs>/queries.md` (Pessimistic locking) · `<docs>/models.md` (Incrementing a column, Updating many rows) · `<docs>/database.md` (Transactions) · Internal: `lock-order-and-deadlocks`, `lock-bounded-waits`, `laravel-rust-best-practices`
