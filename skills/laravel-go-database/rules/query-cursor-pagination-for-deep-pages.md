---
title: Use CursorPaginate for Feeds and Large Tables
impact: HIGH
impactDescription: Prevents deep pages that read and discard every earlier row, and rows shown twice while new rows arrive
tags: laravel-go, postgresql, pagination, cursor, offset, indexes
---

## Use CursorPaginate for Feeds and Large Tables

**Impact: HIGH (Prevents deep pages that read and discard every earlier row, and rows shown twice while new rows arrive)**

## Why It Matters

- **`Paginate` skips rows with `offset`**: "On deep pages, the database still has to read and discard every skipped row, and if new records are inserted while a user is paging through results, rows shift down and may appear twice across adjacent pages". It also "runs a second query that counts every matching row"
- **`CursorPaginate` resumes after the last row**: it encodes "the ordered column values of the page's last row into an opaque `cursor` query parameter, so the next request resumes directly after that row", which "an index on the ordered columns finds directly"
- **Order by a unique combination, and index it**: "Order by a combination of columns that uniquely identifies every row, such as a timestamp followed by the ID", and "Ordered columns can't hold `NULL`". The index `(status, created_at, id)` serves `WhereEq("status", "published").Latest("created_at").Latest("id")`
- **Keep `Paginate` for numbered page links**: "Because a cursor paginator only links to the previous and next pages, use `Paginate` when your page shows numbered page links"
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18** (200,000 posts, 190,000 of them published, index on `(status, created_at, id)`): the Incorrect query for page 10,000 (`limit 15 offset $2`, with 149,985 bound for the offset) had its index scan produce 150,000 rows to return 15; the Correct query (`where ("status" = $1 and "created_at" is not null) and ("created_at" <= $2 and ("created_at" < $3 or ("created_at" = $4 and ("id" < $5)))) .. limit 16`) for the same position, with the values of the row before it, had its index scan produce 16 (one extra to learn whether another page exists). When a post was created between page 1 and page 2, the Incorrect page 2 began with the last post of page 1; the Correct page 2 began with the next post. With every post given the same `created_at`, the Correct query at the same depth discarded about 150,000 rows by filter (149,984) to return its 16. A post with no `created_at`, and the 10,000 drafts, were left out of the Correct feed

## Incorrect

```go
package posts

import (
	"time"

	"go.laravel.com/db"
	"go.laravel.com/web"
)

type PostSummary struct {
	ID        int64     `json:"id"`
	Title     string    `json:"title"`
	CreatedAt time.Time `json:"created_at"`
}

// ❌ offset grows with the page number, a count query runs on every page,
// and new posts push rows onto the next page twice
func Index(r *web.Request) *web.Response {
	posts, err := db.Table("posts").
		Select("id", "title", "created_at").
		WhereEq("status", "published").
		Latest("created_at").
		Latest("id").
		Paginate[PostSummary](r, r.Page(15))
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(posts)
}
```

## Correct

```go
package migrations

import (
	"context"

	"go.laravel.com/schema"
)

// ✅ The index matches the feed's filter and the cursor's order. This builds it in the migration's transaction, for
// a new or idle table; on a busy table build it concurrently (index-online-without-transaction)
func indexPostsStatusCreatedAtID(ctx context.Context) error {
	return schema.Alter(ctx, "posts", func(table *schema.Blueprint) {
		table.Index("status", "created_at", "id")
	})
}
```

```go
package posts

import (
	"time"

	"go.laravel.com/db"
	"go.laravel.com/web"
)

type PostSummary struct {
	ID        int64     `json:"id"`
	Title     string    `json:"title"`
	CreatedAt time.Time `json:"created_at"`
}

// ✅ The public feed lists published posts only, and each page starts right after the
// previous page's last row. The cursor columns cannot hold NULL, and Timestamps() makes
// created_at nullable, so undated posts are left out
func Index(r *web.Request) *web.Response {
	posts, err := db.Table("posts").
		Select("id", "title", "created_at").
		WhereEq("status", "published").
		WhereNotNull("created_at").
		Latest("created_at").
		Latest("id").
		CursorPaginate[PostSummary](r, r.Page(15))
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(posts)
}
```

## Why

- **A deep page costs about what the first one does** when the first order column has few ties: the generated condition bounds `created_at` in the index and filters `id` on the rows that share it, so many rows with the same `created_at` are read and discarded. Order by a column whose values rarely repeat (or by `id` alone when it follows creation order)
- **Rows added while someone scrolls are not shown twice**, and earlier pages do not shift. Rows added ahead of the cursor (newer posts in a newest-first feed) do not appear in the rest of that walk, and a row whose order values change can move across the cursor; order by values that do not change
- **The client follows `next_page_url`**: "`CursorPaginator` encodes `data`, `path`, `per_page`, `next_cursor`, `next_page_url`, `prev_cursor`, and `prev_page_url`". Keep `Paginate` where numbered links are needed; `SimplePaginate` is the offset option for previous and next links only

Reference: `<docs>/pagination.md` (Paginating query results, Cursor pagination, Converting results to JSON) · lab tests `TestQueryCursorPaginationForDeepPages` · Internal: `index-composite-column-order`
