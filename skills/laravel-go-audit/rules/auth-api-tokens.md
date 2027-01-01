---
title: Check What Each API Token Can Reach, and Who Can Create One
impact: HIGH
impactDescription: Stops a limited or stolen token from acting beyond its scopes, and a leaked table from becoming working tokens
tags: laravel-go, audit, authentication, api-tokens, personal-access-tokens, scopes, request-guard
---

## Check What Each API Token Can Reach, and Who Can Create One

**Impact: HIGH (Stops a limited or stolen token from acting beyond its scopes, and a leaked table from becoming working tokens)**

## Why It Matters

- **Risk**: Since v0.6.0 Laravel has personal access tokens (`m.Tokens = true`, `auth.CreateToken`). They are stored safely: "Laravel stores a SHA-256 hash of the credential". The holes are in how the app uses them:
  - **Scopes are checked only where the app checks them**: "You choose the names of your scopes and check them on the routes or inside the handlers and policies that require them." A token made with `auth.WithScopes("orders:read")` passes `auth.Authenticate` on every API route, so each route that changes data needs `auth.RequireScopes`, `auth.RequireAnyScope`, `auth.TokenCan` or a policy with `auth.TokenCanFor`
  - **Tokens created through the API**: `auth.CreateToken` does not look at how the request signed in (read from `auth/tokens.go`). On an API route behind `auth.Authenticate`, a read-only token can create a new token with every scope. The docs register the creation route "in `routes/web.go` so creating a token requires a browser session"
  - **Scopes taken from the request without a list**: "By default, a personal access token is granted every scope", and the doc comment of `auth.WithScopes` says the literal `"*"` grants all scopes. A form that passes `form.Scopes` on without `rule.In(...)` lets the user ask for `*`. That matters when some users may not hold some scopes
  - **Tokens outlive the password**: "Tokens work until you revoke them, even if the user changes or resets their password." Someone holding a stolen session can create a token and keep access after the owner signs out everywhere. Check that creating a token sits behind `auth.RequirePassword`, that users can see and revoke their tokens (`auth.Tokens`, `auth.FindToken`, `Revoke`), and that tokens for scripts have an expiry (`auth.ExpiresIn`). Revoking by ID through a query of the app's own, instead of `auth.FindToken` with the signed-in user, is an `access-authorize-records` finding
- **Request guards the app writes** (`auth.Via`), for credentials of its own:
  - "Store a hash of each API token rather than the API token itself, so a leaked database doesn't leak working tokens." The column must hold `sha256` of a token from `crypto/rand`, and the guard must hash before it looks up. A shared key from config compared in Go needs `crypto/subtle`
  - `auth.Via(a).Or(b)` "tries the guards in order and uses the first user found", so the weakest guard in the chain decides. `.Optional()` lets guests through with `r.User` returning `nil`. `.OrSession()` accepts the session cookie, so on `web` routes it keeps the CSRF check
  - Since v0.7.0 a guard may return a query's error as it is: "When a query matches no row, return its error as it is, and Laravel treats the user as missing." `auth.Found` still works, so neither form is a finding
- **Impact**: A token given to an export script cancels orders; a stolen session becomes a token that works after every password reset; a copy of a plain-text token column signs in as every user
- **How to find it**:
  - `grep -rnE 'm\.Tokens|m\.StatefulAPI|auth\.(CreateToken|WithScopes|ExpiresIn|RequireScopes|RequireAnyScope|TokenCan|TokenCanFor|RevokeAllTokens|FindToken)' --include='*.go' .`
  - `laravel route:list --json`: for each `api/` route with `go.laravel.com/auth.Authenticate`, note whether it also has `RequireScopes` or `RequireAnyScope`, and read the handler of each one that does not. List the routes whose handlers call `auth.CreateToken`: each should be a `web` route
  - Custom guards: `grep -rnE 'auth\.Via\(|BearerToken\(\)' --include='*.go' .` and read each guard and the code that issues its tokens
- **Tested on go.laravel.com v0.7.0** (SQLite, `m.Tokens = true`): with the Incorrect routes, a token with only `orders:read` cancelled another of its owner's orders (`204`, row `cancelled`) and created a token with the scope `*` through `POST /api/tokens`, which then also cancelled an order. With the Correct routes, the same read-only token got `200` on `GET /api/orders` and `403` on `DELETE /api/orders/{id}` with `WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:delete"`, the order still `pending`; `POST /api/tokens` got `404`; a token with `orders:delete` got `204`. On the web route, a signed-in user got `423` until the password was confirmed, then `422` for the scope `*` and `200` for `orders:read`. A token kept working (`200`) after the owner's password changed. A custom guard that stores the token itself accepted the value read from `users.api_token` (`200`); the docs' SHA-256 guard refused the stored hash (`401`), accepted the issued token, and returned `401` for an unknown token when it returned the query's error as it is. `auth.Via(<hashing guard>).Or(<plain guard>)` accepted the raw column value, and `.Optional()` let a guest reach the handler with `r.User` returning `nil`

## Incorrect

```go
package tokens

import (
	"net/http"

	laravel "go.laravel.com"
	"go.laravel.com/auth"
	"go.laravel.com/config"
	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

func Middleware(m *laravel.Middleware, cfg *config.Config) {
	m.Tokens = true
}

type CreateToken struct {
	Name   string   `json:"name"`
	Scopes []string `json:"scopes"`
}

func (CreateToken) Authorize(r *web.Request) error {
	return auth.Authenticated(r)
}

// ❌ Any scope name is accepted, including "*"
func (f *CreateToken) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Name, rule.Required, rule.Max(255)))
}

func Store(r *web.Request) *web.Response {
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

func Index(r *web.Request) *web.Response {
	orders, err := model.Query[models.Order]().WhereEq("user_id", models.CurrentUser(r).ID).Get(r)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(orders)
}

func Destroy(r *web.Request) *web.Response {
	id, err := r.PathInt("order")
	if err != nil {
		return web.Fail(err)
	}
	cancelled, err := model.Query[models.Order]().WhereEq("id", id).WhereEq("user_id", models.CurrentUser(r).ID).
		WhereEq("status", "pending").Update(r, db.Values{"status": "cancelled"})
	if err != nil {
		return web.Fail(err)
	}
	if cancelled == 0 {
		return web.Abort(http.StatusNotFound)
	}

	return web.NoContent()
}

// ❌ Any token may create another token, and DELETE checks no scope
func API(route *routing.Router) {
	route.Middleware(auth.Authenticate{}).Group(func(route *routing.Router) {
		route.Post("/tokens", Store)
		route.Get("/orders", Index).Middleware(auth.RequireScopes("orders:read"))
		route.Delete("/orders/{order}", Destroy)
	})
}
```

## Correct

```go
package tokens

import (
	"net/http"

	laravel "go.laravel.com"
	"go.laravel.com/auth"
	"go.laravel.com/config"
	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

func Middleware(m *laravel.Middleware, cfg *config.Config) {
	m.Tokens = true
}

type CreateToken struct {
	Name   string   `json:"name"`
	Scopes []string `json:"scopes"`
}

func (CreateToken) Authorize(r *web.Request) error {
	return auth.Authenticated(r)
}

// ✅ Only the app's own scope names
func (f *CreateToken) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Name, rule.Required, rule.Max(255)),
		rule.Field(&f.Scopes, rule.Required, rule.Min(1),
			rule.Each(rule.Required, rule.Distinct, rule.In("orders:read", "orders:delete"))),
	)
}

func Store(r *web.Request) *web.Response {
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

func Index(r *web.Request) *web.Response {
	orders, err := model.Query[models.Order]().WhereEq("user_id", models.CurrentUser(r).ID).Get(r)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(orders)
}

func Destroy(r *web.Request) *web.Response {
	id, err := r.PathInt("order")
	if err != nil {
		return web.Fail(err)
	}
	cancelled, err := model.Query[models.Order]().WhereEq("id", id).WhereEq("user_id", models.CurrentUser(r).ID).
		WhereEq("status", "pending").Update(r, db.Values{"status": "cancelled"})
	if err != nil {
		return web.Fail(err)
	}
	if cancelled == 0 {
		return web.Abort(http.StatusNotFound)
	}

	return web.NoContent()
}

// ✅ Tokens are created from a browser session that confirmed the password
func Routes(route *routing.Router) {
	route.Middleware(auth.Authenticate{}, auth.RequirePassword{}).Post("/settings/tokens", Store)
}

// ✅ Every API route names the scope it needs
func API(route *routing.Router) {
	route.Middleware(auth.Authenticate{}).Group(func(route *routing.Router) {
		route.Get("/orders", Index).Middleware(auth.RequireScopes("orders:read"))
		route.Delete("/orders/{order}", Destroy).Middleware(auth.RequireScopes("orders:delete"))
	})
}
```

## Why

- **A scope on every route**: `RequireScopes` answers `403` before the handler runs, so a token can do only what its owner granted it. Sessions pass every scope check, so the same routes still work for the app's own pages
- **Creating a token needs a session and a fresh password**: a bearer token does not sign in to `web` routes, so no token can create another, and `RequirePassword` stops a stolen session from turning into a token that survives a password reset
- **The scope list is the app's**: `rule.In` refuses `*` and names the app does not use

Reference: `<docs>/api-authentication.md` (Issuing tokens, Token scopes, Token expiration, Protecting routes, Checking scopes, Revoking tokens) · `<docs>/authentication.md` (Password confirmation, Stateless authentication, Fallback guards, Optional authentication) · Internal: `auth-two-factor`, `access-authorize-records`, `auth-throttle-login` · laravel-go-best-practices `auth-personal-access-token-scopes` (writing it right)
