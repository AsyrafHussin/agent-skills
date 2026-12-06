---
title: Set a Lock Timeout in Migrations That Change Busy Tables
impact: CRITICAL
impactDescription: Prevents a migration stuck behind one long transaction from blocking every read and write of the table
tags: laravel-go, postgresql, migrations, lock-timeout, deploy, locking
---

## Set a Lock Timeout in Migrations That Change Busy Tables

**Impact: CRITICAL (Prevents a migration stuck behind one long transaction from blocking every read and write of the table)**

## Why It Matters

- **Adding a column needs the table's strongest lock**, even when it finishes at once. To get it, the migration waits for every open transaction that has touched the table, including one that read it a while ago and is still open (a slow report, a stuck job, a console session)
- **While that lock request waits, later reads and writes queue behind it**: in the test a plain `select` waited for the migration, so a change that takes milliseconds turns into an outage as long as the oldest open transaction
- **A lock timeout makes the migration give up waiting instead**: `set local lock_timeout` in the migration applies to the migration's transaction only ("Laravel runs each migration and its entry in the `migrations` table in a single transaction, which the migration's `ctx` carries"). The migration fails, nothing is applied ("On PostgreSQL and SQLite, a failed migration rolls back cleanly without leaving partial schema changes behind, so you can fix the migration and run `migrate` again"), and the deploy can retry it later
- **Tested on go.laravel.com v0.2.0 on PostgreSQL 18**: with another transaction that had read `posts` and stayed open for 3 seconds, the Incorrect migration waited for it, and a plain `select` on `posts` started 100 ms after the migration waited about 2.9 seconds (the test asserts at least 2.5). With the Correct migration, `migrate` failed after about 1 second with `canceling statement due to lock timeout` (`db.FailureOf` is `db.LockTimeout`), the same `select` waited about 1 second (until the migration gave up instead of 2.9), the column was not added and `migrate:status` still listed the migration as pending; the next `migrate`, with no open transaction, applied it. While the Incorrect migration waited, `pg_blocking_pids` on its session returned the session holding the open transaction

## Incorrect

```go
package migrations

import (
	"context"

	"go.laravel.com/schema"
)

// ❌ Waits as long as any open transaction on posts lasts, and every query on posts waits behind it
func addSubtitleToPosts(ctx context.Context) error {
	return schema.Alter(ctx, "posts", func(table *schema.Blueprint) {
		table.String("subtitle").Nullable()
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

// ✅ Gives up after one second of waiting for the lock; the deploy runs migrate again later
func addSubtitleToPosts(ctx context.Context) error {
	if _, err := db.Exec(ctx, "set local lock_timeout = '1s'"); err != nil {
		return err
	}

	return schema.Alter(ctx, "posts", func(table *schema.Blueprint) {
		table.String("subtitle").Nullable()
	})
}
```

## Why

- **It bounds each lock wait of the migration's own statements, nothing more**: in the test, a query that queued behind the migration waited about as long as the timeout. A migration that takes several locks waits up to the timeout for each, the timeout does not limit how long a lock is held once taken, and it does not cover `migrate`'s own migration lock, which is taken before the migration runs. Keep each migration on a busy table short
- **`set local` ends with the migration's transaction**, so it does not leak to other code on the pooled connection
- **Find the blocker** while the migration waits: `select pid, pg_blocking_pids(pid) as blocked_by, query from pg_stat_activity where cardinality(pg_blocking_pids(pid)) > 0` lists each waiting session and the sessions it waits for (active or idle in a transaction). Keep application transactions short (`lock-skip-locked-to-claim-work`)

Reference: `<docs>/migrations.md` (Migration structure, Running migrations, Checking which migrations have run) · `<docs>/database.md` (Handling errors) · lab tests `TestMigrateSetLockTimeout` · Internal: `index-online-without-transaction`, `migrate-avoid-table-rewrites`
