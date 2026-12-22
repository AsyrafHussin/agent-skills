---
title: Order Composite Index Columns by How the Query Uses Them
impact: HIGH
impactDescription: Prevents indexes that exist but make the database read several times more of the index than the rows it returns
tags: laravel-go, postgresql, indexes, composite-index, explain
---

## Order Composite Index Columns by How the Query Uses Them

**Impact: HIGH (Prevents indexes that exist but make the database read several times more of the index than the rows it returns)**

## Why It Matters

- **Column order is part of the index**: `table.Index("user_id", "published_at")` and `table.Index("published_at", "user_id")` are different indexes. A B-tree index is sorted by its first column, then by the second within each value of the first, so it finds rows fast when the query fixes the leading columns
- **Put equality columns first, then the range or sort column**: for `WhereEq("status", ..)` with a `created_at` range, or `WhereEq("user_id", ..)` with `Latest("created_at")`, the index `(status, created_at)` or `(user_id, created_at)` holds the matching rows next to each other, already in order. With the range column first, the index holds those rows spread through the range, and the scan reads more of it (measured below). Treat this as a rule of thumb and check the plan: PostgreSQL 18 can also skip through a leading column with few distinct values
- **A query on only the second column of an index often cannot use it well**: an index on `(user_id, created_at)` also serves `WhereEq("user_id", ..)` alone, but in the test below a filter on `created_at` alone read the whole table. PostgreSQL 18's skip scan can use such an index when the leading column has few distinct values, so measure before relying on it
- **Tested on go.laravel.com v0.5.0 on PostgreSQL 18** (200,000 posts, 274 a day in `created_at` order, 1,000 users, `ANALYZE`d; blocks are `shared hit` plus `read`): for `WhereEq("status", "published")` with a one-month `created_at` range (822 rows), the index `(created_at, status)` touched 151 blocks at the index scan and `(status, created_at)` 7. For `WhereEq("user_id", 42).Latest("created_at").Limit(20)`, the plan with `(created_at, user_id)` touched 100 blocks and with `(user_id, created_at)` 23. All four plans used the index; only the amount read differed. A one-day `created_at` range with only `(user_id, created_at)` present ran as a `Seq Scan` (2,525 blocks); with its own `created_at` index it touched 9. With an index on `(status, created_at)` instead (`status` has 3 values), the same range ran as a `Bitmap Index Scan` on it (PostgreSQL 18 skip scan, 7 index searches) that touched 27 blocks

## Incorrect

```go
package migrations

import (
	"context"

	"go.laravel.com/schema"
)

// ❌ The range and sort column comes first, so each query walks every entry in the
// date range (or from the newest post down) and checks status or user_id on each
func indexPosts(ctx context.Context) error {
	return schema.Alter(ctx, "posts", func(table *schema.Blueprint) {
		table.Index("created_at", "status")
		table.Index("created_at", "user_id")
	})
}
```

## Correct

```go
package migrations

import (
	"context"

	"go.laravel.com/schema"
)

// ✅ Equality columns first, then the range or sort column
func indexPosts(ctx context.Context) error {
	return schema.Alter(ctx, "posts", func(table *schema.Blueprint) {
		table.Index("status", "created_at")
		table.Index("user_id", "created_at")
	})
}
```

## Why

- **The rows a query wants sit together in the index**, so it reads close to the number of rows it returns
- **One index can also serve the foreign key**: `(user_id, created_at)` starts with `user_id` (`index-foreign-key-columns`)
- **Check with `EXPLAIN (ANALYZE, BUFFERS)`** on the query the code builds (`diag-explain-the-built-query`): compare the blocks a scan node touched (hit plus read) with the rows it returned. On a live table, build the new index concurrently (`index-online-without-transaction`), then drop the old one

Reference: `<docs>/schema.md` (Creating indexes) · `<docs>/queries.md` (Ordering, grouping, limit, and offset) · lab tests `TestIndexCompositeColumnOrder` · Internal: `index-foreign-key-columns`, `diag-explain-the-built-query`, `index-online-without-transaction`
