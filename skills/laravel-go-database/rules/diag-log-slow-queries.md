---
title: Log Slow Queries With a QueryListener, Without Querying From It
impact: MEDIUM
impactDescription: Prevents slow queries going unnoticed, and slow-query records that vanish with the transaction that ran the query
tags: laravel-go, postgresql, query-listener, slow-queries, logging, diagnosing
---

## Log Slow Queries With a QueryListener, Without Querying From It

**Impact: MEDIUM (Prevents slow queries going unnoticed, and slow-query records that vanish with the transaction that ran the query)**

## Why It Matters

- **The framework reports each query's duration**: "To act on each query your application runs (for example, to report slow ones), give your options a `QueryListener`". It "receives the context that ran the query and a `db.ExecutedQuery`, exposing `SQL`, `Duration`, `Dialect`, and `Connection`", and "The SQL keeps its placeholders but not the bound values". That keeps out values bound with `?`, not literals written into the SQL text itself (a `WhereRaw` with an inline value, a comment), so bind every value that may be secret
- **Only successful queries reach the listener**: "Laravel calls the listener after every successful query across all connections", so a query cancelled by `statement_timeout` (`conn-statement-timeout`) or failing with an error is not in this log; failed queries come back as errors to the code that ran them, which `web.Fail` reports
- **Log, do not query, from the listener**: the context it receives is the one that ran the query, so a write with it joins that query's transaction and disappears when it rolls back, and the write is itself a query the listener then sees. "The listener runs before the query returns (or once the rows close for queries that return rows), so keep it fast"
- **For local work, `LOG_LEVEL=debug` logs every query**: "Laravel then logs each query with its SQL and how long it took, leaving out the bound values"
- **`pg_stat_statements` needs the server's configuration**: creating the extension succeeds, but reading it fails until the server loads it at start. On v0.3.0 `migrate:fresh` keeps it, "leaving installed extensions (like `citext` or PostGIS) and their objects intact"; on v0.2.0 it failed to drop the extension's views
- **Tested on go.laravel.com v0.3.0 on PostgreSQL 18**: with the Correct listener, `select pg_sleep(0.6)` produced one `slow query` log record with `sql="select pg_sleep(0.6)"` and a duration of about 600 ms, and a slow query with a bound email logged `$1`, not the email. A `select pg_sleep(1)` cancelled by a 300 ms `statement_timeout` produced no record. When a trigger made the Incorrect listener's own insert slow, the listener logged its own insert as a slow query as well. With the Incorrect listener, a slow query outside a transaction left a row in `slow_queries`, and one inside a transaction that then rolled back left none. `select .. from pg_stat_statements` failed with `pg_stat_statements must be loaded via "shared_preload_libraries"` (SQLSTATE 55000), and with the extension installed `migrate:fresh` succeeded and left the extension and its `pg_stat_statements_info` view in place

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
