---
title: Hold Mail and Other Side Effects Until the Transaction Commits
impact: CRITICAL
impactDescription: Prevents receipts, charges and API calls for orders that were rolled back
tags: laravel-go, database, transactions, mail, after-commit, side-effects
---

## Hold Mail and Other Side Effects Until the Transaction Commits

**Impact: CRITICAL (Prevents receipts, charges and API calls for orders that were rolled back)**

## Why It Matters

- **A rollback undoes the database, not the outside world**: an email sent, a card charged or an API called inside `db.Transaction` stays done when a later step fails and the transaction rolls back
- **`mail.Send` does not wait, even with the transaction's `ctx`**: "`Queue` automatically waits for an active database transaction to commit before dispatching, whereas `Send` delivers immediately. If you call `Send` inside a transaction, wrap it in `db.AfterCommit`". Notifications are the same: "`Send` doesn't wait for the commit, so queue the notifications you send inside a transaction"
- **Your own calls do not wait either**: "Some work should happen only once the data it describes is committed (like emailing a receipt for an order). `db.AfterCommit` registers that work from anywhere inside a transaction". "If the transaction rolls back, Laravel discards it"
- **Retried transactions repeat them**: `TransactionWithAttempts` runs the function again on a deadlock. "Keep side effects that can't run twice (for example, sending an email) out of the function, and hold them until the commit with `AfterCommit` instead"
- **`AfterCommit` work lives in memory**: "Held functions live in memory, so they are lost if the process stops before they run. For durable follow-up work, dispatch a queued job instead". Queued mail is a job, and "A worker tries to send each queued email three times" (`MAIL_TRIES` and `MAIL_BACKOFF` change that)
- **A write outside a transaction can run twice**: since 0.5.0, "If Laravel loses the connection while running a query, it reconnects and tries the query once more. This applies to both reads and writes. Laravel skips the retry inside transactions and once the driver starts returning rows". "If the database commits a write before the connection drops, the retry can apply it twice": an insert stores a second row (or, with a unique index, fails with the unique violation although the write happened), `Increment` adds twice, a conditional update returns 0 rows, and `model.Delete` returns `*db.NotFoundError`. Give a write that must happen once a key the server trusts (a provider ID, or a client idempotency key that stays the same across attempts) with a unique index, and write it so a repeat does nothing: `InsertOrIgnore`, or `model.FirstOrCreate` with the user and the key in the lookup (both also work inside a transaction). Catching `db.IsUniqueViolation(err)` yourself works only outside a transaction, and never return a row found by the client's key alone. Inside a transaction nothing is retried, but a drop during `COMMIT` leaves the outcome unknown (`db.TransactionUnknown`) and discards jobs held for the commit, so a side effect that must not be lost also needs a scheduled task that finds changed rows without a sent mark
- **Tested on go.laravel.com v0.7.0** (PostgreSQL 18): for an out-of-stock product, the transaction rolled back after `Send` with the transaction's `ctx` had sent the receipt (recorded by the mail fake); in the same order of steps, `Queue` recorded nothing; for an in-stock product, `Queue` recorded the receipt once the transaction completed; a function held with `db.AfterCommit` did not run on rollback and ran once on commit. With no test transaction, an `UPDATE` whose server connection was ended mid-statement ran again on a new connection and was applied once (the server had not committed it), while the same `UPDATE` inside `db.Transaction` returned the lost-connection error

## Incorrect

```go
package store

import (
	"context"
	"net/http"

	"go.laravel.com/db"
	"go.laravel.com/mail"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/mails"
	"app/models"
)

var ErrOutOfStock = web.Errorf(http.StatusConflict, "This product is out of stock.")

// ❌ The receipt is delivered before the stock check; when the product is out of stock the
// order rolls back, but the customer already has a receipt for it
func PlaceOrder(ctx context.Context, customer models.User, productID int64) (models.Order, error) {
	order := models.Order{UserID: customer.ID, Email: customer.Email, Total: 100}
	err := db.Transaction(ctx, func(ctx context.Context) error {
		if err := model.Create(ctx, &order); err != nil {
			return err
		}
		if err := mail.To(mail.Addr(order.Email)).Send(ctx, mails.OrderReceipt{Order: order}); err != nil {
			return err
		}
		product, err := model.Query[models.Product]().LockForUpdate().Find(ctx, productID)
		if err != nil {
			return err
		}
		if product.Stock < 1 {
			return ErrOutOfStock
		}

		return model.Decrement(ctx, &product, "stock", 1)
	})

	return order, err
}
```

## Correct

```go
package store

import (
	"context"
	"net/http"

	"go.laravel.com/db"
	"go.laravel.com/mail"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/mails"
	"app/models"
)

var ErrOutOfStock = web.Errorf(http.StatusConflict, "This product is out of stock.")

// ✅ Queue with the transaction's ctx waits for the commit and is discarded on rollback,
// and the queue worker retries a failed delivery
func PlaceOrder(ctx context.Context, customer models.User, productID int64) (models.Order, error) {
	order := models.Order{UserID: customer.ID, Email: customer.Email, Total: 100}
	err := db.Transaction(ctx, func(ctx context.Context) error {
		if err := model.Create(ctx, &order); err != nil {
			return err
		}
		if err := mail.To(mail.Addr(order.Email)).Queue(ctx, mails.OrderReceipt{Order: order}); err != nil {
			return err
		}
		product, err := model.Query[models.Product]().LockForUpdate().Find(ctx, productID)
		if err != nil {
			return err
		}
		if product.Stock < 1 {
			return ErrOutOfStock
		}

		return model.Decrement(ctx, &product, "stock", 1)
	})

	return order, err
}
```

For a side effect that is not a job, an event or queued mail, such as a call to another service, hold it with `db.AfterCommit(ctx, func(ctx context.Context) error { .. })`, or dispatch a queued job that makes the call.

## Why

- **Customers hear only about orders that exist**
- **Retried**: queued mail is retried ("A worker tries to send each queued email three times"); your own jobs only when their `JobOptions` set `Tries` or `RetryFor` (`jobs-retries-are-opt-in`); `Send` and `AfterCommit` work are not retried
- **Between the commit and the push, the work is still in memory**: queued mail and jobs are pushed by the same after-commit mechanism, so a crash in that moment loses them. Work that must survive that moment needs a record written in the same transaction (an outbox row a job or command picks up)
- **Payments are a side effect too**: charge after the commit (a queued job with an idempotency key, `run-http-client`), not inside the transaction, and send the receipt from that job once the charge succeeds

Reference: `<docs>/database.md` (Handling errors, Handling deadlocks, Work after the commit) · `<docs>/mail.md` (Sending mail, Queueing mail, Sending in the background) · `<docs>/notifications.md` (Queueing notifications) · Internal: `data-transactions-use-the-callback-ctx`, `run-http-client`
