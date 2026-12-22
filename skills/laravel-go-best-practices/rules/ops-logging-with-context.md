---
title: Log with the Context and Structured Fields, and No Secrets
impact: MEDIUM
impactDescription: Prevents log lines without request, job or command IDs, messages that cannot be searched, and secrets exported to log and tracing services
tags: laravel-go, logging, slog, context, tracing, observability
---

## Log with the Context and Structured Fields, and No Secrets

**Impact: MEDIUM (Prevents log lines without request, job or command IDs, messages that cannot be searched, and secrets exported to log and tracing services)**

## Why It Matters

- **The context carries the IDs**: "Pass the request `r` as the context in a handler, and the `ctx` your code receives everywhere else. Each message then automatically includes the context of the active request, command, or job". "A message logged without a context (with `slog.Info`, for example) doesn't carry it, so always use the functions whose names end in `Context`"
- **Requests interleave**: "Because your application handles many requests concurrently, log lines from different requests are interleaved". Without `request_id`, the lines of one failing request cannot be put back together
- **Fields, not formatted text**: "When a log message refers to a specific record such as an order or a user, pass its details as structured fields rather than formatting them into the message's text. A message whose text never changes is one you can search for and count"
- **Your lines leave the server as written**: with tracing on, "Lines you log yourself are exported as you write them, as are URL paths, route parameters, and cache keys, so keep secrets out of them". Laravel redacts its own lines, not yours
- **Tested on go.laravel.com v0.5.0**: in a command, a line logged with `slog.Info` had no `command=` field, and a line logged with `slog.InfoContext(ctx, ..)` had `command=<name>`

## Incorrect

```go
package orders

import (
	"fmt"
	"log/slog"

	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

// ❌ No request_id, the ID is baked into the text, and the card token is logged
func Store(r *web.Request) *web.Response {
	user := models.CurrentUser(r) // the route is behind auth.Authenticate, so user is not nil
	order := models.Order{UserID: user.ID, Email: user.Email, Total: 100}
	if err := model.Create(r, &order); err != nil {
		return web.Fail(err)
	}
	slog.Info(fmt.Sprintf("Order %d placed with card token %s", order.ID, r.Header.Get("X-Card-Token")))

	return web.NoContent()
}
```

## Correct

```go
package orders

import (
	"log/slog"

	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

// ✅ The request's context, a fixed message, structured fields, nothing secret
func Store(r *web.Request) *web.Response {
	user := models.CurrentUser(r) // the route is behind auth.Authenticate, so user is not nil
	order := models.Order{UserID: user.ID, Email: user.Email, Total: 100}
	if err := model.Create(r, &order); err != nil {
		return web.Fail(err)
	}
	slog.InfoContext(r, "Order placed.", "order", order.ID, "total", order.Total)

	return web.NoContent()
}
```

The order is created outside a transaction, so a dropped connection can create it twice; see `data-side-effects-after-commit` for the unique key that prevents it.

## Why

- **Every line can be traced to its request, job or command**, and counted by its message
- **Use `LOG_FORMAT=json` for log services** so fields stay fields

Reference: `<docs>/logging.md` (Writing log messages, Structured fields, Request context, Commands, jobs, and scheduled tasks, Formats) · `<docs>/tracing.md` (What spans export)
