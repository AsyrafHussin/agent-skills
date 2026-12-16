---
title: Find Every Record Route Whose Policy Result Is Dropped or Missing
impact: CRITICAL
impactDescription: Finds the routes where any signed-in user reads or changes another user's record
tags: laravel-go, audit, authorization, policies, auth-can, idor
---

## Find Every Record Route Whose Policy Result Is Dropped or Missing

**Impact: CRITICAL (Finds the routes where any signed-in user reads or changes another user's record)**

## Why It Matters

- **Risk**: A route such as `/orders/{order}` finds the order by the ID in the URL. Unless something checks that the order is the user's, any signed-in user who changes the number reads or changes someone else's order. In Go the check can also be present and do nothing: "`auth.Can` returns a `bool` so you can branch on it yourself, and returns an error only for an unexpected failure (like a failed query), never for a denial". A handler that keeps only the error of `auth.Can`, or calls `auth.Authorize` as a statement and drops its error, compiles and passes `go vet`
- **Impact**: Reading other customers' orders (email, total) and changing them (cancel, refund, edit)
- **How to find it**:
  - `laravel route:list --json` (or `go run . route:list --json`): every route whose `uri` has a `{model}` parameter is a candidate. `jq -r '.[] | select(.uri | test("[{]")) | "\(.methods|join("|")) \(.uri) \(.handler)"'` lists them with their handlers
  - In each handler, the record must be checked by one of: `if err := auth.Authorize(r, ...); err != nil`, a form whose `Authorize` method runs through `r.Validate` (not `r.Bind`, see `laravel-go-best-practices`), or a query limited to the user (`WhereEq("user_id", user.ID)`, `model.Related`)
  - Dropped results: `grep -rnE '^\s*auth\.Authorize\(' handlers/ routes/` (a statement, so the error is thrown away), `grep -rnE '_, err :?= auth\.Can\(|_ = auth\.(Can|Authorize)\(' handlers/ routes/`. Include `routes/`: inline route functions live there (`route:list` shows them as `app/routes.Web.func1`)
  - `auth.Authenticate` in the route's `middleware` only proves someone is signed in
- **Tested on go.laravel.com v0.4.0**: with the Incorrect handlers, Alice got `200` with Bob's order email through the dropped `auth.Can` bool, and `204` on `DELETE /orders/{Bob's order}` through the dropped `auth.Authorize` error, after which the order's status was `cancelled`; `go vet` on that package reported nothing. With the Correct handlers both requests returned `403` and the order stayed `pending`; Bob got `200` and `204` on his own order, and a guest got `401` with `Unauthenticated.`

## Incorrect

```go
package orders

import (
	"context"

	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

func ViewOrder(order *models.Order) auth.Ability[models.User] {
	return func(_ context.Context, user *models.User) error {
		return auth.Allow(user.ID == order.UserID)
	}
}

func CancelOrder(order *models.Order) auth.Ability[models.User] {
	return func(_ context.Context, user *models.User) error {
		return auth.Allow(user.ID == order.UserID && order.Status == "pending")
	}
}

type OrderView struct {
	ID     int64  `json:"id"`
	Email  string `json:"email"`
	Total  int64  `json:"total"`
	Status string `json:"status"`
}

// ❌ auth.Can reports a denial as false with a nil error, and the bool is dropped
func Show(r *web.Request) *web.Response {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return web.Fail(err)
	}
	if _, err := auth.Can(r, ViewOrder(&order)); err != nil {
		return web.Fail(err)
	}

	return web.JSON(OrderView{ID: order.ID, Email: order.Email, Total: order.Total, Status: order.Status})
}

// ❌ auth.Authorize returns the denial, and this line drops it
func Destroy(r *web.Request) *web.Response {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return web.Fail(err)
	}
	auth.Authorize(r, CancelOrder(&order))
	if err := model.Update(r, &order, db.Values{"status": "cancelled"}); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

func Routes(route *routing.Router) {
	authed := route.Middleware(auth.Authenticate{})
	authed.Get("/orders/{order}", Show)
	authed.Delete("/orders/{order}", Destroy)
}
```

## Correct

```go
package orders

import (
	"context"
	"net/http"

	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

func ViewOrder(order *models.Order) auth.Ability[models.User] {
	return func(_ context.Context, user *models.User) error {
		return auth.Allow(user.ID == order.UserID)
	}
}

func CancelOrder(order *models.Order) auth.Ability[models.User] {
	return func(_ context.Context, user *models.User) error {
		return auth.Allow(user.ID == order.UserID && order.Status == "pending")
	}
}

type OrderView struct {
	ID     int64  `json:"id"`
	Email  string `json:"email"`
	Total  int64  `json:"total"`
	Status string `json:"status"`
}

// ✅ The denial is an error, and it ends the request
func Show(r *web.Request) *web.Response {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, ViewOrder(&order)); err != nil {
		return web.Fail(err)
	}

	return web.JSON(OrderView{ID: order.ID, Email: order.Email, Total: order.Total, Status: order.Status})
}

// ✅ Checked before the write, and the write happens only when it passes
func Destroy(r *web.Request) *web.Response {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, CancelOrder(&order)); err != nil {
		return web.Fail(err)
	}
	// Only a pending order changes, so a shipment saved since the check is not overwritten
	cancelled, err := model.Query[models.Order]().WhereEq("id", order.ID).WhereEq("status", "pending").
		Update(r, db.Values{"status": "cancelled"})
	if err != nil {
		return web.Fail(err)
	}
	if cancelled == 0 {
		return web.Abortf(http.StatusConflict, "This order can no longer be cancelled.")
	}

	return web.NoContent()
}

func Routes(route *routing.Router) {
	authed := route.Middleware(auth.Authenticate{})
	authed.Get("/orders/{order}", Show)
	authed.Delete("/orders/{order}", Destroy)
}
```

## Why

- **The denial has to end the request**: `auth.Authorize` returns it as an error, and only `return web.Fail(err)` turns it into the `403`. With `auth.Can`, branch on the `bool`
- **Check before the write**: a check after `model.Update` answers `403` with the row already changed, so the proof test reads the row after each denied request (`audit-prove-with-tests`). The write itself matches `status = 'pending'`, so a status changed between the check and the write is not overwritten
- **Severity follows the record**: another user's email and total is High; the same hole on a record with no personal data may be Medium (`audit-verdicts`)

Reference: `<docs>/authorization.md` (Checking abilities, Authorizing a form, Testing) · `<docs>/routing.md` (Listing your routes) · Internal: `audit-prove-with-tests`, `access-scope-nested-routes`, `access-mass-assignment`
