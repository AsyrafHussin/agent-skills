---
title: Share a User Summary, and Make Shared Props the Handler Changes Lazy
impact: HIGH
impactDescription: Prevents every page sending the whole user model, and shared values that are one request out of date
tags: laravel-go, inertia, shared-data, share, lazy, data-exposure
---

## Share a User Summary, and Make Shared Props the Handler Changes Lazy

**Impact: HIGH (Prevents every page sending the whole user model, and shared values that are one request out of date)**

## Why It Matters

- **Shared props are on every full page visit**: "Some data belongs on every page, such as the logged-in user shown in your navigation bar ... return it from the `Share` function of `inertia.Middleware` so every page receives it". The docs' own example shares `models.CurrentUser(r)`, the whole model: every field without `json:"-"` goes to every page, including fields added later
- **`Share` runs before the handler**: "`Share` runs on every request before your handler. If a shared prop is expensive to compute or may be modified by your handler, such as a shopping cart count stored in the session, wrap it in `inertia.Lazy` so Inertia evaluates it when the page renders, after your handler returns". Without it, the page that adds an item still shows the old count
- **Login and logout**: "Because `Share` reads the authenticated user before your handler runs, always redirect after logging a user in or out so the next page receives the updated user"
- **Tested on go.laravel.com v0.1.0**: sharing `models.CurrentUser(r)` sent `auth.user.is_admin` with the page, while the summary sent neither `is_admin` nor `email_verified_at`, and guests received `null`; a handler that added an item to the session cart rendered `cartCount` 0 with an eager shared prop and 1 with `inertia.Lazy`

## Incorrect

```go
package bootstrap

import (
	"go.laravel.com/inertia"
	"go.laravel.com/web"

	"app/models"
)

// ❌ The whole user model on every page, and a cart count computed before the handler adds to it
func Share(r *web.Request) (inertia.Props, error) {
	cart, _ := r.Session().Value[[]string]("cart")

	return inertia.Props{
		"auth.user": models.CurrentUser(r),
		"cartCount": len(cart),
	}, nil
}
```

## Correct

```go
package bootstrap

import (
	"context"

	"go.laravel.com/inertia"
	"go.laravel.com/web"

	"app/models"
)

type UserSummary struct {
	ID    int64  `json:"id"`
	Name  string `json:"name"`
	Email string `json:"email"`
}

// ✅ Only the fields the layout shows, and a count read after the handler ran
func Share(r *web.Request) (inertia.Props, error) {
	var user *UserSummary
	if current := models.CurrentUser(r); current != nil {
		user = &UserSummary{ID: current.ID, Name: current.Name, Email: current.Email}
	}

	return inertia.Props{
		"auth.user": user,
		"cartCount": inertia.Lazy(func(context.Context) (int, error) {
			cart, _ := r.Session().Value[[]string]("cart")
			return len(cart), nil
		}),
	}, nil
}
```

## Why

- **Every page carries the minimum**, and a new column on `users` never reaches the browser by accident
- **Shared values match the handler's work**, and guests still receive `null` for `auth.user`

Reference: `<docs>/inertia.md` (Props, Shared data, Lazy and other props) · Internal: `http-responses-send-only-needed`
