---
title: Turn Debug Off in Production, and Keep Internal Messages Out of Abortf and Render
impact: HIGH
impactDescription: Prevents internal error messages, hosts and credentials reaching users even with debug mode off
tags: laravel-go, errors, debug, app-debug, abortf, render, security
---

## Turn Debug Off in Production, and Keep Internal Messages Out of Abortf and Render

**Impact: HIGH (Prevents internal error messages, hosts and credentials reaching users even with debug mode off)**

## Why It Matters

- **Debug mode shows everything**: "When `APP_DEBUG=true`, a failure's error page shows the error's message and its Go type, the source around the line that failed or panicked, the errors it wraps, and the request's headers and route". "Always set `APP_DEBUG` to `false` in production"
- **New apps turn it on**: the `.env.example` a new app copies to `.env` sets `APP_DEBUG=true`, and so does `tests/tests.go`; a server that reuses that `.env` shows debug pages
- **`Abortf` messages are always public**: with debug off, "Laravel replaces failure messages with "Server Error" ... The only exception is a failure you raised intentionally for clients with `web.Abort` or `web.Abortf`". `web.Abortf(500, "charge failed: %v", err)` sends the internal error to every client, and "A status you chose with `web.Abort`, `web.Abortf`, or a `web.Error` without an `Err` field isn't a fault, so Laravel doesn't report it, even a `503`"
- **A `Render` function decides what is shown**: "Laravel sends whatever response `Render` returns, so set its status with `WithStatus` when it shows an error, or the response will be `200 OK`. When `Render` builds a page of its own, show the error with `web.PublicMessage(r, err)` rather than `err.Error()`"
- **Tested on go.laravel.com v0.1.0** (`APP_DEBUG=false`): for a staff user, `web.Abortf(500, "refund failed: %v", err)` returned the provider's internal message, host and user included, and reported nothing; `web.Fail` with the wrapped error returned "Server Error" and reported an error that still holds the internal message; a `Render` that wrote `err.Error()` sent the internal message with status `200`, and with `web.PublicMessage` and `WithStatus` it sent "Server Error" with `500`

## Incorrect

```go
package refunds

import (
	"net/http"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
	"app/payments"
)

// ❌ The provider's internal error goes to the client, and is never reported
func Store(r *web.Request) *web.Response {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.ManageOrders(&order)); err != nil {
		return web.Fail(err)
	}
	if err := payments.Refund(r, order); err != nil {
		return web.Abortf(http.StatusInternalServerError, "refund failed: %v", err)
	}

	return web.NoContent()
}

// ❌ Shows every error's text, with status 200
func RenderError(r *web.Request, err error) *web.Response {
	return web.JSON(map[string]string{"error": err.Error()})
}
```

## Correct

```go
package refunds

import (
	"fmt"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
	"app/payments"
)

// ✅ A failure: logged and reported with its cause, shown as "Server Error" with debug off
func Store(r *web.Request) *web.Response {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.ManageOrders(&order)); err != nil {
		return web.Fail(err)
	}
	if err := payments.Refund(r, order); err != nil {
		return web.Fail(fmt.Errorf("refunding order %d: %w", order.ID, err))
	}

	return web.NoContent()
}

// ✅ The public message and the error's own status
func RenderError(r *web.Request, err error) *web.Response {
	return web.JSON(map[string]string{"error": web.PublicMessage(r, err)}).WithStatus(web.StatusOf(err))
}
```

The refund route is behind `auth.Authenticate`, and `models.ManageOrders` is the app's policy for staff actions. `RenderError` is set as `Errors: web.Errors{Render: refunds.RenderError}` in `laravel.Options`. In production, set `APP_DEBUG=false` in the server's environment.

## Why

- **Users see "Server Error"; your logs and error reports see the cause**
- **Keep `Abortf` for messages written for users**, such as "We're upgrading. Back in a minute."
- **4xx messages are public too**: write them for the user (`http-errors-with-status`)

Reference: `<docs>/errors.md` (Debug mode, HTTP errors, Failures and expected outcomes, Customizing the error handler, Rendering errors) · `<docs>/configuration.md` (Debug mode) · `<docs>/deployment.md` (Environment configuration) · Internal: `http-errors-with-status`
