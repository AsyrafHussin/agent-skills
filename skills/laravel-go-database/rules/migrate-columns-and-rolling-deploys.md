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
- **A model names its columns in the SQL it writes**: on v0.3.0 a model query selects each mapped column (`select "posts"."id", "posts"."title", ...`), so a model that still has a field for a dropped column fails every query that loads rows (`Find`, `First`, `Get`) with `column posts.legacy does not exist`
- **So remove the field first, drop the column in a later deploy**: a model without the field reads a table that still has the column, because "Mapping ignores extra columns"
- **Adding a column no longer fails cached reads outside transactions**: model queries name their columns, and on v0.3.0 the PostgreSQL driver runs a statement once more when PostgreSQL refuses, with `cached plan must not change result type`, the statement the connection prepared before the change, and the connection is not in a transaction (source `db/postgres/postgres.go`, type `replanning`). Inside a transaction it does not, and the first `select *` after the change fails with `cached plan must not change result type` and fails the transaction; `TransactionWithAttempts` does not retry that error. Name the columns (`Select`, or a model query) in code that runs in transactions on tables that get new columns. This is only about cached statements: the `alter table` still waits for and blocks other queries on the table (`migrate-set-lock-timeout`)
- **A query that names a dropped column fails until its SQL changes**, like the old model above
- **Tested on go.laravel.com v0.3.0 on PostgreSQL 18**: after the Incorrect migration (and after the Correct deploy 2 migration, with the old model still in use), each of four reads with the old model (with `Legacy`) failed with `column posts.legacy does not exist` (SQLSTATE 42703); the Correct model read the table before and after the drop. After adding a nullable column (with `DB_MAX_CONNECTIONS=2`), `model.Find`, a `select * from posts` with `db.Select` and a `Select("id", "title")` query, all run before the change, gave no error in twelve reads outside a transaction. The same `select *` inside `db.Transaction` failed with `cached plan must not change result type` (SQLSTATE 0A000), and so did it inside `TransactionWithAttempts` with 3 attempts; `model.Find` inside a transaction did not fail. The `Select("id", "title")` query kept working after `title` changed from `varchar(255)` to `text`, and failed on every run with `column "title" does not exist` after `title` was dropped. On v0.2.0 model queries read `select "posts".*`, so after a column was added, a model query that loaded rows and was cached on a connection failed once there

## Incorrect

```go
package migrations

import (
	"context"

	"go.laravel.com/schema"
)

// ❌ Shipped in the same deploy that removes Legacy from the model: the old build,
// still serving while this runs, fails every model query that loads posts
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

- **No build ever maps a column that is gone**, so a rolling or slow deploy serves no errors from reads of the dropped column
- **Renames follow the same steps**: add the new column, write both, backfill (`migrate-avoid-table-rewrites`), read the new one, stop writing the old one, then drop it. `RenameColumn` in one deploy breaks the old build the same way
- **Set a lock timeout on the drop** (`migrate-set-lock-timeout`), as on any schema change to a busy table
- **A CI check can catch half of this**: a third-party tool such as [laravel-model-sync](https://github.com/hclabsco/laravel-model-sync) runs after `migrate` and fails when a model in the scanned package still maps a column the table lacks (`column posts.legacy does not exist` before any request). It scans `./models` by default, so point `--models` at the package that holds the models; a model outside that package is not checked. It does not see the previous build still serving, so the two-deploy order above still applies

Reference: `<docs>/database.md` (Mapping rows to structs) · `<docs>/migrations.md` (Running migrations in production) · `<docs>/schema.md` (Renaming and dropping columns) · source `db/postgres/postgres.go` · lab tests `TestMigrateColumnsAndRollingDeploys` · Internal: `migrate-avoid-table-rewrites`, `migrate-set-lock-timeout`
