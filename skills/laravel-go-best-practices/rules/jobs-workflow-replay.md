---
title: Keep Every Side Effect of a Workflow Inside a Named Step
impact: HIGH
impactDescription: Prevents emails and calls repeated on every advance, runs that fail on a reused step name, and steps that charge twice
tags: laravel-go, workflows, durable, replay, steps, determinism
---

## Keep Every Side Effect of a Workflow Inside a Named Step

**Impact: HIGH (Prevents emails and calls repeated on every advance, runs that fail on a reused step name, and steps that charge twice)**

## Why It Matters

- **`Handle` runs again from the top on every advance**: "`Handle` runs from the top on every advance, so it must take the same path each time it reaches the same point". Only steps are saved; everything else runs again
- **So I/O belongs in steps**: "**Do all I/O inside steps.** A query or an HTTP call outside a step may return something different on the next advance". `*workflow.Run` is a `context.Context`, so a query with `run` compiles anywhere in `Handle`
- **`defer` runs on every suspend**: "When an operation suspends the run, it doesn't return, and code after it doesn't run in that advance. Deferred functions in `Handle` still run, so don't defer work that should happen once, like sending an email"
- **Step names are keys**: "Each name must be unique within a run, so include an index or a key when you call a step in a loop". "Reusing a step's name or a wait's token fails the run". Renaming a step later makes runs in flight run it again: "Rename a step | The run runs the step again under its new name, so don't rename a step that has side effects"
- **A step can run twice anyway**: "If a worker crashes after a step's work is done but before Laravel saves its result, the step runs again, so make your steps safe to repeat". For a payment, pass `workflow.CurrentStep(ctx).Key` as the idempotency key, and start runs from forms and webhooks with `workflow.StartOnce`
- **Tested on go.laravel.com v0.4.0** (`workflowtest`): the Incorrect run queued the "all set" summary on each of its three advances, starting before the first tip, and failed on the third advance with "runs twice" when the loop reused the step name `send tip`; the Correct run completed with one email per tip and one summary, in order, with no tip before 24 hours and the day-3 tip not before 72 hours

## Incorrect

```go
package workflows

import (
	"context"
	"fmt"
	"time"

	"go.laravel.com/mail"
	"go.laravel.com/model"
	"go.laravel.com/workflow"

	"app/models"
)

type OnboardUser struct {
	UserID int64 `json:"user_id"`
}

// ❌ The query runs on every advance, the deferred email is queued every time the run
// suspends, and the second "send tip" reuses a step name, which fails the run
func (o OnboardUser) Handle(run *workflow.Run) error {
	user, err := model.Find[models.User](run, o.UserID)
	if err != nil {
		return err
	}
	defer func() {
		_ = mail.To(mail.Addr(user.Email)).Queue(run, mail.Message{Subject: "You're all set", Text: "Onboarding finished."})
	}()

	previous := 0
	for _, day := range []int{1, 3} {
		if err := run.Sleep(time.Duration(day-previous)*24*time.Hour, workflow.Named(fmt.Sprintf("wait %d", day))); err != nil {
			return err
		}
		if err := run.Do("send tip", sendTip(user.Email, day)); err != nil {
			return err
		}
		previous = day
	}

	return nil
}

func sendTip(email string, day int) func(ctx context.Context) error {
	return func(ctx context.Context) error {
		return mail.To(mail.Addr(email)).Queue(ctx, mail.Message{Subject: fmt.Sprintf("Tip for day %d", day), Text: "Here is a tip."})
	}
}
```

## Correct

```go
package workflows

import (
	"context"
	"fmt"
	"time"

	"go.laravel.com/mail"
	"go.laravel.com/model"
	"go.laravel.com/workflow"

	"app/models"
)

type OnboardUser struct {
	UserID int64 `json:"user_id"`
}

// ✅ The lookup and every email are named steps: each runs on one advance, and its saved
// result is replayed on later ones
func (o OnboardUser) Handle(run *workflow.Run) error {
	email, err := run.Step("load user", func(ctx context.Context) (string, error) {
		user, err := model.Find[models.User](ctx, o.UserID)
		return user.Email, err
	})
	if err != nil {
		return err
	}

	previous := 0
	for _, day := range []int{1, 3} {
		if err := run.Sleep(time.Duration(day-previous)*24*time.Hour, workflow.Named(fmt.Sprintf("wait %d", day))); err != nil {
			return err
		}
		if err := run.Do(fmt.Sprintf("send tip %d", day), sendTip(email, day)); err != nil {
			return err
		}
		previous = day
	}

	return run.Do("send summary", func(ctx context.Context) error {
		return mail.To(mail.Addr(email)).Queue(ctx, mail.Message{Subject: "You're all set", Text: "Onboarding finished."})
	})
}

func sendTip(email string, day int) func(ctx context.Context) error {
	return func(ctx context.Context) error {
		return mail.To(mail.Addr(email)).Queue(ctx, mail.Message{Subject: fmt.Sprintf("Tip for day %d", day), Text: "Here is a tip."})
	}
}
```

## Why

- **Each email is queued once per step on normal advances**, however many times the run wakes up. A worker that crashes after a step's work but before its result is saved runs that step again, so the step's work must be safe to repeat (the idempotency key above)
- **The run survives deploys**: names are stable, so a new version of `Handle` finds the saved steps

Reference: `<docs>/workflows.md` (How a run advances, Steps, Retries and timeouts, Rules for `Handle`, Changing a workflow with runs in flight, Starting a run once)
