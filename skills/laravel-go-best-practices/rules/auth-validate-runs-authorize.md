---
title: A Form's Authorize Method Runs Only Through r.Validate
impact: CRITICAL
impactDescription: Prevents handlers that bind an authorized form and let any logged-in user change any record
tags: laravel-go, authorization, validation, bind, forms, policies
---

## A Form's Authorize Method Runs Only Through r.Validate

**Impact: CRITICAL (Prevents handlers that bind an authorized form and let any logged-in user change any record)**

## Why It Matters

- **A form may carry its own authorization**: "A form type can authorize the incoming request itself, so every handler that validates the form checks the same ability and doesn't need to call `auth.Authorize`". "`r.Validate` calls `Authorize` for the current user before it validates the input"
- **`r.Bind` does not**: `Bind` "decodes the request's body input ... into a new value of type T" and never calls `Authorize` (in the source, `BindInto` only binds). The docs offer `Bind` "When you don't need validation rules", so a handler switched from `Validate` to `Bind`, or written with `Bind` from the start, silently drops the check that lives on the form
- **Nothing warns you**: the form still compiles, the handler still works for the owner, and only a request from another user shows the hole
- **Tested on go.laravel.com v0.1.0**: with a form whose `Authorize` checks the update policy, a non-owner got `204` and changed the title through `r.Bind`, and `403` through `r.Validate`

## Incorrect

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type RenamePost struct {
	Title string `json:"title"`
}

func (RenamePost) Authorize(r *web.Request) error {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return err
	}
	return auth.Authorize(r, models.UpdatePost(&post))
}

// ❌ Bind never calls Authorize: any logged-in user renames any post
func Update(r *web.Request) *web.Response {
	form, err := r.Bind[RenamePost]()
	if err != nil {
		return web.Fail(err)
	}
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := model.Update(r, &post, db.Values{"title": form.Title}); err != nil {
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

type RenamePost struct {
	Title string `json:"title"`
}

func (RenamePost) Authorize(r *web.Request) error {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return err
	}
	return auth.Authorize(r, models.UpdatePost(&post))
}

func (f *RenamePost) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Title, rule.Required, rule.Max(255)))
}

// ✅ Validate runs Authorize first, so a non-owner gets 403 before the input is read or anything is written
func Update(r *web.Request) *web.Response {
	form, err := r.Validate[RenamePost]()
	if err != nil {
		return web.Fail(err)
	}
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := model.Update(r, &post, db.Values{"title": form.Title}); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Why

- **The check on the form runs every time the form is used**
- **When a handler must use `r.Bind`** (no rules at all), call `auth.Authorize` in the handler, as the policy check is then the handler's job
- **Review rule**: search for `r.Bind[` and `BindInto(`; for each, confirm the type has no `Authorize` method, or that the handler authorizes itself

Reference: `<docs>/authorization.md` (Authorizing a form) · `<docs>/validation.md` (Authorization and rules from the request, Authorizing the request) · `<docs>/requests.md` (Retrieving input) · Internal: `auth-scope-nested-routes`
