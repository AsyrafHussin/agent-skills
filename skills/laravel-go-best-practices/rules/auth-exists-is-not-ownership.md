---
title: model.Exists Proves a Row Exists, Not That the User Owns It
impact: CRITICAL
impactDescription: Prevents bulk actions on IDs that belong to other users or tenants
tags: laravel-go, authorization, validation, exists, bulk-actions, tenancy
---

## model.Exists Proves a Row Exists, Not That the User Owns It

**Impact: CRITICAL (Prevents bulk actions on IDs that belong to other users or tenants)**

## Why It Matters

- **`Exists` checks the whole table**: "`model.Exists` checks that some row of a model's table has the submitted value, such as the ID of a category the user picked". Another user's post ID exists, so it passes
- **A handler that then acts on the IDs acts on other users' rows**: a bulk delete, archive or export with `rule.Each(model.Exists[models.Post]())` and `WhereIn("id", form.IDs)` works on any ID a client sends
- **Limit the rule to the user's rows**: "`Where` limits a `Unique` or `Exists` rule to the rows whose column holds a value". The user comes from the request, so use the `Rules(r *web.Request)` form ("When a condition needs a route parameter, build the rules from the request")
- **And limit the write**: the rule gives a clear `422`; the `user_id` condition on the query is what guarantees nothing else changes, even if the rule is edited later
- **Tested on go.laravel.com v0.1.0**: Alice's bulk delete with Bob's post ID returned `204` and deleted it with the plain `Exists` rule; with the scoped rule it returned `422` and Bob's post stayed

## Incorrect

```go
package bulkposts

import (
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type DestroyPosts struct {
	IDs []int64 `json:"ids"`
}

func (f *DestroyPosts) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.IDs, rule.Required, rule.Max(50), rule.Each(model.Exists[models.Post]())),
	)
}

// ❌ Any existing post ID passes, and the delete is not limited to the user's posts
func Destroy(r *web.Request) *web.Response {
	form, err := r.Validate[DestroyPosts]()
	if err != nil {
		return web.Fail(err)
	}
	if _, err := model.Query[models.Post]().WhereIn("id", form.IDs).Delete(r); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Correct

```go
package bulkposts

import (
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type DestroyPosts struct {
	IDs []int64 `json:"ids"`
}

func (f *DestroyPosts) Rules(r *web.Request) (validation.Rules, error) {
	user := models.CurrentUser(r)

	return validation.For(f,
		rule.Field(&f.IDs, rule.Required, rule.Max(50),
			rule.Each(model.Exists[models.Post]().Where("user_id", user.ID))),
	), nil
}

// ✅ Only the user's own IDs validate, and the delete is limited to the user's posts too
func Destroy(r *web.Request) *web.Response {
	form, err := r.Validate[DestroyPosts]()
	if err != nil {
		return web.Fail(err)
	}
	user := models.CurrentUser(r)
	if _, err := model.Query[models.Post]().WhereEq("user_id", user.ID).WhereIn("id", form.IDs).Delete(r); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

The route sits behind `auth.Authenticate`, so `models.CurrentUser(r)` is never nil here.

## Why

- **IDs from the client are claims, not facts**: the server decides which rows the user may touch
- **Validation is not authorization**: the `Exists` rule only tells the user which IDs are wrong; the query's own condition is the authorization

Reference: `<docs>/validation.md` (Database records, Filtering rows, Validating lists) · Internal: `auth-scope-nested-routes`, `data-bulk-writes-skip-hooks`
