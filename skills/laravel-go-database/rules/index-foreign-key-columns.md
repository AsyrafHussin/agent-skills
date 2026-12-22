---
title: Index Every Foreign Key Column Yourself
impact: CRITICAL
impactDescription: Prevents full table scans on every lookup by parent and on every cascade from the parent
tags: laravel-go, postgresql, indexes, foreign-keys, migrations
---

## Index Every Foreign Key Column Yourself

**Impact: CRITICAL (Prevents full table scans on every lookup by parent and on every cascade from the parent)**

## Why It Matters

- **A foreign key is a check, not an index**: "A foreign key makes the database check that a row's key refers to a row that exists". `ForeignID("post_id").Constrained()` adds the column and the constraint; on PostgreSQL neither creates an index on `post_id`
- **Most queries on a child table start from its parent**: a post's comments, a user's orders, and the rows a `CascadeOnDelete` must find when the parent goes. Without an index each of these reads the whole child table
- **One composite index serves both**: "An index lets the database find rows without reading the whole table". An index that starts with the foreign key column (`post_id`, then the column the list is sorted by) serves the foreign key lookups and the listing; see `index-composite-column-order` for the column order
- **Tested on go.laravel.com v0.5.0 on PostgreSQL 18**: after the Incorrect migration, `pg_indexes` listed only `comments_pkey`, and with 200,000 comments `where post_id = $1 order by created_at desc limit 20` ran as a `Seq Scan` (parallel, two processes) that removed 199,800 rows by filter, and deleting one post added one sequential scan of `comments` (the cascade) in `pg_stat_user_tables`. After the Correct migration the same query ran as an `Index Scan Backward` on `comments_post_id_created_at_index` and removed none, and the delete added one index scan and no sequential scan

## Incorrect

```go
package migrations

import (
	"context"

	"go.laravel.com/schema"
)

// ❌ Constrained adds the foreign key, not an index: listing a post's comments, and
// deleting a post (the cascade), read the whole comments table
func createCommentsTable(ctx context.Context) error {
	return schema.Create(ctx, "comments", func(table *schema.Blueprint) {
		table.ID()
		table.ForeignID("post_id").Constrained().CascadeOnDelete()
		table.Text("body")
		table.Timestamps()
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

// ✅ An index that starts with post_id serves the foreign key and the post's comment list
func createCommentsTable(ctx context.Context) error {
	return schema.Create(ctx, "comments", func(table *schema.Blueprint) {
		table.ID()
		table.ForeignID("post_id").Constrained().CascadeOnDelete()
		table.Text("body")
		table.Timestamps()

		table.Index("post_id", "created_at")
	})
}
```

## Why

- **Lookups by parent can read only that parent's rows**, however large the child table grows (the planner still chooses; check the plan)
- **Deleting a parent can find the children through the index**, as the cascade did in the test
- **Check existing tables** with `schema.Indexes(ctx, "comments")` or `select indexdef from pg_indexes where tablename = 'comments'`, and build a missing index on a live table without blocking writes (`index-online-without-transaction`)

Reference: `<docs>/schema.md` (Foreign keys, Creating indexes, Inspecting the schema) · lab tests `TestIndexForeignKeyColumns` · Internal: `index-composite-column-order`, `index-online-without-transaction`
