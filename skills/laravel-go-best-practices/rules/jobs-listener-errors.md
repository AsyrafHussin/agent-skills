---
title: A Listener's Error Fails the Dispatch: Queue Slow Listeners, Report the Rest
impact: MEDIUM
impactDescription: Prevents a failing email or API call answering 500 for an order that was saved, and skipping the listeners after it
tags: laravel-go, events, listeners, queued-listeners, errors, reporting
---

## A Listener's Error Fails the Dispatch: Queue Slow Listeners, Report the Rest

**Impact: MEDIUM (Prevents a failing email or API call answering 500 for an order that was saved, and skipping the listeners after it)**

## Why It Matters

- **Listeners run in the dispatch, one after another**: "If a listener returns an error, the event's remaining listeners don't run, and `Dispatch` returns that error. A handler that passes the error to `web.Fail` responds with an error response"
- **The write already happened**: the user sees a `500`, submits again, and gets a second order. "The order is already saved, so to keep a failing listener from failing the request, report the error with `laravel.Report` instead of returning it"
- **Slow or flaky work belongs on the queue**: "When a listener performs slow work, such as sending an email or calling another service, run it on your queue instead". With `laravel.ListenQueued`, "Dispatching `OrderPlaced` now pushes a `SendReceipt` job, so a queue worker runs the listener's work, while the event's other listeners still run in the dispatch"
- **Tested on go.laravel.com v0.5.0**: with a CRM listener that got a `500`, the handler that returned the dispatch error answered `500` after the order was saved, and the audit listener after it did not run; with the Correct listeners, the handler answered `204`, the audit ran and the CRM job was pushed; with the Correct handler and a failing synchronous listener, it answered `204` and reported the listener's error

## Incorrect

```go
package orders

import (
	"context"

	laravel "go.laravel.com"
	"go.laravel.com/db"
	"go.laravel.com/event"
	"go.laravel.com/httpclient"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/events"
	"app/models"
)

func NotifyCRM(ctx context.Context, e events.OrderPlaced) error {
	_, err := httpclient.JSON(map[string]int64{"order_id": e.OrderID}).EnsureSuccessful().Post(ctx, "https://crm.example.com/orders")
	return err
}

func RecordAudit(ctx context.Context, e events.OrderPlaced) error {
	_, err := model.Query[models.Order]().WhereEq("id", e.OrderID).Update(ctx, db.Values{"status": "recorded"})
	return err
}

// ❌ The CRM call runs in the request; when it fails, RecordAudit is skipped
var Listeners = []laravel.Listener{
	laravel.Listen(NotifyCRM),
	laravel.Listen(RecordAudit),
}

// ❌ The order is saved, then the request answers 500 because a listener failed
func Store(r *web.Request) *web.Response {
	user := models.CurrentUser(r) // the route is behind auth.Authenticate, so user is not nil
	order := models.Order{UserID: user.ID, Email: user.Email, Total: 100}
	if err := model.Create(r, &order); err != nil {
		return web.Fail(err)
	}
	if err := event.Dispatch(r, events.OrderPlaced{OrderID: order.ID, Email: order.Email}); err != nil {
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
	"fmt"

	laravel "go.laravel.com"
	"go.laravel.com/db"
	"go.laravel.com/event"
	"go.laravel.com/httpclient"
	"go.laravel.com/model"
	"go.laravel.com/queue"
	"go.laravel.com/web"

	"app/events"
	"app/models"
)

type SyncOrderToCRM struct {
	OrderID int64 `json:"order_id"`
}

func (SyncOrderToCRM) JobOptions() queue.Options { return queue.Options{Tries: 3} }

func (j SyncOrderToCRM) Handle(ctx context.Context) error {
	_, err := httpclient.JSON(map[string]int64{"order_id": j.OrderID}).
		EnsureSuccessful().
		Put(ctx, fmt.Sprintf("https://crm.example.com/orders/%d", j.OrderID))
	return err
}

func QueueCRMSync(e events.OrderPlaced) SyncOrderToCRM {
	return SyncOrderToCRM{OrderID: e.OrderID}
}

func RecordAudit(ctx context.Context, e events.OrderPlaced) error {
	_, err := model.Query[models.Order]().WhereEq("id", e.OrderID).Update(ctx, db.Values{"status": "recorded"})
	return err
}

// ✅ The audit runs first, in the dispatch; the CRM call is a queued job whose PUT is safe to retry
var Listeners = []laravel.Listener{
	laravel.Listen(RecordAudit),
	laravel.ListenQueued(QueueCRMSync),
}

// ✅ The order exists, so a listener failure is reported, not returned to the user
func Store(r *web.Request) *web.Response {
	user := models.CurrentUser(r) // the route is behind auth.Authenticate, so user is not nil
	order := models.Order{UserID: user.ID, Email: user.Email, Total: 100}
	if err := model.Create(r, &order); err != nil {
		return web.Fail(err)
	}
	if err := event.Dispatch(r, events.OrderPlaced{OrderID: order.ID, Email: order.Email}); err != nil {
		laravel.Report(r, err)
	}

	return web.NoContent()
}
```

## Why

- **The response says what happened to the order**, and side effects fail, retry and alert on their own
- **Order matters**: listeners run in the order listed, and a queue push that fails stops the ones after it, so list the work that must happen in the request first
- **Make the order itself safe to repeat**: `model.Create` outside a transaction can insert twice after a dropped connection, so a real store gives each order an idempotency key with a unique index and creates it with `model.FirstOrCreate` keyed on the user and the key (`data-side-effects-after-commit`)
- **Inside a transaction**, listeners wait for the commit and `db.Transaction` reports their errors (`data-transactions-use-the-callback-ctx`)

Reference: `<docs>/events.md` (Dispatching events, Failures, Queued listeners, Queue options) · `<docs>/errors.md` (Reporting and carrying on) · Internal: `data-transactions-use-the-callback-ctx`, `jobs-retries-are-opt-in`
