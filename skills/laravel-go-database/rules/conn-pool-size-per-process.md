---
title: Size DB_MAX_CONNECTIONS for Every Process Together
impact: HIGH
impactDescription: Prevents servers and workers that together open more connections than PostgreSQL allows
tags: laravel-go, postgresql, connections, pool, max-connections, deployment
---

## Size DB_MAX_CONNECTIONS for Every Process Together

**Impact: HIGH (Prevents servers and workers that together open more connections than PostgreSQL allows)**

## Why It Matters

- **Each process has its own pool**: "By default, each connection keeps a pool of up to 10 open connections. Under heavy concurrency, you may raise the default connection's pool size with `DB_MAX_CONNECTIONS`, keeping the combined total across every copy of your application below your database server's connection limit". Every web server, queue worker process and scheduler counts, and so does each named connection's `MaxConnections`. With `DB_READ_HOSTS`, each process opens a pool for the writer and one for each replica (`openWriter` and `openReaders` in `db/replicas.go`), so add up the pools that reach each physical server, and keep the total under the usable budget: `max_connections` minus `superuser_reserved_connections`, minus `reserved_connections` when the app's role does not have those slots, minus what other clients use
- **Inside the limit, a full pool makes queries wait**: a request waits for a free connection, so a pool that is too small shows up as latency, and a query whose context ends while it waits (the request is cancelled, a deadline passes) fails
- **Migrations need two**: `migrate` holds its lock on one connection and runs the migrations on another
- **A pooled connection that drops (a server restart, a failover) is replaced, outside transactions**: since v0.5.0, "If Laravel loses the connection while running a query, it reconnects and tries the query once more. This applies to both reads and writes. Laravel skips the retry inside transactions and once the driver starts returning rows", and a connection idle for more than a second is pinged before reuse (the v0.5.0 CHANGELOG: MySQL and MariaDB now match PostgreSQL). Inside a transaction the query fails with `db.LostConnection`. A retried write can apply twice (`index-unique-under-concurrency`)
- **Tested on go.laravel.com v0.5.0 on PostgreSQL 18** (`max_connections` 100): with `DB_MAX_CONNECTIONS=3`, six concurrent `select pg_sleep(0.3)` queries showed 3 sessions in `pg_stat_activity` and took about 600 ms in all, with no error. With all 3 busy, a query whose context had a 100 ms deadline failed with `context deadline exceeded` while waiting. `superuser_reserved_connections` was `3` and `reserved_connections` `0`. With `DB_MAX_CONNECTIONS=1`, `migrate:fresh` failed with `migrations need two or more connections, one of them to hold the migration lock: set DB_MAX_CONNECTIONS to 2 or more`. After `pg_terminate_backend` of every session of the pool, the next query succeeded, both at once and after 1.5 seconds idle; a select that ended its own session before returning a row ran twice and succeeded. Inside `db.Transaction`, a query after its session was terminated failed with `terminating connection due to administrator command` (SQLSTATE 57P01), and `db.FailureOf` returned `db.LostConnection`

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
