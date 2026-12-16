---
title: Port Listeners Knowing They Wait for the Commit, and Write the Schedule in UTC
impact: HIGH
impactDescription: Prevents orders that stay saved when a listener in the transaction fails, and scheduled tasks that run hours off
tags: laravel-go, laravel-php, porting, events, listeners, transactions, scheduling, cron, timezone
---

## Port Listeners Knowing They Wait for the Commit, and Write the Schedule in UTC

**Impact: HIGH (Prevents orders that stay saved when a listener in the transaction fails, and scheduled tasks that run hours off)**

## In Laravel PHP

```php
// A sync listener runs inside the transaction; its exception rolls the order back
class ReserveStock
{
    public function handle(OrderPlaced $event): void
    {
        throw new OutOfStockException();
    }
}

DB::transaction(function () use ($user) {
    $order = Order::create(['user_id' => $user->id, 'email' => $user->email, 'total' => 100]);
    OrderPlaced::dispatch($order->id, $order->email);
});

// routes/console.php, with 'timezone' => 'Asia/Kuala_Lumpur' in config/app.php
Schedule::call(fn () => Report::sendMorning())->name('morning-report')->dailyAt('08:00');
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `OrderPlaced::dispatch(...)`, `event(new OrderPlaced(...))` | `event.Dispatch(ctx, events.OrderPlaced{...})` |
| listener class with `handle(OrderPlaced $e)` | `func(ctx context.Context, e events.OrderPlaced) error`, listed in `listeners.All` |
| listener discovery, `Event::listen` | `laravel.Listen(fn)` in `listeners.All` |
| sync listener inside `DB::transaction` (runs at once) | held until the commit; `laravel.ListenAtDispatch` for one listener, or an `AtDispatch() bool` method on the event for all its listeners, to run at once |
| `ShouldHandleEventsAfterCommit` | the default inside a transaction |
| `ShouldQueue` listener | `laravel.ListenQueued(fn)` with a function that builds a job from the event |
| `Event::fake()` | `eventtest.New(client)` |
| `Event::hasListeners(OrderPlaced::class)` | `event.HasListeners[events.OrderPlaced](ctx)` |
| `php artisan event:list` | `laravel event:list`, in the order the listeners run |
| `Schedule::command('x')->dailyAt('08:00')` | `s.Command("x").DailyAt("08:00")` in `commands.Schedule` |
| `Schedule::call(fn)` | `s.Call("name", fn)` (the name is required) |
| `Schedule::job(new X)` | `s.Job(jobs.X{})` |
| `->timezone('Asia/Kuala_Lumpur')`, `config('app.timezone')` | none; write the time in UTC |
| `->withoutOverlapping()`, `->onOneServer()` | `WithoutOverlapping()`, `OnOneRunner()`, with a shared cache store |
| `* * * * * php artisan schedule:run` | `* * * * * cd /path/to/your-app && ./app schedule:run` |

- **Listeners wait for the commit**: "Events dispatched inside a database transaction wait until the outermost transaction commits before running their listeners." On PHP a plain listener runs at once, inside the transaction. Most listeners (receipts, notifications) are better off waiting, which is why the Go default is this way round
- **Two ways to run at dispatch**: `laravel.ListenAtDispatch` for one listener, and for a whole event, "give the event an `AtDispatch` method that returns `true`". With `ListenAtDispatch`, the event's other listeners still wait for the commit; with `AtDispatch()` returning true, all of them run at dispatch
- **A failing held listener does not roll back**: "If a held listener fails after the commit, the order is already saved, so `db.Transaction` reports the listener's error and returns `nil`." A listener that must succeed or fail with the transaction needs `laravel.ListenAtDispatch`: "Some listeners must take part in the transaction itself, like one that reserves stock and should succeed or roll back alongside the order"
- **Dispatch with the transaction's `ctx`**: "A context from outside the function (like a handler's `r`) isn't in the transaction, so its dispatch runs the listeners at once, before the commit"
- **Outside a transaction, a failure stops the rest of your listeners**: "If a listener returns an error, the event's remaining listeners don't run, and `Dispatch` returns that error". Inside a transaction, a held listener's error is reported after the commit instead, and `Dispatch` and `db.Transaction` return `nil` (see above). In tests, `laraveltest.RefreshDatabase` wraps each test in a transaction that counts as committed (a source comment in `db/tx.go`: "Test harnesses such as laraveltest.RefreshDatabase use AsCommitted so code under test sees its own post-commit hooks"), so a direct `event.Dispatch(client.Context(), ...)` runs the listener at once and `Dispatch` returns its error, as outside a transaction (the order can differ: `ListenAtDispatch` listeners still run first, unless the event's `AtDispatch()` returns true). Code that opens its own `db.Transaction` still holds the listener until that transaction ends. Your own listeners have no way to opt out in v0.4.0: the framework's `event.Listener` has a `ContinueOnError` option (a source comment in `event/event.go`: "ContinueOnError returns a copy of l whose error does not stop later listeners from running"), which the framework's broadcasting and search-sync listeners use, but `laravel.Options.Listeners` takes `laravel.Listener` values, which an `event.Listener` is not. To keep one listener's failure from stopping the others, report the error with `laravel.Report` and return `nil`
- **The schedule is UTC**: "The scheduler evaluates cron expressions, days of the week, and time windows in UTC." There is no timezone option in the scheduler and no application timezone (`app-console-logging-time`), so convert each local time. For a zone with daylight saving, a fixed UTC time moves by an hour twice a year
- **Locks need a shared store**: `WithoutOverlapping` "holds a lock in your cache while the task runs", and "The `memory` store keeps the lock inside one process, where the next minute's `schedule:run` can't see it"
- **No equivalent**: listener discovery (`port-plan`), schedule timezones
- **Tested on go.laravel.com v0.4.0**: with the Incorrect `Listen`, `Place` returned `nil`, 1 order was saved, and `AssertReported(ErrOutOfStock)` passed; with the Correct `ListenAtDispatch`, `Place` returned an error matching `ErrOutOfStock` and 0 orders were saved. With the clock at 2030-03-04 08:00:05 in Asia/Kuala_Lumpur, `schedule:run` ran nothing for `DailyAt("08:00")` and ran the report once for `DailyAt("00:00")`; at 16:00:05 Kuala Lumpur time, `DailyAt("08:00")` ran once. A direct `event.Dispatch(client.Context(), ...)` in a test, with the Incorrect `Listen` listener, returned an error matching `ErrOutOfStock`, and `event.HasListeners[events.OrderPlaced]` returned true. An `event.Listener` with `ContinueOnError()` in a `[]laravel.Listener` failed to compile (`event.Listener does not implement laravel.Listener`). Daylight saving zones and `OnOneRunner` across servers were not tested

## Incorrect

```go
package orders

import (
	"context"
	"errors"

	laravel "go.laravel.com"
	"go.laravel.com/db"
	"go.laravel.com/event"
	"go.laravel.com/model"

	"app/events"
	"app/models"
)

var ErrOutOfStock = errors.New("out of stock")

// ReserveStock stands for a stock check that finds nothing left
func ReserveStock(ctx context.Context, e events.OrderPlaced) error {
	return ErrOutOfStock
}

var Listeners = []laravel.Listener{
	// ❌ Listen: inside a transaction, Laravel holds the listener until the commit, so the order
	// is already saved when it fails, and db.Transaction returns nil
	laravel.Listen(ReserveStock),
}

func Place(ctx context.Context, userID int64, email string) error {
	return db.Transaction(ctx, func(ctx context.Context) error {
		order := models.Order{UserID: userID, Email: email, Total: 100}
		if err := model.Create(ctx, &order); err != nil {
			return err
		}
		return event.Dispatch(ctx, events.OrderPlaced{OrderID: order.ID, Email: email})
	})
}
```

```go
package schedule

import (
	"context"

	"go.laravel.com/schedule"
)

func Schedule(report func(ctx context.Context) error) func(context.Context, *schedule.Schedule) {
	return func(ctx context.Context, s *schedule.Schedule) {
		// ❌ Meant as 08:00 in Kuala Lumpur, as with app.timezone or ->timezone() on PHP;
		// the scheduler reads it as 08:00 UTC, which is 16:00 there
		s.Call("morning-report", report).DailyAt("08:00")
	}
}
```

## Correct

```go
package orders

import (
	"context"
	"errors"

	laravel "go.laravel.com"
	"go.laravel.com/db"
	"go.laravel.com/event"
	"go.laravel.com/model"

	"app/events"
	"app/models"
)

var ErrOutOfStock = errors.New("out of stock")

// ReserveStock stands for a stock check that finds nothing left
func ReserveStock(ctx context.Context, e events.OrderPlaced) error {
	return ErrOutOfStock
}

var Listeners = []laravel.Listener{
	// ✅ ListenAtDispatch: runs inside the transaction, and its error rolls the order back
	laravel.ListenAtDispatch(ReserveStock),
}

func Place(ctx context.Context, userID int64, email string) error {
	return db.Transaction(ctx, func(ctx context.Context) error {
		order := models.Order{UserID: userID, Email: email, Total: 100}
		if err := model.Create(ctx, &order); err != nil {
			return err
		}
		return event.Dispatch(ctx, events.OrderPlaced{OrderID: order.ID, Email: email})
	})
}
```

```go
package schedule

import (
	"context"

	"go.laravel.com/schedule"
)

func Schedule(report func(ctx context.Context) error) func(context.Context, *schedule.Schedule) {
	return func(ctx context.Context, s *schedule.Schedule) {
		// ✅ Written in UTC: 08:00 in Kuala Lumpur (UTC+8, no daylight saving) is 00:00 UTC
		s.Call("morning-report", report).DailyAt("00:00")
	}
}
```

The listeners go into `listeners.All` like any other (`port-plan`). In an app, the schedule is the `Schedule` function in `commands/schedule.go`; this one takes the report function so it can be tested on its own. `laravel schedule:list` shows each task's next run.

Reference: `<docs>/events.md` (Registering listeners, Listing listeners, Dispatching events, Failures, Queued listeners, Database transactions, Running listeners in the transaction, Testing events) · `<docs>/scheduling.md` (Defining schedules, Running the scheduler, Frequencies and constraints, Preventing overlap, Running on one runner) · Internal: `port-plan`, `app-console-logging-time`, `data-transactions`, `async-jobs-and-queues`
