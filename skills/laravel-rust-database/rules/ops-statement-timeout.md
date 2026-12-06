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
- **Set it on every pool**: "`initialize` runs SQL each time the pool opens a new connection". Chain it on each connection in `src/config/database.rs` that runs app queries (the starter's default connection is named `postgres`; add it to named connections such as `reporting` too). `apply_env` keeps it on the default connection ("the connection keeps the settings whose variables aren't set")
- **Raise it where work is meant to be long, to another finite value**: a report or a migration can run `SET LOCAL statement_timeout = '10min'` as the first statement in its transaction; `SET LOCAL` ends with the transaction; call such code outside any other transaction. In a migration that takes `&AnyConnection`, each statement commits on its own, so a `SET LOCAL` there has no effect on the next statement: run the long statement inside `connection.transaction(..)` with its own `SET LOCAL`, or keep each batch under the limit. A concurrent index build runs outside any transaction, so it gets the connection's limit (`schema-online-index-retries`)
- **Failed queries do not reach `db::listen`**, which receives "every successful query", so log the error itself (`diag-explain-built-queries`)
- **Tested on laravel-rust 0.2.0 on PostgreSQL 18**: on a connection configured without `initialize` and a pool of 5, after the Incorrect one-off `SET` of 200 ms, 5 concurrent `SHOW statement_timeout` queries reported `200ms` on one connection and `0` on the others. With the Correct section, every connection reported `5s`, a `pg_sleep(6)` failed after about 5 s with `canceling statement due to statement timeout`, and a `pg_sleep(6)` after `SET LOCAL statement_timeout = '10s'` in a transaction completed; afterwards every connection showed `5s` again. `rebuild_report` refreshed the view with `CONCURRENTLY` (the view had a unique index on `month`)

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

Reference: `<docs>/database.md` (Driver options, Read and write connections, Listening for queries) · `<docs>/configuration.md` · Internal: `schema-online-index-retries`, `ops-pool-size`, `lock-bounded-waits`
