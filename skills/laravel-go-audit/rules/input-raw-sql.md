---
title: Never Build Raw SQL From Request Input
impact: CRITICAL
impactDescription: Prevents SQL injection through WhereRaw, db.Raw, db.Unprepared and raw queries built with fmt.Sprintf or +
tags: laravel-go, audit, sql-injection, queries, raw-sql
---

## Never Build Raw SQL From Request Input

**Impact: CRITICAL (Prevents SQL injection through WhereRaw, db.Raw, db.Unprepared and raw queries built with fmt.Sprintf or +)**

## Why It Matters

- **Risk**: Values are safe by default: "Laravel binds each value as a query parameter, so a value can never inject SQL." The raw methods (`SelectRaw`, `WhereRaw`, `OrWhereRaw`, `HavingRaw`, `OrderByRaw`, `db.Raw`) and the raw query functions (`Select`, `SelectInto`, `SelectOne`, `SelectOneInto`, `SelectSets`, `Exec` and `Unprepared`, both as `db.` functions and as methods on a `*db.DB`; `db.Cursor` as a function only; plus the `database/sql` methods `ExecContext`, `QueryContext`, `QueryRowContext` and `PrepareContext` on a `*db.DB`) take their SQL as a plain Go `string`. The docs say "Laravel embeds a raw expression's SQL in the query verbatim". `db.Unprepared` is the worst place for input: it runs "multiple statements separated by semicolons without preparing them or binding values", and the docs warn "Never interpolate user input into `db.Unprepared`." Nothing stops `fmt.Sprintf` or `+` from putting request input in that string, and `go vet` does not flag it
- **Impact**: The attacker's SQL runs with the app's database user. `WhereRaw` puts its SQL in parentheses, but a `)` in the input closes them, so the condition can return every row or answer yes-or-no questions about any table
- **How to find it**: `grep -rnE 'Raw\(|\b(Select|SelectInto|SelectOne|SelectOneInto|SelectSets|Cursor|Exec|Unprepared|ExecContext|QueryContext|QueryRowContext|PrepareContext)(\[[^]]*\])?\(' --include=*.go .` (it matches calls on `db.`, on a connection from `db.From` and on a transaction) and read the SQL argument of each call; `.Select(` on the query builder takes column names (`input-sort-and-column-names`). Report it when that string is built with `fmt.Sprintf`, `+` or `strings.Join` from a value you can trace to `r.Query`, `r.Validate`, `r.Bind`, `r.PathValue`, a header, or a column a user wrote. A `?` with the value passed as an argument is safe; do not report it
- **Tested on go.laravel.com v0.4.0** (SQLite): against the Incorrect handler, `?q=%') or (1=1 or title like '` returned another user's unpublished post with the published one, and `?q=') and ((select email from users where id = 2) like 'v` returned the published post when that user's email started with `v` and `[]` for `x`; `?q='` returned `500`. Against the Correct handler (`WhereContains`) all of these, and `?q=%`, returned `200` with `[]`, and `?q=Hello` and `?q=hello` still found the post

## Incorrect

```go
package posts

import (
	"fmt"

	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type SearchQuery struct {
	Search string `json:"q"`
}

type PostRow struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}

// ❌ ?q= is pasted into the SQL of WhereRaw
func Search(r *web.Request) *web.Response {
	q, err := r.Query[SearchQuery]()
	if err != nil {
		return web.Fail(err)
	}

	posts, err := model.Query[models.Post]().
		WhereEq("published", true).
		WhereRaw(fmt.Sprintf("title like '%%%s%%'", q.Search)).
		OrderBy("id").
		Get(r)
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
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type SearchQuery struct {
	Search string `json:"q"`
}

type PostRow struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}

// ✅ The search text is a bound value, never part of the SQL
func Search(r *web.Request) *web.Response {
	q, err := r.Query[SearchQuery]()
	if err != nil {
		return web.Fail(err)
	}

	posts, err := model.Query[models.Post]().
		WhereEq("published", true).
		WhereContains("title", q.Search).
		OrderBy("id").
		Get(r)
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

- **The search text is a bound value**: `WhereContains` sends it as a parameter, so quotes and parentheses in it are only text. It "treats `%` and `_` literally", so a user's `%` cannot widen the search either
- **Raw methods are fine with placeholders**: the docs' own example, `WhereRaw("score * ? > ?", multiplier, minimum)`, binds both values. Only report raw SQL whose text depends on input
- **When the SQL itself must vary** (a column, a direction, a table), choose it from constants in code, never from the request (`input-sort-and-column-names`)

Reference: `<docs>/queries.md` (Raw expressions, Conditions) · `<docs>/database.md` (Running queries) · Internal: `input-sort-and-column-names`, `audit-prove-with-tests`
