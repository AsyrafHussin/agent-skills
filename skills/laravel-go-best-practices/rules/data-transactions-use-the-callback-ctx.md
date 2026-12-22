---
title: Inside db.Transaction, Pass the Callback's ctx to Every Call
impact: CRITICAL
impactDescription: Prevents writes that survive a rollback, and jobs and events that run for data that was never committed
tags: laravel-go, database, transactions, context, queue, events, locking
---

## Inside db.Transaction, Pass the Callback's ctx to Every Call

**Impact: CRITICAL (Prevents writes that survive a rollback, and jobs and events that run for data that was never committed)**

## Why It Matters

- **The transaction lives in the callback's `ctx`, not in `r`**: "The function receives a context that's in the transaction, and every query you run with it joins the transaction". "Any call that passes `r` instead of `ctx` runs outside the transaction and will not roll back on error"
- **Jobs and events wait for the commit only with that `ctx`**: "When you dispatch a job inside a database transaction with the transaction's `ctx`, Laravel waits until the outermost transaction commits before pushing the job onto the queue, and discards it if the transaction rolls back". Dispatched with `r`, the job is pushed at once: a worker can run it before the row is visible, and it still runs when the transaction rolls back. Events are the same: "A context from outside the function (like a handler's `r`) isn't in the transaction, so its dispatch runs the listeners at once, before the commit"
- **Tests show the mistake differently from production**: the test already runs in a transaction, so the handler's transaction is a savepoint, and a query with the outer context fails with `db.ErrSavepointOpen` (a `500`) instead of writing outside the transaction. "Inside a nested `db.Transaction`, run queries with the `ctx` that the inner function receives, because a query with the outer function's `ctx` fails with the same error"
- **Read, check and write under a lock**: "When two concurrent requests read and update the same row, like an account balance, one write can silently overwrite the other. Inside a transaction, you can prevent race conditions with `LockForUpdate`". "SQLite doesn't support row-level locks, so both methods do nothing there", and SQLite allows one writer at a time
- **Tested on go.laravel.com v0.5.0** (PostgreSQL 18): under the test's transaction, the Incorrect handler's `model.Decrement` with `r` failed with `db.ErrSavepointOpen` (`500`), and with the `sync` queue a job dispatched with the outer context in a transaction that then rolled back ran once, while one dispatched with `ctx` did not run. With no test transaction, as production runs: when the order insert failed (a check constraint refused it) and the transaction rolled back, the Incorrect handler answered `500` and the stock it had decremented with `r` stayed at 0, while the Correct one left it at 1; a job dispatched with the outer context was already in the `jobs` table, seen from another connection, before the commit and stayed there after the rollback, while one dispatched with the transaction's `ctx` appeared only after a commit. On a SQLite file with no test transaction, the Incorrect handler's write with `r` waited for the transaction's own write lock, failed after 5 seconds with "database is locked", and left the stock, the orders and the jobs table unchanged. MySQL and MariaDB rest on the docs

## Incorrect

```go
package orders

import (
	"context"
	"net/http"

	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/queue"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/jobs"
	"app/models"
)

type PlaceOrder struct {
	ProductID int64 `json:"product_id"`
}

func (f *PlaceOrder) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.ProductID, rule.Required, model.Exists[models.Product]()))
}

// ❌ The stock change and the job use r, so they run outside the transaction: on MySQL, MariaDB
// and PostgreSQL the stock change is not undone on rollback and the job is pushed before the
// commit, even on rollback (on a SQLite file the stock change waits for the transaction's own
// write lock and fails with "database is locked"; an in-memory database has one connection,
// which the transaction holds, so the change waits for it; either way the handler never
// reaches the dispatch)
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[PlaceOrder]()
	if err != nil {
		return web.Fail(err)
	}
	user := models.CurrentUser(r) // the route is behind auth.Authenticate, so user is not nil

	err = db.Transaction(r, func(ctx context.Context) error {
		product, err := model.Find[models.Product](ctx, form.ProductID)
		if err != nil {
			return err
		}
		if product.Stock < 1 {
			return web.Errorf(http.StatusConflict, "This product is out of stock.")
		}
		if err := model.Decrement(r, &product, "stock", 1); err != nil {
			return err
		}
		order := models.Order{UserID: user.ID, Email: user.Email, Total: 1}
		if err := model.Create(ctx, &order); err != nil {
			return err
		}
		_, err = queue.Dispatch(r, jobs.NotifyWarehouse{OrderID: order.ID})
		return err
	})
	if err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Correct

```go
package orders

import (
	"context"
	"net/http"

	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/queue"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/jobs"
	"app/models"
)

type PlaceOrder struct {
	ProductID int64 `json:"product_id"`
}

func (f *PlaceOrder) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.ProductID, rule.Required, model.Exists[models.Product]()))
}

// ✅ Every call uses ctx: the writes commit or roll back together, the product row is locked
// while its stock is checked (on MySQL, MariaDB and PostgreSQL), and the job is pushed after
// the commit
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[PlaceOrder]()
	if err != nil {
		return web.Fail(err)
	}
	user := models.CurrentUser(r) // the route is behind auth.Authenticate, so user is not nil

	err = db.Transaction(r, func(ctx context.Context) error {
		product, err := model.Query[models.Product]().LockForUpdate().Find(ctx, form.ProductID)
		if err != nil {
			return err
		}
		if product.Stock < 1 {
			return web.Errorf(http.StatusConflict, "This product is out of stock.")
		}
		if err := model.Decrement(ctx, &product, "stock", 1); err != nil {
			return err
		}
		order := models.Order{UserID: user.ID, Email: user.Email, Total: 1}
		if err := model.Create(ctx, &order); err != nil {
			return err
		}
		_, err = queue.Dispatch(ctx, jobs.NotifyWarehouse{OrderID: order.ID})
		return err
	})
	if err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Why

- **One outcome for the data**: the stock change and the order commit or roll back together, and the job is pushed only after the commit, never for a rollback. Between the commit and the push the job is held in memory ("Held functions live in memory, so they are lost if the process stops before they run"), so work that must survive a crash in that moment needs a record written in the transaction
- **Name the inner variable `ctx`** so the outer `r` is the odd one out in review; any `r` inside the callback is a bug unless it is meant to escape the transaction, which `db.Outside(ctx)` says explicitly
- **Direct side effects (mail, HTTP calls) need more than the right `ctx`**: see `data-side-effects-after-commit`

Reference: `<docs>/database.md` (Transactions, Work after the commit) · `<docs>/models.md` (Models in transactions) · `<docs>/queues.md` (Database transactions) · `<docs>/events.md` (Database transactions) · `<docs>/queries.md` (Pessimistic locking) · Internal: `data-side-effects-after-commit`, `data-update-not-save`
