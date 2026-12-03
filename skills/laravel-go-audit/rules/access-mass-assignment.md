---
title: Find Request Input Bound Straight Into a Model
impact: CRITICAL
impactDescription: Finds handlers where a client sets columns the form never offered, such as votes, status or the record's owner
tags: laravel-go, audit, mass-assignment, bind, validate, models
---

## Find Request Input Bound Straight Into a Model

**Impact: CRITICAL (Finds handlers where a client sets columns the form never offered, such as votes, status or the record's owner)**

## Why It Matters

- **Risk**: Go has no fillable list. `r.Bind` and `r.Validate` fill every field whose `json` tag matches a key in the body, so binding into a model makes every tagged column input. The docs: "When creating models from request input, a client can submit fields your form never rendered" and "Never validate request input directly into a model struct, as that would allow clients to populate sensitive columns such as `votes` or `is_admin`"
- **Binding onto a loaded model is worse**: `r.BindInto(&post)` after `model.FromRoute` also takes `id` from the body, so the `model.Save` that follows writes the row the client named, after the policy checked a different one
- **Impact**: Users publish without review, inflate counters, make themselves admins, or take over another user's record
- **How to find it**:
  - `grep -rnE 'r\.(Bind|Validate)\[models\.' handlers/` and `grep -rnE 'r\.(BindInto|ValidateInto)\(&' handlers/` (then check whether the target is a model)
  - `grep -rn 'json.NewDecoder(r.Body)\|json.Unmarshal' handlers/` decoding into models
  - For each hit, list the model's fields with a `json` tag other than `-`: each one is settable
- **Tested on go.laravel.com v0.1.0**: with the Incorrect `Store`, a `POST` with `votes: 9000`, `published: true` and `status: "approved"` returned `200` and the row held those values, and `r.Validate[models.Post]()` filled `votes` and `published` the same way. With the Correct form the row had `votes` 0, `published` false and `status` `draft`. `BindInto` on Alice's loaded post, with a body that set `id` to Bob's post and `user_id` to Alice, returned `204` and rewrote Bob's post with those values (title `Taken`). `BindInto` sets every field the body leaves out to its zero value, so without `id` the ID became zero and `model.Save` returned `500`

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

// ❌ Every json-tagged field of the model is input: votes, status and published included
func Store(r *web.Request) *web.Response {
	post, err := r.Bind[models.Post]()
	if err != nil {
		return web.Fail(err)
	}
	post.UserID = models.CurrentUser(r).ID
	if err := model.Create(r, &post); err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]int64{"id": post.ID})
}

func Routes(route *routing.Router) {
	route.Middleware(auth.Authenticate{}).Post("/posts", Store)
}
```

## Correct

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type NewPost struct {
	Title string `json:"title"`
	Body  string `json:"body"`
}

func (f *NewPost) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Title, rule.Required, rule.Max(255)),
		rule.Field(&f.Body, rule.Required, rule.Max(5000)),
	)
}

// ✅ The form names the fields a user may set; the server sets the rest
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[NewPost]()
	if err != nil {
		return web.Fail(err)
	}
	post := models.Post{UserID: models.CurrentUser(r).ID, Title: form.Title, Body: &form.Body}
	if err := model.Create(r, &post); err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]int64{"id": post.ID})
}

func Routes(route *routing.Router) {
	route.Middleware(auth.Authenticate{}).Post("/posts", Store)
}
```

## Why

- **The form is the allow-list**: a column the form does not name cannot be set, whatever the client sends or the model gains later
- **The server sets ownership**: `UserID` comes from `models.CurrentUser(r)`, never from input
- **Not a finding**: a field tagged `json:"-"` (the starter's `Password` and `RememberToken`) is never bound, and `Bind` reads only the body, so a query string parameter does not fill a field (both tested; see `audit-recon`)

Reference: `<docs>/models.md` (Taking values from a form, Updating only the fields a request sends) · `<docs>/validation.md` · Internal: `access-authorize-records`, `audit-recon`
