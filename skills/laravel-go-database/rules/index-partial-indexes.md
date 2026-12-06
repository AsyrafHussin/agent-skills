---
title: Use a Partial Index When Queries Only Read a Small Subset of Rows
impact: MEDIUM
impactDescription: Prevents indexes many times larger than the rows the queries read through them
tags: laravel-go, postgresql, indexes, partial-index, migrations
---

## Use a Partial Index When Queries Only Read a Small Subset of Rows

**Impact: MEDIUM (Prevents indexes many times larger than the rows the queries read through them)**

## Why It Matters

- **Some lists only ever show a small slice of a table**: published posts, unpaid invoices, exports not yet started. A full index on `(status, created_at)` holds an entry for every row, including the drafts and archived rows no query reads through it, and each inserted row adds an entry
- **PostgreSQL indexes only the rows a `where` clause keeps**: the docs show one for posts with a publish date: `create index posts_published_at_index on posts (published_at) where published_at is not null`. The schema builder's index methods take only column names, so write it with `db.Exec` in a migration (and check `db.From(ctx).Dialect()` when the app also runs on MySQL or MariaDB, which "have no partial indexes")
- **The query must imply the index's condition, as the planner sees it**: an index `where status = 'published'` can serve `status = 'published'`, not `status = 'draft'`. With the value bound (`WhereEq("status", "published")` sends `$1`), only a plan made for that value can use it; a generic prepared plan cannot. For a fixed condition, write it as SQL with no input (`WhereRaw("status = 'published'")`); keep values that come from input bound
- **Tested on go.laravel.com v0.2.0 on PostgreSQL 18** (200,000 posts, 10% published): the full index `(status, created_at)` was 6,610,944 bytes and the partial index 466,944 bytes. With the value bound (`WhereEq("status", "published")`), the partial index served each of 10 runs in a row with `DB_MAX_CONNECTIONS=2`, but not a run with `plan_cache_mode = force_generic_plan`; the Correct query (`WhereRaw("status = 'published'")`) used it in both cases. The same query for `"draft"` ran as a `Seq Scan`. A unique index `on subs (email) where deleted_at is null` accepted two deleted rows and one live row with the same email, and refused a second live row (`db.IsUniqueViolation`)

## Incorrect

```go
package migrations

import (
	"context"

	"go.laravel.com/schema"
)

// ❌ Every draft and archived post gets an index entry that the published feed never reads
func indexPublishedPosts(ctx context.Context) error {
	return schema.Alter(ctx, "posts", func(table *schema.Blueprint) {
		table.Index("status", "created_at")
	})
}
```

## Correct

```go
package migrations

import (
	"context"

	"go.laravel.com/db"
)

// ✅ Only published posts are in the index
func indexPublishedPosts(ctx context.Context) error {
	_, err := db.Exec(ctx, "create index posts_published_created_at_index on posts (created_at) where status = 'published'")

	return err
}
```

```go
package feed

import (
	"context"

	"go.laravel.com/model"

	"app/models"
)

// ✅ The condition is the index's where clause, written as fixed SQL (no input), so the
// planner can match it even in a generic plan that does not see bound values
func Published(ctx context.Context) ([]models.Post, error) {
	return model.Query[models.Post]().
		WhereRaw("status = 'published'").
		Latest("created_at").
		Limit(20).
		Get(ctx)
}
```

## Why

- **A smaller index**: 14 times smaller in the test, and rows outside the condition add no entry
- **Uniqueness for a subset** works the same way: `create unique index .. where deleted_at is null` allows one live row per value while keeping deleted ones
- **Keep the condition in the index and the query identical**, and check the plan with `diag-explain-the-built-query` after changing either

Reference: `<docs>/migrations.md` (Supporting several databases) · `<docs>/schema.md` (Creating indexes) · lab tests `TestIndexPartialIndexes` · Internal: `diag-explain-the-built-query`, `index-online-without-transaction`
