---
title: Allow-List Column Names Taken From the Request
impact: HIGH
impactDescription: Prevents ?fields= and ?sort= from reading or sorting by private columns, such as password hashes
tags: laravel-go, audit, queries, columns, sorting, data-exposure
---

## Allow-List Column Names Taken From the Request

**Impact: HIGH (Prevents ?fields= and ?sort= from reading or sorting by private columns, such as password hashes)**

## Why It Matters

- **Risk**: Column and table names are not an injection point. `Dialect.Quote` in `db/dialect.go` quotes each part of a name and doubles any quote inside it, and the docs say "Although Laravel quotes every table and column name to prevent SQL injection, passing untrusted request input as a column name can still expose columns users shouldn't be able to read or sort by". `Select` also accepts `column as alias`, so a request that picks the column names can pick any column of the table and give it the name of a field the response already sends
- **Impact**: On a `db.Table` query (no model), any column can be read: `?fields[]=password as name` puts the password hash in the `Name` field of a struct that only has `ID` and `Name`. Sorting by a private column (`is_admin`, a balance) reveals its order. On a model query, an unknown column panics into a `500` (laravel-go-best-practices, `data-sort-allowlist`)
- **How to find it**: `grep -rnE '\.(Select|OrderBy|OrderByDesc|OrderByDirection|Latest|Oldest|GroupBy|WhereColumn)\(' --include=*.go .` and report the calls whose column arguments are variables you can trace to the request (`r.Query`, `r.Validate`, `r.Bind`). Check `Pluck`, `Value` and the column argument of `Where` the same way. Report it as data exposure, not SQL injection
- **Tested on go.laravel.com v0.1.0** (SQLite): against the Incorrect handler, `?fields[]=id&fields[]=password as name` returned `200` with the user's bcrypt hash as `name`, and `?sort=name" desc, (select 1) --` returned `500` with `no such column` (the whole value was quoted as one name, nothing ran). Against the Correct handler both returned `200` with the name `Taylor`

## Incorrect

```go
package members

import (
	"go.laravel.com/db"
	"go.laravel.com/web"
)

type DirectoryQuery struct {
	Fields []string `json:"fields"`
	Sort   string   `json:"sort"`
}

type Member struct {
	ID   int64  `json:"id"`
	Name string `json:"name"`
}

// ❌ Column names come from the URL: ?fields=password as name fills Name with the password hash
func Index(r *web.Request) *web.Response {
	q, err := r.Query[DirectoryQuery]()
	if err != nil {
		return web.Fail(err)
	}
	if len(q.Fields) == 0 {
		q.Fields = []string{"id", "name"}
	}
	if q.Sort == "" {
		q.Sort = "name"
	}

	members, err := db.Table("users").Select(q.Fields...).OrderBy(q.Sort).OrderBy("id").Get[Member](r)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(members)
}
```

## Correct

```go
package members

import (
	"go.laravel.com/db"
	"go.laravel.com/web"
)

// The names a client may sort by, and the column each one means
var sortable = map[string]string{
	"name":   "name",
	"joined": "created_at",
}

type DirectoryQuery struct {
	Sort string `json:"sort"`
}

type Member struct {
	ID   int64  `json:"id"`
	Name string `json:"name"`
}

// ✅ The code names every column; the URL only picks a key of sortable
func Index(r *web.Request) *web.Response {
	q, err := r.Query[DirectoryQuery]()
	if err != nil {
		return web.Fail(err)
	}
	column, ok := sortable[q.Sort]
	if !ok {
		column = "name"
	}

	members, err := db.Table("users").Select("id", "name").OrderBy(column).OrderBy("id").Get[Member](r)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(members)
}
```

## Why

- **The request picks a key, the code picks the column**: an unknown `?sort=` falls back to `name`, and no request can name `password`
- **The selected columns are fixed in code**, so no alias can move a private column into the response
- **`id` breaks ties**, so pages stay stable when names repeat

Reference: `<docs>/queries.md` (Select statements, Ordering, grouping, limit, and offset) · Internal: `input-raw-sql`, `data-serialize-models`, `laravel-go-best-practices`
