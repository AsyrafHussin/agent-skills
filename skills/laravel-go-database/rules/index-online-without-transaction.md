---
title: Build Indexes on Live Tables Concurrently, Outside migrate on v0.7.0
impact: CRITICAL
impactDescription: Prevents a deploy that blocks every write to a busy table while an index builds, or a migrate that never finishes
tags: laravel-go, postgresql, indexes, migrations, create-index-concurrently, deploy
---

## Build Indexes on Live Tables Concurrently, Outside migrate on v0.7.0

**Impact: CRITICAL (Prevents a deploy that blocks every write to a busy table while an index builds, or a migrate that never finishes)**

## Why It Matters

- **A plain index build blocks writes**: "On PostgreSQL, building an index blocks writes to the table until the index is ready. Call `.Online()` to build the index concurrently, so writes continue"
- **And the migration's transaction holds that lock until the migration ends**: "Laravel runs each migration and its entry in the `migrations` table in a single transaction", so writes wait for the whole migration, not only the build
- **The documented fix, `Online()` with `NoTransaction`, hangs under `migrate` on v0.7.0 with PostgreSQL 18, as on earlier releases** (without `NoTransaction` it fails at once, as below): the docs say to use `.Online()` and "set `NoTransaction` on the migration's entry in `All`". But `migrate` holds its migration lock in a transaction of its own for the whole run (a comment in the source file `db/migrate.go` says that lock transaction stays idle while the migrations run), and a concurrent build waits for that transaction to end, which happens only after the build. Run the concurrent build from a console command before `migrate` instead, and keep a migration that builds the index only where it is missing, so new and test databases get it
- **A failed concurrent build leaves an invalid index behind**: "A failed concurrent build leaves an invalid index behind, so drop it before trying again"
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18**: while the Incorrect migration ran in its transaction on 1,000,000 posts, an insert started once the build was running waited until the migration committed: it finished after the migration had recorded itself in `migrations`, its last statement before the commit, in every run (the wait itself varied: 213 ms to 1.6 seconds in four lab runs). A `NoTransaction` migration calling `table.Index("votes").Online()` (on the empty `posts` table) made `migrate` hang: after 10 seconds it had not finished, and `pg_locks` showed the `create index concurrently` waiting for a `ShareLock` on the virtual transaction of the session that held `pg_advisory_xact_lock`. The same build inside a migration's transaction failed with `CREATE INDEX CONCURRENTLY cannot run inside a transaction block` (SQLSTATE 25001). The Correct command built a valid index on the same 1,000,000 posts while an insert started during the build finished in under 50 ms (under 1 ms in four lab runs), and the Correct migration then built nothing (same `pg_relation_filenode`); on a fresh database the migration built it. A second run of the command left the index untouched. After a cancelled concurrent build left an invalid index with the intended definition, the command replaced it with a valid one. A valid same-name index on `(user_id)`, and an invalid unique one left by a failed unique build, each made the command fail with `already exists with another definition` and stayed in place, and made the migration fail with `needs review`. So did a same-name index on `(user_id) INCLUDE (created_at)`, valid or left invalid by a cancelled build. With the index missing and `APP_ENV=production`, the migration stopped with `is missing: run db:index-posts before migrate`; with `APP_ENV=testing` it built the index. After `migrate:fresh --force` under `APP_ENV=production` stopped at that migration, `db:index-posts` followed by `migrate --force` finished with the index valid; with `DB_MAX_CONNECTIONS=2`, `migrate` ran the registered migration and built the index. With `quote_all_identifiers = on` on every connection (and two connections), `pg_get_indexdef` quoted every name, so the command failed with `already exists with another definition`, `migrate` with `needs review`, and the index stayed as it was. With `search_path` set to a schema holding another `posts` and a same-name index, `Check` still reported the `public` index ready. On a database without `posts` the command did nothing

## Incorrect

```go
package migrations

import (
	"context"

	"go.laravel.com/schema"
)

// ❌ Runs in the migration's transaction: inserts, updates and deletes on posts wait
// until the build ends and the migration commits. Adding .Online() fails inside the
// transaction, and with NoTransaction the migrate run hangs on v0.7.0
func indexPostsUserIDCreatedAt(ctx context.Context) error {
	return schema.Alter(ctx, "posts", func(table *schema.Blueprint) {
		table.Index("user_id", "created_at")
	})
}
```

## Correct

```go
// database/indexes/indexes.go
package indexes

import (
	"context"

	"go.laravel.com/db"
)

// The index the posts feed needs, and its definition as pg_get_indexdef prints it
const (
	PostsUserIDCreatedAt           = "public.posts_user_id_created_at_index"
	PostsUserIDCreatedAtDefinition = "CREATE INDEX posts_user_id_created_at_index ON public.posts USING btree (user_id, created_at)"
)

type Status int

const (
	Missing     Status = iota // no index of that name
	Ready                     // valid, with the expected definition
	FailedBuild               // the expected definition, but invalid: left by a failed concurrent build
	Conflict                  // another index has the name: an operator must look at it
)

// Check compares pg_get_indexdef of the index (name, unique, table, method, key and included
// columns, sort options, predicate; not the tablespace) with the expected text, on the primary.
// It assumes quote_all_identifiers is off, the default: with it on, a ready index is a Conflict
func Check(ctx context.Context, index, definition string) (Status, error) {
	type found struct {
		Valid   bool
		Matches bool
	}
	rows, err := db.Select[found](db.Writer(ctx), checkSQL, definition, index)
	switch {
	case err != nil || len(rows) == 0:
		return Missing, err
	case !rows[0].Matches:
		return Conflict, nil
	case !rows[0].Valid:
		return FailedBuild, nil
	}

	return Ready, nil
}

const checkSQL = `select indisvalid as valid,
	pg_get_indexdef(indexrelid) = ? as matches
	from pg_index
	where indexrelid = to_regclass(?)`
```

```go
package commands

import (
	"context"
	"fmt"

	"go.laravel.com/console"
	"go.laravel.com/db"

	"app/database/indexes"
)

// IndexPosts builds the index without blocking writes. Register it and the migration below:
//
//	commands.All:   &IndexPosts{},
//	migrations.All: {Name: "2026_12_06_090000_index_posts_user_id_created_at", Run: indexPostsUserIDCreatedAt},
//
// On an existing database with posts, deploy runs both on the same DATABASE_URL, from one
// step at a time, the command first:
//
//	./app db:index-posts && ./app migrate --force
type IndexPosts struct{}

func (*IndexPosts) Name() string        { return "db:index-posts" }
func (*IndexPosts) Description() string { return "Build a posts index without blocking writes" }

func (*IndexPosts) Run(ctx context.Context, c *console.Console) error {
	// The build inherits the default connection's statement_timeout; with the maintenance
	// connection of conn-statement-timeout, start from db.Connection(ctx, "maintenance")
	ctx = db.Writer(ctx)
	name, definition := indexes.PostsUserIDCreatedAt, indexes.PostsUserIDCreatedAtDefinition

	table, err := db.SelectOne[*string](ctx, "select to_regclass('public.posts')::text")
	if err != nil {
		return err
	}
	if table == nil {
		c.Info("posts does not exist yet: nothing to build")
		return nil
	}

	status, err := indexes.Check(ctx, name, definition)
	switch {
	case err != nil:
		return err
	case status == indexes.Ready:
		return nil
	case status == indexes.Conflict:
		return fmt.Errorf("%s already exists with another definition: review it before deploying", name)
	case status == indexes.FailedBuild:
		if _, err := db.Exec(ctx, "drop index concurrently "+name); err != nil {
			return err
		}
	}

	if _, err := db.Exec(ctx, "create index concurrently posts_user_id_created_at_index on public.posts (user_id, created_at)"); err != nil {
		return err
	}
	if status, err = indexes.Check(ctx, name, definition); err == nil && status != indexes.Ready {
		err = fmt.Errorf("%s is not ready after the build", name)
	}

	return err
}
```

```go
package migrations

import (
	"context"
	"fmt"

	"go.laravel.com/config"
	"go.laravel.com/schema"

	"app/database/indexes"
)

// ✅ Elsewhere db:index-posts has built the index before migrate. A plain build blocks
// writes to posts, so this migration makes one only in local and test databases
func indexPostsUserIDCreatedAt(ctx context.Context) error {
	status, err := indexes.Check(ctx, indexes.PostsUserIDCreatedAt, indexes.PostsUserIDCreatedAtDefinition)
	switch {
	case err != nil || status == indexes.Ready:
		return err
	case status != indexes.Missing:
		return fmt.Errorf("%s needs review: run db:index-posts", indexes.PostsUserIDCreatedAt)
	}

	if env := config.From(ctx).App.Env; env != config.Local && env != config.Testing {
		return fmt.Errorf("%s is missing: run db:index-posts before migrate", indexes.PostsUserIDCreatedAt)
	}

	return schema.Alter(ctx, "public.posts", func(table *schema.Blueprint) {
		table.Index("user_id", "created_at").Name("posts_user_id_created_at_index")
	})
}
```

## Why

- **Writes continue while the index builds**, and outside local and test databases `migrate` never builds the index itself: it finds it ready, or stops and asks for `db:index-posts`. A new database just runs `migrate` (the framework can create a missing database, see Creating a missing database in the migration docs): in local and test databases that builds the index; in production that run stops at this migration with `is missing: run db:index-posts before migrate`, and after checking that this is the error, run the command and `migrate` again
- **The command can run on every deploy**: it does nothing before the table exists or when the index is ready, rebuilds only an invalid index with the intended definition (a failed earlier build), and never drops a valid index: a same-name index with another definition or on another table stops the deploy for review. It reads the catalog on the primary (`db.Writer`), and names the table and the index with their schema, so neither a lagging replica nor the `search_path` changes what it finds. When the index changes, copy the new definition from `pg_get_indexdef` of the index built in a test database. Run it from one deploy step at a time, like `migrate`. If the app sets a `statement_timeout` for every connection, run the build on a connection without one (`conn-statement-timeout`): a build cancelled by the timeout leaves an invalid index, which the next run replaces
- **Small or new tables do not need this**: an index created in the same migration as its table, or on a table no request writes to yet, can be built in the migration. Set a lock timeout for the other schema changes (`migrate-set-lock-timeout`). Check `docs/upgrade.md` of later releases for a change to the migration lock before going back to `Online()` in a migration

Reference: `<docs>/schema.md` (Changing large tables, Inspecting the schema) · `<docs>/migrations.md` (Migration structure, Running a migration without a transaction, Creating a missing database, Running migrations in production) · `<docs>/console.md` (Writing commands, Registering commands) · the hang: source `db/migrate.go` (the migration lock) and lab tests `TestIndexOnlineWithoutTransaction`, `TestOnlineMigrationHangsUnderMigrate` · Internal: `migrate-set-lock-timeout`, `index-composite-column-order`
