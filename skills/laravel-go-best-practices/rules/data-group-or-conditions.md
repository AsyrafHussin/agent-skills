---
title: Group OrWhere Conditions on Scoped and Related Queries
impact: CRITICAL
impactDescription: Prevents a query scoped to one user from returning other users' rows
tags: laravel-go, queries, relationships, orwhere, wheregroup, tenancy
---

## Group OrWhere Conditions on Scoped and Related Queries

**Impact: CRITICAL (Prevents a query scoped to one user from returning other users' rows)**

## Why It Matters

- **`OrWhere` is joined to everything before it**: "`Where(a).OrWhere(b).Where(c)` evaluates as `a or (b and c)`"
- **On a relationship query that includes its own condition**: "Laravel joins your conditions to the condition that keeps this user's posts with `and`. A condition that you add with `OrWhere` would be joined with `or` instead, and would match other users' posts too. To combine conditions with `or`, put them in a `WhereGroup`"
- **The same happens with any scope you add by hand**: `WhereEq("user_id", user.ID).WhereGt("votes", 100).OrWhereEq("title", "Hello")` reads `(user_id = ? and votes > 100) or title = 'Hello'`, so every user's post titled "Hello" comes back
- **Tested on go.laravel.com v0.5.0** (PostgreSQL 18): `model.Related[models.Post](&alice, "posts").WhereGt("votes", 100).OrWhereEq("title", "Hello")` returned Bob's post titled "Hello"; the same conditions inside `WhereGroup` returned only Alice's posts

## Incorrect

```go
package posts

import (
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type Highlight struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}

// ❌ "this user's posts AND votes > 100" OR "any post titled Hello": other users' posts leak
func Highlights(r *web.Request) *web.Response {
	user := models.CurrentUser(r) // the route is behind auth.Authenticate, so user is not nil

	posts, err := model.Related[models.Post](user, "posts").
		WhereGt("votes", 100).
		OrWhereEq("title", "Hello").
		Get(r)
	if err != nil {
		return web.Fail(err)
	}

	rows := make([]Highlight, 0, len(posts))
	for _, post := range posts {
		rows = append(rows, Highlight{ID: post.ID, Title: post.Title})
	}

	return web.JSON(rows)
}
```

## Correct

```go
package posts

import (
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type Highlight struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}

// ✅ The or-conditions are grouped, so the user scope applies to both
func Highlights(r *web.Request) *web.Response {
	user := models.CurrentUser(r) // the route is behind auth.Authenticate, so user is not nil

	posts, err := model.Related[models.Post](user, "posts").
		WhereGroup(func(q *model.Builder[models.Post]) *model.Builder[models.Post] {
			return q.WhereGt("votes", 100).OrWhereEq("title", "Hello")
		}).
		Get(r)
	if err != nil {
		return web.Fail(err)
	}

	rows := make([]Highlight, 0, len(posts))
	for _, post := range posts {
		rows = append(rows, Highlight{ID: post.ID, Title: post.Title})
	}

	return web.JSON(rows)
}
```

## Why

- **The tenant or owner condition holds for every row returned**
- **Review rule**: on any query that carries a scope (a relationship, a `user_id`, a team, a published flag), every `OrWhere` belongs inside a `WhereGroup`

Reference: `<docs>/queries.md` (Combining conditions) · `<docs>/model-relationships.md` (Querying related models) · Internal: `auth-scope-nested-routes`
