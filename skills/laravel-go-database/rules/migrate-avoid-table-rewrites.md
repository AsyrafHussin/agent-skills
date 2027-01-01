---
title: Add Columns Without Rewriting the Table, and Backfill in Batches
impact: CRITICAL
impactDescription: Prevents migrations that copy a large table while every read and write of it waits
tags: laravel-go, postgresql, migrations, alter-table, backfill, deploy
---

## Add Columns Without Rewriting the Table, and Backfill in Batches

**Impact: CRITICAL (Prevents migrations that copy a large table while every read and write of it waits)**

## Why It Matters

- **Some column changes copy every row while holding the table's strongest lock**: "A change that finishes at once on a new table can block a busy production table for minutes, while the database copies its rows or holds a lock on it"
- **On PostgreSQL 18, adding a column needs no rewrite when its default is a constant or `now()`**, and is a full rewrite when the default must be computed per row (`gen_random_uuid()`). A type change rewrites the table unless the stored values stay as they are, as when a `varchar` is widened or becomes `text` (PostgreSQL's `ALTER TABLE` notes give the exact rule); `integer` to `bigint` rewrites even though every value fits. Separately, PostgreSQL rebuilds an index on the changed column, even without a table rewrite, unless it can tell the new index would be the same (in the test, widening a `varchar` kept its index), and the change holds the table's strong lock for as long as that takes, so set a lock timeout (`migrate-set-lock-timeout`)
- **Backfill computed values in batches instead**: add the column as nullable, then fill it in a migration with `NoTransaction`, because "a large backfill often needs to commit in batches rather than hold one long transaction open". `ChunkByID` pages by key, "so the loop may update or delete the rows it reads", and each batch commits on its own
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18**, reading `pg_relation_filenode('posts')` before and after each change on 200,000 posts: no new file for `Integer("score").Default(0)`, a `.Nullable()` column, `Timestamp("seen_at").UseCurrent()`, `String("title").Length(500).Change()` (from 255) or `Text(..).Change()` of another `varchar(255)` column; a new file (a rewrite) for `UUID("public_id").Default(db.Raw("gen_random_uuid()"))`, `BigInteger("votes").Default(0).Change()` (from `integer`) and `Length(100).Change()` (from 500). The index on the widened `varchar` column kept its file; with each rewrite every index of the table got a new file. On 1,000,000 posts, an insert started 50 ms into the Incorrect migration waited for its whole run: it finished after the migration had recorded itself in `migrations`, its last statement before the commit, in every run (0.8 to 1.6 seconds in two lab runs); with the Correct column migration it finished in under 50 ms (about 1 ms observed), and the Correct backfill filled all 1,000,001 rows with 1,001 `update` statements of up to 1,000 rows each and found none left; with a row left unfilled it returned `1 posts still have no public_id`

## Incorrect

```go
package migrations

import (
	"context"

	"go.laravel.com/db"
	"go.laravel.com/schema"
)

// ❌ A per-row default: PostgreSQL rewrites every post while inserts and reads wait
func addPublicIDToPosts(ctx context.Context) error {
	return schema.Alter(ctx, "posts", func(table *schema.Blueprint) {
		table.UUID("public_id").Default(db.Raw("gen_random_uuid()"))
	})
}
```

## Correct

```go
package migrations

import (
	"context"

	"go.laravel.com/db"
	"go.laravel.com/schema"
)

// ✅ A nullable column is added without touching the rows, giving up after one second
// of waiting for the table's lock (migrate-set-lock-timeout)
func addPublicIDToPosts(ctx context.Context) error {
	if _, err := db.Exec(ctx, "set local lock_timeout = '1s'"); err != nil {
		return err
	}

	return schema.Alter(ctx, "posts", func(table *schema.Blueprint) {
		table.UUID("public_id").Nullable()
	})
}
```

```go
package migrations

import (
	"context"
	"fmt"

	"go.laravel.com/db"
)

// ✅ Registered with NoTransaction, so each batch of 1,000 commits on its own:
//
//	{Name: "2026_12_06_110000_backfill_posts_public_id", Run: backfillPostsPublicID, NoTransaction: true},
//
// It reads and writes on the primary, skips rows already filled (so a failed run can
// start again from the top), and checks that no row is left
func backfillPostsPublicID(ctx context.Context) error {
	type row struct{ ID int64 }

	ctx = db.Writer(ctx)

	pending := db.Table("posts").Select("id").WhereNull("public_id")
	for rows, err := range pending.ChunkByID[row](ctx, 1000, "id") {
		if err != nil {
			return err
		}

		ids := make([]int64, len(rows))
		for i, r := range rows {
			ids[i] = r.ID
		}

		_, err = db.Table("posts").
			WhereIn("id", ids).
			WhereNull("public_id").
			Update(ctx, db.Values{"public_id": db.Raw("gen_random_uuid()")})
		if err != nil {
			return err
		}
	}

	left, err := db.Table("posts").WhereNull("public_id").Count(ctx)
	if err == nil && left > 0 {
		err = fmt.Errorf("%d posts still have no public_id", left)
	}

	return err
}
```

## Why

- **The table stays available**: adding the nullable column changes no rows (it still takes the table's lock for a moment), and each batch of 1,000 rows is one short statement that commits on its own. Paging on the primary matters: a `NoTransaction` migration's reads can go to a lagging replica, which could end the loop early
- **New rows need the value too**: set it when the app creates a row (for a `uuid.UUID` field, `uuid.NewV7()`), deploy that before the backfill, and add `NOT NULL` or a unique index afterwards (`migrate-constraints-not-valid-separately`, `index-online-without-transaction`)
- **For a type change**, add a new column, write both, backfill, switch reads, then drop the old column (`migrate-columns-and-rolling-deploys`); set a lock timeout on each step (`migrate-set-lock-timeout`)

Reference: `<docs>/schema.md` (Changing large tables, Changing columns, Defaults) · `<docs>/migrations.md` (Running a migration without a transaction) · `<docs>/queries.md` (Chunking and streaming) · lab tests `TestMigrateAvoidTableRewrites` · Internal: `migrate-set-lock-timeout`, `migrate-constraints-not-valid-separately`, `migrate-columns-and-rolling-deploys`, `index-online-without-transaction`
