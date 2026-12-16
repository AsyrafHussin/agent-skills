---
title: client.Attempt Runs Attempt 1 Only and Never Calls Failed
impact: HIGH
impactDescription: Prevents job tests that miss a broken last attempt or a broken Failed hook
tags: laravel-go, testing, jobs, attempt, retries, number, failed
---

## client.Attempt Runs Attempt 1 Only and Never Calls Failed

**Impact: HIGH (Prevents job tests that miss a broken last attempt or a broken Failed hook)**

## Why It Matters

- **One attempt, number 1, no hook**: "Pass `queuetest.Number(3)` to simulate a specific retry count for `Number()` ... Test attempts run once without retrying or calling `Failed`"
- **So the last attempt is untested by default**: a job that releases itself until its final attempt and then gives up passes a test of attempt 1, even when the final-attempt branch is off by one and never runs
- **`Number(n)` does not check `Tries`**: `Attempt` runs whatever attempt number you give, so assert the job's `Tries` too (and that it sets no `RetryFor`, which replaces `Tries`), or the "last attempt" in the test may be one the worker never reaches
- **And `Failed` is untested**: "Once a job fails permanently, the worker records it in the failed jobs table, calls its `Failed` method". `AssertFailed` does not call it, so a broken cleanup in `Failed` passes. Call it yourself after the attempt when the hook needs only the job's fields and the context; a hook that reads `queue.AttemptOf(ctx)` needs the real worker (`laraveltest.Queue("database")` and `queue:work --stop-when-empty`)
- **Tested on go.laravel.com v0.4.0**: with a `Tries: 3` job that kept releasing on attempt 3, a test of attempt 1 passed; the Correct test failed with "expected the job to have failed, but it released"; with a `Failed` hook that updated the wrong row, `AssertFailedWith` passed, and calling the hook and checking the order failed; the real worker did call `Failed`

## Incorrect

```go
package feature_test

import (
	"testing"

	"app/database/factories"
	"app/jobs"
	"app/tests"
)

// ❌ Only attempt 1 runs: the last attempt's branch, and Failed, are never exercised
func TestChargingRetriesWhileThePaymentProviderIsDown(t *testing.T) {
	client := tests.New(t)
	order := client.Create(factories.Order)

	client.Attempt(jobs.ChargeOrder{OrderID: order.ID}).AssertReleased()
	client.Attempt(jobs.RefundOrder{OrderID: order.ID}).AssertFailedWith(jobs.ErrDeclined)
}
```

## Correct

```go
package feature_test

import (
	"testing"
	"time"

	"go.laravel.com/db"
	"go.laravel.com/queuetest"

	"app/database/factories"
	"app/jobs"
	"app/payments"
	"app/tests"
)

// ✅ The first and the last attempt, and the Failed hook's effect
func TestChargingGivesUpOnTheLastAttempt(t *testing.T) {
	client := tests.New(t)
	order := client.Create(factories.Order)
	job := jobs.ChargeOrder{OrderID: order.ID}

	if opts := job.JobOptions(); opts.Tries != 3 || opts.RetryFor != 0 {
		t.Fatalf("Tries = %d, RetryFor = %v; want 3 and none: the test below checks attempt 3 as the last one", opts.Tries, opts.RetryFor)
	}
	client.Attempt(job).AssertReleasedAfter(time.Minute)
	client.Attempt(job, queuetest.Number(3)).AssertFailedWith(payments.ErrUnavailable)
	client.AssertDatabaseHas("orders", db.Values{"id": order.ID, "status": "payment_failed"})
}

// ✅ Attempt does not call Failed, so the test calls it and checks what it did
func TestAFailedRefundMarksTheOrder(t *testing.T) {
	client := tests.New(t)
	order := client.Create(factories.Order)
	job := jobs.RefundOrder{OrderID: order.ID}

	client.Attempt(job).AssertFailedWith(jobs.ErrDeclined)
	if err := job.Failed(client.Context(), jobs.ErrDeclined); err != nil {
		t.Fatal(err)
	}
	client.AssertDatabaseHas("orders", db.Values{"id": order.ID, "status": "refund_failed"})
}
```

## Why

- **The job's branches have tests**: the retry, the give-up on the last attempt `Tries` allows, and the cleanup (the worker's own checks before an attempt, such as an expired `RetryFor`, are tested only by running the worker)

Reference: `<docs>/queues.md` (Testing a job, Retries and timeouts, Testing the worker) · Internal: `bg-attempt-retryable`, `bg-attempt-assert-the-effect`
