---
title: Never Change Data on GET Routes
impact: HIGH
impactDescription: Prevents cross-site requests from deleting or changing data for a logged-in user
tags: laravel-go, csrf, routing, get, security
---

## Never Change Data on GET Routes

**Impact: HIGH (Prevents cross-site requests from deleting or changing data for a logged-in user)**

## Why It Matters

- **CSRF protection skips GET**: "The `web` middleware group includes a middleware that checks every request except `GET`, `HEAD`, and `OPTIONS` requests. Since those three methods are never checked, make sure your routes that respond to them don't change any data"
- **Authorization does not help**: the request carries the victim's own session, so the policy check passes. A link on another site, or a page that sends the user's browser to the URL, triggers it
- **Other requests need the token**: a request whose `Sec-Fetch-Site` header does not show it comes from the app's own origin must carry the CSRF token stored in the user's session. "If the token is missing or doesn't match, the middleware rejects the request with a `403` response carrying an `X-CSRF-Error: token-mismatch` header"
- **Tested on go.laravel.com v0.5.0**: after a real session login, a cross-site `GET /posts/{post}/delete` deleted the post (`204`); a cross-site `DELETE /posts/{post}` without a token returned `403` with `X-CSRF-Error: token-mismatch` and the post stayed, and the same `DELETE` from the app's own origin deleted it

## Incorrect

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

func Destroy(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.DeletePost(&post)); err != nil {
		return web.Fail(err)
	}
	if err := model.Delete(r, &post); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

// ❌ A GET route that deletes: no CSRF check, so another site can trigger it
func Routes(route *routing.Router) {
	route.Get("/posts/{post}/delete", Destroy).Middleware(auth.Authenticate{})
}
```

## Correct

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

func Destroy(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.DeletePost(&post)); err != nil {
		return web.Fail(err)
	}
	if err := model.Delete(r, &post); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

// ✅ DELETE is checked for the CSRF token (or a same-origin Sec-Fetch-Site)
func Routes(route *routing.Router) {
	route.Delete("/posts/{post}", Destroy).Middleware(auth.Authenticate{})
}
```

After a dropped connection, a delete that already committed is retried and `model.Delete` returns `*db.NotFoundError` (`data-side-effects-after-commit`); a handler that must report it as done can treat `db.IsNotFound(err)` after `Delete` as success.

## Why

- **Only your own pages can change data**
- **Links in emails** (unsubscribe, confirm) open a page with a GET, and the change happens on a POST from that page (`http-signed-urls-read-the-url`). A signed GET that writes still runs for link previews and prefetches
- **Links that act, such as logout, become small forms** (Inertia's `router.post` or `<Link method="post">`, or an HTML form with the token)

Reference: `<docs>/csrf.md` (Introduction, How Laravel protects your application) · `<docs>/routing.md` (Form method spoofing) · Internal: `http-signed-urls-read-the-url`
