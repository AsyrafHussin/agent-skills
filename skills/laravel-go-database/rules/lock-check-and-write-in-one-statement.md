---
title: Check and Change a Value in One Statement, or Lock the Row First
impact: CRITICAL
impactDescription: Prevents overselling stock, overdrawn balances and double-used coupons when two requests read the same row at once
tags: laravel-go, postgresql, concurrency, lost-update, locking, transactions
---

## Check and Change a Value in One Statement, or Lock the Row First

**Impact: CRITICAL (Prevents overselling stock, overdrawn balances and double-used coupons when two requests read the same row at once)**

## Why It Matters

- **A transaction alone does not stop two readers**: "When two concurrent requests read and update the same row, like an account balance, one write can silently overwrite the other." On PostgreSQL's default isolation, two transactions can both read `stock = 1`, both pass the check, and both write `stock = 0`: two orders for one item
- **Put the check in the `where` clause of the write**: `WhereGe("stock", 1).Decrement(ctx, "stock", 1)` changes the row only if it still has stock, in one statement, and returns how many rows it changed. A second request that waited for the first one's row lock checks the condition again against the new value and changes nothing
- **When the check needs more than one row or some Go code**, read the row with `LockForUpdate` inside the transaction instead. This rule builds on laravel-go-best-practices `data-transactions-use-the-callback-ctx`, which shows that version, and adds the single-statement alternative and the PostgreSQL race test. On PostgreSQL, `LockForUpdate` "also makes other transactions wait before they insert a row whose foreign key references the locked row", such as a new order for the locked product. "If you won't change the locked row's key or delete the row, use `LockForNoKeyUpdate` to let those inserts through"
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18**: with a lab hook that paused each `model.Update` until both requests had read the product, two concurrent Incorrect reservations of a product with stock 1 both returned `nil` and left stock 0. Ten concurrent Correct reservations of a product with stock 3 gave 3 `nil` results and 7 `ErrOutOfStock`, and left stock 0; the stock never went below 0. Through a lab proxy that dropped the connection after PostgreSQL had run the decrement, the decrement without a transaction returned `nil` and took the stock from 2 to 0 (Laravel ran it again on a new connection); the Correct `Reserve`, alone and inside a caller's `db.Transaction`, returned an error that `db.FailureOf` reported as `db.LostConnection`, and the stock stayed 2. While another transaction held the product with `LockForUpdate` for 300 ms, an insert of an order referencing it waited about 300 ms; with `LockForNoKeyUpdate` it finished in under 1 ms

## Incorrect

```go
package inventory

import (
	"context"
	"errors"

	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

var ErrOutOfStock = errors.New("the product is out of stock")

// ❌ Two requests can both read stock 1, both pass the check, and both write 0
func Reserve(ctx context.Context, productID int64) error {
	return db.Transaction(ctx, func(ctx context.Context) error {
		product, err := model.Find[models.Product](ctx, productID)
		if err != nil {
			return err
		}
		if product.Stock < 1 {
			return ErrOutOfStock
		}

		return model.Update(ctx, &product, db.Values{"stock": product.Stock - 1})
	})
}
```

## Correct

```go
package inventory

import (
	"context"
	"errors"

	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

var ErrOutOfStock = errors.New("the product is out of stock")

// ✅ The check is part of the update, so the database decides, one request at a time. The
// transaction (a savepoint inside a caller's) keeps a dropped connection from repeating it
func Reserve(ctx context.Context, productID int64) error {
	reserved, err := db.TransactionValue(ctx, func(ctx context.Context) (int64, error) {
		return model.Query[models.Product]().
			WhereEq("id", productID).
			WhereGe("stock", 1).
			Decrement(ctx, "stock", 1)
	})
	if err != nil {
		return err
	}
	if reserved == 0 {
		return ErrOutOfStock
	}

	return nil
}
```

## Why

- **No reservation is lost or doubled**, however many requests arrive at once, and a dropped connection fails the call instead of repeating the decrement
- **Why the transaction around one statement**: since v0.5.0, "If Laravel loses the connection while running a query, it reconnects and tries the query once more. This applies to both reads and writes", and "If the database commits a write before the connection drops, the retry can apply it twice". Laravel "skips the retry inside transactions", so the transaction makes a dropped connection an error, though a drop during the commit leaves the outcome unknown. For an order the client may submit again, call `Reserve` inside the same `db.Transaction` as the insert of the order, keyed by a reference that stays the same across attempts (a client idempotency key) with a unique index, and answer a repeat with the existing order, looked up by that key and the same user (`index-unique-under-concurrency`): then a retry finds the order instead of decrementing again
- **No lock is held while Go code runs** when `Reserve` runs on its own: the row is locked from the statement to its commit, with no app code in between. Called inside a caller's transaction, the lock lasts until that transaction ends
- **0 rows changed means missing or out of stock**: a product that does not exist also changes 0 rows. A check before the call can race with a delete (and can read a replica), and a lookup after a 0 can see a later state. When the caller must know which it was at the moment of the attempt, use the locked read in the Correct example of laravel-go-best-practices `data-transactions-use-the-callback-ctx`: it finds the product with `LockForUpdate`, checks its stock and decrements it in one transaction, so a missing product is a `404` and an empty one a `409`. A query `Decrement` skips model hooks and events (laravel-go-best-practices `data-bulk-writes-skip-hooks`)

Reference: `<docs>/queries.md` (Updates, Pessimistic locking, Non-key updates) · `<docs>/models.md` (Updating many rows, Which writes run hooks and events) · `<docs>/database.md` (Handling errors) · lab tests `TestLockCheckAndWriteInOneStatement` · Internal: `lock-skip-locked-to-claim-work`, `lock-same-order-and-retry`
