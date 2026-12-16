---
title: Filter Days With a Timestamp Range, Not is_today or date()
impact: HIGH
impactDescription: Prevents day filters and date pickers from scanning the whole table despite an index
tags: laravel-rust, rust, postgresql, dates, timestamps, indexes, sargable
---

## Filter Days With a Timestamp Range, Not is_today or date()

**Impact: HIGH (Prevents day filters and date pickers from scanning the whole table despite an index)**

## Why It Matters

- **What the helpers send**: on PostgreSQL, `Order::placed_at.is_today()` compiles to `"orders"."placed_at"::date = $1` and `col("placed_at").date().eq(day)` to `"placed_at"::date = $1`. The cast is applied to each row's value, so a plain index on `placed_at` cannot serve it as a range (for this `timestamp without time zone` column an expression index on `(placed_at::date)` could, but the range below needs no extra index)
- **Compare the column itself**: `ge(start)` and `lt(end)` on the timestamp leave the column bare, so the index can serve the range as an index condition. The docs build exactly this range for a user's day: "When you need "today" in a specific user's timezone, query the range between the start and end of their day instead"
- **Same result in UTC**: `is_today` compares with "today's date in UTC". The schema builder's `timestamp` columns are `timestamp without time zone` holding UTC, and the app's sessions reported `TimeZone` `UTC` (Laravel sets it on each new connection; do not change it in `initialize`, see `ops-statement-timeout`), so the range from UTC midnight to the next UTC midnight matched the same rows. On a `timestamp with time zone` column, which 0.4.0's `timestamp_tz` and `timestamps_tz()` create, `is_today()` and the UTC range also matched the same rows in the test. Compute each boundary as the start of its own day (`tomorrow()` then `start_of_day()`), not start plus 24 hours, so a day that is 23 or 25 hours long in the user's zone is still one calendar day
- **Tested on laravel-rust 0.4.0 on PostgreSQL 18** (200,000 orders over 200 days, an index on `placed_at`, after `VACUUM ANALYZE`; asserted): the Incorrect count applied `::date` as a `Filter`, never as an index condition, so it read every row (a parallel `Index Only Scan` over the whole index, observed); the range count returned the same 1,000 orders using `orders_placed_at_index` as an index condition (an `Index Only Scan`, observed). `to_sql()` showed the two SQL forms above

## Incorrect

```rust
use crate::models::Order;

// ❌ "orders"."placed_at"::date = $1 on PostgreSQL: the cast is applied row by row, so the
// index on placed_at cannot narrow the rows to one day
pub async fn todays_orders() -> laravel::Result<u64> {
    Order::query().filter(Order::placed_at.is_today()).count().await
}
```

## Correct

```rust
use crate::models::Order;

// ✅ A range on the bare column, from the start of the user's day to the start of the next
pub async fn todays_orders(timezone: &str) -> laravel::Result<u64> {
    let today = laravel::now().in_tz(timezone)?;
    let start = today.start_of_day()?;
    let end = today.tomorrow()?.start_of_day()?;

    Order::query()
        .filter(Order::placed_at.ge(start.timestamp()) & Order::placed_at.lt(end.timestamp()))
        .count()
        .await
}
```

## Why

- **The index can do the work**: in the test the range read one day's rows, not every row
- **The day is the user's day**, not the server's

Reference: `<docs>/queries.md` (Dates) · `<docs>/models.md` (Filtering with typed columns) · `<docs>/time.md` · Internal: `index-composite-order`, `diag-explain-built-queries`, `ops-statement-timeout`
