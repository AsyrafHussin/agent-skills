---
title: On Signed Routes, Read Values from the URL, Never the Body
impact: HIGH
impactDescription: Prevents a valid signed link for one user acting on any user the client names in the body
tags: laravel-go, signed-urls, validate-signature, unsubscribe, security
---

## On Signed Routes, Read Values from the URL, Never the Body

**Impact: HIGH (Prevents a valid signed link for one user acting on any user the client names in the body)**

## Why It Matters

- **The signature covers the URL only**: "The signature covers the URL, not the request body. Read signed values from route parameters with `r.PathValue` or from the query string with `r.Query`, never from `r.Validate` or `r.Bind`"
- **So a body field is whatever the client sends**: with a signed unsubscribe link for user 1, a POST whose body says `user_id: 999` passes `ValidateSignature` and unsubscribes user 999
- **Ignored parameters are not signed either**: "Because ignored parameters aren't covered by the signature, anyone can modify them, so never trust their values"
- **Tested on go.laravel.com v0.1.0**: opening the signed link rendered the confirmation page and changed nothing; a POST to the link with `{"user_id": <another user>}` in the body unsubscribed that other user through `r.Bind`, and unsubscribed the user in the URL through the route parameter; the same signature on another user's URL returned `403`

## Incorrect

```go
package newsletter

import (
	"go.laravel.com/db"
	"go.laravel.com/inertia"
	"go.laravel.com/middleware"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

// Show answers the link in the email with a page whose form posts back to the same signed URL
func Show(r *web.Request) *web.Response {
	if _, err := model.FromRoute[models.User](r, "user"); err != nil {
		return web.Fail(err)
	}
	return inertia.Render("Newsletter/Unsubscribe", inertia.Props{"action": r.URL.String()})
}

type Unsubscribe struct {
	UserID int64 `json:"user_id"`
}

// ❌ The user comes from the body, which the signature does not cover
func Store(r *web.Request) *web.Response {
	form, err := r.Bind[Unsubscribe]()
	if err != nil {
		return web.Fail(err)
	}
	if _, err := model.Query[models.User]().WhereEq("id", form.UserID).Update(r, db.Values{"subscribed": false}); err != nil {
		return web.Fail(err)
	}

	return inertia.Render("Newsletter/Unsubscribe", inertia.Props{"done": true})
}

func Routes(route *routing.Router) {
	route.Get("/unsubscribe/{user}", Show).Name("unsubscribe").Middleware(middleware.ValidateSignature{})
	route.Post("/unsubscribe/{user}", Store).Middleware(middleware.ValidateSignature{})
}
```

## Correct

```go
package newsletter

import (
	"go.laravel.com/db"
	"go.laravel.com/inertia"
	"go.laravel.com/middleware"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

// Show answers the link in the email with a page whose form posts back to the same signed URL
func Show(r *web.Request) *web.Response {
	if _, err := model.FromRoute[models.User](r, "user"); err != nil {
		return web.Fail(err)
	}
	return inertia.Render("Newsletter/Unsubscribe", inertia.Props{"action": r.URL.String()})
}

// ✅ The user comes from the signed route parameter
func Store(r *web.Request) *web.Response {
	user, err := model.FromRoute[models.User](r, "user")
	if err != nil {
		return web.Fail(err)
	}
	if err := model.Update(r, &user, db.Values{"subscribed": false}); err != nil {
		return web.Fail(err)
	}

	return inertia.Render("Newsletter/Unsubscribe", inertia.Props{"done": true})
}

func Routes(route *routing.Router) {
	route.Get("/unsubscribe/{user}", Show).Name("unsubscribe").Middleware(middleware.ValidateSignature{})
	route.Post("/unsubscribe/{user}", Store).Middleware(middleware.ValidateSignature{})
}
```

The email carries `urls.TemporarySignedRoute(ctx, "unsubscribe", 30*24*time.Hour, "user", user.ID)`, so old links stop working and an old `APP_KEY` can be retired (`ops-app-key-rotation`). Opening it only shows the page, whose form posts to `action`; the change happens on that POST, which carries the same signature and the session's CSRF protection, so link previews and prefetches change nothing (`http-no-writes-on-get`).

## Why

- **The link does exactly what it was signed for**, for exactly the user it names
- **Signed links are bearer tokens**: anyone holding one can use it, so sign the smallest action (one user, one list) and use `urls.TemporarySignedRoute` for links that should expire

Reference: `<docs>/urls.md` (Signed URLs, Validating signed route requests) · `<docs>/csrf.md` (How Laravel protects your application) · Internal: `http-no-writes-on-get`, `ops-app-key-rotation`
