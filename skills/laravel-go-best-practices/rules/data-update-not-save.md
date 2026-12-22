---
title: Update the Columns That Changed, Not the Whole Struct
impact: CRITICAL
impactDescription: Prevents writes that set every column the struct does not hold to NULL, 0 or false, and lost updates from stale copies
tags: laravel-go, models, update, save, increment, lost-update
---

## Update the Columns That Changed, Not the Whole Struct

**Impact: CRITICAL (Prevents writes that set every column the struct does not hold to NULL, 0 or false, and lost updates from stale copies)**

## Why It Matters

- **`Save` writes every column**: "`model.Save` writes every column except `id` and `created_at`, refreshes `updated_at`, and reloads the stored row". A struct built from a form, or from part of a row, overwrites every field it does not hold with its zero value. `db:",default"` does not help here: the default is used only when the row is created
- **A stale copy undoes other writes**: two requests load the same post, one adds votes, the other changes the title and calls `Save`, which writes the old vote count back. "To atomically adjust a numeric counter (like a post's vote count) without lost updates under concurrency, use `model.Increment` or `model.Decrement`"
- **`Update` writes only what you name**: "`model.Update` writes only the columns you specify along with `updated_at`, then reloads the updated fields onto the struct"
- **`Update` compares against the struct, not the row**: it "compares each value against the model's current field and skips the query, `Updating` hook, and `Updated` event when nothing changed". Writing a value from an old copy that already holds it does nothing and returns `nil`; reload the model first (or lock it, see `data-transactions-use-the-callback-ctx`) when it may have changed since it was read
- **Tested on go.laravel.com v0.5.0** (PostgreSQL 18): `Save` on a struct holding only the ID, owner and new title set `body` to NULL, `votes` to 0, `status` to `""` and `published` to false; `Save` on a copy loaded before another request's `Increment(.., 5)` put `votes` back to 0; `Update` with only `title` kept the other columns; another user's vote on a draft got `403`; through `Routes`, a guest's vote got `401` and the eleventh vote in a minute got `429`

## Incorrect

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type UpdatePost struct {
	Title string `json:"title"`
}

func (f *UpdatePost) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Title, rule.Required, rule.Max(255)))
}

// ❌ The new struct holds only three fields, so Save sets body, votes, status and
// published back to their zero values
func Update(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.UpdatePost(&post)); err != nil {
		return web.Fail(err)
	}
	form, err := r.Validate[UpdatePost]()
	if err != nil {
		return web.Fail(err)
	}

	changed := models.Post{ID: post.ID, UserID: post.UserID, Title: form.Title}
	if err := model.Save(r, &changed); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Correct

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/middleware"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type UpdatePost struct {
	Title string `json:"title"`
}

func (f *UpdatePost) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Title, rule.Required, rule.Max(255)))
}

// ✅ Only the title (and updated_at) is written
func Update(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.UpdatePost(&post)); err != nil {
		return web.Fail(err)
	}
	form, err := r.Validate[UpdatePost]()
	if err != nil {
		return web.Fail(err)
	}

	if err := model.Update(r, &post, db.Values{"title": form.Title}); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

// ✅ Counters change in SQL (votes = votes + 1), so concurrent votes are all kept; only posts
// the user may see take votes
func Vote(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}
	if err := model.Increment(r, &post, "votes", 1); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

// ✅ Only logged-in users vote, and not without limit
func Routes(route *routing.Router) {
	route.Post("/posts/{post}/vote", Vote).Middleware(auth.Authenticate{}, middleware.ThrottlePerMinute(10).WithBucket("votes"))
}
```

`models.ViewPost` is the app's copy of the `ViewPost` policy from `auth-guest-abilities`. `Increment` is atomic but not exactly once: after a dropped connection it can add twice (`data-side-effects-after-commit`), so a vote that must count once per user is a row with a unique (`user_id`, `post_id`) index.

## Why

- **A form changes only its own fields**: columns it does not send keep their values
- **Concurrent writers do not undo each other**: each request writes only its own columns, and counters change in SQL
- **Use `Save` only on a model you just loaded and changed in the same request**, when every column is meant to be written

Reference: `<docs>/models.md` (Updating models, Saving every column, Incrementing a column) · Internal: `http-partial-updates`, `data-transactions-use-the-callback-ctx`
