---
title: Set a statement_timeout on Every Connection With Init
impact: MEDIUM
impactDescription: Prevents runaway queries from jobs, commands and slow requests that hold connections and locks for minutes
tags: laravel-go, postgresql, connections, statement-timeout, init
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
