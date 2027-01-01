---
title: Check That Every Signed Link's Route Validates the Signature, and That the Link Expires
impact: CRITICAL
impactDescription: Finds signed links whose route answers anyone who guesses the URL, and links that work forever
tags: laravel-go, audit, signed-urls, validate-signature, receipts, expiry
---

## Check That Every Signed Link's Route Validates the Signature, and That the Link Expires

**Impact: CRITICAL (Finds signed links whose route answers anyone who guesses the URL, and links that work forever)**

## Why It Matters

- **Risk**: Signing happens where the link is built (a mail, a notification); checking happens on the route. `urls.SignedRoute` adds a `signature`, but nothing rejects a request without one unless the route has `middleware.ValidateSignature`, which "responds with a `403` when the signature is missing, invalid, or expired", or the handler checks `r.HasValidSignature()`. Without it, `/orders/1/receipt`, `/orders/2/receipt`, ... answer anyone
- **Links that never expire**: `urls.SignedRoute` has no `expires`, so a receipt link forwarded or leaked once works for good. The docs' choice for this case: "If the link should expire after a period of time (like a temporary invoice download), use `urls.TemporarySignedRoute` with how long the link should work"
- **Impact**: Customers' receipts, invoices or account actions for anyone who counts IDs
- **How to find it**:
  - `grep -rnE 'urls\.(Temporary)?Signed(Route|URL)(Until)?\(' .` lists every link and its route name; `grep -rn 'ValidateSignature\|HasValidSignature' routes/ handlers/` lists the checks
  - For each route name, `laravel route:list --json | jq '.[] | select(.name=="orders.receipt")'`: its `middleware` must include `go.laravel.com/middleware.ValidateSignature`, or its handler must return early when `r.HasValidSignature()` is false
  - Check both methods when a signed page posts back (a `GET` that shows a form and a `POST` that acts): each route needs the middleware
  - `Ignore:` on `ValidateSignature` and `APP_SIGNED_URL_IGNORE`: "Because ignored parameters aren't covered by the signature, anyone can modify them, so never trust their values". A handler that reads an ignored parameter, or reads the user from the body (`laravel-go-best-practices`), is a finding
- **Tested on go.laravel.com v0.7.0**: with the Incorrect code, the receipt link had no `expires` parameter, `route:list --json` showed no `ValidateSignature` on the route, and an unsigned `GET /orders/{id}/receipt` returned `200` with the customer's email. With the Correct code the unsigned request returned `403`, the signed link `200`, the same signature on another order's URL `403` with `Invalid signature.`, and the signed link after `client.Travel(8 * 24 * time.Hour)` `403` with `This link has expired.`. A handler that calls `urls.Verify` itself and returns `web.Fail(err)` answered `403` for a missing or expired signature (a `403` since v0.7.0, per its changelog)

## Incorrect

```go
package receipts

import (
	"context"

	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/urls"
	"go.laravel.com/web"

	"app/models"
)

type Receipt struct {
	ID    int64  `json:"id"`
	Email string `json:"email"`
	Total int64  `json:"total"`
}

// ReceiptLink is the link the receipt email carries.
func ReceiptLink(ctx context.Context, order *models.Order) (string, error) {
	return urls.SignedRoute(ctx, "orders.receipt", "order", order.ID)
}

func Show(r *web.Request) *web.Response {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(Receipt{ID: order.ID, Email: order.Email, Total: order.Total})
}

// ❌ The link is signed, but nothing checks the signature, and the link never expires
func Routes(route *routing.Router) {
	route.Get("/orders/{order}/receipt", Show).Name("orders.receipt")
}
```

## Correct

```go
package receipts

import (
	"context"
	"time"

	"go.laravel.com/middleware"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/urls"
	"go.laravel.com/web"

	"app/models"
)

type Receipt struct {
	ID    int64  `json:"id"`
	Email string `json:"email"`
	Total int64  `json:"total"`
}

// ReceiptLink is the link the receipt email carries.
func ReceiptLink(ctx context.Context, order *models.Order) (string, error) {
	return urls.TemporarySignedRoute(ctx, "orders.receipt", 7*24*time.Hour, "order", order.ID)
}

func Show(r *web.Request) *web.Response {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(Receipt{ID: order.ID, Email: order.Email, Total: order.Total})
}

// ✅ The route rejects a missing, changed or expired signature with a 403
func Routes(route *routing.Router) {
	route.Get("/orders/{order}/receipt", Show).Name("orders.receipt").Middleware(middleware.ValidateSignature{})
}
```

## Why

- **The signature only matters where it is checked**: the middleware on the route is the control, and `route:list` shows whether it is there
- **A signed link is a bearer token**: anyone holding it can use it, so give it the shortest lifetime the email allows and sign one record, not a list
- **Severity**: an unchecked signature on personal data is High; when the link only shows something public, it is Hardening (`audit-verdicts`)

Reference: `<docs>/urls.md` (Signed URLs, Validating signed route requests, Responding to invalid signed routes) · Internal: `access-authorize-records`, `test-fakes-and-determinism`
