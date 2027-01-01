---
title: Lock Rows in One Order, and Retry Deadlocks With TransactionWithAttempts
impact: HIGH
impactDescription: Prevents transfers and batch updates that fail with deadlock errors under load, and 500s for conflicts a retry would resolve
tags: laravel-go, postgresql, deadlocks, locking, serializable, transactions, retries
---

## Lock Rows in One Order, and Retry Deadlocks With TransactionWithAttempts

**Impact: HIGH (Prevents transfers and batch updates that fail with deadlock errors under load, and 500s for conflicts a retry would resolve)**

## Why It Matters

- **Two transactions that lock the same rows in opposite orders deadlock**: a transfer from A to B locks A then B, a transfer from B to A locks B then A, and each waits for the other. "Under high concurrency, two transactions can deadlock, and the database cancels one of them"
- **Lock every row up front, ordered by id**: `WhereIn("id", ids).OrderBy("id").LockForUpdate()` takes the locks in the same order in every transaction, so one waits for the other instead of deadlocking
- **Retry what is left**: "`TransactionWithAttempts` runs the function again when a deadlock or lock wait timeout occurs, up to the total number of attempts you give it". On PostgreSQL that includes serialization failures: the driver maps SQLSTATE `40P01` and `40001` both to `db.Deadlock` (`db/postgres/postgres.go`), and the source comment on `db.Deadlock` describes it as a deadlock or serialization conflict that a retry may resolve. "Keep side effects that can't run twice (for example, sending an email) out of the function"
- **Retries happen only at the outermost transaction**: the source comment on `TransactionWithAttempts` (`db/tx.go`) says that inside an existing transaction the function runs once, as a savepoint, and the deadlock goes up to the outermost transaction. Put `TransactionWithAttempts` at the top of the unit of work, not inside a helper that callers wrap in `db.Transaction`
- **On MySQL and MariaDB a deadlock ends the whole transaction**: they "roll back the whole transaction on a deadlock", savepoints included. Since v0.7.0, "later queries and `db.Transaction` return the deadlock error even if your function returns `nil`", so code that ignores a deadlock and carries on no longer commits the writes made after it. Retry the whole unit with `TransactionWithAttempts` at the top (from the docs; MySQL was not tested here)
- **A lost connection is not retried inside the transaction**: `TransactionWithAttempts` retries only `db.Deadlock` and `db.LockTimeout` (its source comment), and the retry of a query on a new connection that v0.5.0 added "skips the retry inside transactions", so a transfer whose connection drops returns the error and rolls back, though a drop during the commit leaves the outcome unknown
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18** (a query listener paused each transaction after its first update until both had made one): two opposite Incorrect transfers ended with one `nil` and one `deadlock detected` (SQLSTATE 40P01), for which `db.FailureOf` returned `db.Deadlock`. Two opposite Correct transfers both returned `nil` and both balances were back at 100.00. A raw `0.005` transfer between two `100.00` balances (the Incorrect body) left them at `100.00` and `100.01`; the Correct `Transfer` returned `ErrInvalidTransfer` for amount `0`, `-5`, `0.005` and for the same account twice, `ErrAccountNotFound` for a missing destination, and `ErrInsufficientFunds` for `150.00` from a balance of `100.00`, each leaving both balances unchanged. The Incorrect body inside `TransactionWithAttempts(ctx, 3, ..)` ran 3 times in all across the two transfers and both succeeded; inside an outer `db.Transaction` each body ran once, and one transfer returned the deadlock. Two `serializable` transactions that each read both on-call rows and took one off call: one failed at its commit with `could not serialize access due to read/write dependencies among transactions` (SQLSTATE 40001), `db.FailureOf` returned `db.Deadlock`, and under `TransactionWithAttempts` it ran again, saw only one doctor on call and left that one on call. When the lab terminated the Correct `Transfer`'s connection after its debit, it returned `terminating connection due to administrator command` (SQLSTATE 57P01), which `db.FailureOf` reported as `db.LostConnection`; the body ran once and both balances stayed at 100.00

## Incorrect

```go
package accounts

import (
	"context"

	"go.laravel.com/db"
	"go.laravel.com/numeric"
)

// ❌ Transfer(a, b) locks a then b; Transfer(b, a) at the same time locks b then a: deadlock
func Transfer(ctx context.Context, from, to int64, amount numeric.Decimal) error {
	return db.Transaction(ctx, func(ctx context.Context) error {
		if _, err := db.Table("accounts").WhereEq("id", from).Decrement(ctx, "balance", amount); err != nil {
			return err
		}

		_, err := db.Table("accounts").WhereEq("id", to).Increment(ctx, "balance", amount)

		return err
	})
}
```

## Correct

```go
package accounts

import (
	"context"
	"errors"

	"go.laravel.com/db"
	"go.laravel.com/numeric"
)

var (
	ErrInvalidTransfer   = errors.New("the amount must be positive, in whole cents, between two accounts")
	ErrAccountNotFound   = errors.New("an account in the transfer does not exist")
	ErrInsufficientFunds = errors.New("the balance is too low for this transfer")
)

type lockedAccount struct {
	ID      int64
	Balance numeric.Decimal
}

// ✅ Both rows are locked first, in id order, checked, and each write must change exactly
// one row; a deadlock that still happens is retried. The caller has already authorized
// both accounts, and calls Transfer outside any other transaction so the retries happen
func Transfer(ctx context.Context, from, to int64, amount numeric.Decimal) error {
	// balance is decimal(12, 2): an amount with more places would be rounded differently
	// on each side, creating or destroying money
	if from == to || amount.Sign() <= 0 || !amount.Equal(amount.Round(2)) {
		return ErrInvalidTransfer
	}

	return db.TransactionWithAttempts(ctx, 3, func(ctx context.Context) error {
		accounts, err := db.Table("accounts").
			Select("id", "balance").
			WhereIn("id", []int64{from, to}).
			OrderBy("id").
			LockForUpdate().
			Get[lockedAccount](ctx)
		if err != nil {
			return err
		}
		if len(accounts) != 2 {
			return ErrAccountNotFound
		}
		source := accounts[0]
		if source.ID != from {
			source = accounts[1]
		}
		if source.Balance.Cmp(amount) < 0 {
			return ErrInsufficientFunds
		}

		debited, err := db.Table("accounts").WhereEq("id", from).Decrement(ctx, "balance", amount)
		if err != nil {
			return err
		}
		credited, err := db.Table("accounts").WhereEq("id", to).Increment(ctx, "balance", amount)
		if err != nil {
			return err
		}
		if debited != 1 || credited != 1 {
			return ErrAccountNotFound
		}

		return nil
	})
}
```

## Why

- **Opposite transfers wait for each other instead of failing**, and a transfer never debits without crediting: a missing account, a non-positive amount, an amount with more than 2 decimal places, the same account twice or too low a balance returns an error and rolls everything back
- **Recognized conflicts get a bounded number of retries**: after the last attempt `TransactionWithAttempts` returns the final error, so the caller still has to answer it (for example with a `409` or "try again"). The retry runs at once, so keep the transaction short, and send email or call other services after the commit (`db.AfterCommit`, see laravel-go-best-practices `data-side-effects-after-commit`)
- **For rules that span several rows** (at least one doctor on call), run the outermost transaction as `serializable` with `db.Exec(ctx, "set transaction isolation level serializable")` as its first statement, and let `TransactionWithAttempts` retry the conflicts. Inside a caller's transaction the statement cannot change that transaction's isolation level

Reference: `<docs>/database.md` (Transactions, Handling deadlocks, Work after the commit, Handling errors) · `<docs>/queries.md` (Pessimistic locking, Updates) · source `db/tx.go`, `db/postgres/postgres.go` · lab tests `TestLockSameOrderAndRetry` · Internal: `lock-check-and-write-in-one-statement`, `lock-skip-locked-to-claim-work`
