---
title: After client.Attempt, Assert What the Job Did, Not Only Its Outcome
impact: HIGH
impactDescription: Prevents job tests that pass while the job returned early and did nothing
tags: laravel-go, testing, jobs, attempt, assertsucceeded
---

## After client.Attempt, Assert What the Job Did, Not Only Its Outcome

**Impact: HIGH (Prevents job tests that pass while the job returned early and did nothing)**

## Why It Matters

- **`client.Attempt` runs one attempt**: "To test a job's `Handle` method directly, execute a single attempt with `client.Attempt` and assert on the outcome"
- **The outcome is only how the attempt ended**: `AssertSucceeded` means the attempt (the job's middleware, which may skip `Handle`, and then `Handle`) returned `nil`. A job that finds nothing to do (a wrong status filter, a missing row it treats as "already done") and returns early passes it
- **Check the side effects too**: the row the job should change, the mail or notification it should send (on a fake), the HTTP call it should make
- **Tested on go.laravel.com v0.1.0**: with a shipping job that only looked for `paid` orders while orders start `pending`, the Incorrect test passed and the order stayed `pending`; the Correct test failed with "no row in orders has id=1 status=shipped"

## Incorrect

```go
package feature_test

import (
	"testing"

	"app/database/factories"
	"app/jobs"
	"app/tests"
)

// ❌ Passes when the job returns nil without shipping anything
func TestTheShippingJobShipsTheOrder(t *testing.T) {
	client := tests.New(t)
	order := client.Create(factories.Order)

	client.Attempt(jobs.ShipOrder{OrderID: order.ID}).AssertSucceeded()
}
```

## Correct

```go
package feature_test

import (
	"testing"

	"go.laravel.com/db"

	"app/database/factories"
	"app/jobs"
	"app/tests"
)

// ✅ The attempt succeeded and the order is shipped
func TestTheShippingJobShipsTheOrder(t *testing.T) {
	client := tests.New(t)
	order := client.Create(factories.Order)

	client.Attempt(jobs.ShipOrder{OrderID: order.ID}).AssertSucceeded()

	client.AssertDatabaseHas("orders", db.Values{"id": order.ID, "status": "shipped"})
}
```

## Why

- **The test fails when the job does nothing**, which is the failure no outcome assertion sees

Reference: `<docs>/queues.md` (Testing a job) · Internal: `bg-attempt-retries-and-failed`
