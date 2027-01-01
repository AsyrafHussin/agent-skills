# Laravel for Go Database - Complete Guide

**Version:** 1.4.0
**Laravel for Go:** 0.7.x (tested 0.7.0)
**Go:** 1.27+
**PostgreSQL:** 18 (tested 18.7)
**Organization:** AsyrafHussin
**Date:** January 2027

## Overview

Database performance and safety for apps built with Laravel for Go (the `go.laravel.com` module) on PostgreSQL. Contains 29 rules across 7 categories. Each rule shows the common version and the version to write. Every Go example compiles against `go.laravel.com` v0.7.0, and each "Tested on go.laravel.com v0.7.0 on PostgreSQL 18" note records what a named test measured.

Laravel for Go is in beta: check APIs against the docs bundled with the installed version (`go list -m -f '{{.Dir}}/docs' go.laravel.com` prints their path), and re-check query plans after an upgrade (the v0.6.0 and v0.7.0 sections of the bundled `docs/upgrade.md`, or the `upgrading-laravel-go` skill a new app ships in `.agents/skills/`). MySQL and MariaDB notes come from the docs and are untested.

## How This Skill Fits

A new app ships a `database-and-models` skill in `.agents/skills/` that describes how models, queries and migrations work. This skill covers what makes them fast and safe on PostgreSQL. It builds on rules in the skills below and links to them; where it touches the same topic (`lock-check-and-write-in-one-statement` and `data-transactions-use-the-callback-ctx`, `conn-cache-forget-after-commit` and `data-side-effects-after-commit`, `query-bulk-inserts-in-one-statement` and `data-bulk-writes-skip-hooks`), the rule here adds the PostgreSQL behaviour, the measurements and the limits, and the other rule stays the reference for the general pattern:

- **laravel-go-best-practices**: N+1 queries and eager loading (`data-eager-load`); transactions and `LockForUpdate` with the callback's `ctx` (`data-transactions-use-the-callback-ctx`); side effects after the commit (`data-side-effects-after-commit`); atomic counters and `model.Update` (`data-update-not-save`); chunking while writing (`data-chunk-by-id-when-writing`); pagination order and links (`data-pagination-keep-filters`); sort allow-lists (`data-sort-allowlist`); writes that skip hooks (`data-bulk-writes-skip-hooks`); nullable columns and aggregates (`data-nullable-columns-and-aggregates`); the cache store (`ops-shared-cache-store`)
- **laravel-go-audit**: SQL injection through raw SQL (`input-raw-sql`) and column names from the request (`input-sort-and-column-names`)
- **laravel-go-testing**: database assertions (`db-assert-the-row-you-changed`), the test transaction and `db.ErrSavepointOpen` (`db-savepoint-open-is-an-app-bug`), factories (`db-factory-for-the-acting-user`)
- Related skills: `laravel-database-optimization` (Laravel on PHP), `laravel-rust-database` (Laravel for Rust)

## Categories

This guide is organized into 7 categories:

1. **Indexes** (CRITICAL) — Foreign key indexes, unique indexes under concurrency, index builds on live tables, composite column order, expression indexes, JSONB containment with GIN, partial indexes
2. **Locking and Concurrency** (CRITICAL) — Check and write in one statement, lock order and retries, SkipLocked work claims
3. **Schema Changes** (CRITICAL) — Lock timeouts, changes without table rewrites and batched backfills, NOT VALID constraints, columns and rolling deploys
4. **Queries** (HIGH) — Date ranges, cursor pagination, aggregates in the database, bulk inserts and upserts, full-text search, Exists instead of Count
5. **Column Types** (HIGH) — Decimal money, timestamps and the session time zone, lengths and enum values that match validation
6. **Connections and Caching** (HIGH) — Pool sizes across processes, statement timeouts, read replicas and stale reads, cache invalidation after the commit
7. **Diagnosing** (MEDIUM) — EXPLAIN (ANALYZE, BUFFERS) of the built SQL, slow-query logging

## Reviewing Database Code

1. **Find the slow and the risky queries first**: the slow-query log (`diag-log-slow-queries`), then plain `EXPLAIN` of each, and `EXPLAIN (ANALYZE, BUFFERS)` on a copy of the data unless the statement has no side effects (`diag-explain-the-built-query`)
2. **Search for these patterns.** A match is a place to read, not a finding

| Search for | What to confirm | Rule |
|---|---|---|
| `ForeignID(` in migrations | An index whose first column is the foreign key | `index-foreign-key-columns` |
| `model.Unique[`, `FirstOrCreate`, `UpdateOrCreate` | A unique index on the lookup columns; `db.IsUniqueViolation` handled after `model.Unique` and an insert (`FirstOrCreate` and `UpdateOrCreate` handle it themselves) | `index-unique-under-concurrency` |
| `table.Index(` / `.Unique(` in `schema.Alter` on large tables; `.Online()`; `NoTransaction` | Built concurrently outside `migrate`, or on a table nothing writes to yet | `index-online-without-transaction` |
| Composite `table.Index(` | Equality columns before range and sort columns | `index-composite-column-order` |
| `WhereLike(` with `false`; `lower(` in `WhereRaw` | An expression or trigram index, or normalized data | `index-expression-indexes` |
| `WhereJSONContains(`, `->` paths in `WhereEq` on big tables; `table.JSON(` | `JSONB`, a GIN index and `WhereJSONContains` on the whole column, with the path in the filter | `index-jsonb-containment` |
| Indexes on status or flag columns where one value is rare | A partial index | `index-partial-indexes` |
| `Find`/`First` then a check then `Update` in a transaction | A conditional single-statement write, or `LockForUpdate` | `lock-check-and-write-in-one-statement` |
| Transactions that update several rows of one table; money transfers | Rows locked in id order and checked; one row per write; `TransactionWithAttempts` at the top | `lock-same-order-and-retry` |
| `WhereNull("started_at")`-style claims by workers | `SkipLocked` in a short transaction | `lock-skip-locked-to-claim-work` |
| `schema.Alter` on tables with traffic | `set local lock_timeout` first | `migrate-set-lock-timeout` |
| `.Default(db.Raw(`, `.Change()` of a type, backfills in one migration | No rewrite; batches with `NoTransaction` | `migrate-avoid-table-rewrites` |
| `table.Check(` on existing tables | `not valid`, then `validate` in another migration | `migrate-constraints-not-valid-separately` |
| `DropColumn(`, `RenameColumn(` | The previous deploy already stopped reading the column | `migrate-columns-and-rolling-deploys` |
| `WhereDate(`, `WhereYear(`, `WhereMonth(`, `WhereToday(` on large tables | A `WhereGe`/`WhereLt` range (check local-day boundaries separately) | `query-ranges-not-date-functions` |
| `Paginate(` on feeds and large lists with only previous and next links | `CursorPaginate` and an index on its order (keep `Paginate` for numbered links) | `query-cursor-pagination-for-deep-pages` |
| `.Get(` followed by a loop that adds or counts | `Sum`, `Count`, `GroupBy` in SQL | `query-aggregate-in-the-database` |
| `model.Create` in a loop; `model.Upsert` or `Insert` with large slices | `InsertMany`, or deduplicated batches sized by bound columns | `query-bulk-inserts-in-one-statement` |
| `search:"text"` / `search:"prefix"` on long text; `WhereLike("%..%")`, `WhereContains(` | `search:"fulltext"` and `table.FullText` on the same columns, or a trigram index on the expression the query compares | `query-fulltext-search-not-like` |
| `Count(ctx)` compared with 0 | `Exists` | `query-exists-not-count` |
| `table.Float(` / `table.Double(`, `float64` for money; `map[numeric.Decimal]` | `Decimal` and `numeric.Decimal`, rounded in code; `Equal` or `Cmp`, and the amount's text as a map key | `types-decimal-for-money` |
| `now()`, `current_timestamp`, `UseCurrent()`; `timezone=` in `DATABASE_URL` | Times bound from Go; no zone in the URL | `types-timestamps-stay-utc` |
| `table.String(` / `.Length(` / `Enum(` columns written from forms | `rule.Max` and `rule.In` that match | `types-string-length-matches-validation` |
| `DB_MAX_CONNECTIONS`, `MaxConnections`, `DB_READ_HOSTS`, worker counts | The total per server under `max_connections` minus reserved slots and other clients | `conn-pool-size-per-process` |
| `DB_READ_HOSTS`, `DB_STICKY=false` | `PreventStaleDatabaseReads`; `db.Writer` where needed | `conn-replicas-and-stale-reads` |
| `cfg.Database.Init` | A `statement_timeout`; behind a transaction-mode pooler, set on the role instead | `conn-statement-timeout` |
| `cache.Forget(` inside `db.Transaction`; cached reads by ID | `db.AfterCommit`; the caller authorized the record | `conn-cache-forget-after-commit` |

3. **Report each finding** with the file and line, what happens (the plan node, the lock wait, the error or the wrong value), the rule, and the fix from the rule's Correct example.

### References

- [Laravel for Go](https://laravel.com/go)
- [Laravel for Go documentation](https://laravel.com/go/docs)
- [laravel/go skeleton](https://github.com/laravel/go)
- [laravel/go-framework](https://github.com/laravel/go-framework)
- [PostgreSQL 18 documentation](https://www.postgresql.org/docs/18/)


---

## Index Every Foreign Key Column Yourself

**Impact: CRITICAL (Prevents full table scans on every lookup by parent and on every cascade from the parent)**

## Why It Matters

- **A foreign key is a check, not an index**: "A foreign key makes the database check that a row's key refers to a row that exists". `ForeignID("post_id").Constrained()` adds the column and the constraint; on PostgreSQL neither creates an index on `post_id`
- **Most queries on a child table start from its parent**: a post's comments, a user's orders, and the rows a `CascadeOnDelete` must find when the parent goes. Without an index each of these reads the whole child table
- **One composite index serves both**: "An index lets the database find rows without reading the whole table". An index that starts with the foreign key column (`post_id`, then the column the list is sorted by) serves the foreign key lookups and the listing; see `index-composite-column-order` for the column order
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18**: after the Incorrect migration, `pg_indexes` listed only `comments_pkey`, and with 200,000 comments `where post_id = $1 order by created_at desc limit 20` ran as a `Parallel Seq Scan` (two processes) that removed 199,800 rows by filter, and deleting one post added one sequential scan of `comments` (the cascade) in `pg_stat_user_tables`. After the Correct migration the same query ran as an `Index Scan Backward` on `comments_post_id_created_at_index` and removed none, and the delete added one index scan and no sequential scan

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


---

## Enforce Uniqueness With a Unique Index, Not Only a Validation Rule

**Impact: CRITICAL (Prevents duplicate accounts, subscriptions and slugs when two requests pass the same check at once)**

## Why It Matters

- **`model.Unique` is a query, not a lock**: it "checks that no row of a model's table already has the submitted value". Two requests with the same email can both run that check before either inserts, and both pass
- **Only the database can refuse the second row**: "An index lets the database find rows without reading the whole table, and a unique index also refuses a second row with the same value". The docs give the same advice for `FirstOrCreate`: "Add a unique index on the lookup columns (`slug` or `email`) so concurrent requests can't insert duplicate rows"
- **Turn the violation into a validation error**: "When a write breaks a unique index (for example, a second account with the same email address), `db.IsUniqueViolation(err)` reports it". Without that check the losing request answers `500`
- **Keep `model.Unique` too**: it gives the usual error message in the common case; the index covers the race
- **Since v0.5.0 one request can also write twice**: when the connection drops while a query runs outside a transaction, Laravel runs it once more on a new connection, and "If the database commits a write before the connection drops, the retry can apply it twice. For example, to prevent duplicate orders, give each order a unique reference and enforce it with a unique index." With only the unique index the retried insert fails with the violation, so the request would answer `422` for the address it has just stored. Inside a transaction there is no retry, so the Correct handler inserts in `db.Transaction`: a drop answers `500`, and the user can submit again (measured below). A drop during the commit leaves the outcome unknown, so a transaction only stops Laravel's own retry. A write that must happen once (an order, a payment) needs a key that stays the same across attempts (a provider id, or a client idempotency key) with a unique index, written so a repeat is a no-op: `InsertOrIgnore`, or `model.FirstOrCreate` with the user in the lookup. Catching `db.IsUniqueViolation` as "already stored" works only outside a transaction (inside one, PostgreSQL aborts it), and the existing row is looked up scoped to the same user
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18**: with a query listener that held each request after its `model.Unique` query until both requests had run theirs, two concurrent requests to the Incorrect handler (a plain index on `email`) both answered `204` and left 2 rows with the same email. With the Correct migration and handler, one answered `204` and the other `422`, 1 row remained (the error came from PostgreSQL with constraint name `subscribers_email_unique`), and a later request with the same email answered `422` with the `email` error. Adding a unique index to the table that already held the 2 duplicates failed with `could not create unique index "subscribers_email_unique"` (SQLSTATE 23505). A 313-character address whose domain held 300 soft hyphens (`example.com` to DNS) passed `rule.Email` and was refused only by `rule.Max(255)`, with `422`. With a lab proxy that dropped the connection after PostgreSQL had run the insert, one request to the Incorrect handler answered `204` and left 2 rows; with the Correct migration and the handler inserting outside a transaction, the retried insert broke `subscribers_email_unique`, the request answered `422` (`That email address is already subscribed.`) and 1 row remained. With the Correct handler (the insert in `db.Transaction`), the same drop answered `500` and left no row, and submitting again answered `204` and stored 1 row; the race above still gave one `204` and one `422` in each of 5 rounds. A drop during the `commit` itself was not tested: the request then answers `500` whether or not the row was stored

## Incorrect

```go
package subscribers

import (
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type Subscribe struct {
	Email string `json:"email" transform:"lowercase"`
}

func (f *Subscribe) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Email, rule.Required, rule.Email, rule.Max(255), model.Unique[models.Subscriber]()))
}

// ❌ The subscribers table has only a plain index on email: two requests can both pass
// model.Unique and both insert
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Subscribe]()
	if err != nil {
		return web.Fail(err)
	}

	subscriber := models.Subscriber{Email: form.Email}
	if err := model.Create(r, &subscriber); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Correct

```go
package migrations

import (
	"context"

	"go.laravel.com/schema"
)

// ✅ The database refuses a second row with the same email
func createSubscribersTable(ctx context.Context) error {
	return schema.Create(ctx, "subscribers", func(table *schema.Blueprint) {
		table.ID()
		table.String("email").Unique()
		table.Timestamps()
	})
}
```

```go
package subscribers

import (
	"context"
	"errors"

	"github.com/jackc/pgx/v5/pgconn"

	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type Subscribe struct {
	Email string `json:"email" transform:"lowercase"`
}

func (f *Subscribe) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Email, rule.Required, rule.Email, rule.Max(255), model.Unique[models.Subscriber]()))
}

// ✅ model.Unique handles the common case; the unique index catches the race, and only a
// violation of that index becomes the email error. The insert runs in a transaction, so a
// dropped connection fails the request instead of running the insert a second time
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Subscribe]()
	if err != nil {
		return web.Fail(err)
	}

	subscriber := models.Subscriber{Email: form.Email}
	err = db.Transaction(r, func(ctx context.Context) error { return model.Create(ctx, &subscriber) })
	if db.IsUniqueViolation(err) && violated(err, "subscribers_email_unique") {
		return web.Invalid("email", "That email address is already subscribed.")
	}
	if err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

// violated reports whether err is PostgreSQL refusing a write because of the named constraint
func violated(err error, constraint string) bool {
	pgErr, ok := errors.AsType[*pgconn.PgError](err)

	return ok && pgErr.ConstraintName == constraint
}
```

## Why

- **Duplicates are impossible as the index compares them**, whichever code path writes the row (a handler, a job, an import). The index compares exact values, so every writer must normalize the same way (here `transform:"lowercase"`), or use a unique index on `lower(email)`
- **The user sees a validation error, not a `500`**, when they lose the race. `rule.Max(255)` matches the `String` column: `rule.Email` checks the domain as DNS spells it, which can be shorter than the text stored
- **The `422` tells the caller the address is already subscribed**: fine for an account sign-up, where users need to know. For a public newsletter form that must not reveal who subscribed, answer the same `204` for a duplicate (drop `model.Unique` and treat the violation as success), and throttle the route (`middleware.ThrottlePerMinute`), since the `api` group has no middleware by default
- **For case-insensitive values that are not normalized on write**, use a unique index on `lower(email)` (`index-expression-indexes`). Adding a unique index to a live table fails if duplicates already exist: find and merge them first

Reference: `<docs>/validation.md` (Database records) · `<docs>/schema.md` (Creating indexes) · `<docs>/database.md` (Handling errors) · `<docs>/models.md` (Finding or creating models) · lab tests `TestIndexUniqueUnderConcurrency`, `TestIndexUniqueLostConnection` · Internal: `index-expression-indexes`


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


---

## Order Composite Index Columns by How the Query Uses Them

**Impact: HIGH (Prevents indexes that exist but make the database read several times more of the index than the rows it returns)**

## Why It Matters

- **Column order is part of the index**: `table.Index("user_id", "published_at")` and `table.Index("published_at", "user_id")` are different indexes. A B-tree index is sorted by its first column, then by the second within each value of the first, so it finds rows fast when the query fixes the leading columns
- **Put equality columns first, then the range or sort column**: for `WhereEq("status", ..)` with a `created_at` range, or `WhereEq("user_id", ..)` with `Latest("created_at")`, the index `(status, created_at)` or `(user_id, created_at)` holds the matching rows next to each other, already in order. With the range column first, the index holds those rows spread through the range, and the scan reads more of it (measured below). Treat this as a rule of thumb and check the plan: PostgreSQL 18 can also skip through a leading column with few distinct values
- **A query on only the second column of an index often cannot use it well**: an index on `(user_id, created_at)` also serves `WhereEq("user_id", ..)` alone, but in the test below a filter on `created_at` alone read the whole table. PostgreSQL 18's skip scan can use such an index when the leading column has few distinct values, so measure before relying on it
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18** (200,000 posts, 274 a day in `created_at` order, 1,000 users, `ANALYZE`d; blocks are `shared hit` plus `read`): for `WhereEq("status", "published")` with a one-month `created_at` range (823 rows), the index `(created_at, status)` touched 124 blocks at the index scan and `(status, created_at)` 7. For `WhereEq("user_id", 42).Latest("created_at").Limit(20)`, the plan with `(created_at, user_id)` touched 97 blocks and with `(user_id, created_at)` 23. All four plans used the index; only the amount read differed. A one-day `created_at` range with only `(user_id, created_at)` present ran as a `Seq Scan` (1,786 blocks); with its own `created_at` index it touched 7. With an index on `(status, created_at)` instead (`status` has 3 values), the same range ran as a `Bitmap Index Scan` on it (PostgreSQL 18 skip scan, 7 index searches) that touched 23 blocks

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


---

## Index the Expression the Query Compares, Such as lower(email)

**Impact: HIGH (Prevents case-insensitive lookups that read the whole table past a unique index, and wildcard matches on login emails)**

## Why It Matters

- **An index serves the column as stored, not a function of it**: a query on `lower(email)` cannot use the index on `email`. The docs say the same of date functions: "These clauses wrap the column in a function, so the database can't use an index on it"
- **`WhereLike` with case ignored is `ilike` on PostgreSQL**: "The `like` operator ignores case on MySQL and SQLite, but not on PostgreSQL", so `WhereLike(.., false)` on a model query writes `"users"."email"::text ilike $1`, which a plain B-tree index does not serve. It is also a pattern match: `%` and `_` in the input are wildcards, so it is not an equality check
- **The schema builder's index methods take column names** (`Index(columns ...string)`): write an expression index with `db.Exec` in a migration, as the docs do for SQL one database needs: "Laravel sends the SQL you pass to `db.Exec` exactly as you wrote it". A unique expression index also stops a second account that differs only in case
- **The query must use the same expression as the index** (PostgreSQL matches the expression, not its spelling): `WhereRaw("lower(email) = lower(?)", email)` matches an index on `lower(email)`
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18** (100,000 users): the Incorrect lookup ran as a `Seq Scan` although `users_email_unique` existed, and the input `user4%`, which is no user's email, returned the user `user4@example.com`. After the Correct migration the lookup ran as an `Index Scan` on `users_email_lower_unique`, `user4%` found no user, `USER42@EXAMPLE.COM` found user 42, and inserting `User42@example.com` failed with `db.IsUniqueViolation` (with only `users_email_unique` it was accepted). `WhereContains("email", "user4%")` matched no user and `WhereContains("email", "R42@EXAMPLE")` matched one, as a `Seq Scan`

## Incorrect

```go
package accounts

import (
	"context"

	"go.laravel.com/model"

	"app/models"
)

// ❌ ilike cannot use the email index, and % or _ in the input match other emails
func FindByEmail(ctx context.Context, email string) (models.User, error) {
	return model.Query[models.User]().WhereLike("email", email, false).First(ctx)
}
```

## Correct

```go
package migrations

import (
	"context"

	"go.laravel.com/db"
)

// ✅ A unique index on lower(email): case-insensitive lookups use it, and an
// address that differs only in case is refused
func indexUsersLowerEmail(ctx context.Context) error {
	_, err := db.Exec(ctx, "create unique index users_email_lower_unique on users (lower(email))")

	return err
}
```

```go
package accounts

import (
	"context"

	"go.laravel.com/model"

	"app/models"
)

// ✅ The condition repeats the indexed expression, and the input is a bound value, not a pattern
func FindByEmail(ctx context.Context, email string) (models.User, error) {
	return model.Query[models.User]().WhereRaw("lower(email) = lower(?)", email).First(ctx)
}
```

## Why

- **The lookup can use the index** instead of reading every user
- **Case-insensitive uniqueness is enforced by the database**, including writes that skip validation
- **`WhereContains` (new in v0.4.0) is no lookup either**: it treats `%` and `_` literally, but it still finds the text anywhere in the column (`lower("users"."email") like lower($1) escape $2` with `%` around the input), and it read every user in the test. Keep it for search boxes
- **When every write lowercases the address** (for example `transform:"lowercase"` on the form field, as in laravel-go-best-practices `auth-login-email-and-throttle`), a plain `WhereEq("email", ..)` and the unique index on `email` are enough; the expression index is for data you cannot normalize. On a live table, build it with `create unique index concurrently` from a console command, as `index-online-without-transaction` shows

Reference: `<docs>/queries.md` (Comparing columns and values, Dates, Raw expressions) · `<docs>/migrations.md` (Supporting several databases) · lab tests `TestIndexExpressionIndexes` · Internal: `index-online-without-transaction`, `index-unique-under-concurrency`


---

## Filter JSONB by Containment on the Whole Column So the GIN Index Is Used

**Impact: HIGH (Prevents JSON filters that read the whole table while a GIN index sits unused)**

## Why It Matters

- **Use `JSONB` and a GIN index for documents you filter by**: "Only PostgreSQL distinguishes `JSONB`", and "To choose an index algorithm, such as `gin` for a PostgreSQL `JSONB` column, call `.Algorithm`". A `JSON` column cannot take that index
- **A GIN index on the column serves containment of the whole document**: `WhereJSONContains("attributes", map[string]string{"color": color})` writes `(("attributes"::jsonb) @> $1 and ("attributes"::jsonb) is not null)` on v0.7.0, which the index can serve. Earlier releases wrapped the operator in `coalesce`, which hid it from the index (the v0.7.0 CHANGELOG: "`WhereJSONContains` can use a GIN index on PostgreSQL")
- **A path in the column name is not served by that index**: `WhereEq("attributes->color", ..)` writes `"attributes"->>'color' = $1`, and `WhereJSONContains("attributes->color", ..)` writes `@>` on `("attributes"::jsonb->'color')`. Both compare a value taken out of the document, not the indexed column, so both read every row
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18** (200,000 products, 2,000 red, a GIN index on `attributes`): the Incorrect query (`WhereEq` on the path) ran as a `Seq Scan`, and so did `WhereJSONContains("attributes->color", "red")`. The Correct query ran as a `Bitmap Index Scan` on `products_attributes_index`. Both returned the same 2,000 rows. Creating a GIN index on a `json` column failed with `data type json has no default operator class for access method "gin"`, and `WhereJSONContains` on a `json` column ran as a `Seq Scan`

## Incorrect

```go
package catalog

import (
	"context"

	"go.laravel.com/db"
)

type Product struct {
	ID   int64
	Name string
}

// ❌ "attributes"->>'color' = $1: the GIN index on attributes is not used
func ByColor(ctx context.Context, color string) ([]Product, error) {
	return db.Table("products").
		Select("id", "name").
		WhereEq("attributes->color", color).
		Get[Product](ctx)
}
```

## Correct

```go
package migrations

import (
	"context"

	"go.laravel.com/schema"
)

// ✅ JSONB, with a GIN index on the whole document, for a table nothing writes to yet.
// On a busy table, split it: a migration that adds only the column, then the index built
// concurrently ("using gin (attributes)") and checked as index-online-without-transaction shows
func addProductAttributes(ctx context.Context) error {
	return schema.Alter(ctx, "products", func(table *schema.Blueprint) {
		table.JSONB("attributes").Default("{}")
		table.Index("attributes").Algorithm("gin")
	})
}
```

```go
package catalog

import (
	"context"

	"go.laravel.com/db"
)

type Product struct {
	ID   int64
	Name string
}

// ✅ Containment of the whole document: ("attributes"::jsonb) @> $1, with the filter bound
func ByColor(ctx context.Context, color string) ([]Product, error) {
	return db.Table("products").
		Select("id", "name").
		WhereJSONContains("attributes", map[string]string{"color": color}).
		Get[Product](ctx)
}
```

## Why

- **Containment queries can use the index**: the bitmap scan finds candidate rows and rechecks them
- **The filter value is never SQL**: it is encoded as JSON and bound, so request input stays safe
- **Filter on the column, not a path**: put the path into the filter document instead (`{"color": ..}`, `{"tags": ["sale"]}`). Keep path comparisons for small tables. Re-check the plan (`diag-explain-the-built-query`) after upgrading the framework, since the SQL it writes may change

Reference: `<docs>/schema.md` (Column types, Creating indexes) · `<docs>/queries.md` (JSON columns) · `CHANGELOG.md` (v0.7.0, Added) · lab tests `TestIndexJSONBContainment` · Internal: `diag-explain-the-built-query`, `index-online-without-transaction`


---

## Use a Partial Index When Queries Only Read a Small Subset of Rows

**Impact: MEDIUM (Prevents indexes many times larger than the rows the queries read through them)**

## Why It Matters

- **Some lists only ever show a small slice of a table**: published posts, unpaid invoices, exports not yet started. A full index on `(status, created_at)` holds an entry for every row, including the drafts and archived rows no query reads through it, and each inserted row adds an entry
- **PostgreSQL indexes only the rows a `where` clause keeps**: the docs show one for posts with a publish date: `create index posts_published_at_index on posts (published_at) where published_at is not null`. The schema builder's index methods take only column names, so write it with `db.Exec` in a migration (and check `db.From(ctx).Dialect()` when the app also runs on MySQL or MariaDB, which "have no partial indexes")
- **The query must imply the index's condition, as the planner sees it**: an index `where status = 'published'` can serve `status = 'published'`, not `status = 'draft'`. With the value bound (`WhereEq("status", "published")` sends `$1`), only a plan made for that value can use it; a generic prepared plan cannot. For a fixed condition, write it as SQL with no input (`WhereRaw("status = 'published'")`); keep values that come from input bound
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18** (200,000 posts, 10% published): the full index `(status, created_at)` was 7,421,952 bytes and the partial index 466,944 bytes. With the value bound (`WhereEq("status", "published")`), the partial index served each of 10 runs in a row with `DB_MAX_CONNECTIONS=2`, but not a run with `plan_cache_mode = force_generic_plan`; the Correct query (`WhereRaw("status = 'published'")`) used it in both cases. The same query for `"draft"` ran as a `Seq Scan`. A unique index `on subs (email) where deleted_at is null` accepted two deleted rows and one live row with the same email, and refused a second live row (`db.IsUniqueViolation`)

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

- **A smaller index**: 16 times smaller in the test, and rows outside the condition add no entry
- **Uniqueness for a subset** works the same way: `create unique index .. where deleted_at is null` allows one live row per value while keeping deleted ones
- **Keep the condition in the index and the query identical**, and check the plan with `diag-explain-the-built-query` after changing either

Reference: `<docs>/migrations.md` (Supporting several databases) · `<docs>/schema.md` (Creating indexes) · lab tests `TestIndexPartialIndexes` · Internal: `diag-explain-the-built-query`, `index-online-without-transaction`


---

## Check and Change a Value in One Statement, or Lock the Row First

**Impact: CRITICAL (Prevents overselling stock, overdrawn balances and double-used coupons when two requests read the same row at once)**

## Why It Matters

- **A transaction alone does not stop two readers**: "When two concurrent requests read and update the same row, like an account balance, one write can silently overwrite the other." On PostgreSQL's default isolation, two transactions can both read `stock = 1`, both pass the check, and both write `stock = 0`: two orders for one item
- **Put the check in the `where` clause of the write**: `WhereGe("stock", 1).Decrement(ctx, "stock", 1)` changes the row only if it still has stock, in one statement, and returns how many rows it changed. A second request that waited for the first one's row lock checks the condition again against the new value and changes nothing
- **When the check needs more than one row or some Go code**, read the row with `LockForUpdate` inside the transaction instead. This rule builds on laravel-go-best-practices `data-transactions-use-the-callback-ctx`, which shows that version, and adds the single-statement alternative and the PostgreSQL race test. On PostgreSQL, `LockForUpdate` "also makes other transactions wait before they insert a row whose foreign key references the locked row", such as a new order for the locked product. "If you won't change the locked row's key or delete the row, use `LockForNoKeyUpdate` to let those inserts through"
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18**: with a lab hook that paused each `model.Update` until both requests had read the product, two concurrent Incorrect reservations of a product with stock 1 both returned `nil` and left stock 0. Ten concurrent Correct reservations of a product with stock 3 gave 3 `nil` results and 7 `ErrOutOfStock`, and left stock 0; the stock never went below 0. Through a lab proxy that dropped the connection after PostgreSQL had run the decrement, the decrement without a transaction returned `nil` and took the stock from 2 to 0 (Laravel ran it again on a new connection); the Correct `Reserve`, alone and inside a caller's `db.Transaction`, returned an error that `db.FailureOf` reported as `db.LostConnection`, and the stock stayed 2. While another transaction held the product with `LockForUpdate` for 300 ms, an insert of an order referencing it waited about 300 ms; with `LockForNoKeyUpdate` it finished in under 1 ms

## Incorrect

```go
package inventory

import (
	"context"
	"errors"

	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

var ErrOutOfStock = errors.New("the product is out of stock")

// ❌ Two requests can both read stock 1, both pass the check, and both write 0
func Reserve(ctx context.Context, productID int64) error {
	return db.Transaction(ctx, func(ctx context.Context) error {
		product, err := model.Find[models.Product](ctx, productID)
		if err != nil {
			return err
		}
		if product.Stock < 1 {
			return ErrOutOfStock
		}

		return model.Update(ctx, &product, db.Values{"stock": product.Stock - 1})
	})
}
```

## Correct

```go
package inventory

import (
	"context"
	"errors"

	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

var ErrOutOfStock = errors.New("the product is out of stock")

// ✅ The check is part of the update, so the database decides, one request at a time. The
// transaction (a savepoint inside a caller's) keeps a dropped connection from repeating it
func Reserve(ctx context.Context, productID int64) error {
	reserved, err := db.TransactionValue(ctx, func(ctx context.Context) (int64, error) {
		return model.Query[models.Product]().
			WhereEq("id", productID).
			WhereGe("stock", 1).
			Decrement(ctx, "stock", 1)
	})
	if err != nil {
		return err
	}
	if reserved == 0 {
		return ErrOutOfStock
	}

	return nil
}
```

## Why

- **No reservation is lost or doubled**, however many requests arrive at once, and a dropped connection fails the call instead of repeating the decrement
- **Why the transaction around one statement**: since v0.5.0, "If Laravel loses the connection while running a query, it reconnects and tries the query once more. This applies to both reads and writes", and "If the database commits a write before the connection drops, the retry can apply it twice". Laravel "skips the retry inside transactions", so the transaction makes a dropped connection an error, though a drop during the commit leaves the outcome unknown. For an order the client may submit again, call `Reserve` inside the same `db.Transaction` as the insert of the order, keyed by a reference that stays the same across attempts (a client idempotency key) with a unique index, and answer a repeat with the existing order, looked up by that key and the same user (`index-unique-under-concurrency`): then a retry finds the order instead of decrementing again
- **No lock is held while Go code runs** when `Reserve` runs on its own: the row is locked from the statement to its commit, with no app code in between. Called inside a caller's transaction, the lock lasts until that transaction ends
- **0 rows changed means missing or out of stock**: a product that does not exist also changes 0 rows. A check before the call can race with a delete (and can read a replica), and a lookup after a 0 can see a later state. When the caller must know which it was at the moment of the attempt, use the locked read in the Correct example of laravel-go-best-practices `data-transactions-use-the-callback-ctx`: it finds the product with `LockForUpdate`, checks its stock and decrements it in one transaction, so a missing product is a `404` and an empty one a `409`. A query `Decrement` skips model hooks and events (laravel-go-best-practices `data-bulk-writes-skip-hooks`)

Reference: `<docs>/queries.md` (Updates, Pessimistic locking, Non-key updates) · `<docs>/models.md` (Updating many rows, Which writes run hooks and events) · `<docs>/database.md` (Handling errors) · lab tests `TestLockCheckAndWriteInOneStatement` · Internal: `lock-skip-locked-to-claim-work`, `lock-same-order-and-retry`


---

## Lock Rows in One Order, and Retry Deadlocks With TransactionWithAttempts

**Impact: HIGH (Prevents transfers and batch updates that fail with deadlock errors under load, and 500s for conflicts a retry would resolve)**

## Why It Matters

- **Two transactions that lock the same rows in opposite orders deadlock**: a transfer from A to B locks A then B, a transfer from B to A locks B then A, and each waits for the other. "Under high concurrency, two transactions can deadlock, and the database cancels one of them"
- **Lock every row up front, ordered by id**: `WhereIn("id", ids).OrderBy("id").LockForUpdate()` takes the locks in the same order in every transaction, so one waits for the other instead of deadlocking
- **Retry what is left**: "`TransactionWithAttempts` runs the function again when a deadlock or lock wait timeout occurs, up to the total number of attempts you give it". On PostgreSQL that includes serialization failures: the driver maps SQLSTATE `40P01` and `40001` both to `db.Deadlock` (`db/postgres/postgres.go`), and the source comment on `db.Deadlock` describes it as a deadlock or serialization conflict that a retry may resolve. "Keep side effects that can't run twice (for example, sending an email) out of the function"
- **Retries happen only at the outermost transaction**: the source comment on `TransactionWithAttempts` (`db/tx.go`) says that inside an existing transaction the function runs once, as a savepoint, and the deadlock goes up to the outermost transaction. Put `TransactionWithAttempts` at the top of the unit of work, not inside a helper that callers wrap in `db.Transaction`
- **On MySQL and MariaDB a deadlock ends the whole transaction**: they "roll back the whole transaction on a deadlock", savepoints included. Since v0.7.0, "later queries and `db.Transaction` return the deadlock error even if your function returns `nil`", so code that ignores a deadlock and carries on no longer commits the writes made after it. Retry the whole unit with `TransactionWithAttempts` at the top (from the docs; MySQL was not tested here)
- **A lost connection is not retried inside the transaction**: `TransactionWithAttempts` retries only `db.Deadlock` and `db.LockTimeout` (its source comment), and the retry of a query on a new connection that v0.5.0 added "skips the retry inside transactions", so a transfer whose connection drops returns the error and rolls back, though a drop during the commit leaves the outcome unknown
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18** (a query listener paused each transaction after its first update until both had made one): two opposite Incorrect transfers ended with one `nil` and one `deadlock detected` (SQLSTATE 40P01), for which `db.FailureOf` returned `db.Deadlock`. Two opposite Correct transfers both returned `nil` and both balances were back at 100.00. A raw `0.005` transfer between two `100.00` balances (the Incorrect body) left them at `100.00` and `100.01`; the Correct `Transfer` returned `ErrInvalidTransfer` for amount `0`, `-5`, `0.005` and for the same account twice, `ErrAccountNotFound` for a missing destination, and `ErrInsufficientFunds` for `150.00` from a balance of `100.00`, each leaving both balances unchanged. The Incorrect body inside `TransactionWithAttempts(ctx, 3, ..)` ran 3 times in all across the two transfers and both succeeded; inside an outer `db.Transaction` each body ran once, and one transfer returned the deadlock. Two `serializable` transactions that each read both on-call rows and took one off call: one failed at its commit with `could not serialize access due to read/write dependencies among transactions` (SQLSTATE 40001), `db.FailureOf` returned `db.Deadlock`, and under `TransactionWithAttempts` it ran again, saw only one doctor on call and left that one on call. When the lab terminated the Correct `Transfer`'s connection after its debit, it returned `terminating connection due to administrator command` (SQLSTATE 57P01), which `db.FailureOf` reported as `db.LostConnection`; the body ran once and both balances stayed at 100.00

## Incorrect

```go
package accounts

import (
	"context"

	"go.laravel.com/db"
	"go.laravel.com/numeric"
)

// ❌ Transfer(a, b) locks a then b; Transfer(b, a) at the same time locks b then a: deadlock
func Transfer(ctx context.Context, from, to int64, amount numeric.Decimal) error {
	return db.Transaction(ctx, func(ctx context.Context) error {
		if _, err := db.Table("accounts").WhereEq("id", from).Decrement(ctx, "balance", amount); err != nil {
			return err
		}

		_, err := db.Table("accounts").WhereEq("id", to).Increment(ctx, "balance", amount)

		return err
	})
}
```

## Correct

```go
package accounts

import (
	"context"
	"errors"

	"go.laravel.com/db"
	"go.laravel.com/numeric"
)

var (
	ErrInvalidTransfer   = errors.New("the amount must be positive, in whole cents, between two accounts")
	ErrAccountNotFound   = errors.New("an account in the transfer does not exist")
	ErrInsufficientFunds = errors.New("the balance is too low for this transfer")
)

type lockedAccount struct {
	ID      int64
	Balance numeric.Decimal
}

// ✅ Both rows are locked first, in id order, checked, and each write must change exactly
// one row; a deadlock that still happens is retried. The caller has already authorized
// both accounts, and calls Transfer outside any other transaction so the retries happen
func Transfer(ctx context.Context, from, to int64, amount numeric.Decimal) error {
	// balance is decimal(12, 2): an amount with more places would be rounded differently
	// on each side, creating or destroying money
	if from == to || amount.Sign() <= 0 || !amount.Equal(amount.Round(2)) {
		return ErrInvalidTransfer
	}

	return db.TransactionWithAttempts(ctx, 3, func(ctx context.Context) error {
		accounts, err := db.Table("accounts").
			Select("id", "balance").
			WhereIn("id", []int64{from, to}).
			OrderBy("id").
			LockForUpdate().
			Get[lockedAccount](ctx)
		if err != nil {
			return err
		}
		if len(accounts) != 2 {
			return ErrAccountNotFound
		}
		source := accounts[0]
		if source.ID != from {
			source = accounts[1]
		}
		if source.Balance.Cmp(amount) < 0 {
			return ErrInsufficientFunds
		}

		debited, err := db.Table("accounts").WhereEq("id", from).Decrement(ctx, "balance", amount)
		if err != nil {
			return err
		}
		credited, err := db.Table("accounts").WhereEq("id", to).Increment(ctx, "balance", amount)
		if err != nil {
			return err
		}
		if debited != 1 || credited != 1 {
			return ErrAccountNotFound
		}

		return nil
	})
}
```

## Why

- **Opposite transfers wait for each other instead of failing**, and a transfer never debits without crediting: a missing account, a non-positive amount, an amount with more than 2 decimal places, the same account twice or too low a balance returns an error and rolls everything back
- **Recognized conflicts get a bounded number of retries**: after the last attempt `TransactionWithAttempts` returns the final error, so the caller still has to answer it (for example with a `409` or "try again"). The retry runs at once, so keep the transaction short, and send email or call other services after the commit (`db.AfterCommit`, see laravel-go-best-practices `data-side-effects-after-commit`)
- **For rules that span several rows** (at least one doctor on call), run the outermost transaction as `serializable` with `db.Exec(ctx, "set transaction isolation level serializable")` as its first statement, and let `TransactionWithAttempts` retry the conflicts. Inside a caller's transaction the statement cannot change that transaction's isolation level

Reference: `<docs>/database.md` (Transactions, Handling deadlocks, Work after the commit, Handling errors) · `<docs>/queries.md` (Pessimistic locking, Updates) · source `db/tx.go`, `db/postgres/postgres.go` · lab tests `TestLockSameOrderAndRetry` · Internal: `lock-check-and-write-in-one-statement`, `lock-skip-locked-to-claim-work`


---

## Claim Rows for Workers With SkipLocked

**Impact: HIGH (Prevents two workers processing the same row, and workers that queue behind each other's locks)**

## Why It Matters

- **Reading the next pending row and then marking it is a race**: two workers (queued jobs, scheduled commands, several servers) read the same oldest row before either marks it, and both process it
- **`LockForUpdate` alone makes workers wait in line**: the second worker blocks on the first one's lock until it commits, then moves on to the next row
- **`SkipLocked` gives each worker a different row at once**: "Call `SkipLocked` to omit rows locked by other transactions, which is useful when multiple workers claim jobs from a shared table". It also locks what it reads: "Both methods lock the rows for update when the query has no lock of its own"
- **Queued jobs need no claim code of their own**: on v0.7.0 the `database` queue driver claims each job with `FOR UPDATE SKIP LOCKED` "so competing workers claim distinct rows" (a comment in the source file `queue/database.go`). Write a claim like the Correct one for rows the app owns and lists itself, such as an `exports` table
- **Claim in a short transaction, work after it**: mark the row (`started_at`) and commit, then do the slow work outside the transaction, so the lock is held only for the claim
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18** (5 pending exports, a lab hook pausing each claim's `model.Update` until both workers had read): the Incorrect `Claim` gave both workers export 1. The Correct `Claim` gave them exports 1 and 2. With `LockForUpdate` and no `SkipLocked`, and a 200 ms pause inside each claim, the two claims took about 400 ms together (the second waited for the first) against about 200 ms with `SkipLocked`. With `NoWait` instead, the second claim failed at once with `could not obtain lock on row in relation "exports"` and `db.FailureOf` returned `db.LockTimeout`

## Incorrect

```go
package exports

import (
	"context"

	"go.laravel.com/date"
	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

// ❌ Two workers can read the same pending export before either marks it
func Claim(ctx context.Context) (models.Export, error) {
	export, err := model.Query[models.Export]().WhereNull("started_at").OrderBy("id").First(ctx)
	if err != nil {
		return models.Export{}, err
	}

	err = model.Update(ctx, &export, db.Values{"started_at": date.Now(ctx)})

	return export, err
}
```

## Correct

```go
package exports

import (
	"context"

	"go.laravel.com/date"
	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

// ✅ Each worker locks a pending export no other worker holds, marks it and commits.
// Call it outside any other transaction: inside one, TransactionValue is a savepoint and
// nothing commits until the caller's transaction does. db.IsNotFound(err) means nothing to claim
func Claim(ctx context.Context) (models.Export, error) {
	return db.TransactionValue(ctx, func(ctx context.Context) (models.Export, error) {
		export, err := model.Query[models.Export]().
			WhereNull("started_at").
			OrderBy("id").
			SkipLocked().
			First(ctx)
		if err != nil {
			return models.Export{}, err
		}

		err = model.Update(ctx, &export, db.Values{"started_at": date.Now(ctx)})

		return export, err
	})
}
```

## Why

- **Each row is claimed once**, and workers do not wait for each other's row locks. `SkipLocked` skips rows locked by other transactions; it does not skip other kinds of waits
- **The claim is committed before the work starts** (when `Claim` runs outside other transactions), so a slow export holds no lock. A worker that dies after claiming leaves `started_at` set. Reclaiming by `started_at` alone can hand an export to a second worker while the first is still running, so record which worker owns the claim and until when, and make the work safe to repeat
- **Use `NoWait` when the caller should give up instead of waiting** for a specific row: "`NoWait` to fail immediately when a row is locked. For that error, `db.FailureOf` returns `db.LockTimeout`"

Reference: `<docs>/queries.md` (Pessimistic locking, Skipping or failing on locked rows) · `<docs>/database.md` (Transactions, Handling errors) · source `queue/database.go` · lab tests `TestLockSkipLockedToClaimWork` · Internal: `lock-check-and-write-in-one-statement`, `lock-same-order-and-retry`


---

## Set a Lock Timeout in Migrations That Change Busy Tables

**Impact: CRITICAL (Prevents a migration stuck behind one long transaction from blocking every read and write of the table)**

## Why It Matters

- **Adding a column needs the table's strongest lock**, even when it finishes at once. To get it, the migration waits for every open transaction that has touched the table, including one that read it a while ago and is still open (a slow report, a stuck job, a console session)
- **While that lock request waits, later reads and writes queue behind it**: in the test a plain `select` waited for the migration, so a change that takes milliseconds turns into an outage as long as the oldest open transaction
- **A lock timeout makes the migration give up waiting instead**: `set local lock_timeout` in the migration applies to the migration's transaction only ("Laravel runs each migration and its entry in the `migrations` table in a single transaction, which the migration's `ctx` carries"). The migration fails, nothing is applied ("On PostgreSQL and SQLite, a failed migration rolls back cleanly without leaving partial schema changes behind, so you can fix the migration and run `migrate` again"), and the deploy can retry it later
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18**: with another transaction that had read `posts` and stayed open for 3 seconds, the Incorrect migration waited for it, and a plain `select` on `posts` started 100 ms after the migration waited about 2.9 seconds (the test asserts at least 2.5). With the Correct migration, `migrate` failed after about 1 second with `canceling statement due to lock timeout` (`db.FailureOf` is `db.LockTimeout`), the same `select` waited about 1 second (until the migration gave up instead of 2.9), the column was not added and `migrate:status` still listed the migration as pending; the next `migrate`, with no open transaction, applied it. While the Incorrect migration waited, `pg_blocking_pids` on its session returned the session holding the open transaction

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


---

## Add Check Constraints NOT VALID, and Validate Them in a Separate Migration

**Impact: HIGH (Prevents a constraint migration that blocks every write to a large table while it checks each row)**

## Why It Matters

- **A new `CHECK` constraint checks every existing row under the table's strongest lock** (foreign keys take other locks, not tested here): "A check constraint is a condition every row must meet, such as a product price that's never negative. The database refuses any insert or update that breaks the condition". `table.Check` adds it in one step, so on a large table writes wait while PostgreSQL reads all of it
- **PostgreSQL can split this in two**: `add constraint .. not valid` only records the constraint (new and changed rows are checked from then on), and `validate constraint` checks the old rows later with a lock that ordinary reads and writes do not conflict with. `table.Check(name, condition)` has no option for `not valid`, so write both with `db.Exec`
- **The two steps must commit separately**: "Laravel runs each migration and its entry in the `migrations` table in a single transaction", so in one migration the lock taken by the first step is held through the second step's scan, and nothing is gained. Two migrations give two transactions
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18** (1,000,000 posts): each migration's transaction was kept open 500 ms after its statements, as a longer migration would be, and an insert started 100 ms in. During the Incorrect migration, and during one migration that ran both Correct steps, the insert waited until the commit (at least 300 ms in every run; about 440 ms in the last lab run). During the Correct validation migration it finished in under 50 ms (under 1 ms observed). After the first Correct migration, an insert with `votes = -1` failed with a check violation (`db.FailureOf` returned `db.CheckViolation`); with an old row that broke the rule, `validate constraint` failed with `check constraint "posts_votes_check" of relation "posts" is violated by some row` (SQLSTATE 23514) and the constraint stayed not validated

## Incorrect

```go
package migrations

import (
	"context"

	"go.laravel.com/schema"
)

// ❌ Checks all existing posts while every write to posts waits
func addPostsVotesCheck(ctx context.Context) error {
	return schema.Alter(ctx, "posts", func(table *schema.Blueprint) {
		table.Check("posts_votes_check", "votes >= 0")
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

// ✅ First migration: new and changed rows are checked from now on; old rows are not read.
// It still needs the strong lock for a moment, so it gives up after one second of waiting
func addPostsVotesCheck(ctx context.Context) error {
	if _, err := db.Exec(ctx, "set local lock_timeout = '1s'"); err != nil {
		return err
	}
	_, err := db.Exec(ctx, "alter table posts add constraint posts_votes_check check (votes >= 0) not valid")

	return err
}
```

```go
package migrations

import (
	"context"

	"go.laravel.com/db"
)

// ✅ A later migration, in its own transaction: checks the old rows while writes continue
func validatePostsVotesCheck(ctx context.Context) error {
	_, err := db.Exec(ctx, "alter table posts validate constraint posts_votes_check")

	return err
}
```

## Why

- **Writes wait only for the short first step**; the long scan runs without blocking them. The first step still needs the strong lock and can queue behind an open transaction like any schema change
- **Bad old rows surface as a failed validation**, not a failed deploy of the whole schema change: fix the rows and run `migrate` again
- **The first step sets a lock timeout** (`migrate-set-lock-timeout`), since it still needs the strong lock for a moment. To drop the constraint later, `table.DropCheck("posts_votes_check")`

Reference: `<docs>/schema.md` (Check constraints, Changing large tables) · `<docs>/migrations.md` (Migration structure) · `<docs>/database.md` (Handling errors) · lab tests `TestMigrateConstraintsNotValidSeparately` · Internal: `migrate-set-lock-timeout`, `migrate-avoid-table-rewrites`


---

## Drop a Column Only After No Running Code Reads It

**Impact: HIGH (Prevents 500s from servers still running the previous build when a migration drops or adds columns)**

## Why It Matters

- **During a deploy, the previous build keeps serving**: the migration runs once ("When you deploy to several servers, run `migrate` from a single server or deploy step"), while servers and queue workers on the old binary still answer requests until they restart
- **A model names its columns in the SQL it writes**: on v0.7.0 a model query selects each mapped column (`select "posts"."id", "posts"."title", ...`), so a model that still has a field for a dropped column fails every query that loads rows (`Find`, `First`, `Get`) with `column posts.legacy does not exist`
- **So remove the field first, drop the column in a later deploy**: a model without the field reads a table that still has the column, because "Mapping ignores extra columns"
- **Dropping a column deletes its values for good**: migrations only run forward, so copy what you still need (or back up the table) before the deploy that drops it
- **Adding a column no longer fails cached reads outside transactions**: model queries name their columns, and since v0.5.0 the PostgreSQL driver runs a statement once more when PostgreSQL refuses, with `cached plan must not change result type`, the statement the connection prepared before the change, and the connection is not in a transaction (source `db/postgres/postgres.go`, type `replanning`). Inside a transaction it does not, and the first `select *` after the change fails with `cached plan must not change result type` and fails the transaction; `TransactionWithAttempts` does not retry that error. Name the columns (`Select`, or a model query) in code that runs in transactions on tables that get new columns. This is only about cached statements: the `alter table` still waits for and blocks other queries on the table (`migrate-set-lock-timeout`)
- **A query that names a dropped column fails until its SQL changes**, like the old model above
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18**: after the Incorrect migration (and after the Correct deploy 2 migration, with the old model still in use), each of four reads with the old model (with `Legacy`: `Find`, `First`, `Get` and `Paginate`) failed with `column posts.legacy does not exist` (SQLSTATE 42703); the Correct model read the table before and after the drop. After adding a nullable column (with `DB_MAX_CONNECTIONS=1`, so every query used the connection that had cached the statements), `model.Find`, a `select * from posts` with `db.Select` and a `Select("id", "title")` query, all run before the change, gave no error in twelve reads outside a transaction. The same `select *` inside `db.Transaction` failed with `cached plan must not change result type` (SQLSTATE 0A000), and so did it inside `TransactionWithAttempts` with 3 attempts, which ran the function once; `model.Find` inside a transaction did not fail. The `Select("id", "title")` query kept working after `title` changed from `varchar(255)` to `text`, and failed on every run with `column "title" does not exist` after `title` was dropped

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

	"go.laravel.com/db"
	"go.laravel.com/schema"
)

// ✅ Deploy 2, once every server and worker runs deploy 1's build: drop the column,
// giving up after one second of waiting for the table's lock
func dropPostsLegacy(ctx context.Context) error {
	if _, err := db.Exec(ctx, "set local lock_timeout = '1s'"); err != nil {
		return err
	}

	return schema.Alter(ctx, "posts", func(table *schema.Blueprint) {
		table.DropColumn("legacy")
	})
}
```

## Why

- **No build ever maps a column that is gone**, so a rolling or slow deploy serves no errors from reads of the dropped column
- **Renames follow the same steps**: add the new column, write both, backfill (`migrate-avoid-table-rewrites`), read the new one, stop writing the old one, then drop it. `RenameColumn` in one deploy breaks the old build the same way
- **The drop sets a lock timeout** (`migrate-set-lock-timeout`), as any schema change to a busy table should

Reference: `<docs>/database.md` (Mapping rows to structs) · `<docs>/migrations.md` (Running migrations in production) · `<docs>/schema.md` (Renaming and dropping columns) · source `db/postgres/postgres.go` · lab tests `TestMigrateColumnsAndRollingDeploys` · Internal: `migrate-avoid-table-rewrites`, `migrate-set-lock-timeout`


---

## Filter Dates With Ranges, Not WhereDate, WhereYear or WhereToday

**Impact: HIGH (Prevents date filters that read the whole table even though the column is indexed)**

## Why It Matters

- **The date helpers wrap the column in a function**: "These clauses wrap the column in a function, so the database can't use an index on it. On a large table, compare the column with a range instead, like `WhereBetween("created_at", start, end)`". On PostgreSQL a model query's `WhereDate("created_at", "=", ..)` writes `("posts"."created_at")::date = $1`
- **A half-open range can use a plain index**: `WhereGe("created_at", start)` with `WhereLt("created_at", end)`, where `end` is the next midnight, includes the whole UTC day, however many fractional seconds a time has, and nothing from the next day (an inclusive `WhereBetween` to `23:59:59` misses the last second's microseconds)
- **The example works in UTC days**, as the date helpers do ("read Laravel's clock in UTC"). A user's local day is a different range, and around clock changes it may not be a single range at all; check the zone's transitions before reusing this for local days
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18** (200,000 posts, index on `created_at`, 274 posts on the day): `WhereDate` ran as a `Seq Scan` (parallel, two processes) that removed about 199,700 rows by filter; the Correct range ran as an `Index Scan` on `posts_created_at_index` and returned the same 274 rows. `WhereToday("created_at")` also wrote a cast to `date`, and `WhereYear` wrote `extract(year from "posts"."created_at")`. A post at `23:59:59.5` was missed by `WhereBetween("created_at", start, start + 23:59:59)` and found by the Correct range

## Incorrect

```go
package reports

import (
	"context"

	"go.laravel.com/date"
	"go.laravel.com/model"

	"app/models"
)

// ❌ ("posts"."created_at")::date = $1: every row is read and cast
func PostsOn(ctx context.Context, day date.Date) ([]models.Post, error) {
	return model.Query[models.Post]().WhereDate("created_at", "=", day.String()).Get(ctx)
}
```

## Correct

```go
package reports

import (
	"context"
	"time"

	"go.laravel.com/date"
	"go.laravel.com/model"

	"app/models"
)

// ✅ created_at >= midnight UTC and < the next midnight UTC: an index on created_at can
// find the day's rows
func PostsOn(ctx context.Context, day date.Date) ([]models.Post, error) {
	return model.Query[models.Post]().
		WhereGe("created_at", day.In(time.UTC)).
		WhereLt("created_at", day.AddDays(1).In(time.UTC)).
		Get(ctx)
}
```

## Why

- **A plain index on the column becomes usable**, so the planner can read just the day's rows however large the table grows
- **The same applies to months and years**: replace `WhereMonth`/`WhereYear` with the first instant of the period and the first instant of the next
- **`WherePast` and `WhereFuture` compare the column itself** (`"published_at" < $1`, with the time bound), with no function around it

Reference: `<docs>/queries.md` (Dates) · `<docs>/time.md` (Calendar dates) · lab tests `TestQueryRangesNotDateFunctions` · Internal: `index-composite-column-order`, `diag-explain-the-built-query`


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


---

## Sum, Count and Group in the Database, Not in Go

**Impact: HIGH (Prevents reports that load every row into memory to add them up)**

## Why It Matters

- **Loading rows to add them up moves the whole table into the app**: `Get` "returns a slice of rows", so a revenue report over every paid order holds every paid order in memory at once, and sends each one over the connection
- **The query builder aggregates in SQL**: "`Count` and `CountDistinct` return an `int`. `Sum`, `Avg`, `Min`, and `Max` return the column's aggregate as the type in brackets", and `GroupBy` with `SelectRaw` returns one row per group
- **Keep money exact**: "Sum a `decimal` column, such as an order's total, into a `numeric.Decimal`, which keeps every digit that a `float64` would round"
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18** (100,000 paid orders across 1,000 users): the Incorrect report read 100,000 rows into Go; the Correct report read 1,000 rows, one per user, and every user's total was equal (`numeric.Decimal.Equal`) in both. `OrderBySumDesc("orders", "total").Limit(3)` on a user model sent one query (a `left join` on the grouped sums, `order by coalesce(..) desc limit 3`) and returned the three users with the largest totals; a `model:"sum=orders.total"` field of type `*numeric.Decimal` panicked with `it's a *numeric.Decimal`

## Incorrect

```go
package reports

import (
	"context"

	"go.laravel.com/model"
	"go.laravel.com/numeric"

	"app/models"
)

// ❌ Every paid order is loaded to be added up in Go
func RevenueByUser(ctx context.Context) (map[int64]numeric.Decimal, error) {
	orders, err := model.Query[models.Order]().WhereEq("status", "paid").Get(ctx)
	if err != nil {
		return nil, err
	}

	totals := map[int64]numeric.Decimal{}
	for _, order := range orders {
		totals[order.UserID] = totals[order.UserID].Add(order.Total)
	}

	return totals, nil
}
```

## Correct

```go
package reports

import (
	"context"

	"go.laravel.com/db"
	"go.laravel.com/numeric"
)

// ✅ One row per user comes back, with the sum computed by the database
func RevenueByUser(ctx context.Context) (map[int64]numeric.Decimal, error) {
	type userRevenue struct {
		UserID  int64
		Revenue numeric.Decimal
	}

	rows, err := db.Table("orders").
		Select("user_id").
		SelectRaw("sum(total) as revenue").
		WhereEq("status", "paid").
		GroupBy("user_id").
		Get[userRevenue](ctx)
	if err != nil {
		return nil, err
	}

	totals := make(map[int64]numeric.Decimal, len(rows))
	for _, row := range rows {
		totals[row.UserID] = row.Revenue
	}

	return totals, nil
}
```

## Why

- **Memory and transfer stay proportional to the answer** (one row per user), not to the table
- **`sum()` of a group with only NULLs is NULL**: `orders.total` is `NOT NULL` here; for a nullable column write `coalesce(sum(total), 0)` in `SelectRaw`, as the builder's `Sum` does itself (it sent `select coalesce(sum("total"), 0)` in the lab)
- **Single numbers use the aggregate methods directly**: `db.Table("orders").WhereEq("status", "paid").Sum[numeric.Decimal](ctx, "total")`. For `Avg`, `Min` and `Max` on rows that may not exist, read a pointer (laravel-go-best-practices `data-nullable-columns-and-aggregates`)
- **Filter groups with `Having`**, repeating the expression: "Repeat the aggregate expression in `Having` rather than referencing its alias, because PostgreSQL doesn't allow column aliases in `having` clauses"
- **To rank models by a related column's total**, such as authors by their posts' votes, use `OrderBySumDesc` (new in v0.6.0): "To sort by one of these values, pass the relationship and the column to `OrderBySum`, `OrderByAvg`, `OrderByMin`, or `OrderByMax`, or add `Desc` to the name to put the largest values first". It sorts without loading the sums. To also show them, `WithSum` needs a `sum=` field that is "A pointer to an integer or float (or value type)", so read exact money totals with the Correct query instead

Reference: `<docs>/queries.md` (Aggregates, Select statements, Ordering, grouping, limit, and offset) · `<docs>/database.md` (Dates, times, and decimals) · `<docs>/model-relationships.md` (Sums, extremes, averages, and existence) · lab tests `TestQueryAggregateInTheDatabase` · Internal: `diag-explain-the-built-query`


---

## Insert Many Rows With InsertMany or Upsert, Not One Create per Row

**Impact: HIGH (Prevents imports that send one statement and one round trip per row)**

## Why It Matters

- **`model.Create` in a loop runs one `insert` per row**, each a round trip to the database, plus the model's hooks
- **`model.InsertMany` writes many rows per statement**: "For bulk imports or seeders inserting thousands of rows, use `model.InsertMany` instead. It executes multi-row `INSERT` statements without reading generated keys back, and skips hooks and events". Its source comment (`model/write.go`) adds that it sets unset timestamps to the current time and keeps each statement to at most 30,000 bound parameters
- **A raw multi-row insert must stay within the parameter limit itself**: "Each column of each row is a parameter, and PostgreSQL and MySQL allow 65,535 parameters in one query", so split the rows into chunks of at most 65,535 ÷ (columns per row) rows; the docs' example uses `slices.Chunk(rows, 1000)`, which fits rows of up to 65 columns
- **When existing rows should be updated, use `Upsert`**, which "inserts rows that don't exist yet and updates matching rows that already do"; "The identifying columns must have a unique index". Unlike `InsertMany`, `model.Upsert` (still on v0.7.0) sends all the rows it gets in one statement, so split them yourself, sized by the columns each row binds. Two rows with the same key in one statement fail (`ON CONFLICT DO UPDATE command cannot affect row a second time`), so normalize and deduplicate first. With no update columns, `Upsert` rewrites every column except the key, `id` and `created_at`, so a rerun refreshes `updated_at`; when existing rows must stay untouched, insert with `db.Table(..).InsertOrIgnore` instead ("`InsertOrIgnore` may also hide errors other than duplicates", such as a string MySQL shortens, so keep `Insert` where invalid data must fail)
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18**: importing 5,000 subscribers, the Incorrect loop sent 5,000 `insert` statements and the Correct import 1; 30,000 took 2. Running the Correct import twice left 5,000 rows, and `Taylor@Example.com ` with `taylor@example.com` gave one row. One `model.Upsert` call whose rows held the same email twice failed with `ON CONFLICT DO UPDATE command cannot affect row a second time`. One `model.Upsert` call with 30,000 subscribers (3 columns each) failed with `extended protocol limited to 65535 parameters`, and so did one `db.Table("subscribers").Insert` of 20,000 rows with 4 columns; `model.InsertMany` with 30,000 subscribers sent 3 statements and set `created_at` on every row

## Incorrect

```go
package imports

import (
	"context"

	"go.laravel.com/model"

	"app/models"
)

// ❌ One insert statement, and one round trip, per email
func Subscribers(ctx context.Context, emails []string) error {
	for _, email := range emails {
		subscriber := models.Subscriber{Email: email}
		if err := model.Create(ctx, &subscriber); err != nil {
			return err
		}
	}

	return nil
}
```

## Correct

```go
package imports

import (
	"context"
	"slices"
	"strings"

	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

// boundColumns is what each subscriber binds: email, created_at and updated_at
const boundColumns = 3

// ✅ Emails are normalized and deduplicated first (one statement cannot update the same row
// twice), then upserted in batches of at most 65,535 bound parameters, in one transaction
func Subscribers(ctx context.Context, emails []string) error {
	seen := make(map[string]bool, len(emails))
	subscribers := make([]models.Subscriber, 0, len(emails))
	for _, email := range emails {
		email = strings.ToLower(strings.TrimSpace(email))
		if email == "" || seen[email] {
			continue
		}
		seen[email] = true
		subscribers = append(subscribers, models.Subscriber{Email: email})
	}

	return db.Transaction(ctx, func(ctx context.Context) error {
		for batch := range slices.Chunk(subscribers, 65535/boundColumns) {
			if _, err := model.Upsert(ctx, batch, []string{"email"}); err != nil {
				return err
			}
		}

		return nil
	})
}
```

## Why

- **The import costs one statement per 21,845 rows instead of one per row**, and either all of it commits or none of it
- **Hooks and events do not run** for `InsertMany` and `Upsert` (laravel-go-best-practices `data-bulk-writes-skip-hooks`): when they must, keep `model.CreateMany`, which runs them in one transaction
- **Use `model.InsertMany` when every row is new** and a duplicate should fail the import
- **On MySQL and MariaDB (from the docs, not tested here)**: since v0.6.0, "If a row passed to `Upsert` conflicts with an existing row on a unique index other than the columns you named, the upsert now fails with a unique violation. Earlier versions updated the other row"

Reference: `<docs>/models.md` (Creating many models, Upserts, Which writes run hooks and events) · `<docs>/queries.md` (Inserts, Upserts) · `<docs>/database.md` (Inserting many rows) · `<docs>/upgrade.md` (v0.6.0) · source `model/write.go` · lab tests `TestQueryBulkInsertsInOneStatement` · Internal: `index-unique-under-concurrency`


---

## Tag Long Text Fields fulltext and Give Them a Full-Text Index

**Impact: HIGH (Prevents search boxes that read every row with ilike '%terms%' on each keystroke)**

## Why It Matters

- **The `database` search engine turns `text` into a substring match**: "On the `database` engine, `text` runs a case-insensitive substring `like` match (`%terms%`)", which on PostgreSQL is `ilike` with a leading `%`. No B-tree index can serve it, and "A `like` condition gets slow on large text columns and can't rank its matches"
- **`fulltext` uses PostgreSQL's full-text search and its index**: "`fulltext` runs a word-based full-text search ranked by relevance, which fits long text like bios or article bodies", and "A `fulltext` field requires a full-text index on PostgreSQL, MySQL, and MariaDB. Create it in a migration with `table.FullText`". The fulltext fields of a model are searched together, so the index must list the same columns in the same order
- **A model can mix `text` and `fulltext` fields**: on v0.7.0 the engine runs the two kinds as separate key queries joined by `union` ("Unioning the filtered keys lets each branch use its own indexes", a comment in the source file `search/query.go`), so the planner can pick an index for each part separately. In the lab below the full-text part used its index and the `text` part ran as a `Seq Scan` (a trigram index on the `text` column could change that; check the plan on your data).
- **`prefix` did not use a plain index on PostgreSQL 18**: the docs say "`prefix` runs a prefix `like` match (`terms%`) that can use a standard index", but on PostgreSQL the engine writes `ilike`, and a B-tree index on the column was not used for it in the test below
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18** (200,000 posts, database collation `en_US.UTF-8`): searching `postgres` with the Incorrect model wrote `(("posts"."title" ilike $1 escape $2) or ("posts"."body" ilike $3 escape $4))` and ran as a `Seq Scan`; with the Correct model and migration it ran as a `Bitmap Index Scan` on `posts_title_body_fulltext` and returned the 200 matching posts (the SQL orders them by `ts_rank` descending). A model with `Title` tagged `text` and `Body` tagged `fulltext` wrote `where "posts"."id" in ((select "posts"."id" .. ilike ..) union (select "posts"."id" .. @@ plainto_tsquery(..)))`, and its plan had a `Bitmap Index Scan` on a full-text index on `body` and a `Seq Scan` of `posts` filtered by the `ilike`. A `prefix`-tagged title with a B-tree index on `title` ran as a `Seq Scan`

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


---

## Use Exists, Not Count, to Ask Whether Any Row Matches

**Impact: MEDIUM (Prevents yes-or-no checks that count every matching row)**

## Why It Matters

- **`Count` must find every matching row**: to return 170,000 it reads 170,000 rows, even when the code only compares the result with 0
- **`Exists` can stop at the first match**: the query builder lists it as "Whether any row matches", and model queries have the same method
- **The same goes for a yes-or-no badge**: a badge that shows whether a user has unread notifications needs `Exists`; a badge that shows how many needs `Count`, ideally on an index (`index-composite-column-order`)
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18** (200,000 posts, 170,000 drafts, no index on `status`): the Incorrect `Count` query's scan (parallel, two processes of 85,000) returned 170,000 rows to the aggregate; the Correct `Exists` query's scan stopped after 1 row. Both answered `true`. The Incorrect SQL was `select count(*) from "posts" where "posts"."status" = $1`

## Incorrect

```go
package posts

import (
	"context"

	"go.laravel.com/model"

	"app/models"
)

// ❌ Counts every draft just to compare with 0
func HasDrafts(ctx context.Context) (bool, error) {
	n, err := model.Query[models.Post]().WhereEq("status", "draft").Count(ctx)

	return n > 0, err
}
```

## Correct

```go
package posts

import (
	"context"

	"go.laravel.com/model"

	"app/models"
)

// ✅ Stops at the first draft
func HasDrafts(ctx context.Context) (bool, error) {
	return model.Query[models.Post]().WhereEq("status", "draft").Exists(ctx)
}
```

## Why

- **`Exists` can stop at the first qualifying row**; when no row matches it still reads whatever its plan must check, so an index on the condition still matters
- **A model query's `Exists` writes `select 1 from "posts" where .. limit 1`** on PostgreSQL

Reference: `<docs>/queries.md` (Retrieving rows, Aggregates) · `<docs>/models.md` (Aggregates) · lab tests `TestQueryExistsNotCount` · Internal: `index-composite-column-order`, `diag-explain-the-built-query`


---

## Store Money in Decimal Columns, and Round It Yourself

**Impact: HIGH (Prevents totals that are off by fractions of a cent, and amounts the database rounds or refuses without the code noticing)**

## Why It Matters

- **`Float` and `Double` are binary floating point**: "For exact decimals such as prices or account balances, use `numeric.Decimal` rather than a `float64`, because floats round: `0.1 + 0.2` is `0.30000000000000004`". On PostgreSQL both `table.Float` and `table.Double` create `double precision`
- **`Decimal(name, total, places)` is exact, and maps to `numeric.Decimal`**: "`Decimal` maps to a `decimal` column, which the schema builder creates with `table.Decimal`". Sums stay exact too: "Sum a `decimal` column, such as an order's total, into a `numeric.Decimal`"
- **The column rounds extra places without an error**: a `decimal(12, 2)` column stores `19.999` as `20.00`. Round in code to the column's places (with the rounding your business uses) before writing, so the stored value is the one you computed: "`Add`, `Sub`, and `Mul` are exact, while `Div` and `Round` round half away from zero to the number of places you give them"
- **Too many digits before the point is an error**: a value larger than the column holds fails, and `db.FailureOf` returns `db.InvalidValue`
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18**: ten payments of `0.1` in the Incorrect `double precision` column summed (`Sum[float64]`) to `0.9999999999999999`; ten of `0.10` in the Correct `decimal(12, 2)` column summed (`Sum[numeric.Decimal]`) to `1.00`. `19.999` written to the Correct column read back as `20.00`; `numeric.MustParse("19.999").Round(2)` is `20.00` too, and `Round(2)` of `0.125` is `0.13`. `12345678901.00` failed with `numeric field overflow` (SQLSTATE 22003), which `db.FailureOf` reported as `db.InvalidValue`. `Record` called twice with the same reference stored one row, and through a lab proxy that dropped the connection after PostgreSQL had run the insert, `Record` returned `nil` and stored one row (a plain `Insert` stored two). `numeric.MustParse("1.5").Equal(numeric.MustParse("1.50"))` is `true`, and a function that compares two decimals with `==` failed to compile (`invalid operation`)

## Incorrect

```go
package migrations

import (
	"context"

	"go.laravel.com/schema"
)

// ❌ double precision: amounts are binary fractions, and sums drift
func createPaymentsTable(ctx context.Context) error {
	return schema.Create(ctx, "payments", func(table *schema.Blueprint) {
		table.ID()
		table.Double("amount")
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

// ✅ An exact decimal with 2 places, up to 9,999,999,999.99, and one row per provider reference
func createPaymentsTable(ctx context.Context) error {
	return schema.Create(ctx, "payments", func(table *schema.Blueprint) {
		table.ID()
		table.String("reference").Unique()
		table.Decimal("amount", 12, 2)
		table.Timestamps()
	})
}
```

```go
package payments

import (
	"context"

	"go.laravel.com/db"
	"go.laravel.com/numeric"
)

// ✅ The amount is rounded to the column's 2 places before it is stored. reference is the
// payment provider's id from a verified webhook, never client input, so a repeat (the webhook
// sent again, or Laravel's retry after a dropped connection) stores nothing
func Record(ctx context.Context, reference string, amount numeric.Decimal) error {
	_, err := db.Table("payments").InsertOrIgnore(ctx, db.Values{"reference": reference, "amount": amount.Round(2)})

	return err
}
```

## Why

- **Totals add up exactly** once you choose where rounding happens: rounding each line and then summing can differ from summing and then rounding, so pick one place (per line, per invoice) and use it everywhere
- **When the insert succeeds, the value stored is the rounded value the code chose**, not one the column rounded on its own. Since v0.5.0 a plain insert outside a transaction runs again when the connection drops after it ran, storing the payment twice; `InsertOrIgnore` on the unique `reference` makes a repeat a no-op (`index-unique-under-concurrency`)
- **Parse amounts from text** with `numeric.Parse`, "rather than from floats, so they preserve every digit". Since v0.7.0, "You can't compare decimals with `==`. Use `Equal` or `Cmp`, which treat `1.5` and `1.50` as equal". A map keyed by an amount uses its text (`Round` first, since `1.5` and `1.50` have different text). Keep money out of JSON floats: "A `Decimal` encodes to JSON as a string (`"149.99"`), so a JavaScript client keeps every digit"

Reference: `<docs>/database.md` (Dates, times, and decimals) · `<docs>/schema.md` (Column types) · `<docs>/queries.md` (Aggregates) · lab tests `TestTypesDecimalForMoney` · Internal: `query-aggregate-in-the-database`


---

## Keep Database Sessions in UTC, and Compare Times With Values From Go

**Impact: HIGH (Prevents invites that expire hours early and default timestamps that are hours off when a session runs in another time zone)**

## Why It Matters

- **`Timestamp` columns have no time zone on PostgreSQL**: `Timestamp` is "A moment in time, which Laravel writes in UTC: `timestamp` on PostgreSQL", and "Laravel writes every `time.Time` in UTC, whatever its location, and reads times back in UTC"
- **The driver starts the app's sessions in UTC, and session settings can change that**: the source comments of the PostgreSQL driver (`db/postgres/postgres.go`) say connections default to the UTC session time zone unless the URL sets a `timezone` parameter, so that `CURRENT_TIMESTAMP` is the time Go reads back. Add `timezone=` to `DATABASE_URL` (or a `set timezone` in `Init`) and PostgreSQL converts between `timestamp` columns and `now()` in that zone: comparisons shift, and `UseCurrent()` defaults store local wall-clock times in a column that has no zone to say so
- **Compare with the app's clock, bound as a value**: `WherePast`, `WhereFuture` and `WhereGe(.., date.Now(ctx))` send the time from Go: "These conditions read Laravel's clock in UTC from the context when the query runs", which also follows `client.Travel` in tests. Raw `now()` follows neither
- **Tools connect with their own zone**: a `psql` session on a server whose `TimeZone` is not UTC compares these columns the same wrong way; run `set time zone 'UTC'` first
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18** (server `TimeZone` `Asia/Kuala_Lumpur`): the app's own sessions reported `UTC`. With `?timezone=Asia/Kuala_Lumpur` in `DATABASE_URL`, an invite that expires in 2 hours was returned by the Incorrect `Expired` (`expires_at < now()`) and not by the Correct one, and a `UseCurrent()` column read back 8 hours ahead of `date.Now`. `set timezone to 'Asia/Kuala_Lumpur'` in `Init` also changed the app's sessions from `UTC`. With the default URL both functions agreed, and after `client.Travel` 3 hours forward the Correct one returned the invite while the Incorrect one did not. In `psql` with the server's zone, `expires_at < now()` counted the invite as expired; after `set time zone 'UTC'` it did not. A `TimestampTZ("expires_at")` column was created as `timestamp with time zone`, and the same comparison with `now()` did not count an invite that expires in 2 hours as expired, in an app session with the zone in the URL or in `psql` in the server's zone

## Incorrect

```go
package invites

import (
	"context"

	"go.laravel.com/db"
)

// ❌ now() is a timestamptz; compared with the zone-less expires_at, PostgreSQL reads
// expires_at in the session's zone, hours off when that is not UTC. Blind to client.Travel
func Expired(ctx context.Context) ([]int64, error) {
	return db.Select[int64](ctx, "select id from invites where expires_at < now() order by id")
}
```

## Correct

```go
package invites

import (
	"context"

	"go.laravel.com/db"
)

// ✅ WherePast binds Laravel's clock, in UTC, as the comparison value
func Expired(ctx context.Context) ([]int64, error) {
	return db.Table("invites").WherePast("expires_at").OrderBy("id").Pluck[int64](ctx, "id")
}
```

## Why

- **Every time the app writes means UTC**. A `timestamp` column does not enforce it: other writers (a `psql` session, another service) must write UTC too. For columns other systems also write, a column with a time zone records the instant itself: since v0.4.0 the schema builder has `TimestampTZ`, `TimestampsTZ()` and `SoftDeletesTZ()`, "`timestamp with time zone` on PostgreSQL", which read back as `time.Time`
- **Times written by Go stay correct even with a zone in the URL**; it is SQL-side times (`now()`, `current_timestamp`, `UseCurrent()`) whose conversion to or from these columns shifts, so leave `timezone` out of `DATABASE_URL`
- **Show times in the user's zone in Go**, with `In(location)` (laravel-go-best-practices `run-time-and-clock`)

Reference: `<docs>/schema.md` (Column types, Column modifiers) · `<docs>/database.md` (Dates, times, and decimals, Driver options) · `<docs>/queries.md` (Dates) · `<docs>/testing.md` (Time travel) · lab tests `TestTypesTimestampsStayUTC` · Internal: `query-ranges-not-date-functions`


---

## Validate Lengths and Allowed Values to Match the Column

**Impact: MEDIUM (Prevents 500s for input that is simply too long or not an allowed value)**

## Why It Matters

- **`String` has a length limit**: `Char` and `String` hold "Text of up to 255 characters. Set another length with `.Length(n)`". On PostgreSQL `String` is `varchar(255)` (and `Char` is `character(255)`), and a longer value is refused
- **The database error is a `500`**: "A query that fails returns a `*db.QueryError`, so passing it to `web.Fail` from a handler produces a `500` response". `db.FailureOf` has no kind for a value that is too long, so it reports `db.OtherFailure`
- **`Enum` is a check constraint on PostgreSQL**: "Text that must be one of the listed values"; a value outside the list fails with a check violation, also a `500` through `web.Fail`
- **Validate both in the form**: `rule.Max(255)` for a `String` column (or the `.Length(n)` you set), and the same list for an `Enum` column. Use `Text` for text with no natural limit, such as a post body
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18**: posting a 256-character title to the Incorrect handler answered `500` (`value too long for type character varying(255)`, SQLSTATE 22001, `db.FailureOf` `db.OtherFailure`), and the status `pending` answered `500` with a check violation (`db.CheckViolation`). The Correct handler answered `422` with errors for `title` and `status`, and stored a title of 255 `é` characters (510 bytes) with `204`. `table.Enum("status", "draft", "published").Default("draft").Change()` made the column a `varchar` with a `CHECK` constraint. `table.Char("code")` created a `character` column, and a title containing a NUL character passed the Correct rules and answered `500` (`invalid byte sequence for encoding "UTF8": 0x00`)

## Incorrect

```go
package posts

import (
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type StorePost struct {
	Title  string `json:"title"`
	Body   string `json:"body"`
	Status string `json:"status"`
}

// ❌ Nothing limits the title to the column's 255 characters or the status to the
// enum's values, so the database refuses them and the handler answers 500
func (f *StorePost) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Title, rule.Required),
		rule.Field(&f.Body, rule.Required),
		rule.Field(&f.Status, rule.Required),
	)
}

func Store(r *web.Request) *web.Response {
	form, err := r.Validate[StorePost]()
	if err != nil {
		return web.Fail(err)
	}
	user := models.CurrentUser(r) // the route is behind auth.Authenticate

	post := models.Post{UserID: user.ID, Title: form.Title, Body: form.Body, Status: form.Status}
	if err := model.Create(r, &post); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Correct

```go
package posts

import (
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type StorePost struct {
	Title  string `json:"title"`
	Body   string `json:"body"`
	Status string `json:"status"`
}

// ✅ The rules match the columns: String("title") is 255 characters, and
// Enum("status", "draft", "published") allows two values
func (f *StorePost) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Title, rule.Required, rule.Max(255)),
		rule.Field(&f.Body, rule.Required),
		rule.Field(&f.Status, rule.Required, rule.In("draft", "published")),
	)
}

func Store(r *web.Request) *web.Response {
	form, err := r.Validate[StorePost]()
	if err != nil {
		return web.Fail(err)
	}
	user := models.CurrentUser(r) // the route is behind auth.Authenticate

	post := models.Post{UserID: user.ID, Title: form.Title, Body: form.Body, Status: form.Status}
	if err := model.Create(r, &post); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Why

- **Users get a field error they can fix**, not a `500`, for text that is too long or a value outside the list (a NUL character still needs a rule of its own, see below). Since v0.5.0, `model.Create` outside a transaction runs again when the connection drops after the insert ran, which can store the post twice. Where that matters, give the row a unique reference with a unique index, written so a repeat is a no-op (`InsertOrIgnore` returns 0; or, outside a transaction, treat `db.IsUniqueViolation` as already stored), see `index-unique-under-concurrency`
- **`rule.Max` counts what `varchar` counts**: "Lengths count characters, not bytes, and limits are inclusive", so text in any language fits the length. PostgreSQL text cannot hold a NUL character at all: such input still fails as a `500` after validation, so refuse it in the form if clients may send it
- **Keep the column and the rule in step, in the right order for a rolling deploy**: to allow more (a longer `.Length(n)`, a new `Enum` value), migrate the column first and deploy the wider rule after it; to allow less, deploy the narrower rule first, clean up existing rows, then migrate the column. Otherwise one build's input meets the other build's column

Reference: `<docs>/schema.md` (Column types, Changing columns, Check constraints) · `<docs>/database.md` (Handling errors) · `<docs>/validation.md` (Text and choices) · lab tests `TestTypesStringLengthMatchesValidation` · Internal: `index-unique-under-concurrency`


---

## Size DB_MAX_CONNECTIONS for Every Process Together

**Impact: HIGH (Prevents servers and workers that together open more connections than PostgreSQL allows)**

## Why It Matters

- **Each process has its own pool**: "By default, each connection keeps a pool of up to 10 open connections. Under heavy concurrency, you may raise the default connection's pool size with `DB_MAX_CONNECTIONS`, keeping the combined total across every copy of your application below your database server's connection limit". Every web server, queue worker process and scheduler counts, and so does each named connection's `MaxConnections`. With `DB_READ_HOSTS`, each process opens a pool for the writer and one for each replica (`openWriter` and `openReaders` in `db/replicas.go`), so add up the pools that reach each physical server, and keep the total under the usable budget: `max_connections` minus `superuser_reserved_connections`, minus `reserved_connections` when the app's role does not have those slots, minus what other clients use
- **Inside the limit, a full pool makes queries wait**: a request waits for a free connection, so a pool that is too small shows up as latency, and a query whose context ends while it waits (the request is cancelled, a deadline passes) fails
- **Migrations need two**: `migrate` holds its lock on one connection and runs the migrations on another
- **A pooled connection that drops (a server restart, a failover) is replaced, outside transactions**: since v0.5.0, "If Laravel loses the connection while running a query, it reconnects and tries the query once more. This applies to both reads and writes. Laravel skips the retry inside transactions and once the driver starts returning rows", and a connection idle for more than a second is pinged before reuse (the v0.5.0 CHANGELOG: MySQL and MariaDB now match PostgreSQL). Inside a transaction the query fails with `db.LostConnection`. A retried write can apply twice (`index-unique-under-concurrency`)
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18** (`max_connections` 100): with `DB_MAX_CONNECTIONS=3`, six concurrent `select pg_sleep(0.3)` queries showed 3 sessions in `pg_stat_activity` and took about 600 ms in all, with no error. With all 3 busy, a query whose context had a 100 ms deadline failed with `context deadline exceeded` while waiting. `superuser_reserved_connections` was `3` and `reserved_connections` `0`. With `DB_MAX_CONNECTIONS=1`, `migrate:fresh` failed with `migrations need two or more connections, one of them to hold the migration lock: set DB_MAX_CONNECTIONS to 2 or more`. After `pg_terminate_backend` of every session of the pool, the next query succeeded, both at once and after 1.5 seconds idle; a select that ended its own session before returning a row ran twice and succeeded. Inside `db.Transaction`, a query after its session was terminated failed with `terminating connection due to administrator command` (SQLSTATE 57P01), and `db.FailureOf` returned `db.LostConnection`

## Incorrect

```ini
# ❌ 4 web servers x 40, plus 6 queue workers x 40: up to 400 connections
# against PostgreSQL's default max_connections of 100
DB_MAX_CONNECTIONS=40
```

## Correct

```ini
# ✅ Web servers: 4 x 12 = 48
DB_MAX_CONNECTIONS=12
```

```ini
# ✅ Queue worker processes, in their own environment: 6 x 5 = 30.
# 48 + 30 = 78, below max_connections (100), with room for migrations,
# the scheduler and an admin session
DB_MAX_CONNECTIONS=5
```

## Why

- **The total stays under the server's limit** for every server the pools reach
- **Measure before raising it**: a pool that waits is a sign of slow queries as often as of a small pool (`diag-log-slow-queries`). For more processes than the server can take, put a pooler such as PgBouncer in front (not tested here)
- **Read `max_connections`** with `show max_connections`, and subtract what other applications on the same server use

Reference: `<docs>/database.md` (Defining more connections, Handling errors) · `<docs>/migrations.md` (Running migrations in production) · `CHANGELOG.md` (v0.5.0, Lost database connections) · lab tests `TestConnPoolSizePerProcess` · Internal: `conn-statement-timeout`, `diag-log-slow-queries`


---

## With Read Replicas, Add PreventStaleDatabaseReads and Keep DB_STICKY On

**Impact: HIGH (Prevents 404s and old values right after a user saves, when the next request reads a replica that has not caught up)**

## Why It Matters

- **`DB_READ_HOSTS` sends selects to replicas**: "A select outside a transaction reads from a replica, unless it locks rows with `LockForUpdate` or `SharedLock`", and "Replicas can lag briefly behind the primary"
- **The request that writes reads its own writes by default**: "once a request, queued job, or console command writes to a connection, its later reads on that connection use the primary". `DB_STICKY=false` turns that off
- **The next request does not**: a form that saves and redirects to the record's page reads it in a new request, from a replica. "When someone edits a post and the browser loads it again, a replica may still have the old title. To give replicas time to catch up, append `PreventStaleDatabaseReads` to the `web` middleware group". It "must run after the session starts, on both the route that writes and the route that reads"
- **For a single read that must be current, use `db.Writer(r)`**: "To force a single query onto the primary (for example, one that reads a row another request wrote a moment ago), pass `db.Writer(r)` as the context". Since v0.4.0, `model.Fresh` and `model.Refresh` read from the primary on their own (CHANGELOG, Fixed)
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18** (a second database, which never received the writes, as the only replica in `DB_READ_HOSTS`): with the Incorrect middleware, a request that created a post and was then followed by a request to show it got `404`; with the Correct middleware it found the post. Within the creating request, reading the new post found it by default and failed with `404` under `DB_STICKY=false`. A read with `db.Writer(r)` found it in a later request with either middleware, and so did `model.Fresh` and `model.Refresh` with the plain request context

## Incorrect

```go
package bootstrap

import (
	laravel "go.laravel.com"
	"go.laravel.com/auth"
	"go.laravel.com/config"

	"app/models"
)

// ❌ With DB_READ_HOSTS set, the page a save redirects to reads a replica,
// which may not have the row yet
func webMiddleware(m *laravel.Middleware, cfg *config.Config) {
	m.Web.Append(auth.Session[models.User]{})
}
```

## Correct

```go
package bootstrap

import (
	laravel "go.laravel.com"
	"go.laravel.com/auth"
	"go.laravel.com/config"
	"go.laravel.com/middleware"

	"app/models"
)

// ✅ For two seconds after a request writes, the same session reads from the primary
func webMiddleware(m *laravel.Middleware, cfg *config.Config) {
	m.Web.Append(auth.Session[models.User]{})
	m.Web.Append(middleware.PreventStaleDatabaseReads{})
}
```

## Why

- **Users usually see what they just saved**, while other sessions keep reading from the replicas. The middleware is a mitigation, not a guarantee: "For two seconds after a request writes to the default database connection and finishes, later requests in the same session read from that connection's primary". It does not know whether a replica has caught up, and it does not cover other connections, other sessions, or writes it does not track (its source comment in `middleware/database.go`: queries through the raw pool or a `*sql.Stmt` are not tracked), so reads that must be current use `db.Writer`. Pass the function as `Middleware: webMiddleware` in `bootstrap/app.go`, keeping the web middleware the app already appends (such as Inertia's). Its place in the list does not matter: since v0.6.0 Laravel moves it to just after the session starts, before `auth.Session` loads the user (`orderWebMiddleware` in `laravel.go`)
- **The window is a setting**: "If replicas typically take longer to catch up, set a longer window with `middleware.PreventStaleDatabaseReads{Window: 5 * time.Second}`"
- **Jobs and API clients without a session** do not get this (API requests that use the session cookie, with `m.StatefulAPI`, do since v0.7.0: "API requests that use a session follow `PreventStaleDatabaseReads` when your `web` middleware group has it"): pass `db.Writer(ctx)` for reads that must see a write another process just made, and keep `DB_STICKY` at its default

Reference: `<docs>/database.md` (Read and write connections, Preventing stale reads across requests) · `CHANGELOG.md` (v0.4.0, Fixed: `model.Fresh` and `model.Refresh`; v0.7.0, Fixed) · source `laravel.go` · lab tests `TestConnReplicasAndStaleReads` · Internal: `conn-pool-size-per-process`


---

## Set a statement_timeout on Every Connection With Init

**Impact: MEDIUM (Prevents runaway queries from jobs, commands and slow requests that hold connections and locks for minutes)**

## Why It Matters

- **A query has no time limit by default** (`show statement_timeout` is `0`): a missing index or an unexpected plan turns into a query that runs for minutes, holding one of the pool's connections and any locks it took
- **`Init` runs settings on every new pooled connection**: "If every new pooled connection needs session settings (like a PostgreSQL `search_path` or a SQLite `PRAGMA`), list those statements in `Init` on `cfg.Database.Init` or a named `config.Connection`". `set statement_timeout` on `cfg.Database.Init` applies to every connection of the default database's pools, including those of jobs and commands; a named connection takes its own `Init`
- **Not behind a transaction-mode pooler**: "Don't use `Init` for session settings behind a transaction-mode pooler (such as PgBouncer, Neon, or Laravel Cloud Serverless Postgres), because pooled connections are shared across transactions." There, set the limit on the database role (`alter role app set statement_timeout = '5s'`), or connect with the direct URL as the docs suggest (not tested here)
- **The cancelled query is an ordinary error**: `db.FailureOf` has no kind for it and returns `db.OtherFailure`, so `web.Fail` answers `500` and reports it. It is not a lost connection, so Laravel does not run it again (since v0.5.0, a query whose connection drops is retried once, `conn-pool-size-per-process`)
- **Raise it where a long statement is expected**: `migrate` runs with the same `Init`, so give a long migration its own limit with `set local statement_timeout` as its first statement; that lasts until its transaction ends. A `NoTransaction` migration has no transaction for `set local`, so keep each of its statements under the limit (as batched backfills do), and run statements that must take longer, such as a concurrent index build, from a command on a connection with its own `Init`, as the Correct example's `maintenance` connection
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18**: with the Correct `Configure` (and `300ms` instead of `5s` for the test), `show statement_timeout` returned `300ms` on two different pooled connections, and `select pg_sleep(1)` failed after about 300 ms (not 600: it ran once) with `canceling statement due to statement timeout` (SQLSTATE 57014, `db.OtherFailure`). Inside a transaction that ran `set local statement_timeout = '2s'` first, the same `pg_sleep(1)` succeeded, and the next query outside it was back at `300ms`. A migration that ran `select pg_sleep(1)` failed under `migrate` with the same error, and passed with `set local statement_timeout = '2s'` first. On `db.Connection(ctx, "maintenance")`, `show statement_timeout` returned `0` and `select pg_sleep(1)` succeeded. Without `Init`, `show statement_timeout` returned `0`

## Incorrect

```go
package bootstrap

import "go.laravel.com/config"

// ❌ No limit: a bad query runs until it finishes, however long that takes
func configure(cfg *config.Config, env *config.Env) {
	cfg.Database.Init = []string{"set search_path to public"}
}
```

## Correct

```go
package bootstrap

import "go.laravel.com/config"

// ✅ Every pooled connection cancels statements that run longer than 5 seconds. Commands
// that run long statements on purpose (index builds, backfills) use the "maintenance"
// connection to the same database, with no limit: db.Connection(ctx, "maintenance")
func configure(cfg *config.Config, env *config.Env) {
	cfg.Database.Init = []string{"set statement_timeout = '5s'"}
	cfg.Database.Connections = map[string]config.Connection{
		"maintenance": {URL: cfg.Database.URL, MaxConnections: 2, Init: []string{"set statement_timeout = 0"}},
	}
}
```

## Why

- **One bad statement cannot run for minutes**. The limit is per statement: it does not bound the time spent waiting for a pool connection (the request's context does), or how long an open transaction holds its locks between statements
- **Pick a limit above your slowest legitimate request**, and find the slow ones first (`diag-log-slow-queries`)
- **Pass `configure` as `Configure` in your options**; the docs show it as "your options' `configure` function", which "Laravel runs for your application and its tests"

Reference: `<docs>/database.md` (Defining more connections, Handling errors) · `<docs>/configuration.md` (Changing Laravel's configuration) · lab tests `TestConnStatementTimeout` · Internal: `conn-pool-size-per-process`, `migrate-set-lock-timeout`, `diag-log-slow-queries`


---

## Forget Cached Query Results After the Commit, Not Inside the Transaction

**Impact: MEDIUM (Narrows the window in which a write leaves the old value cached for the key's whole lifetime)**

## Why It Matters

- **`cache.Remember` caches what a query returns**: "it returns the cached value if there is one, or calls your function and stores what the function returns for the given duration". A write must forget the key, or readers see the old value until it expires
- **Inside a transaction, a cache outside the database forgets at once, before the commit** (tested with `memory`; `redis` is not in the transaction either): another request that reads in between misses the cache, queries the database (which still shows the old, committed row) and caches the old value again. Only the `database` store on the same database joins the transaction: "Writes to the database cache store join it too, when the cache lives on the same database"
- **Hold the forget until the commit**: "`db.AfterCommit` registers that work from anywhere inside a transaction", and "Inside a savepoint, the function waits until the outermost transaction commits". If the transaction rolls back, the key is not forgotten
- **Concurrent misses each run the query**: "If several requests miss the cache at the same time, each of them calls the function. When the work should only run once at a time, coordinate it with an atomic lock", or use `cache.Flexible` to serve the old value while one refresh runs (with the `ctx` it gives, see laravel-go-best-practices `run-background-not-go-func`)
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18** (`CACHE_STORE=memory`): `Rename` ran inside a caller's transaction, and another request (outside it) read the title before that transaction committed. With the Incorrect `Rename`, the cache still held the old title after the commit; with the Correct one, the next read after the commit returned the new title.

## Incorrect

```go
package posts

import (
	"context"
	"fmt"
	"time"

	"go.laravel.com/cache"
	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

// Title and Rename trust their caller: the handler has already found the post through the
// user's scope (or a policy allowed it), and the cached title is visible to every such reader.
// Call Title outside any transaction, so it never caches a title that is not committed
func Title(ctx context.Context, id int64) (string, error) {
	return cache.Remember(ctx, fmt.Sprintf("posts:%d:title", id), time.Hour, func(ctx context.Context) (string, error) {
		return model.Query[models.Post]().WhereEq("id", id).Value[string](ctx, "title")
	})
}

// ❌ The key is forgotten before the commit; a read in between caches the old title again
func Rename(ctx context.Context, id int64, title string) error {
	return db.Transaction(ctx, func(ctx context.Context) error {
		_, err := model.Query[models.Post]().WhereEq("id", id).Update(ctx, db.Values{"title": title})
		if err != nil {
			return err
		}

		return cache.Forget(ctx, fmt.Sprintf("posts:%d:title", id))
	})
}
```

## Correct

```go
package posts

import (
	"context"
	"fmt"
	"time"

	"go.laravel.com/cache"
	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

// Title and Rename trust their caller: the handler has already found the post through the
// user's scope (or a policy allowed it), and the cached title is visible to every such reader.
// Call Title outside any transaction, so it never caches a title that is not committed
func Title(ctx context.Context, id int64) (string, error) {
	return cache.Remember(ctx, fmt.Sprintf("posts:%d:title", id), time.Hour, func(ctx context.Context) (string, error) {
		return model.Query[models.Post]().WhereEq("id", id).Value[string](ctx, "title")
	})
}

// ✅ The key is forgotten once the new title is committed (or never, on a rollback)
func Rename(ctx context.Context, id int64, title string) error {
	return db.Transaction(ctx, func(ctx context.Context) error {
		_, err := model.Query[models.Post]().WhereEq("id", id).Update(ctx, db.Values{"title": title})
		if err != nil {
			return err
		}

		return db.AfterCommit(ctx, func(ctx context.Context) error {
			return cache.Forget(ctx, fmt.Sprintf("posts:%d:title", id))
		})
	})
}
```

## Why

- **The window shrinks, it does not close**: `Remember` runs the function and then stores its result, so a reader that loaded the old row just before the commit can still store it just after the forget. Against that race, put a version in the key that the write bumps, or coordinate fills and forgets with a lock; a short lifetime bounds how long it lasts. A separate cause is a fill that reads a lagging replica, which can store old data at any time; fill from the primary (`db.Writer(ctx)`) to rule that out
- **Never fill a shared cache from inside a write transaction**: a fill there could store a title that is then rolled back, so call `Title` only outside transactions
- **A forget after the commit can be missed**: a failed one is reported, not returned ("`Transaction` reports the error as a `*db.AfterCommitError` and returns `nil`"), and "Held functions live in memory, so they are lost if the process stops before they run". Keep cache lifetimes short enough that a missed forget heals itself
- **Use a shared store** (`database` or `redis`) so every server forgets the same key (laravel-go-best-practices `ops-shared-cache-store`). This rule builds on laravel-go-best-practices `data-side-effects-after-commit`, which holds mail and other side effects for the commit the same way

Reference: `<docs>/cache.md` (Retrieve and store, Stale while revalidate, Removing items) · `<docs>/database.md` (Transactions, Work after the commit) · lab tests `TestConnCacheForgetAfterCommit` · Internal: `lock-same-order-and-retry`


---

## Read EXPLAIN (ANALYZE, BUFFERS) of the SQL the Code Builds, on Real Data Sizes

**Impact: HIGH (Prevents index decisions made from guesses, estimates or a development table with a few rows)**

## Why It Matters

- **Get the exact SQL from the query itself**: "To inspect the SQL and bound values a query will send to the database without running it, call `ToSQL`". Model queries have `ToSQL` too. Explain that SQL with those values, not a hand-written copy
- **`EXPLAIN` alone shows estimates; `ANALYZE` runs the query** and adds the real row counts and times, and `BUFFERS` how many blocks each node touched (`shared hit` found in PostgreSQL's shared buffers plus `read` brought into them, from the operating system's cache or the disk; a parent node's counts include its children's). Look for `Seq Scan` on a large table, `Rows Removed by Filter` far above the rows returned, and blocks touched (hit plus read) far above the rows returned at the same node (`index-composite-column-order`)
- **`ANALYZE` really runs the statement**, and the rollback undoes row changes, not every effect: a `select` that calls `nextval` (or a function that writes) still advances the sequence. Run plain `EXPLAIN` first; run `ANALYZE` on a copy of the data unless you know the statement has no such effects
- **Plans depend on table size**: on a table of 100 rows PostgreSQL read the whole table although an index fitted, so a development database says little about production. Explain on a copy with production-sized data, after `analyze`
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18**: `ToSQL` gave `select * from "posts" where "user_id" = $1` with `[42]`, and both functions ran `explain` on that SQL and its values. For `WhereRaw("attributes ?? 'color'")`, `ToSQL` gave `attributes ? 'color'`; the Incorrect function failed on it and the Correct one returned the plan. The Incorrect output had no `actual time`; the Correct one had `actual time` and `Buffers`. Explaining a `delete` with the Correct function left every row in place, but explaining `select nextval('posts_id_seq')` advanced the sequence by one. With an index on `user_id`, the same query ran as a `Seq Scan` on 100 posts and as a `Bitmap Index Scan` on `posts_user_id_index` on 200,000

## Incorrect

```go
package diagnose

import (
	"context"
	"strings"

	"go.laravel.com/db"
)

// ❌ Estimates only: no real row counts, times or buffers. And db.Select binds its SQL
// again, so a ? that ToSQL left as an operator (jsonb's ?) becomes a placeholder
func Explain(ctx context.Context, q *db.Query) (string, error) {
	sql, args, err := q.ToSQL(ctx)
	if err != nil {
		return "", err
	}

	lines, err := db.Select[string](ctx, "explain "+sql, args...)

	return strings.Join(lines, "\n"), err
}
```

## Correct

```go
package diagnose

import (
	"context"
	"errors"
	"strings"

	"go.laravel.com/db"
)

var errRollBack = errors.New("roll back the explained statement")

// ✅ Runs the query with ANALYZE and BUFFERS inside a transaction that always rolls back.
// sql is ToSQL output or SQL you wrote, never request input. It is already in PostgreSQL's
// form ($1, and ? only as an operator), so it goes through QueryContext as written
func Explain(ctx context.Context, sql string, args ...any) (string, error) {
	var plan []string
	err := db.Transaction(ctx, func(ctx context.Context) error {
		rows, err := db.From(ctx).QueryContext(ctx, "explain (analyze, buffers) "+sql, args...)
		if err != nil {
			return err
		}
		defer rows.Close()
		for rows.Next() {
			var line string
			if err := rows.Scan(&line); err != nil {
				return err
			}
			plan = append(plan, line)
		}
		if err := rows.Err(); err != nil {
			return err
		}

		return errRollBack
	})
	// Only the bare sentinel means success: a failed rollback comes back joined to it
	if err != errRollBack {
		return "", err
	}

	return strings.Join(plan, "\n"), nil
}
```

## Why

- **The plan is close to what production gets** only when the rest matches too: the same role, settings, data sizes and values, and the same server. The transaction runs on the primary even when the original read goes to a replica, and the `explain` prefix makes a separate statement with its own prepared-plan history
- **Pass it the SQL and values from `ToSQL`**, of a `db.Table` or a model query, or the SQL a query listener logged (`diag-log-slow-queries`) with values you choose. Run it from a console command or a test against a copy of production data, never with request input
- **Compare the error with the sentinel itself**: when a rollback fails, `db.Transaction` returns it joined to the function's error (`db/tx.go`), which `errors.Is(err, errRollBack)` would still accept
- **Then fix the cause**: an index (`index-foreign-key-columns`, `index-composite-column-order`), a range instead of a function on the column (`query-ranges-not-date-functions`), or less data (`query-exists-not-count`, `query-cursor-pagination-for-deep-pages`)

Reference: `<docs>/queries.md` (Debugging) · `<docs>/database.md` (Running a select query, Transactions, Using database/sql directly) · source `db/tx.go` · lab tests `TestDiagExplainTheBuiltQuery` · Internal: `diag-log-slow-queries`, `index-composite-column-order`, `index-foreign-key-columns`, `query-ranges-not-date-functions`, `query-exists-not-count`, `query-cursor-pagination-for-deep-pages`


---

## Log Slow Queries With a QueryListener, Without Querying From It

**Impact: MEDIUM (Prevents slow queries going unnoticed, and slow-query records that vanish with the transaction that ran the query)**

## Why It Matters

- **The framework reports each query's duration**: "To act on each query your application runs (for example, to report slow ones), give your options a `QueryListener`". It "receives the context that ran the query and a `db.ExecutedQuery`, exposing `SQL`, `Duration`, `Dialect`, and `Connection`", and "The SQL keeps its placeholders but not the bound values". That keeps out values bound with `?`, not literals written into the SQL text itself (a `WhereRaw` with an inline value, a comment), so bind every value that may be secret
- **Only successful queries reach the listener**: "Laravel calls the listener after every successful query across all connections", so a query cancelled by `statement_timeout` (`conn-statement-timeout`) or failing with an error is not in this log; failed queries come back as errors to the code that ran them, which `web.Fail` reports
- **Log, do not query, from the listener**: the context it receives is the one that ran the query, so a write with it joins that query's transaction and disappears when it rolls back, and the write is itself a query the listener then sees. "The listener runs before the query returns (or once the rows close for queries that return rows), so keep it fast"
- **For local work, `LOG_LEVEL=debug` logs every query**: "Laravel then logs each query with its SQL and how long it took, leaving out the bound values"
- **`pg_stat_statements` needs the server's configuration**: creating the extension succeeds, but reading it fails until the server loads it at start. On v0.7.0 `migrate:fresh` keeps it, "leaving installed extensions (like `citext` or PostGIS) and their objects intact"
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18**: with the Correct listener, `select pg_sleep(0.6)` produced one `slow query` log record with `sql="select pg_sleep(0.6)"` and a duration of about 600 ms, and a slow query with a bound email logged `$1`, not the email. A `select pg_sleep(1)` cancelled by a 300 ms `statement_timeout` produced no record. When a trigger made the Incorrect listener's own insert slow, the listener logged its own insert as a slow query as well. With the Incorrect listener, a slow query outside a transaction left a row in `slow_queries`, and one inside a transaction that then rolled back left none. `select .. from pg_stat_statements` failed with `pg_stat_statements must be loaded via "shared_preload_libraries"` (SQLSTATE 55000), and with the extension installed `migrate:fresh` succeeded and left the extension and its `pg_stat_statements_info` view in place

## Incorrect

```go
package bootstrap

import (
	"context"
	"time"

	"go.laravel.com/db"
)

// ❌ The insert runs with the slow query's context: inside a transaction it joins it,
// and the record is lost when that transaction rolls back
func logSlowQuery(ctx context.Context, q db.ExecutedQuery) {
	if q.Duration > 500*time.Millisecond {
		_, _ = db.Exec(ctx, "insert into slow_queries (sql, duration_ms) values (?, ?)", q.SQL, q.Duration.Milliseconds())
	}
}
```

## Correct

```go
package bootstrap

import (
	"context"
	"log/slog"
	"time"

	"go.laravel.com/db"
)

// ✅ Logged through slog with the query's context, never written
// with the query's own transaction. Register it as QueryListener: logSlowQuery in Options
func logSlowQuery(ctx context.Context, q db.ExecutedQuery) {
	if q.Duration > 500*time.Millisecond {
		slog.WarnContext(ctx, "slow query",
			"connection", q.Connection,
			"sql", q.SQL,
			"duration", q.Duration,
		)
	}
}
```

## Why

- **Every slow query that succeeds through Laravel's connection is recorded with its SQL**, and the record survives a rollback. Queries through the `*sql.DB` from `Pool` are not: they "skip Laravel's query listeners". A listener that writes to the database recurses if its own write is slow enough to cross the threshold
- **Then explain it** with values of your own choosing (`diag-explain-the-built-query`)
- **Pick the threshold from your latency budget**, below the `statement_timeout` (`conn-statement-timeout`)

Reference: `<docs>/database.md` (Logging queries, Listening for queries) · `<docs>/logging.md` · `<docs>/migrations.md` (Rebuilding the database) · lab tests `TestDiagLogSlowQueries` (also for `pg_stat_statements` and `migrate:fresh`) · Internal: `diag-explain-the-built-query`, `conn-statement-timeout`
