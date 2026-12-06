---
title: Drop a Column Only After No Running Code Reads It
impact: HIGH
impactDescription: Prevents 500s from servers still running the previous build when a migration drops or adds columns
tags: laravel-go, postgresql, migrations, deploy, drop-column, prepared-statements
---

## Drop a Column Only After No Running Code Reads It

**Impact: HIGH (Prevents 500s from servers still running the previous build when a migration drops or adds columns)**

## Why It Matters

- **During a deploy, the previous build keeps serving**: the migration runs once ("When you deploy to several servers, run `migrate` from a single server or deploy step"), while servers and queue workers on the old binary still answer requests until they restart
- **A model with a field for a dropped column fails every read of all columns**: model queries read every column (`select "posts".*`), and "When a model or a query builder query reads every column, a field without a column is an error too"
- **So remove the field first, drop the column in a later deploy**: a model without the field reads a table that still has the column, because "Mapping ignores extra columns"
- **A change to the columns a cached statement returns costs one error per statement and connection on PostgreSQL**: the pgx driver underneath caches prepared statements on each pooled connection, and the first run of such a statement after the change fails with `cached plan must not change result type`; in pgx's default mode the next run prepares the statement again against the new columns, and works if the SQL and the Go struct still fit them. A `select "posts".*` returns every column, so adding or dropping any column affects it, including the new build's model after a drop. In the test, a query naming its columns kept working when another column was added, failed once when a column it selects changed type, and failed on every run once a column it selects was dropped, until its SQL changed. If one failed request per cached statement and connection is not acceptable, `default_query_exec_mode=describe_exec` (or `exec`) in `DATABASE_URL` turns that cache off; measure query latency before and after
- **Tested on go.laravel.com v0.2.0 on PostgreSQL 18**: after the Incorrect migration, each of four reads with the old model (with `Legacy`) failed: the first with `cached plan must not change result type` (SQLSTATE 0A000), and the others, like a query the connection had not run before, with `db: posts has no column legacy for OldPost.Legacy`. The Correct model read the table both before and after the drop. After adding a nullable column (with `DB_MAX_CONNECTIONS=2`), the first of four `model.Find` calls that had run before the change failed with SQLSTATE 0A000 and the next three succeeded; a query naming its columns with `Select` did not fail, and failed once (SQLSTATE 0A000) after `title` changed from `varchar(255)` to `text`. After `title` was dropped it failed on every run with `column "title" does not exist`. After the drop, the Correct model's `model.Find`, warmed before the drop, failed once with SQLSTATE 0A000 and then succeeded. With `?default_query_exec_mode=describe_exec`, `exec` or `simple_protocol` no read failed (and decimals and times still read back); with `cache_describe` the first read failed with `bind message has 9 result formats but query has 10 columns`

## Incorrect

```go
package migrations

import (
	"context"

	"go.laravel.com/schema"
)

// ❌ Shipped in the same deploy that removes Legacy from the model: the old build,
// still serving while this runs, fails every read of posts
func dropPostsLegacy(ctx context.Context) error {
	return schema.Alter(ctx, "posts", func(table *schema.Blueprint) {
		table.DropColumn("legacy")
	})
}
```

## Correct

```go
package models

import "time"

// ✅ Deploy 1: the model no longer has a Legacy field, and no code writes the column
// (it must be nullable or have a default). The column stays in the table
type Post struct {
	ID        int64     `json:"id"`
	Title     string    `json:"title"`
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

// ✅ Deploy 2, once every server and worker runs deploy 1's build: drop the column
func dropPostsLegacy(ctx context.Context) error {
	return schema.Alter(ctx, "posts", func(table *schema.Blueprint) {
		table.DropColumn("legacy")
	})
}
```

## Why

- **No build ever maps a column that is gone**, so a rolling or slow deploy serves no struct-mapping errors; the cached-statement errors above can still happen once per affected statement and connection unless the exec mode is changed
- **Renames follow the same steps**: add the new column, write both, backfill (`migrate-avoid-table-rewrites`), read the new one, stop writing the old one, then drop it. `RenameColumn` in one deploy breaks the old build the same way
- **Set a lock timeout on the drop** (`migrate-set-lock-timeout`), as on any schema change to a busy table

Reference: `<docs>/database.md` (Mapping rows to structs, Driver options) · `<docs>/migrations.md` (Running migrations in production) · `<docs>/schema.md` (Renaming and dropping columns) · lab tests `TestMigrateColumnsAndRollingDeploys` · Internal: `migrate-avoid-table-rewrites`, `migrate-set-lock-timeout`
