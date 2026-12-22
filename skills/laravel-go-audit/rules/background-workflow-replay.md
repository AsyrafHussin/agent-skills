---
title: Find Workflow Side Effects Outside Steps, Which Repeat on Every Advance That Reaches Them
impact: HIGH
impactDescription: Catches workflows that charge, email or call a service again each time a run wakes up
tags: laravel-go, audit, workflows, durable, replay, steps, idempotency
---

## Find Workflow Side Effects Outside Steps, Which Repeat on Every Advance That Reaches Them

**Impact: HIGH (Catches workflows that charge, email or call a service again each time a run wakes up)**

## Why It Matters

- **Risk**: "The worker calls `Handle` from the top, returns the recorded result of every step that already ran, and runs the first step that hasn't". Only steps are recorded. A charge, an email or an HTTP call written straight in `Handle` runs again on every advance that reaches it. An effect before the first sleep runs at the start and again after every later sleep, wait and step retry; an effect after a sleep runs only on the advances that get past that sleep
- **Laravel does not catch it**: `*workflow.Run` is a `context.Context`, so a query or a provider call with `run` compiles anywhere in `Handle`. The rules say "**Do all I/O inside steps.** A query or an HTTP call outside a step may return something different on the next advance", and "Laravel checks what it can", but a call outside a step is not one of the things it checks
- **`defer` repeats too**: "Deferred functions in `Handle` still run, so don't defer work that should happen once, like sending an email"
- **How to find it**:
  - `grep -rln 'workflow\.Run' --include='*.go' .` lists the workflows; in each `Handle`, every line outside a `run.Do`/`run.Step`/`run.Go` function that passes `run` as a context (`(run,`), calls `mail.`, `httpclient.`, `queue.Dispatch`, `event.Dispatch`, `model.`, `db.` or a provider, or uses `defer`, `time.Now` or random values is a candidate
  - Count the repeats per effect: each `run.Sleep`, token wait or step retry placed after the effect is one more run of it; ones placed before it do not count
  - Prove it with `workflowtest`: start the run, `client.Travel` past the sleep, `Advance`, and assert the side effect happened once (a fake's count, a row count, a counter)
- **Tested on go.laravel.com v0.5.0** (`workflowtest`, one 24-hour sleep): the Incorrect run completed, the order was `shipped`, and `payments.Charge` ran twice; Laravel did not fail the run for the query and the charge outside a step. The Correct run completed with one charge, made with the idempotency key `<run ID>:charge`. A worker crash between the charge and the saved result was not simulated; the key is what covers it

## Incorrect

```go
package workflows

import (
	"context"
	"fmt"
	"time"

	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/workflow"

	"app/models"
	"app/payments"
)

type ChargeThenShip struct {
	OrderID int64 `json:"order_id"`
}

func (w ChargeThenShip) Handle(run *workflow.Run) error {
	// ❌ Outside a step: the query and the charge run again on every advance
	order, err := model.Find[models.Order](run, w.OrderID)
	if err != nil {
		return err
	}
	if err := payments.Charge(run, order); err != nil {
		return err
	}

	if err := run.Sleep(24 * time.Hour); err != nil {
		return err
	}

	return run.Do("mark shipped", func(ctx context.Context) error {
		shipped, err := model.Query[models.Order]().WhereEq("id", w.OrderID).Update(ctx, db.Values{"status": "shipped"})
		if err == nil && shipped == 0 {
			err = fmt.Errorf("order %d no longer exists", w.OrderID)
		}
		return err
	})
}
```

## Correct

```go
package workflows

import (
	"context"
	"fmt"
	"time"

	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/workflow"

	"app/models"
	"app/payments"
)

type ChargeThenShip struct {
	OrderID int64 `json:"order_id"`
}

func (w ChargeThenShip) Handle(run *workflow.Run) error {
	// ✅ A step: its result is saved, and later advances return it without running it again.
	// The step's key stays the same across retries, so a repeat after a crash is not charged twice
	if err := run.Do("charge", func(ctx context.Context) error {
		order, err := model.Find[models.Order](ctx, w.OrderID)
		if err != nil {
			return err
		}
		return payments.ChargeWithKey(ctx, order, workflow.CurrentStep(ctx).Key)
	}); err != nil {
		return err
	}

	if err := run.Sleep(24 * time.Hour); err != nil {
		return err
	}

	return run.Do("mark shipped", func(ctx context.Context) error {
		shipped, err := model.Query[models.Order]().WhereEq("id", w.OrderID).Update(ctx, db.Values{"status": "shipped"})
		if err == nil && shipped == 0 {
			err = fmt.Errorf("order %d no longer exists", w.OrderID)
		}
		return err
	})
}
```

Register the workflow in `workflows.All`. `payments.ChargeWithKey` stands for a provider call that accepts an idempotency key. A step can still run twice if a worker crashes after the work and before the result is saved; `workflow.CurrentStep(ctx).Key` stays the same across those runs, so the provider charges once.

## Why

- **The step's result is saved**: later advances return it without calling the function again
- **A step without an idempotency key is still a finding for payments**, at a lower likelihood: a crash or a retried step repeats it
- **Severity follows the side effect**: a repeated charge or payout is the top of the range, a repeated email or log line the bottom; give the number of repeats the code allows for that effect (the sleeps, waits and retries after it)
- **Writing workflows that replay safely** (step names, waits, renaming steps) is covered by laravel-go-best-practices `jobs-workflow-replay`

Reference: `<docs>/workflows.md` (How a run advances, Steps, Rules for `Handle`, Testing) · Internal: `test-fakes-and-determinism`, `laravel-go-best-practices`
