---
title: Tag Long Text Fields fulltext and Give Them a Full-Text Index
impact: HIGH
impactDescription: Prevents search boxes that read every row with ilike '%terms%' on each keystroke
tags: laravel-go, postgresql, search, full-text, gin, like
---

## Tag Long Text Fields fulltext and Give Them a Full-Text Index

**Impact: HIGH (Prevents search boxes that read every row with ilike '%terms%' on each keystroke)**

## Why It Matters

- **The `database` search engine turns `text` into a substring match**: "On the `database` engine, `text` runs a case-insensitive substring `like` match (`%terms%`)", which on PostgreSQL is `ilike` with a leading `%`. No B-tree index can serve it, and "A `like` condition gets slow on large text columns and can't rank its matches"
- **`fulltext` uses PostgreSQL's full-text search and its index**: "`fulltext` runs a word-based full-text search ranked by relevance, which fits long text like bios or article bodies", and "A `fulltext` field requires a full-text index on PostgreSQL, MySQL, and MariaDB. Create it in a migration with `table.FullText`". The fulltext fields of a model are searched together, so the index must list the same columns in the same order
- **A model can mix `text` and `fulltext` fields**: on v0.4.0 the engine runs the two kinds as separate key queries joined by `union` ("Unioning the filtered keys lets each branch use its own indexes", a comment in the source file `search/query.go`), so the planner can pick an index for each part separately. In the lab below the full-text part used its index and the `text` part ran as a `Seq Scan` (a trigram index on the `text` column could change that; check the plan on your data).
- **`prefix` did not use a plain index on PostgreSQL 18**: the docs say "`prefix` runs a prefix `like` match (`terms%`) that can use a standard index", but on PostgreSQL the engine writes `ilike`, and a B-tree index on the column was not used for it in the test below
- **Tested on go.laravel.com v0.4.0 on PostgreSQL 18** (200,000 posts, database collation `en_US.UTF-8`): searching `postgres` with the Incorrect model wrote `(("posts"."title" ilike $1 escape $2) or ("posts"."body" ilike $3 escape $4))` and ran as a `Seq Scan`; with the Correct model and migration it ran as a `Bitmap Index Scan` on `posts_title_body_fulltext` and returned the 200 matching posts (the SQL orders them by `ts_rank` descending). A model with `Title` tagged `text` and `Body` tagged `fulltext` wrote `where "posts"."id" in ((select "posts"."id" .. ilike ..) union (select "posts"."id" .. @@ plainto_tsquery(..)))`, and its plan had a `Bitmap Index Scan` on a full-text index on `body` and a `Seq Scan` of `posts` filtered by the `ilike`. A `prefix`-tagged title with a B-tree index on `title` ran as a `Seq Scan`

## Incorrect

```go
package models

import "time"

// ❌ search:"text" is ilike '%terms%' on each field: every post is read for every search
type Post struct {
	ID        int64     `json:"id"`
	Title     string    `json:"title" search:"text"`
	Body      string    `json:"body" search:"text"`
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}
```

## Correct

```go
package models

import "time"

// ✅ Both fields are searched together with full-text search, ranked by relevance. Register the
// model in bootstrap/app.go: Searchable: []any{models.Post{}}
type Post struct {
	ID        int64     `json:"id"`
	Title     string    `json:"title" search:"fulltext"`
	Body      string    `json:"body" search:"fulltext"`
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}
```

```go
package migrations

import (
	"context"

	"go.laravel.com/schema"
)

// ✅ One full-text index on the same columns, in the same order as the model's fields
func addPostsFullTextIndex(ctx context.Context) error {
	return schema.Alter(ctx, "posts", func(table *schema.Blueprint) {
		table.FullText("title", "body")
	})
}
```

## Why

- **Searches can use the index** (the bitmap scan rechecks the candidate rows), and come back ranked
- **Words match by stem**: the docs note that PostgreSQL stems words, so `running` finds `run`. For search-as-you-type on short fields (names, slugs), full-text search does not match partial words; a trigram index (`create extension pg_trgm`, then `create index .. using gin (title gin_trgm_ops)` with `db.Exec`) served `WhereLike("title", "%..%", false)` (`ilike`) with a `Bitmap Index Scan` in the same test. `WhereContains`, new in v0.4.0 for search boxes, treats `%` and `_` in the input literally but writes `lower("title") like lower($1)`, which that index did not serve; a trigram index on the same expression (`using gin (lower(title) gin_trgm_ops)`) did
- **The index and the search must use the same language**: "On PostgreSQL, a full-text index uses the `english` text search configuration by default. To use another configuration, call `.Language("simple")` on the index, and give your full-text search the same language so the search can use the index". Tagged search (`search.Query`) always searched with `english` in the test, so keep its index on the default; for another configuration, query with `WhereFullText(db.FullText{.., Language: "simple"})` on the query builder and give the index the same `.Language`. In the test, a `simple` search against the `english` index ran as a `Seq Scan`. On a live table, build the index without blocking writes (`index-online-without-transaction`)

Reference: `<docs>/search.md` (Introduction, Search tags, Database) · `<docs>/queries.md` (Comparing columns and values, Full-text search) · `<docs>/schema.md` (Creating indexes) · lab tests `TestQueryFulltextSearchNotLike` · Internal: `index-online-without-transaction`, `diag-explain-the-built-query`
