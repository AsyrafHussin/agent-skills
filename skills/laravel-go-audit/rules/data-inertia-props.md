---
title: Treat Every Inertia Prop as Sent, Including Ones the Page Hides or Loads Later
impact: HIGH
impactDescription: Finds admin-only or owner-only data that any user can load with a partial reload
tags: laravel-go, audit, inertia, props, partial-reloads, data-exposure
---

## Treat Every Inertia Prop as Sent, Including Ones the Page Hides or Loads Later

**Impact: HIGH (Finds admin-only or owner-only data that any user can load with a partial reload)**

## Why It Matters

- **Risk**: The React page decides what to show; the server decides what to send. "Every prop is sent to the browser and visible to anyone inspecting the page". Props that are not in the first response are still reachable: `inertia.Optional` is "Sent only when a partial reload explicitly requests it", and any client can send that request, not only the page's own button. A deferred prop is fetched by every visitor's page: "Inertia omits the prop from the first response and fetches it automatically in a background request right after the page mounts"
- **So `{isAdmin && ...}` in the component is not access control**: a non-admin requests the prop by name and gets it
- **Impact**: Admin dashboards, other customers' orders, internal notes, delivered to any signed-in user
- **How to find it**:
  - `grep -rnE 'inertia\.(Optional|Defer|Lazy|Always|Merge|Scroll)\(' handlers/`: is the prop added for everyone, while the data is meant for some users?
  - `grep -rn 'inertia.Props{' handlers/` with a `grep -rn 'isAdmin &&\|can\.' resources/js/pages/` on the page: a prop the page shows conditionally must be added conditionally on the server
  - The `share` function in `bootstrap/app.go` and `inertia.Share(` calls: shared props go to every page, guests included (`laravel-go-best-practices`)
- **Tested on go.laravel.com v0.1.0**: with the Incorrect handler, a non-admin's dashboard had no `recentOrders`, and `ReloadOnly("recentOrders")` returned `200` with another customer's email. With the Correct handler the same reload had no `recentOrders`, and an admin's reload had it. A prop wrapped in `inertia.Defer` reached a guest through `LoadDeferredProps`, and a plain prop the page never renders was in the first response

## Incorrect

```go
package dashboard

import (
	"context"

	"go.laravel.com/auth"
	"go.laravel.com/inertia"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

type OrderRow struct {
	ID    int64  `json:"id"`
	Email string `json:"email"`
	Total int64  `json:"total"`
}

func recentOrders(ctx context.Context) ([]OrderRow, error) {
	orders, err := model.Query[models.Order]().Latest("id").Limit(20).Get(ctx)
	if err != nil {
		return nil, err
	}
	rows := make([]OrderRow, 0, len(orders))
	for _, order := range orders {
		rows = append(rows, OrderRow{ID: order.ID, Email: order.Email, Total: order.Total})
	}

	return rows, nil
}

// ❌ The page asks for recentOrders only when isAdmin, but any user may ask for it
func Show(r *web.Request) *web.Response {
	user := models.CurrentUser(r)

	return inertia.Render("Dashboard", inertia.Props{
		"isAdmin":      user.IsAdmin,
		"recentOrders": inertia.Optional(recentOrders),
	})
}

func Routes(route *routing.Router) {
	route.Middleware(auth.Authenticate{}).Get("/dashboard", Show)
}
```

## Correct

```go
package dashboard

import (
	"context"

	"go.laravel.com/auth"
	"go.laravel.com/inertia"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

type OrderRow struct {
	ID    int64  `json:"id"`
	Email string `json:"email"`
	Total int64  `json:"total"`
}

func recentOrders(ctx context.Context) ([]OrderRow, error) {
	orders, err := model.Query[models.Order]().Latest("id").Limit(20).Get(ctx)
	if err != nil {
		return nil, err
	}
	rows := make([]OrderRow, 0, len(orders))
	for _, order := range orders {
		rows = append(rows, OrderRow{ID: order.ID, Email: order.Email, Total: order.Total})
	}

	return rows, nil
}

// ✅ The prop exists only for admins, so no request can load it for anyone else
func Show(r *web.Request) *web.Response {
	user := models.CurrentUser(r)
	props := inertia.Props{"isAdmin": user.IsAdmin}
	if user.IsAdmin {
		props["recentOrders"] = inertia.Optional(recentOrders)
	}

	return inertia.Render("Dashboard", props)
}

func Routes(route *routing.Router) {
	route.Middleware(auth.Authenticate{}).Get("/dashboard", Show)
}
```

## Why

- **A prop that is not added does not exist**: "A prop you don't add is omitted completely rather than sent as `null`", so no partial reload can ask for it
- **Decide on the server, then let the page follow**: send `isAdmin` for the layout, and add the data only when the user may see it

Reference: `<docs>/inertia.md` (Props, Deferred props, Lazy and other props, Testing partial reloads) · Internal: `data-serialize-models`, `access-authorize-records`
