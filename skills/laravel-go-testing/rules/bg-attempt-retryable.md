---
title: AssertFailed Does Not Say Whether the Worker Will Retry; Check Retryable
impact: HIGH
impactDescription: Prevents tests that a declined card is not retried from passing while the worker charges the card again
tags: laravel-go, testing, jobs, attempt, retryable, queue-fail
---

## AssertFailed Does Not Say Whether the Worker Will Retry; Check Retryable

**Impact: HIGH (Prevents tests that a declined card is not retried from passing while the worker charges the card again)**

## Why It Matters

- **Two kinds of failure look the same**: a job that returns a plain error fails the attempt and is retried while its `Tries` allow; a job that returns `queue.Fail(err)` fails for good. `AssertFailed` and `AssertFailedWith(target)` ("which checks the error with `errors.Is`") pass for both
- **The result says which**: the attempt's result carries `Retryable` ("Retryable reports whether a worker would retry this failure if the job's options allow another attempt"); check it when a retry would repeat a side effect, such as a charge. Whether the worker then retries also depends on `Tries`, `RetryFor` and `MaxErrors`
- **Tested on go.laravel.com v0.1.0**: with a `Tries: 3` charge job that returned the decline as a plain error, the Incorrect test passed and the Correct test failed on `Retryable`; on a real worker, that job went back on the queue instead of into `failed_jobs`

## Incorrect

```go
package feature_test

import (
	"testing"

	"go.laravel.com/model"

	"app/database/factories"
	"app/jobs"
	"app/models"
	"app/payments"
	"app/tests"
)

// ❌ Passes whether the job gives up or will be retried (and charge the card again)
func TestADeclinedCardIsNotRetried(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	order := models.Order{UserID: user.ID, Email: user.Email, Total: 2500}
	if err := model.Create(client.Context(), &order); err != nil {
		t.Fatal(err)
	}

	client.Attempt(jobs.ChargeOrder{OrderID: order.ID}).AssertFailedWith(payments.ErrDeclined)
}
```

## Correct

```go
package feature_test

import (
	"testing"

	"go.laravel.com/model"

	"app/database/factories"
	"app/jobs"
	"app/models"
	"app/payments"
	"app/tests"
)

// ✅ The failure is final: no worker would retry it
func TestADeclinedCardIsNotRetried(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	order := models.Order{UserID: user.ID, Email: user.Email, Total: 2500}
	if err := model.Create(client.Context(), &order); err != nil {
		t.Fatal(err)
	}

	result := client.Attempt(jobs.ChargeOrder{OrderID: order.ID}).AssertFailedWith(payments.ErrDeclined)
	if result.Retryable {
		t.Fatal("a declined card is retryable: a worker that may still retry the job would charge it again")
	}
}
```

## Why

- **The test states the policy**: this failure is final

Reference: `<docs>/queues.md` (Testing a job, Releasing, deleting, and failing, Retries and timeouts) · Internal: `bg-attempt-retries-and-failed`
