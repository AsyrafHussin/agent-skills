---
title: Give Personal Access Tokens Scopes, and Check the Scope on Every Route That Writes
impact: HIGH
impactDescription: Prevents a read-only integration token from deleting data, and tokens that outlive a password change
tags: laravel-go, api, personal-access-tokens, scopes, requirescopes, authorization
---

## Give Personal Access Tokens Scopes, and Check the Scope on Every Route That Writes

**Impact: HIGH (Prevents a read-only integration token from deleting data, and tokens that outlive a password change)**

## Why It Matters

- **A token can do everything by default**: "By default, a personal access token is granted every scope. If you want to restrict what a token is allowed to do, pass `auth.WithScopes(...)` when creating it"
- **A scope protects only the routes that check it**: "you can enforce them directly on your routes using the `auth.RequireScopes` middleware". A token made with `orders:read` passes every route that has `auth.Authenticate` and no scope check, so the read-only token a user gave a reporting tool can delete orders. "If the token lacks a required scope, Laravel returns a `403` response whose `WWW-Authenticate` header tells the client which scopes the route needs"
- **Scopes do not replace the policy**: "Scopes limit what a token can do on behalf of its owner, so you should still use a policy to verify the user's own permissions". "For requests authenticated by a browser session, `auth.TokenCanFor(ctx, user, ...)` always returns `true`, allowing the same policy to protect both your web UI and your API routes"
- **A password change does not end a token**: "Tokens work until you revoke them, even if the user changes or resets their password". `auth.LogoutOtherDevices` signs out browser sessions and "doesn't revoke personal access tokens". Give temporary integrations `auth.ExpiresIn`, and revoke with `auth.RevokeAllTokens` when an account may be compromised
- **Tested on go.laravel.com v0.7.0** (PostgreSQL 18): a token created without `WithScopes` passed `auth.TokenCan(r, "orders:delete")`; a token with only `orders:read` deleted an order (`204`) on the Incorrect route, and got `403` with `WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:delete"` on the Correct one while the order stayed; another user's token with `orders:delete` got `403` from the policy, and the owner's browser session passed the same policy (`204`); a token kept working after `auth.UpdatePassword` and got `401` after `auth.RevokeAllTokens`; a token made with `ExpiresIn(time.Hour)` got `401` after `client.Travel(2 * time.Hour)`

## Incorrect

```go
package apiorders

import (
	"context"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type CreateToken struct {
	Name string `json:"name"`
}

func (CreateToken) Authorize(r *web.Request) error { return auth.Authenticated(r) }

func (f *CreateToken) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Name, rule.Required, rule.Max(255)))
}

// ❌ No scopes: the token may do anything its owner may do, until someone revokes it
func StoreToken(r *web.Request) *web.Response {
	form, err := r.Validate[CreateToken]()
	if err != nil {
		return web.Fail(err)
	}
	token, err := auth.CreateToken(r, models.CurrentUser(r), form.Name)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"token": token.PlainText()})
}

func DeleteOrder(order *models.Order) auth.Ability[models.User] {
	return func(_ context.Context, user *models.User) error {
		return auth.Allow(user.ID == order.UserID)
	}
}

func Destroy(r *web.Request) *web.Response {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, DeleteOrder(&order)); err != nil {
		return web.Fail(err)
	}
	if err := model.Delete(r, &order); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

// ❌ Only the read route checks a scope, so a read-only token can delete
func API(route *routing.Router) {
	route.Middleware(auth.Authenticate{}).Group(func(route *routing.Router) {
		route.Get("/orders", Index).Middleware(auth.RequireScopes("orders:read"))
		route.Delete("/orders/{order}", Destroy)
	})
}

func Index(r *web.Request) *web.Response { return web.NoContent() }
```

## Correct

```go
package apiorders

import (
	"context"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type CreateToken struct {
	Name   string   `json:"name"`
	Scopes []string `json:"scopes"`
}

func (CreateToken) Authorize(r *web.Request) error { return auth.Authenticated(r) }

func (f *CreateToken) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Name, rule.Required, rule.Max(255)),
		rule.Field(&f.Scopes, rule.Required, rule.Min(1),
			rule.Each(rule.Required, rule.Distinct, rule.In("orders:read", "orders:delete"))),
	)
}

// ✅ The user picks the scopes from a fixed list; the token gets only those
func StoreToken(r *web.Request) *web.Response {
	form, err := r.Validate[CreateToken]()
	if err != nil {
		return web.Fail(err)
	}
	token, err := auth.CreateToken(r, models.CurrentUser(r), form.Name, auth.WithScopes(form.Scopes...))
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"token": token.PlainText()})
}

func DeleteOrder(order *models.Order) auth.Ability[models.User] {
	return func(ctx context.Context, user *models.User) error {
		return auth.Allow(user.ID == order.UserID && auth.TokenCanFor(ctx, user, "orders:delete"))
	}
}

func Destroy(r *web.Request) *web.Response {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, DeleteOrder(&order)); err != nil {
		return web.Fail(err)
	}
	if err := model.Delete(r, &order); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

// ✅ Every route names the scope it needs, and the policy checks the owner and the scope
func API(route *routing.Router) {
	route.Middleware(auth.Authenticate{}).Group(func(route *routing.Router) {
		route.Get("/orders", Index).Middleware(auth.RequireScopes("orders:read"))
		route.Delete("/orders/{order}", Destroy).Middleware(auth.RequireScopes("orders:delete"))
	})
}

func Index(r *web.Request) *web.Response { return web.NoContent() }
```

`StoreToken` is a `POST` route in `routes/web.go` behind `auth.Authenticate` and `auth.RequirePassword{}`, so only a browser session that has just confirmed the password creates tokens (a stolen session cookie alone cannot mint a token that outlives a password reset); `API` runs in `routes/api.go` with `m.Tokens = true`. A real `Index` lists only the user's own orders.

## Why

- **A token can do only what its user chose**, and every route that writes says which scope it needs
- **The same policy serves the web UI and the API**: a session passes `TokenCanFor`, a token needs the scope
- **Revoke on compromise**: after a reset because of a suspected break-in, call `auth.RevokeAllTokens(r, user)` and let the user create new tokens
- **Review rule**: every route in `routes/api.go` behind `auth.Authenticate` that changes data has `auth.RequireScopes` or `auth.RequireAnyScope`, or a policy that calls `auth.TokenCanFor`

Reference: `<docs>/api-authentication.md` (Token scopes, Token expiration, Checking scopes, Revoking tokens) · `<docs>/authentication.md` (Logging out other devices) · Internal: `auth-two-factor-on-every-login`, `auth-scope-nested-routes`
