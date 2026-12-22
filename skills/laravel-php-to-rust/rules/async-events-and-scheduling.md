---
title: Port Events, Listeners and the Schedule, in UTC
impact: HIGH
impactDescription: Avoids scheduled tasks that run at the wrong hour, listeners that never run, and one failing listener stopping the rest
tags: laravel-rust, laravel-php, porting, events, listeners, scheduling, cron, timezone
---

## Port Events, Listeners and the Schedule, in UTC

**Impact: HIGH (Avoids scheduled tasks that run at the wrong hour, listeners that never run, and one failing listener stopping the rest)**

## In Laravel PHP

```php
// app/Listeners/SendReceipt.php, discovered automatically
class SendReceipt implements ShouldQueue
{
    public function handle(OrderPlaced $event): void { /* ... */ }
}

OrderPlaced::dispatch($order);

// routes/console.php, with config('app.timezone') = 'Asia/Kuala_Lumpur'
Schedule::command('reports:send')->dailyAt('08:00')->withoutOverlapping()->onOneServer();
```

## What Changes

- **Events and listeners**: `#[derive(Event)] pub struct OrderPlaced { .. }` and `#[listener] pub async fn send_receipt(event: Event<OrderPlaced>) -> laravel::Result<()>`. Dispatch with `OrderPlaced { .. }.dispatch().await?`
- **Discovery needs a `mod` line**: listeners are found only "as long as `src/lib.rs` declares the module" (see `laravel-rust-audit`, rule `background-declare-modules`). As in PHP, `laravel event:list` lists the registered listeners under each event, in the order they run (0.4.0)
- **Queued listeners**: `#[listener(queued)]`, and "the event must also derive `Queueable`"
- **A failing listener stops the others**: "If a listener returns an error, any remaining listeners are skipped and `dispatch` returns that error"
- **The schedule is a function**: `#[schedule::tasks] fn schedule(schedule: &mut Schedule)` in `src/console/mod.rs`, with snake_case frequencies (`daily_at`, `every_five_minutes`, `weekly_on`), `.without_overlapping()` and `.on_one_runner()` (PHP's `onOneServer`)
- **UTC only**: "all frequencies are evaluated in UTC", and there is no app timezone. Convert local times by hand
- **Concurrent**: "Due tasks run concurrently"; mark a task `.blocking()` when order matters
- **Locks need a shared cache**: `without_overlapping` and `on_one_runner` cannot coordinate with the default `memory` store; closures using them need a `name`
- **Cron**: `* * * * * cd /path && ./your-app schedule:run`; locally `laravel schedule:work`. `laravel schedule:list` shows each task's cron expression and next run in UTC, and refuses a schedule that names a command the app does not register

## Incorrect

```rust
use laravel::schedule::{self, Schedule};

// ❌ Ported from a PHP app in Asia/Kuala_Lumpur: this runs at 08:00 UTC, which is 16:00 there
#[schedule::tasks]
fn schedule(schedule: &mut Schedule) {
    schedule.command("reports:send").daily_at("08:00");
}
```

Tested on laravel-rust 0.5.0: `schedule:list` showed this task as `0 8 * * *` in the `Schedule` column, with the next run at `08:00:00` under `Next run (UTC)`; the version below showed `0 0 * * *`.

## Correct

```rust
use laravel::schedule::{self, Schedule};

// ✅ 08:00 in Kuala Lumpur (UTC+8, no daylight saving) is 00:00 UTC.
// The locks live in a cache every server shares (the database store needs its lock table)
#[schedule::tasks]
fn schedule(schedule: &mut Schedule) {
    schedule.use_cache("database");

    schedule.command("reports:send").daily_at("00:00").without_overlapping().on_one_runner();
}
```

For a zone with daylight saving, the docs schedule both candidate UTC hours and add a `when` check on the local time.

## Why

- **Same wall-clock time as before**: the port keeps the time users expect
- **Same guarantees as `withoutOverlapping()->onOneServer()`**: `on_one_runner` lets one server run the task for that minute, and `without_overlapping` stops a long run from overlapping the next one. Both coordinate only through a shared store, so with `memory` every server would send the report

Reference: `<docs>/events.md` (Listing listeners) · `<docs>/scheduling.md` (Timezones) · `<docs>/time.md` · Internal: `app-console-logging-time`, `app-cache-storage-http`
