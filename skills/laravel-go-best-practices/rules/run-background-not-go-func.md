---
title: Run Work That Should Not Hold Up the Response with r.Background, Not a Bare go
impact: HIGH
impactDescription: Prevents work that fails silently once the response is sent, and panics that end the whole server
tags: laravel-go, goroutines, background, context, panics, cache-flexible
---

## Run Work That Should Not Hold Up the Response with r.Background, Not a Bare go

**Impact: HIGH (Prevents work that fails silently once the response is sent, and panics that end the whole server)**

## Why It Matters

- **`r` ends with the response**: "A goroutine you start with `go` gets only the context you pass it. If you pass `r`, the goroutine's queries fail as soon as the response is sent, because the request's context has ended by then, and a panic in the goroutine ends your whole application"
- **`r.Background` gives the work its own context**: the work's `ctx` "doesn't end when the response is sent, so pass that `ctx` to the work, not `r`". "When the work returns an error or panics, Laravel reports it", and "When the server shuts down, it waits for background work, up to `SERVER_SHUTDOWN_TIMEOUT`"
- **Read the request first**: "Read what the work needs from the request before you start it", because the body and uploads are cleaned up once the handler returns
- **Inside a transaction it waits, given the transaction's `ctx`**: "If you start the work inside a transaction, it starts once the transaction commits, and a rollback discards it". `r.Background` uses the request's own context, which is outside a `db.Transaction(r, ..)` callback, so inside the callback start the work with `laravel.Background(ctx, ..)` and the callback's `ctx`
- **It is still not a queue**: "Background work isn't a queue. Nothing retries it, and a crash or a deploy that outlasts the shutdown timeout loses it. For work that must happen, such as charging a card or sending a receipt, dispatch a queued job instead"
- **The same applies to functions Laravel runs in the background**: `cache.Flexible` refreshes a stale value in a goroutine that may outlive the request, so its function "receives a context that the end of the request doesn't cancel. Use that `ctx`, not the request"
- **Tested on go.laravel.com v0.5.0**: a query in a bare goroutine that ran after the response failed with `context canceled`; a panic in a bare goroutine ended the test process, while the same panic in `r.Background` left the process running; the Correct handler returned `403` to a customer, sent the webhook once for an admin (recorded by the HTTP fake), and sent nothing when the same request was repeated; a `cache.Flexible` refresh function that used `r` kept serving the stale value, and one that used its `ctx` refreshed it; inside `db.Transaction(r, ..)` with a rollback, `r.Background` work ran and `laravel.Background(ctx, ..)` work did not

## Incorrect

```go
package orders

import (
	"log/slog"

	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/httpclient"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

// ❌ r is cancelled once the response is sent, so the call usually fails and is only logged;
// a panic here ends the whole server
func Ship(r *web.Request) *web.Response {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.ManageOrders(&order)); err != nil {
		return web.Fail(err)
	}
	shipped, err := model.Query[models.Order]().WhereEq("id", order.ID).WhereEq("status", "pending").
		Update(r, db.Values{"status": "shipped"})
	if err != nil {
		return web.Fail(err)
	}
	if shipped == 0 {
		return web.NoContent() // not pending (already shipped, for example): no notification
	}

	go func() {
		_, err := httpclient.JSON(map[string]int64{"order_id": order.ID}).
			EnsureSuccessful().
			Post(r, "https://warehouse.example.com/webhooks/shipped")
		if err != nil {
			slog.Error("webhook failed", "error", err)
		}
	}()

	return web.NoContent()
}
```

## Correct

```go
package orders

import (
	"context"

	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/httpclient"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

// ✅ The work gets a ctx that the end of the request does not cancel; errors and panics are
// reported, and the server waits for it on shutdown
func Ship(r *web.Request) *web.Response {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.ManageOrders(&order)); err != nil {
		return web.Fail(err)
	}
	shipped, err := model.Query[models.Order]().WhereEq("id", order.ID).WhereEq("status", "pending").
		Update(r, db.Values{"status": "shipped"})
	if err != nil {
		return web.Fail(err)
	}
	if shipped == 0 {
		return web.NoContent() // not pending (already shipped, for example): no notification
	}

	r.Background(func(ctx context.Context) error {
		_, err := httpclient.JSON(map[string]int64{"order_id": order.ID}).
			EnsureSuccessful().
			Post(ctx, "https://warehouse.example.com/webhooks/shipped")
		return err
	})

	return web.NoContent()
}
```

`models.ManageOrders` is the app's policy for staff actions on orders. After a dropped connection, the retried update can return 0 for an order this request shipped, so the webhook is skipped; dispatching a queued job with the update inside `db.Transaction` covers a drop during the update (the request fails and the order stays pending), but not one during `COMMIT`, which needs a scheduled task that re-queues shipped orders without a sent mark (`data-side-effects-after-commit`).

## Why

- **The response does not wait for the work, and the end of the request does not stop it**: the work may start before or after the response is written, and runs to the end or has its failure reported, unless the shutdown deadline cuts it off (that cancellation is not reported)
- **Code without a request** (a job, a command, a scheduled task) uses `laravel.Background(ctx, ..)`; to run several things at once and wait for them, use the `task` package
- **Work that must not be lost goes on the queue** (`jobs-retries-are-opt-in`)

Reference: `<docs>/context.md` (Background work) · `<docs>/tasks.md` (Introduction, Background work) · `<docs>/errors.md` (Panics) · `<docs>/cache.md` (Stale while revalidate) · Internal: `jobs-retries-are-opt-in`
