---
title: Set FailWhenMissingModels When a Missing Row Means Something Went Wrong
impact: HIGH
impactDescription: Prevents jobs that are deleted without running, with no failed job and no alert, when their model's row is gone
tags: laravel-go, queues, jobs, models, failwhenmissingmodels
---

## Set FailWhenMissingModels When a Missing Row Means Something Went Wrong

**Impact: HIGH (Prevents jobs that are deleted without running, with no failed job and no alert, when their model's row is gone)**

## Why It Matters

- **A missing model deletes the job silently**: "If a model's row no longer exists when the job runs, the worker deletes the job without running it". It is logged at `INFO` and reported to `JobProcessed` listeners as a missing-models outcome: no failed job, no error report, and in a chain "the rest of the chain doesn't run, and the chain's `Catch` callback isn't called, since no job failed"
- **That is right for a welcome email and wrong for money**: "If a deleted row means something went wrong, such as a payment job whose invoice should never disappear, or a chain that must undo its earlier steps in `Catch`, set the `FailWhenMissingModels` option to fail the job permanently with a `*queue.MissingModelsError` instead"
- **`Failed` still does not run**: "Even when using `FailWhenMissingModels`, the failed job's `Failed` method does not run, since the worker can't read the job's models to pass to it". The failed job is in `failed_jobs`, and the error is reported
- **Single model fields only**: a model in a slice field (`[]models.Order` with `queue:"model"`) that is gone is left out of the slice, and the job runs with the rest, even with `FailWhenMissingModels`
- **Tested on go.laravel.com v0.4.0** (database queue on PostgreSQL 18): with the order row deleted before the worker ran, the default job was deleted without calling `payments.Charge` and left `failed_jobs` empty; with `FailWhenMissingModels` it was recorded in `failed_jobs`, also without a charge

## Incorrect

```go
package jobs

import (
	"context"

	"app/models"
	"app/payments"
)

type ChargeOrder struct {
	Order models.Order `queue:"model"`
}

// ❌ If the order row is gone when the worker runs, the job disappears: nothing is charged,
// nothing fails, nobody is told
func (j ChargeOrder) Handle(ctx context.Context) error {
	return payments.Charge(ctx, j.Order)
}
```

## Correct

```go
package jobs

import (
	"context"

	"go.laravel.com/queue"

	"app/models"
	"app/payments"
)

type ChargeOrder struct {
	Order models.Order `queue:"model"`
}

// ✅ A missing order fails the job, so it shows in failed_jobs and is reported; for the retries
// to be safe, payments.Charge must send an idempotency key (run-http-client)
func (ChargeOrder) JobOptions() queue.Options {
	return queue.Options{Tries: 3, FailWhenMissingModels: true}
}

func (j ChargeOrder) Handle(ctx context.Context) error {
	return payments.Charge(ctx, j.Order)
}
```

`app/payments` stands for a package of your own.

## Why

- **A charge job whose order is gone is visible** in `failed_jobs` and in your error reports
- **Decide per job**: keep the default for work that no longer matters once the row is gone (a welcome email to a deleted account), and fail for work that must not vanish

Reference: `<docs>/queues.md` (Models in jobs, Retries and timeouts, Failed jobs) · Internal: `jobs-retries-are-opt-in`
