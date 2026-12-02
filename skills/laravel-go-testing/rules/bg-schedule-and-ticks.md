---
title: Test the Schedule Entry, and a Tick's When, Not Only the Function They Run
impact: MEDIUM
impactDescription: Prevents tests that pass while the task is scheduled at the wrong time, or the tick never runs where it is needed
tags: laravel-go, testing, scheduler, schedule-run, ticks, time-travel
---

## Test the Schedule Entry, and a Tick's When, Not Only the Function They Run

**Impact: MEDIUM (Prevents tests that pass while the task is scheduled at the wrong time, or the tick never runs where it is needed)**

## Why It Matters

- **Calling the function tests the function**: the docs say your tests "don't need to run" `schedule:run`, and the skill a new app ships says never to. That leaves the schedule entry itself untested: a task registered `Weekly()` instead of `DailyAt("02:00")`, or not registered at all, passes
- **`schedule:run` works in a test, on the test's clock**: in the source, "time travel in tests runs the tasks due at the simulated time". Travel to a time it must not run and to the minute it is due, run `schedule:run`, and check the effect each time
- **`client.Tick` ignores `When`**: it runs the tick's function directly ("call the client's `Tick` method with the tick's name"), so a tick limited to queue workers passes its test while the HTTP server, where its data lives, never runs it. Check `When` against the host the tick must run in (a nil `When` runs in every host)
- **Tested on go.laravel.com v0.1.0**: with the cleanup scheduled `Weekly()`, calling the function directly passed and the `schedule:run` test failed with "no row in orders has id=1 status=closed"; with a tick limited to workers, `client.Tick` passed and the `When` check failed

## Incorrect

```go
package feature_test

import (
	"testing"

	"go.laravel.com/db"

	"app/commands"
	"app/database/factories"
	"app/tests"
)

// ❌ The function works, but nothing checks that the schedule runs it at 02:00
func TestStaleOrdersAreClosed(t *testing.T) {
	client := tests.New(t)
	order := client.Create(factories.Order)

	if err := commands.CloseStaleOrders(client.Context()); err != nil {
		t.Fatal(err)
	}
	client.AssertDatabaseHas("orders", db.Values{"id": order.ID, "status": "closed"})
}
```

## Correct

```go
package feature_test

import (
	"testing"
	"time"

	"go.laravel.com/db"

	"app/database/factories"
	"app/tests"
)

// ✅ The schedule itself: nothing at 01:00, the orders closed at 02:00 (UTC)
func TestStaleOrdersAreClosedAtTwo(t *testing.T) {
	client := tests.New(t)
	order := client.Create(factories.Order)

	client.TravelTo(time.Date(2030, time.January, 1, 1, 0, 0, 0, time.UTC))
	client.Command("schedule:run").AssertSuccessful()
	client.AssertDatabaseHas("orders", db.Values{"id": order.ID, "status": "pending"})

	client.TravelTo(time.Date(2030, time.January, 1, 2, 0, 0, 0, time.UTC))
	client.Command("schedule:run").AssertSuccessful()
	client.AssertDatabaseHas("orders", db.Values{"id": order.ID, "status": "closed"})
}
```

```go
package feature_test

import (
	"testing"

	laravel "go.laravel.com"
	"go.laravel.com/db"

	"app/bootstrap"
	"app/tests"
)

// ✅ The tick does its work, and it runs in the HTTP server, where the views it flushes are buffered
func TestTheViewsTickRunsInTheServer(t *testing.T) {
	client := tests.New(t)
	if err := client.Tick("flush-views"); err != nil {
		t.Fatal(err)
	}
	client.AssertDatabaseHas("products", db.Values{"name": "views-flushed"})

	for _, tick := range bootstrap.Options().Ticks {
		if tick.Name == "flush-views" {
			if tick.When != nil && !tick.When(laravel.Host{Kind: laravel.HostServer}) {
				t.Fatal("flush-views does not run in the HTTP server")
			}
			return
		}
	}
	t.Fatal("no flush-views tick")
}
```

## Why

- **The test fails when the task does not run at the time it checks, or the tick runs in the wrong place**; check every time that matters (a weekend day for a task that must run daily)

Reference: `<docs>/scheduling.md` (Testing, Frequencies and constraints) · `<docs>/tasks.md` (Ticks, Choosing where ticks run, Testing ticks)
