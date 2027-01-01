---
title: With Read Replicas, Add PreventStaleDatabaseReads and Keep DB_STICKY On
impact: HIGH
impactDescription: Prevents 404s and old values right after a user saves, when the next request reads a replica that has not caught up
tags: laravel-go, postgresql, read-replicas, sticky, stale-reads, middleware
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
