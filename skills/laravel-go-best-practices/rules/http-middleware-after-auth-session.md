---
title: Add Middleware That Reads the User After auth.Session
impact: HIGH
impactDescription: Prevents every page returning 500 for logged-in users, in a way acting-as tests do not catch
tags: laravel-go, middleware, ordering, auth-session, web-group, testing
---

## Add Middleware That Reads the User After auth.Session

**Impact: HIGH (Prevents every page returning 500 for logged-in users, in a way acting-as tests do not catch)**

## Why It Matters

- **Order is the order you add them**: "Within each step, middleware run in the order you added them"
- **The user exists only after `auth.Session`**: global middleware "run before the `web` group starts the session, so they can't read the current route, the session, or the signed-in user. A middleware that needs any of these belongs on your routes, or in the `web` group. Middleware on your routes always run after `StartSession` and `auth.Session`. If you append a middleware to the `web` group, append it after the line in `bootstrap/app.go` that adds `auth.Session`"
- **Before it, reading the user panics**: `models.CurrentUser(r)` in a middleware that runs before `auth.Session` panics with `auth: ctx has no authentication for models.User`, so every page answers `500`
- **`ActingAs` hides it**: the test helper puts the user straight into the context, "bypassing passwords, sessions, and route request guards", so a test that uses `client.ActingAs` passes while real logins fail
- **Tested on go.laravel.com v0.1.0**: a middleware that reads `models.CurrentUser(r)`, appended to the `web` group before `auth.Session`, made every web request return `500` (the login request itself included), while a test of the same app with `ActingAs` passed; appended after `auth.Session`, the real login and the next page worked

## Incorrect

```go
package bootstrap

import (
	laravel "go.laravel.com"
	"go.laravel.com/auth"
	"go.laravel.com/config"
	"go.laravel.com/inertia"
	"go.laravel.com/web"

	"app/models"
)

// NoStoreForUsers keeps browsers and proxies from storing pages that belong to a logged-in user
func NoStoreForUsers(r *web.Request, next web.Next) *web.Response {
	signedIn := models.CurrentUser(r) != nil
	res := next(r)
	if signedIn || models.CurrentUser(r) != nil {
		res = res.WithHeader("Cache-Control", "no-store")
	}
	return res
}

// ❌ NoStoreForUsers runs before auth.Session, so CurrentUser panics on every web request
func Middleware(m *laravel.Middleware, cfg *config.Config) {
	m.Web.Append(web.MiddlewareFunc(NoStoreForUsers))
	m.Web.Append(auth.Session[models.User]{})
	m.Web.Append(inertia.Middleware{ErrorPage: "Error"})
}
```

## Correct

```go
package bootstrap

import (
	laravel "go.laravel.com"
	"go.laravel.com/auth"
	"go.laravel.com/config"
	"go.laravel.com/inertia"
	"go.laravel.com/web"

	"app/models"
)

// NoStoreForUsers keeps browsers and proxies from storing pages that belong to a logged-in user
func NoStoreForUsers(r *web.Request, next web.Next) *web.Response {
	signedIn := models.CurrentUser(r) != nil
	res := next(r)
	if signedIn || models.CurrentUser(r) != nil {
		res = res.WithHeader("Cache-Control", "no-store")
	}
	return res
}

// ✅ auth.Session first, then everything that reads the user
func Middleware(m *laravel.Middleware, cfg *config.Config) {
	m.Web.Append(auth.Session[models.User]{})
	m.Web.Append(web.MiddlewareFunc(NoStoreForUsers))
	m.Web.Append(inertia.Middleware{ErrorPage: "Error"})
}
```

## Why

- **Middleware that read the user always find it**
- **Check the order with `laravel route:list --middleware`**: "Each route's middleware appear under its handler, in the order they run, without the global middleware"
- **Test logins at least once through the real session** (`client.Post` to the login route), not only with `ActingAs`

Reference: `<docs>/middleware.md` (Ordering, Middleware groups, Global middleware) · `<docs>/testing.md` (Acting as a user)
