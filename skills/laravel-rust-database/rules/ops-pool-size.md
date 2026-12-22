---
title: Size the Pool for Every Process, and Never Hold a Connection Across Slow Work
impact: HIGH
impactDescription: Prevents requests stalling for a pooled connection, and processes that together exceed max_connections
tags: laravel-rust, rust, postgresql, connection-pool, max-connections, transactions, performance
---

## Size the Pool for Every Process, and Never Hold a Connection Across Slow Work

**Impact: HIGH (Prevents requests stalling for a pooled connection, and processes that together exceed max_connections)**

## Why It Matters

- **Each pool is separate**: "By default, each connection maintains a pool of up to 10 open connections." Raise it with `DB_MAX_CONNECTIONS` (or `max_connections` on a `ConnectionConfig`), "keeping the combined total across all application instances below your database server's connection limit". Budget per PostgreSQL server: add up every process (web servers, queue workers, the scheduler, one-off commands) times every pool that reaches that server (the default connection, named connections, and the read endpoints when a replica runs on the same server), and leave headroom for migrations, consoles and other clients. Four processes with one pool of 30 is already 120, more than the `max_connections` of 100 that the test server reported
- **A transaction holds its connection until it ends**: a closure that calls an API, sends mail or sleeps keeps one of the pool's connections the whole time. When every connection is held, other queries wait: "Queries wait up to 30 seconds to acquire a connection from the pool before returning an error". Shorten that with `.acquire_timeout(5.seconds())` on the `ConnectionConfig`, so a starved pool fails fast
- **Slow requests with fast queries**: the wait for a connection is not part of `elapsed` in `db::listen` (`diag-explain-built-queries`), so pool starvation does not show up as slow queries
- **Move the slow call out, and keep it recoverable**: in the transaction, mark the order with a conditional update and dispatch a queued job; "Jobs dispatched inside a transaction automatically wait for the commit". The job makes the call with the order id as its idempotency key (so a retry does not ship twice) and records the result only if the order is still `shipping`. If the call fails, the queue retries the job. The job is pushed after the commit, so a crash between the commit and the push, a failed push, a commit whose outcome is unknown after a lost connection (the job is then discarded), or a job that used up its tries leaves the order in `shipping` with no job; a scheduled reconciler re-queues orders that have sat in `shipping` for 15 minutes, re-claiming each one first so the next run skips it (the job is idempotent, so a duplicate is harmless). The queue must be durable for any of this to survive a restart: `QUEUE_CONNECTION=database` (or another durable driver) with a worker running, and the scheduler must be running for the reconciler to fire. The candidate query reads from the writer, since a lagging replica could leave stuck orders out. The example uses `updated_at` as the claim time, so any other write to a shipping order also postpones its re-queue (`run-background-vs-queue` in `laravel-rust-best-practices`)
- **Dropped connections (since 0.5.0)**: Laravel pings a pooled connection that has been idle for more than one second before reusing it (one minute before 0.5.0), and sends no pings while the pool is idle (the v0.5.0 changelog). Outside a transaction, a statement whose connection drops is rerun once on a new one, so a write that had committed can apply twice (`lock-read-modify-write`). The Correct code's writes outside a transaction are conditional, so a rerun changes nothing; a re-claim that returns 0 may be its own retried write, and that order is re-queued about 15 minutes later, since the first run moved `updated_at`. A second job for the same order is harmless
- **Behind PgBouncer in transaction mode**: Laravel caches prepared statements on each connection. "When connecting through a transaction-mode pooler such as PgBouncer, add `statement_cache_capacity=0` to the connection URL". In a test, 8 runs of one query left one named statement in `pg_prepared_statements` by default and none with `?statement_cache_capacity=0` (asserted)
- **Tested on laravel-rust 0.5.0 on PostgreSQL 18** (`DB_MAX_CONNECTIONS=2`, `QUEUE_CONNECTION=sync`): while two Incorrect `ship` calls held both connections for about 1 s, a simple query started 200 ms in waited more than 0.6 s (asserted; about 0.8 s observed), and `db::listen` reported its `elapsed` as under 100 ms (asserted; under 1 ms observed). With the Correct `ship`, the same query waited under 50 ms for a connection (asserted; the whole query took under 1 ms, observed), both orders ended `shipped`, and a second `ship` of a shipped order changed nothing. An order left in `shipping` with an `updated_at` 20 minutes old was re-queued by `requeue_stuck_shipments` and ended `shipped`, an order claimed just now stayed in `shipping`, and with `queue::fake()` (so the job did not run and the order stayed in `shipping`) the first run pushed one job and a second run straight after pushed none. The tests used the `sync` queue and called the function directly, not through the scheduler. On a named connection `tiny` configured with `max_connections(1)` and `acquire_timeout(1.seconds())`, a second concurrent query failed after about 1 s; the observed error was ``couldn't acquire a connection to database `tiny`: timed out waiting for a database connection``. Through a proxy that left a pool-of-one connection looking open and closed it when the app next wrote to it (a connection that died while idle): after 1.5 s idle, a cursor got a new connection and returned its rows (the ping found the dead one); within 0.1 s, a cursor failed with `connection closed`, and a plain `SELECT` returned its value (retried on a new connection). With the answer to the reconciler's re-claim dropped after it committed, Laravel's retry re-claimed nothing: `requeue_stuck_shipments` returned 0 and pushed no job, the order stayed in `shipping` with `updated_at` moved to the current time, and an immediate second run re-queued nothing

## Incorrect

```rust
use laravel::db;
use laravel::model::update;

use crate::models::Order;

async fn notify_warehouse(_order_id: i64) -> laravel::Result<()> {
    // Stands in for an HTTP call that takes about a second
    tokio::time::sleep(std::time::Duration::from_secs(1)).await;
    Ok(())
}

// ❌ Holds a pooled connection (and the row lock) for the whole HTTP call
pub async fn ship(order_id: i64) -> laravel::Result<()> {
    db::transaction(async |_| {
        let mut order = Order::query().lock_for_update().find_or_fail(order_id).await?;

        notify_warehouse(order.id).await?;

        update!(order { status: "shipped" }).await?;

        Ok(())
    })
    .await
}
```

## Correct

```rust
use laravel::db;
use laravel::model::update;
use laravel::prelude::*;
use laravel::queue::{Queueable, job};
use laravel::schedule::{self, Schedule};

use crate::models::Order;

async fn notify_warehouse(_order_id: i64) -> laravel::Result<()> {
    // Stands in for an HTTP call that takes about a second; the warehouse treats the
    // order id as an idempotency key, so a retried call does not ship twice
    tokio::time::sleep(std::time::Duration::from_secs(1)).await;
    Ok(())
}

#[derive(Queueable)]
pub struct NotifyWarehouse {
    pub order_id: i64,
}

#[job(name = "orders.notify-warehouse", tries = 5)]
impl NotifyWarehouse {
    async fn handle(self) -> laravel::Result<()> {
        notify_warehouse(self.order_id).await?;

        update!(Order::query().filter(Order::id.eq(self.order_id) & Order::status.eq("shipping")) {
            status: "shipped",
        })
        .await?;

        Ok(())
    }
}

#[schedule::tasks]
fn schedule(schedule: &mut Schedule) {
    schedule.call(reconcile_shipments).every_five_minutes();
}

async fn reconcile_shipments() -> laravel::Result<()> {
    requeue_stuck_shipments().await?;

    Ok(())
}

// ✅ Re-queues up to 100 orders whose job was lost or gave up. Each order is re-claimed first
// (its updated_at moves to now), so the next run skips it for another 15 minutes, and a
// failed dispatch is logged without stopping the batch.
pub async fn requeue_stuck_shipments() -> laravel::Result<usize> {
    let cutoff = laravel::now().minus(15.minutes()).timestamp();
    let stuck = Order::query()
        .filter(Order::status.eq("shipping") & Order::updated_at.lt(cutoff))
        .order_by(Order::id)
        .limit(100)
        .use_write_connection()
        .pluck(Order::id)
        .await?;

    let mut requeued = 0;

    for order_id in stuck {
        let reclaimed = update!(Order::query().filter(
            Order::id.eq(order_id) & Order::status.eq("shipping") & Order::updated_at.lt(cutoff)
        ) {
            status: "shipping",
        })
        .await?;

        if reclaimed == 0 {
            continue;
        }

        match (NotifyWarehouse { order_id }).dispatch().await {
            Ok(_) => requeued += 1,
            Err(error) => tracing::warn!(order_id, %error, "could not re-queue the shipment"),
        }
    }

    Ok(requeued)
}

// ✅ A short transaction: claim the order and queue the call; no connection is held during it
pub async fn ship(order_id: i64) -> laravel::Result<()> {
    db::transaction(async |_| {
        let claimed = update!(Order::query().filter(Order::id.eq(order_id) & Order::status.eq("paid")) {
            status: "shipping",
        })
        .await?;

        if claimed == 1 {
            NotifyWarehouse { order_id }.dispatch().await?;
        }

        Ok(())
    })
    .await
}
```

## Why

- **Connections are used for milliseconds**, so a pool of 10 serves many concurrent requests
- **A failed call is retried**, by the queue and then by the reconciler, and the order's status says where it stands
- **The total stays under the server's limit** when every process and every pool is counted

Reference: `<docs>/database.md` (Defining more connections, Connection options and session initialization, Read and write connections, Listening for queries, Handling errors, After-commit work) · `<docs>/queues.md` (Database transactions) · `<docs>/scheduling.md` (Defining schedules, Running the scheduler) · Internal: `lock-bounded-waits`, `diag-explain-built-queries`
