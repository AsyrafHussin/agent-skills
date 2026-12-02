---
title: Allow-List Sort Columns and Parse the Direction
impact: HIGH
impactDescription: Prevents panics that return 500 on an unknown column, and sorting by columns users should not see
tags: laravel-go, queries, sorting, orderby, allowlist, request-input
---

## Allow-List Sort Columns and Parse the Direction

**Impact: HIGH (Prevents panics that return 500 on an unknown column, and sorting by columns users should not see)**

## Why It Matters

- **An unknown column panics**: "Laravel validates every column name against the model's schema when you build the query and panics immediately on a typo". With `?sort=` passed straight to `OrderBy`, any request with a made-up column of the model is a `500`, and the panic message lists every column of the model
- **A real column is not a safe column**: "passing untrusted request input as a column name can still expose columns users shouldn't be able to read or sort by". Sorting by a private column leaks its order (who is an admin, whose balance is highest)
- **The docs' rule**: "Because an unknown column panics, always validate user-supplied column names (such as sort parameters) against an allow-list before passing them to a query clause"
- **The direction has a parser**: "parse it with `db.ParseDirection` and pass it to `OrderByDirection`. It accepts `asc` and `desc` in any case, and anything else is an error that responds with a `400`"
- **Tested on go.laravel.com v0.1.0**: `OrderBy` with `?sort=password` on posts returned `500` (panic `model: Post has no column "password"`), and `?sort=user_id` was accepted; with the allow-list, `?sort=password` returned `200`, `?direction=up` returned `400` and `?direction=ASC` was accepted

## Incorrect

```go
package posts

import (
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type ListQuery struct {
	Sort string `json:"sort"`
}

type PostRow struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}

// ❌ Any column name from the URL reaches OrderBy: unknown ones panic, private ones are sortable
func Index(r *web.Request) *web.Response {
	q, err := r.Query[ListQuery]()
	if err != nil {
		return web.Fail(err)
	}

	posts, err := model.Query[models.Post]().WhereEq("published", true).OrderBy(q.Sort).OrderBy("id").Get(r)
	if err != nil {
		return web.Fail(err)
	}

	rows := make([]PostRow, 0, len(posts))
	for _, post := range posts {
		rows = append(rows, PostRow{ID: post.ID, Title: post.Title})
	}

	return web.JSON(rows)
}
```

## Correct

```go
package posts

import (
	"slices"

	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

var sortable = []string{"title", "votes", "created_at"}

type ListQuery struct {
	Sort      string `json:"sort"`
	Direction string `json:"direction"`
}

type PostRow struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}

// ✅ Only listed columns are used; a bad direction is a 400; id breaks ties
func Index(r *web.Request) *web.Response {
	q, err := r.Query[ListQuery]()
	if err != nil {
		return web.Fail(err)
	}

	column := "created_at"
	if slices.Contains(sortable, q.Sort) {
		column = q.Sort
	}
	direction := db.Desc
	if q.Direction != "" {
		if direction, err = db.ParseDirection(q.Direction); err != nil {
			return web.Fail(err)
		}
	}

	posts, err := model.Query[models.Post]().WhereEq("published", true).OrderByDirection(column, direction).OrderBy("id").Get(r)
	if err != nil {
		return web.Fail(err)
	}

	rows := make([]PostRow, 0, len(posts))
	for _, post := range posts {
		rows = append(rows, PostRow{ID: post.ID, Title: post.Title})
	}

	return web.JSON(rows)
}
```

## Why

- **No request can crash the page or sort by a hidden column**
- **The tie-breaker keeps the order stable** when many rows share a value, which pagination needs (`data-pagination-keep-filters`)

Reference: `<docs>/models.md` (Filtering models) · `<docs>/queries.md` (Select statements, Ordering, grouping, limit, and offset) · Internal: `data-pagination-keep-filters`
