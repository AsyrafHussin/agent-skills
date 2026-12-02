---
title: Use validation.Sometimes So a PATCH Does Not Clear What It Leaves Out
impact: HIGH
impactDescription: Prevents partial updates that set every field the client did not send to NULL
tags: laravel-go, validation, patch, sometimes, partial-update, inertia
---

## Use validation.Sometimes So a PATCH Does Not Clear What It Leaves Out

**Impact: HIGH (Prevents partial updates that set every field the client did not send to NULL)**

## Why It Matters

- **A pointer cannot tell "left out" from "sent null"**: "A pointer can't tell a field the request left out from one it sent empty. An HTML form sends every field, so that's usually fine. A JSON `PATCH` request, or an Inertia form that sends only what changed, leaves out the fields the user didn't touch"
- **So writing the pointer clears the column**: a PATCH that sends only `title` leaves `Body` nil, and `db.Values{"body": form.Body}` stores NULL. The user changed one field and lost another
- **`Sometimes` knows which fields were sent**: "When the request leaves a field out, its `Present` is `false`, and validation skips all of its rules, `rule.Required` included". "You may pass `Sometimes` fields directly into `db.Values`: Laravel writes the fields the request sent and leaves out the ones it didn't"
- **`Required` on a `Sometimes` field means "not empty, if sent"**, so a client can still not blank the title
- **Tested on go.laravel.com v0.1.0**: a PATCH with only `title` set `body` to NULL through `*string` fields, and kept it through `validation.Sometimes`; a PATCH with `"body": null` cleared it through `Sometimes`

## Incorrect

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type PatchPost struct {
	Title *string `json:"title"`
	Body  *string `json:"body"`
}

func (f *PatchPost) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Title, rule.Max(255)),
		rule.Field(&f.Body, rule.Max(5000)),
	)
}

// ❌ A PATCH without "body" stores NULL in body
func Patch(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.UpdatePost(&post)); err != nil {
		return web.Fail(err)
	}
	form, err := r.Validate[PatchPost]()
	if err != nil {
		return web.Fail(err)
	}

	values := db.Values{"body": form.Body}
	if form.Title != nil {
		values["title"] = *form.Title
	}
	if err := model.Update(r, &post, values); err != nil {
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
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type PatchPost struct {
	Title validation.Sometimes[string]  `json:"title"`
	Body  validation.Sometimes[*string] `json:"body"`
}

func (f *PatchPost) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Title, rule.Required, rule.Max(255)),
		rule.Field(&f.Body, rule.Max(5000)),
	)
}

// ✅ Only the fields the request sent are written; "body": null still clears body
func Patch(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.UpdatePost(&post)); err != nil {
		return web.Fail(err)
	}
	form, err := r.Validate[PatchPost]()
	if err != nil {
		return web.Fail(err)
	}

	if err := model.Update(r, &post, db.Values{"title": form.Title, "body": form.Body}); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Why

- **The client changes only what it sends**, which is what PATCH and Inertia's partial forms mean
- **Plain fields are still right for a full HTML form**, which always sends every field; `Sometimes` is for requests that may leave fields out

Reference: `<docs>/validation.md` (Fields a request may leave out) · `<docs>/models.md` (Updating only the fields a request sends) · Internal: `data-update-not-save`
