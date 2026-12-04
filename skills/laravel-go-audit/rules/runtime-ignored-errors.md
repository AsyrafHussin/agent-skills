---
title: Find Discarded Errors From Authorize, Model Writes and HTTP Calls
impact: MEDIUM
impactDescription: Catches authorization checks that deny nothing, writes reported as saved when they were refused, and failed calls treated as success
tags: laravel-go, audit, errors, authorize, http-client, ensuresuccessful, go-vet
---

## Find Discarded Errors From Authorize, Model Writes and HTTP Calls

**Impact: MEDIUM (Catches authorization checks that deny nothing, writes reported as saved when they were refused, and failed calls treated as success)**

## Why It Matters

- **Risk**: in Laravel for Go a denial, a refused write and a failed call are all returned as an `error`. `auth.Authorize` returns `nil` when the ability allows the user and a `*auth.Denial` when it does not, so `auth.Authorize(r, ..)` written as a statement checks the policy and lets everyone through. Grade a dropped `Authorize` as an access-control hole, not as code quality, with the anchors in `audit-verdicts`: another user's records changed or their personal data read is High; Critical only when it reaches any record in the app or takes over accounts
- **Writes fail for reasons the handler must pass on**: a model's `Updating` hook can refuse a change, a unique index can reject a row, and `model.Update` returns a `*db.NotFoundError` "if the row no longer exists". `_ = model.Update(..)` answers `204` for a change that did not happen
- **A failed status is not an error**: "You get the response back whatever its status, so a `404` or a `500` isn't an error. The error is non-nil only when the request couldn't be sent or never got a response". Checking `err` alone without `EnsureSuccessful` treats a `500` as done
- **The compiler and `go vet` say nothing**: Go allows calling a function that returns an error as a statement, and `go vet` has no check for it
- **How to find it**:
  - Dropped results: `grep -rnE '^[[:space:]]*(auth\.Authorize|model\.(Create|Update|Delete|Save)|mail\.To\(.*\.(Send|Queue)|queue\.Dispatch|event\.Dispatch)\(' --include='*.go' .` lists calls written as statements; `grep -rnE '(^|[,[:space:]])_ *:?= *(auth|model|db|mail|queue|event|httpclient|storage)\.' --include='*.go' .` lists results assigned to `_`, including `_ = ..`, `_, _ = ..` and `id, _ := ..`. If you can install tools, `errcheck ./...` reports both
  - Errors checked and then ignored: read each `if err != nil { slog... }` or `r.Report(err)` that is followed by a success response for work the user asked for
  - HTTP calls: `grep -rn 'httpclient\.' --include='*.go' . | grep -v EnsureSuccessful`, then for each call check that the code reads `res.Status` or uses `EnsureSuccessful`
  - Prove each one: a request from a user the policy denies, a write the database or a hook refuses, an `httpclienttest` fake that answers `500`
- **Tested on go.laravel.com v0.2.0** (`go vet` reported nothing for the Incorrect file): another user renamed the owner's post through the Incorrect `RenamePost` (`204`, title changed), a locked product's restock answered `204` while its stock stayed `3`, and with the warehouse answering `500` the order was marked `sent` with `204`. The Correct handlers answered `403` with the title unchanged, `409` "This product is locked.", and `500` with the order still `pending` and a reported `*httpclient.StatusError` for the warehouse's `500`

## Incorrect

```go
package admin

import (
	"context"

	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/httpclient"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

func staffOnly(_ context.Context, user *models.User) error {
	return auth.Allow(user.IsAdmin)
}

// ❌ The denial is returned and dropped: every logged-in user may rename any post
func RenamePost(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	auth.Authorize(r, models.UpdatePost(&post))
	var form struct {
		Title string `json:"title"`
	}
	if err := r.BindInto(&form); err != nil {
		return web.Fail(err)
	}
	if err := model.Update(r, &post, db.Values{"title": form.Title}); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

// ❌ A locked product refuses the update, and the client is told it worked
func Restock(r *web.Request) *web.Response {
	product, err := model.FromRoute[models.Product](r, "product")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, staffOnly); err != nil {
		return web.Fail(err)
	}
	_ = model.Update(r, &product, db.Values{"stock": 100})

	return web.NoContent()
}

// ❌ err is nil for a 500 from the warehouse, so the order is marked as sent
func SendToWarehouse(r *web.Request) *web.Response {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.ManageOrders(&order)); err != nil {
		return web.Fail(err)
	}
	if _, err := httpclient.JSON(map[string]int64{"order_id": order.ID}).Post(r, "https://warehouse.example.com/orders"); err != nil {
		return web.Fail(err)
	}
	if err := model.Update(r, &order, db.Values{"status": "sent"}); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Correct

```go
package admin

import (
	"context"
	"errors"
	"net/http"

	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/httpclient"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

func staffOnly(_ context.Context, user *models.User) error {
	return auth.Allow(user.IsAdmin)
}

// ✅ A denial stops the handler with 403
func RenamePost(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.UpdatePost(&post)); err != nil {
		return web.Fail(err)
	}
	var form struct {
		Title string `json:"title"`
	}
	if err := r.BindInto(&form); err != nil {
		return web.Fail(err)
	}
	if err := model.Update(r, &post, db.Values{"title": form.Title}); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

// ✅ The refusal reaches the client, and any other failure is reported
func Restock(r *web.Request) *web.Response {
	product, err := model.FromRoute[models.Product](r, "product")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, staffOnly); err != nil {
		return web.Fail(err)
	}
	err = model.Update(r, &product, db.Values{"stock": 100})
	if errors.Is(err, models.ErrProductLocked) {
		return web.Abortf(http.StatusConflict, "This product is locked.")
	}
	if err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

// ✅ EnsureSuccessful turns a status outside 2xx into an error
func SendToWarehouse(r *web.Request) *web.Response {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.ManageOrders(&order)); err != nil {
		return web.Fail(err)
	}
	if _, err := httpclient.JSON(map[string]int64{"order_id": order.ID}).EnsureSuccessful().Post(r, "https://warehouse.example.com/orders"); err != nil {
		return web.Fail(err)
	}
	if err := model.Update(r, &order, db.Values{"status": "sent"}); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

`models.UpdatePost` allows only the post's author, `models.ManageOrders` only staff, and `Product`'s `Updating` hook returns `models.ErrProductLocked` for a locked product.

## Why

- **Every returned error is a decision**: pass it to `web.Fail`, turn a known one into a status the user can act on, or report it with `r.Report` when the request should still succeed
- **Related checks**: the HTTP client's timeouts and retries are in laravel-go-best-practices `run-http-client`; a listener whose error fails the dispatch is in its `jobs-listener-errors`

Reference: `<docs>/authorization.md` · `<docs>/models.md` · `<docs>/http-client.md` (Error handling) · `<docs>/errors.md` (Returning errors, Reporting and carrying on) · Internal: `access-authorize-records`, `audit-verdicts`, `laravel-go-best-practices`
