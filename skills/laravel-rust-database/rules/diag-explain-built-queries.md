---
title: Find Slow Queries With db::listen, Then EXPLAIN the SQL the Builder Sends
impact: HIGH
impactDescription: Prevents tuning a hand-written query that differs from what the app actually runs
tags: laravel-rust, rust, postgresql, explain, diagnostics, db-listen, to-sql
---

## Find Slow Queries With db::listen, Then EXPLAIN the SQL the Builder Sends

**Impact: HIGH (Prevents tuning a hand-written query that differs from what the app actually runs)**

## Why It Matters

- **Find them**: "To see each query your application runs (for example, to log slow ones), register a listener with `db::listen`. Do it in a `booted` callback in `src/app.rs`". The listener gets `sql`, `elapsed` and `location` (where the query was built: the app's line for a `db::table` query in the test, but a line inside the framework's `model/query.rs` for a model query), and "leaving `value` as `None` by default so passwords and tokens stay out of your logs"
- **What the listener does not see**: it receives "every successful query", so a query that fails (a statement timeout, a lock timeout) is not reported; log errors separately. `elapsed` does not include the wait for a pooled connection (the doc comment on `QueryInfo::elapsed` in the `laravel-rust-database` crate says so, and the `ops-pool-size` test showed it), so a slow request with fast queries may be waiting for the pool (`ops-pool-size`)
- **Explain what the builder sends, not a rewrite of it**: the builder's SQL is often not what you would type. On PostgreSQL `Order::placed_at.is_today()` sends `"orders"."placed_at"::date = $1`, `Post::title.contains(..)` sends `"posts"."title"::text ilike $1`, and `json_contains` wraps its test in `coalesce(..)`. `cursor_paginate` adds its cursor condition (since 0.4.0 a row comparison when two or more order columns all sort in the same direction, or a bound on the first column plus an `or` when directions are mixed; an `or` before) when it runs, so `to_sql()` on the query you built does not show it, and this helper does not explain it; the listener's `sql` shows it, without the values.
- **Read the plan**: it shows the plan PostgreSQL chose for this query and these values, not every plan it could use. A `Seq Scan` with a large `Rows Removed by Filter` means the chosen plan read rows the filter then discarded; an `Index Scan` that removes many rows means the index served only part of the filter (`index-composite-order`); a condition listed under `Filter` rather than `Index Cond` was checked row by row; a `Sort` above a scan means the chosen plan did not read in index order. `EXPLAIN ANALYZE` runs the query, so the helper only adds `ANALYZE` when asked
- **Same connection, same context**: the helper explains on the default connection's writer (`use_write_connection()`). A query that runs on a named connection, or on a replica, may get another plan there; explain it on that connection
- **Tested on laravel-rust 0.5.0 on PostgreSQL 18** (200,000 orders, an index on `placed_at`): the Incorrect hand-written range query showed an `Index Only Scan` on `orders_placed_at_index`, while the app's `is_today()` query, explained with the Correct helper, applied `(placed_at)::date = ...` as a `Filter` and read every row. A listener registered with `db::listen` received the `SELECT` with `elapsed` and `location`, and binding values of `None`; a query cancelled by `statement_timeout` did not reach it. `to_sql()` of `json_contains` showed `coalesce(("attributes")::jsonb @> $1, false)`

## Incorrect

```rust
use laravel::db;

// ❌ Explains a query typed by hand: the app sends "orders"."placed_at"::date = $1, which plans differently
pub async fn explain_todays_orders() -> laravel::Result<Vec<String>> {
    db::query!(
        "EXPLAIN ANALYZE SELECT count(*) FROM orders WHERE placed_at >= current_date AND placed_at < current_date + 1"
    )
    .select_as::<String>()
    .await
}
```

## Correct

```rust
use laravel::db::{self, Builder, col};
use laravel::db::AssertSqlSafe;
use laravel::time::ToSpan;

use crate::models::Order;

/// EXPLAIN of a SELECT builder query's SQL and bindings, on the default connection's writer.
/// For builder queries written in code only: `to_sql()` text holds placeholders, but any
/// `db::raw!` fragment in the builder is embedded as written. `to_sql()` compiles a SELECT;
/// builder updates and deletes are not covered. `analyze` runs the query (EXPLAIN ANALYZE),
/// which can take locks and run functions it calls: use it only where running the query is safe.
pub async fn explain<M>(query: &Builder<M>, analyze: bool) -> laravel::Result<Vec<String>> {
    let sql = query.to_sql()?;
    let options = if analyze { "ANALYZE, BUFFERS" } else { "COSTS" };

    let mut explain = db::default_connection()?.query(AssertSqlSafe(format!("EXPLAIN ({options}) {}", sql.text())));

    for binding in sql.bindings() {
        explain = explain.bind(binding.clone());
    }

    explain.use_write_connection().select_as::<String>().await
}

/// The plan for the query the handler builds, replayed on the writer.
pub async fn explain_todays_orders() -> laravel::Result<Vec<String>> {
    explain(&Order::query().filter(Order::placed_at.is_today()).select_column(col("*").count()), true).await
}

/// Called once from a `booted` callback in src/app.rs.
pub fn log_slow_queries() {
    db::listen(|query| {
        if query.elapsed > 500.milliseconds() {
            tracing::warn!(
                connection = %query.connection,
                sql = %query.sql,
                elapsed = %query.elapsed,
                location = %query.location,
                "Slow query",
            );
        }
    });
}
```

## Why

- **You look at the plan PostgreSQL chooses for the SQL the app sends**, with those values, in your diagnostic session
- **No values are pasted into SQL**: the helper binds them; keep its input to builder queries written in code (`input-raw-sql` in `laravel-rust-audit`)

Reference: `<docs>/database.md` (Listening for queries) · `<docs>/queries.md` (Debugging, Raw expressions) · Internal: `index-composite-order`, `query-dates-as-ranges`, `ops-pool-size`, `laravel-rust-audit`
