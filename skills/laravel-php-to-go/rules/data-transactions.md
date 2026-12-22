---
title: Pass the Transaction's ctx to Every Call Inside db.Transaction
impact: CRITICAL
impactDescription: Prevents writes that run outside the transaction, which wait on SQLite's lock, fail in tests, or survive a rollback
tags: laravel-go, laravel-php, porting, transactions, context, locking
---

## Pass the Transaction's ctx to Every Call Inside db.Transaction

**Impact: CRITICAL (Prevents writes that run outside the transaction, which wait on SQLite's lock, fail in tests, or survive a rollback)**

## In Laravel PHP

```php
DB::transaction(function () use ($user, $product) {
    $product = Product::lockForUpdate()->findOrFail($product->id);
    if ($product->stock < 1) {
        throw new OutOfStockException;
    }

    Order::create(['user_id' => $user->id, 'email' => $user->email, 'total' => 100]);

    $product->decrement('stock');
});

$order = DB::transaction(fn () => Order::create($attributes), attempts: 5);

DB::afterCommit(fn () => Mail::to($user)->send(new OrderPlaced($order)));
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `DB::transaction(fn () => ...)` | `db.Transaction(ctx, func(ctx context.Context) error {...})` |
| `DB::transaction(fn () => $order)` returning a value | `db.TransactionValue(ctx, func(ctx context.Context) (T, error) {...})` |
| `DB::transaction($fn, attempts: 5)` | `db.TransactionWithAttempts(ctx, 5, fn)` |
| `DB::beginTransaction()`, `commit()`, `rollBack()` | `db.Transaction`; managing one yourself is in the docs' Managing a transaction yourself |
| a nested `DB::transaction` (a savepoint) | a nested `db.Transaction`, also a savepoint |
| `DB::afterCommit(fn)`, `$afterCommit` on jobs and listeners | `db.AfterCommit(ctx, fn)`; jobs, broadcasts and events dispatched with the transaction's `ctx` wait for the commit, except listeners registered with `laravel.ListenAtDispatch` and events whose `AtDispatch()` returns `true` |
| `lockForUpdate()`, `sharedLock()` | `.LockForUpdate()`, `.SharedLock()`, run with the transaction's `ctx` (they do nothing on SQLite, which has one writer at a time) |
| `DB::connection('reporting')->transaction(...)` | `db.Transaction(db.Connection(ctx, "reporting"), ...)` |
| a write that must survive a rollback | `db.Outside(ctx)` |

- **The transaction lives in the context, not the connection**: in PHP every query in the closure uses the same connection, so it joins. In Go, "The function receives a context that's in the transaction, and every query you run with it joins the transaction". A call given `r` or the outer `ctx` does not join: "Any call that passes `r` instead of `ctx` runs outside the transaction and will not roll back on error"
- **What the outside write does depends on the database**: on SQLite, "which lets one transaction write at a time", it waits for the transaction's lock and fails. Inside a test's `RefreshDatabase` transaction it fails with `db.ErrSavepointOpen`. On PostgreSQL and MySQL the docs' rule above applies: the write commits on its own and stays after a rollback. PostgreSQL 18 showed it (below); MySQL rests on the docs
- **Hand results out after the commit**: `db.TransactionValue` returns the function's value only when it committed, so the caller's struct is not updated when the transaction fails. Called inside another transaction, it only releases a savepoint: the caller's struct then reflects the savepoint, and an outer rollback can still undo the write
- **Call, check, then return**: `return stored, model.Decrement(ctx, &stored, ...)` leaves the order of reading `stored` and running the call unspecified in Go, so call `Decrement` in its own statement first
- **Name the callback's parameter `ctx`**: it shadows the outer one, so the outer context cannot be used by mistake inside the function
- **Errors come back unchanged**: "`Transaction` returns the function's error as it is", so a `*db.NotFoundError` inside still becomes a 404 and `errors.Is(err, ErrOutOfStock)` matches. If the rollback itself fails, the source returns `errors.Join(err, rollbackErr)`: `errors.Is` and `errors.As` still find the function's error, but `err ==` no longer matches
- **Side effects wait for the commit**: events, jobs and broadcasts dispatched with the transaction's `ctx` are held until it commits, so a failing listener cannot undo the write. Two things run at once instead: a listener registered with `laravel.ListenAtDispatch`, and every listener of an event whose `AtDispatch()` method returns `true`. Their errors fail `Dispatch`, and returning that error from the function rolls the transaction back (`data-observers-to-hooks`)
- **A dropped connection is retried once, as in PHP**: Laravel PHP reconnects and reruns a query whose connection was lost when no transaction is open (`Connection::handleQueryException` in Laravel 13.46). Since v0.5.0, Go does the same: "If Laravel loses the connection while running a query, it reconnects and tries the query once more. This applies to both reads and writes. Laravel skips the retry inside transactions and once the driver starts returning rows." The risk is the same too: "If the database commits a write before the connection drops, the retry can apply it twice." Give a write that must happen once a unique key with a unique index, and write it so a repeat is a no-op: `InsertOrIgnore`, or `model.FirstOrCreate` with the user in the lookup, so the existing row is only ever loaded for the same user. Both also work inside a transaction; catching `db.IsUniqueViolation(err)` yourself works only outside one, because PostgreSQL aborts a transaction after the violation. A test in the `laravel-go-database` lab that dropped the connection right after a committed insert got a second row without a unique index, the unique violation with one, and no retry inside `db.Transaction`; the rest rests on the docs
- **Tested on go.laravel.com v0.5.0**: on a SQLite file opened outside any test transaction, the Incorrect `Checkout` returned an error with `db.FailureOf(err) == db.LockTimeout` containing `database is locked (5) (SQLITE_BUSY)` after at least 4 seconds, no order was stored and the stock stayed at 3; the Correct one returned `nil`, stored one order and left the stock at 2, and at stock 0 returned `ErrOutOfStock` with no new order and the stock still 0. Inside the test client's transaction, the Incorrect `Checkout` returned an error matching `db.ErrSavepointOpen`, the Correct one set the caller's `Stock` to 2 on success, and at stock 0 returned `ErrOutOfStock`, left the stored stock at 0 and left the caller's struct as it was. On PostgreSQL 18 with no test transaction, when the stock change failed (a lab database trigger refused it) and rolled the transaction back, the Incorrect `Checkout` left the order it had created with the outer `ctx` in the table (1 order, stock still 3), and the Correct one added none; on success both stored the order and decremented the stock. A failed commit was not forced

## Incorrect

```go
package incorrect

import (
	"context"
	"errors"

	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

var ErrOutOfStock = errors.New("the product is out of stock")

func Checkout(ctx context.Context, user models.User, product *models.Product) error {
	stored, err := db.TransactionValue(ctx, func(tx context.Context) (models.Product, error) {
		stored, err := model.Query[models.Product]().LockForUpdate().Find(tx, product.ID)
		if err != nil {
			return stored, err
		}
		if stored.Stock < 1 {
			return stored, ErrOutOfStock
		}

		order := models.Order{UserID: user.ID, Email: user.Email, Total: 100}
		if err := model.Create(ctx, &order); err != nil { // ❌ ctx is the outer context, not the transaction
			return stored, err
		}

		if err := model.Decrement(tx, &stored, "stock", 1); err != nil {
			return stored, err
		}

		return stored, nil
	})
	if err != nil {
		return err
	}

	*product = stored // only after db.TransactionValue returns nil (an outer rollback can still undo the row, not this struct)

	return nil
}
```

## Correct

```go
package correct

import (
	"context"
	"errors"

	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

var ErrOutOfStock = errors.New("the product is out of stock")

func Checkout(ctx context.Context, user models.User, product *models.Product) error {
	stored, err := db.TransactionValue(ctx, func(ctx context.Context) (models.Product, error) {
		stored, err := model.Query[models.Product]().LockForUpdate().Find(ctx, product.ID)
		if err != nil {
			return stored, err
		}
		if stored.Stock < 1 {
			return stored, ErrOutOfStock
		}

		// ✅ Every call takes the callback's ctx, so the order and the stock change commit together
		order := models.Order{UserID: user.ID, Email: user.Email, Total: 100}
		if err := model.Create(ctx, &order); err != nil {
			return stored, err
		}

		if err := model.Decrement(ctx, &stored, "stock", 1); err != nil {
			return stored, err
		}

		return stored, nil
	})
	if err != nil {
		return err
	}

	*product = stored // only after db.TransactionValue returns nil (an outer rollback can still undo the row, not this struct)

	return nil
}
```

In a handler the outer context is `r`: `db.Transaction(r, func(ctx context.Context) error {...})`, and nothing inside the function should use `r` for a query.

Reference: `<docs>/database.md` (Transactions, Handling deadlocks, Handling errors, Work after the commit, Managing a transaction yourself) · `<docs>/models.md` (Models in transactions) · `<docs>/queries.md` (Inserts, Pessimistic locking) · Internal: `data-observers-to-hooks`, `data-writes`, `async-jobs-and-queues`, `test-pest-to-go-test`
