---
title: Find Models Sent Whole to Users Who Should See Only Part of Them
impact: HIGH
impactDescription: Finds JSON and pages that send other users' emails, flags and private columns to the browser
tags: laravel-go, audit, serialization, json, data-exposure, models
---

## Find Models Sent Whole to Users Who Should See Only Part of Them

**Impact: HIGH (Finds JSON and pages that send other users' emails, flags and private columns to the browser)**

## Why It Matters

- **Risk**: "Models serialize directly to JSON when returned from `web.JSON` or passed as Inertia props using standard `json` struct tags". Every field without `json:"-"` is sent, including columns added after the handler was written and every relationship loaded with `With`. The worst place is a list of other users: a search box, an @mention lookup, a comment list with authors, a team page
- **Impact**: Emails, admin flags, verification dates and internal columns of every user the endpoint returns
- **How to find it**:
  - `grep -rn 'web.JSON(' handlers/` and `grep -rn 'inertia.Props{' handlers/`: for each value, is it a model, a slice of models (`model.Query[...]...Get`), or a struct that embeds one?
  - `grep -rnE 'With(Where|Required|RequiredWhere)?\("' handlers/`: a loaded relationship is serialized with its parent, including the filtered eager loads added in v0.4.0
  - Read `models/*.go`: every field whose `json` tag is not `-` is public wherever the model is sent
  - Rank by who receives it: a model of the signed-in user sent to that user is usually fine; other users' models are the finding
- **Tested on go.laravel.com v0.5.0**: with the Incorrect handler, Alice's `GET /mentions?q=bob` returned Bobby's `email`, `is_admin: true`, `email_verified_at` and `subscribed`, but not `password` or `remember_token` (tagged `json:"-"`). With the Correct handler the body was exactly `[{"id":…,"name":"Bobby Admin"}]`. A `crypt.Encrypted` field without `json:"-"` made `web.JSON` fail with `500`, and the secret was not in the body

## Incorrect

```go
package mentions

import (
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

type Search struct {
	Q string `json:"q"`
}

// ❌ The @mention box gets every matching user's email, is_admin and email_verified_at
func Index(r *web.Request) *web.Response {
	search, err := r.Query[Search]()
	if err != nil {
		return web.Fail(err)
	}
	users, err := model.Query[models.User]().WhereLike("name", search.Q+"%", false).Limit(10).Get(r)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(users)
}

func Routes(route *routing.Router) {
	route.Middleware(auth.Authenticate{}).Get("/mentions", Index)
}
```

## Correct

```go
package mentions

import (
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

type Search struct {
	Q string `json:"q"`
}

type Mention struct {
	ID   int64  `json:"id"`
	Name string `json:"name"`
}

// ✅ Only the two fields the box shows, whatever columns users gain later
func Index(r *web.Request) *web.Response {
	search, err := r.Query[Search]()
	if err != nil {
		return web.Fail(err)
	}
	users, err := model.Query[models.User]().WhereLike("name", search.Q+"%", false).Limit(10).Get(r)
	if err != nil {
		return web.Fail(err)
	}
	mentions := make([]Mention, 0, len(users))
	for _, user := range users {
		mentions = append(mentions, Mention{ID: user.ID, Name: user.Name})
	}

	return web.JSON(mentions)
}

func Routes(route *routing.Router) {
	route.Middleware(auth.Authenticate{}).Get("/mentions", Index)
}
```

## Why

- **A response struct is an allow-list**: a column the struct does not name is never sent, whatever the model gains later
- **Not a finding**: fields tagged `json:"-"`, and `crypt.Encrypted` fields, which fail to encode rather than leak
- **Severity**: other users' emails or flags is High; a non-personal column is Medium (`audit-verdicts`)

Reference: `<docs>/models.md` (Serializing models) · `<docs>/encryption.md` · Internal: `data-inertia-props`, `audit-verdicts`
