---
title: Fake the Queue to Test Dispatching; Know What the Sync Queue Hides
impact: CRITICAL
impactDescription: Prevents tests that pass when a delay is missing, and tests that fail on a job error a worker would have retried
tags: laravel-go, testing, queues, sync, queuetest, delay
---

## Fake the Queue to Test Dispatching; Know What the Sync Queue Hides

**Impact: CRITICAL (Prevents tests that pass when a delay is missing, and tests that fail on a job error a worker would have retried)**

## Why It Matters

- **Tests run jobs inline**: "In tests, Laravel routes all jobs to the `sync` connection by default, even when a job, chain, batch, or queued notification names another connection. Unless you fake the queue, dispatched jobs execute immediately"
- **The sync queue ignores what matters in production**:
  - Delays: "The `sync` connection ignores delays and runs the job immediately". A test that checks the job's effect passes when the code forgot `queue.Delay`, and the reminder meant for tomorrow goes out at once in production
  - Retries: `sync` "Runs each job as soon as you dispatch it, in the current process, and returns its error from the dispatch". A job with `Tries: 3` that fails its first try turns the request into a `500` in the test, although a worker would retry it
- **Fake the queue to test the dispatch**: `queuetest.New` records the job with its `Delay` and `Queue`, so the test checks what was queued and when; test the job's own work separately with `client.Attempt` (`bg-attempt-assert-the-effect`)
- **`Connection` cannot check `OnConnection` in an app test**: the docs say "`Connection` reflects the connection requested at dispatch", but under `APP_ENV=testing` the queue routes every job to the test's connection before the fake records it, so a job sent with `OnConnection("redis")` is recorded with `Connection == "sync"` (or the connection set with `laraveltest.Queue`)
- **Tested on go.laravel.com v0.1.0**: with the delay removed from the handler, the Incorrect test still passed; the Correct test failed with "expected a jobs.SendReminder that matches, but none of the 1 dispatched matches"; a job dispatched with `OnConnection("redis")` was recorded with `Connection` `"sync"`

## Incorrect

```go
package feature_test

import (
	"fmt"
	"testing"

	"app/database/factories"
	"app/jobs"
	"app/tests"
)

// ❌ The sync queue runs the reminder at once, so this passes whether or not the handler delays it
func TestBookingSendsAReminder(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	before := jobs.RemindersSent.Load()

	client.PostJSON(fmt.Sprintf("/api/reminders?user_id=%d", user.ID), nil).AssertAccepted()

	if got := jobs.RemindersSent.Load() - before; got != 1 {
		t.Fatalf("reminder ran %d times, want 1", got)
	}
}
```

## Correct

```go
package feature_test

import (
	"fmt"
	"testing"
	"time"

	"go.laravel.com/queuetest"

	"app/database/factories"
	"app/jobs"
	"app/tests"
)

// ✅ The fake records the job and its delay instead of running it
func TestBookingQueuesAReminderForAnHourLater(t *testing.T) {
	client := tests.New(t)
	queued := queuetest.New(client)
	user := client.Create(factories.User)

	client.PostJSON(fmt.Sprintf("/api/reminders?user_id=%d", user.ID), nil).AssertAccepted()

	queued.AssertPushedTimes[jobs.SendReminder](1)
	queued.AssertPushed(func(job queuetest.Job[jobs.SendReminder]) bool {
		return job.Job.UserID == user.ID && job.Delay == time.Hour
	})
}
```

## Why

- **The test checks the contract between the request and the worker**: which job, with what data, and when
- **Job failures are tested where they belong**: with `client.Attempt` and `queuetest.Number(n)`, not by a request that fails because the sync queue ran the job inline

Reference: `<docs>/queues.md` (Connections and queues, Testing, Faking the queue, Testing a job) · `<docs>/testing.md` (Fakes) · Internal: `bg-attempt-assert-the-effect`, `fake-install-before-the-request`
