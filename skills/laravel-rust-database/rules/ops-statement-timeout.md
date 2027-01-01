---
title: Set statement_timeout With initialize, Not With a One-Off SET
impact: MEDIUM
impactDescription: Prevents runaway queries holding connections and locks indefinitely, and timeouts that apply to one pooled connection only
tags: laravel-rust, rust, postgresql, statement-timeout, connection-pool, configuration
---

## Set statement_timeout With initialize, Not With a One-Off SET

**Impact: MEDIUM (Prevents runaway queries holding connections and locks indefinitely, and timeouts that apply to one pooled connection only)**

## Why It Matters

- **No limit by default**: a query with a bad plan, or one waiting on a lock, runs until it finishes, holding a pooled connection (`ops-pool-size`) and whatever it has locked
- **A plain `SET` reaches one connection**: `db::query!("SET statement_timeout = ..")` runs on whichever pooled connection the query gets; the other connections in the pool keep the server's default
- **Set it on every pool**: "When you need to run SQL statements each time the pool opens a new physical connection, call `initialize` in `src/config/database.rs`". Chain it on each connection in `src/config/database.rs` that runs app queries (the starter's default connection is named `postgres`; add it to named connections such as `reporting` too). `apply_env` keeps it on the default connection ("the connection keeps the settings whose variables aren't set")
- **Raise it where work is meant to be long, to another finite value**: a report or a migration can run `SET LOCAL statement_timeout = '10min'` as the first statement in its transaction; `SET LOCAL` ends with the transaction; call such code outside any other transaction. In a migration that takes `&Connection`, each statement commits on its own, so a `SET LOCAL` there has no effect on the next statement: run the long statement inside `connection.transaction(..)` with its own `SET LOCAL`, or keep each batch under the limit. A concurrent index build runs outside any transaction, so it gets the connection's limit (`schema-online-index-retries`)
- **Session settings only, not the time zone**: Laravel sets each new PostgreSQL connection to UTC (`SET TIME ZONE 'UTC'` in the `laravel-rust-database` driver), and `initialize` runs after that. A `SET TIME ZONE` in `initialize` therefore changes the zone used to store times in `timestamp` columns (see the test below). A `timezone=` or `options=-c TimeZone=..` in `DATABASE_URL` did not change it on 0.5.0 (not retested on 0.7.0)
- **Failed queries do not reach `db::listen`**, which receives "every successful query", so log the error itself (`diag-explain-built-queries`)
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18**: on a connection configured without `initialize` and a pool of 5, after the Incorrect one-off `SET` of 200 ms, 5 concurrent `SHOW statement_timeout` queries reported `200ms` on one connection and `0` on the others. With the Correct section, every connection reported `5s`, a `pg_sleep(6)` failed after about 5 s with `canceling statement due to statement timeout`, and a `pg_sleep(6)` after `SET LOCAL statement_timeout = '10s'` in a transaction completed; afterwards every connection showed `5s` again. `rebuild_report` refreshed the view with `CONCURRENTLY` (the view had a unique index on `month`). With `?timezone=Asia/Kuala_Lumpur` or `?options=-c%20TimeZone%3DAsia%2FKuala_Lumpur` in the URL, `SHOW TimeZone` returned `UTC` and the time `2026-01-01T12:00:00Z` was stored as `2026-01-01 12:00:00` and read back unchanged; with an `initialize` that ran `SET TIME ZONE 'Asia/Kuala_Lumpur'` it was stored as `2026-01-01 20:00:00` and read back as `2026-01-01T20:00:00Z`, eight hours off

## Incorrect

```rust
use laravel::db;

// ❌ Runs on one pooled connection; the others never get the timeout
pub async fn limit_query_time() -> laravel::Result<()> {
    db::query!("SET statement_timeout = '200ms'").statement().await?;

    Ok(())
}
```

## Correct

```rust
use laravel::config::database::{ConnectionConfig, Database};
use laravel::config::{self, Env};

// ✅ src/config/database.rs: each new connection of the `postgres` pool (the starter's default,
// selected by DB_CONNECTION=postgres) starts with a 5-second limit; give other pools the same
#[config::section]
fn database(env: &Env) -> Database {
    let mut database = Database::from_env(env);

    database
        .add_connection(
            "postgres",
            ConnectionConfig::new("postgres://postgres@127.0.0.1/laravel").initialize("SET statement_timeout = '5s'"),
        )
        .apply_env(env);

    database
}
```

```rust
use laravel::db;

// ✅ A job that is meant to run long raises the limit, to another finite value, for its own
// transaction. Call it outside any other transaction
pub async fn rebuild_report() -> laravel::Result<()> {
    db::transaction(async |_| {
        db::query!("SET LOCAL statement_timeout = '10min'").statement().await?;

        // CONCURRENTLY keeps the view readable. The view must already be populated and have a
        // unique index on plain columns covering every row (here: monthly_sales (month)), and the
        // job's role needs the MAINTAIN privilege on it (PostgreSQL's REFRESH MATERIALIZED VIEW docs)
        db::query!("REFRESH MATERIALIZED VIEW CONCURRENTLY monthly_sales").statement().await?;

        Ok(())
    })
    .await
}
```

## Why

- **Every connection of a configured pool has the same limit**, whichever one a query gets
- **Long work is an explicit exception**, visible in the code that needs it

Reference: `<docs>/database.md` (Connection options and session initialization, Read and write connections, Listening for queries) · `<docs>/configuration.md` · Internal: `schema-online-index-retries`, `ops-pool-size`, `lock-bounded-waits`
