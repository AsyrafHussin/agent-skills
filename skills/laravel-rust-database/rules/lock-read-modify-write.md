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
