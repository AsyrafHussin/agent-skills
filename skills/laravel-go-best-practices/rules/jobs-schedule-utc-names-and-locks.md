---
title: Schedule in UTC, Name Repeated Job Tasks, and Lock in a Shared Cache
impact: MEDIUM
impactDescription: Prevents tasks that run at the wrong hour, scheduled jobs that silently never run, and tasks run on every server
tags: laravel-go, scheduler, utc, onerunner, withoutoverlapping, cache
---

## Schedule in UTC, Name Repeated Job Tasks, and Lock in a Shared Cache

**Impact: MEDIUM (Prevents tasks that run at the wrong hour, scheduled jobs that silently never run, and tasks run on every server)**

## Why It Matters

- **Times are UTC, with no setting to change it**: "The scheduler evaluates cron expressions, days of the week, and time windows in UTC". `DailyAt("08:00")` meant for 08:00 in Kuala Lumpur runs at 16:00 there
- **Repeated job tasks need names**: "A job's task is named after the job's type, so if you schedule one job type several times with different values, give each task its own name with `Name`. Otherwise, the servers can't tell the tasks apart, and only one of them runs". This happens on one server too, whenever both tasks use `OnOneRunner` on the same schedule
- **Several servers run every task**: "When `schedule:run` runs on several servers, every server runs every task ... `OnOneRunner` lets only one server run the task each minute". "`OnOneRunner` doesn't stop a long task from overlapping the next minute's run, so combine it with `WithoutOverlapping`"
- **The locks live in the cache**: "`WithoutOverlapping` holds a lock in your cache while the task runs ... the lock needs a store that every process shares". The `memory` store is the default when `CACHE_STORE` is not set (`ops-shared-cache-store`)
- **Long work goes on the queue**: "For work that takes more than a few seconds, schedule a queued job with `Job`"
- **Tested on go.laravel.com v0.1.0**: with the clock at 08:00 in Kuala Lumpur, `DailyAt("08:00")` pushed nothing, and at 08:00 UTC the two unnamed `SendDigest` tasks pushed only one digest; with names and `DailyAt("00:00")`, both digests were pushed at 08:00 in Kuala Lumpur

## Incorrect

```go
package commands

import (
	"context"

	"go.laravel.com/schedule"
)

type SendDigest struct {
	Plan string `json:"plan"`
}

func (SendDigest) Handle(ctx context.Context) error { return nil }

// ❌ Meant 08:00 in Kuala Lumpur, runs at 08:00 UTC; and the two tasks share one name,
// so only one of the digests is sent
func Schedule(ctx context.Context, s *schedule.Schedule) {
	s.Job(SendDigest{Plan: "pro"}).DailyAt("08:00").OnOneRunner()
	s.Job(SendDigest{Plan: "free"}).DailyAt("08:00").OnOneRunner()
}
```

## Correct

```go
package commands

import (
	"context"

	"go.laravel.com/schedule"
)

type SendDigest struct {
	Plan string `json:"plan"`
}

func (SendDigest) Handle(ctx context.Context) error { return nil }

// ✅ 08:00 in Kuala Lumpur (UTC+8, no daylight saving) is 00:00 UTC, and each task has its own
// name; OnOneRunner needs CACHE_STORE set to a shared store such as database or redis
func Schedule(ctx context.Context, s *schedule.Schedule) {
	s.Job(SendDigest{Plan: "pro"}).Name("pro-digest").DailyAt("00:00").OnOneRunner()
	s.Job(SendDigest{Plan: "free"}).Name("free-digest").DailyAt("00:00").OnOneRunner()
}
```

## Why

- **Each task runs at the hour meant, and each named `OnOneRunner` task runs on at most one server each minute it is due**
- **Zones with daylight saving** move against UTC twice a year, so a fixed UTC time drifts by an hour there; write the UTC time for the season you care about, or check the local time inside the task
- **`laravel schedule:list` shows each task's next run in UTC** and warns when the cache store cannot hold the locks

Reference: `<docs>/scheduling.md` (Scheduling queued jobs, Frequencies and constraints, Preventing overlap, Running on one runner, Naming tasks) · Internal: `ops-shared-cache-store`, `run-time-and-clock`
