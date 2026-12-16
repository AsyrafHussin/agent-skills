---
title: Give Long-Lived Jobs a Stable JobName and Dispatch Values
impact: MEDIUM
impactDescription: Prevents every queued job failing for good after a type is renamed or moved, and dispatches that fail on a pointer
tags: laravel-go, queues, jobs, job-name, refactoring, deploy
---

## Give Long-Lived Jobs a Stable JobName and Dispatch Values

**Impact: MEDIUM (Prevents every queued job failing for good after a type is renamed or moved, and dispatches that fail on a pointer)**

## Why It Matters

- **The queue stores the Go type's path**: "By default, the name is the type's package path and name (`app/jobs.ProcessPodcast`, for example). If you rename or move the type, jobs already sitting on the queue have no type to run. To keep a job's name stable across refactors, give it a `JobName` method"
- **An unknown name is not retried**: the worker fails such a job permanently, whatever its `Tries` ("Because retrying cannot resolve an unknown type, the worker fails the job permanently"). Delayed jobs and jobs waiting in a backlog are the ones caught by a deploy
- **Fields need the same care**: "When renaming a field, keep its old name in a `json` tag so previously queued jobs still decode", and "If you add a new model field to a job, make it a pointer or a slice"
- **Queued listeners and workflows too**: a queued listener's job takes a `JobName` the same way, and "give a workflow you might move a `WorkflowName` method"
- **Dispatch the value you registered**: `&jobs.SendInvoice{..}` is a different type from the `jobs.SendInvoice{}` in `jobs.All`, and `queue.Dispatch` returns an error for it
- **Tested on go.laravel.com v0.4.0** (database queue on PostgreSQL 18): a queued payload whose job name no longer matched a registered type went to `failed_jobs` with "no job type is named app/jobs.SendInvoice", although the job has `Tries: 3`; a job with `JobName` was stored as `invoices.send` and ran; dispatching a pointer returned "isn't a job the application knows"

## Incorrect

```go
package billing

import (
	"context"

	"go.laravel.com/queue"
)

// ❌ Stored as "app/billing.SendInvoice": moving or renaming the type strands every queued copy
type SendInvoice struct {
	InvoiceID int64 `json:"invoice_id"`
}

func (SendInvoice) JobOptions() queue.Options { return queue.Options{Tries: 3} }

func (j SendInvoice) Handle(ctx context.Context) error { return nil }

// ❌ A pointer is not the registered type, so this returns an error
func QueueInvoice(ctx context.Context, invoiceID int64) error {
	_, err := queue.Dispatch(ctx, &SendInvoice{InvoiceID: invoiceID})

	return err
}
```

## Correct

```go
package billing

import (
	"context"

	"go.laravel.com/queue"
)

// ✅ The stored name stays "invoices.send" wherever the type lives
type SendInvoice struct {
	InvoiceID int64 `json:"invoice_id"`
}

func (SendInvoice) JobName() string { return "invoices.send" }

func (SendInvoice) JobOptions() queue.Options { return queue.Options{Tries: 3} }

func (j SendInvoice) Handle(ctx context.Context) error { return nil }

// ✅ The value type that jobs.All registers
func QueueInvoice(ctx context.Context, invoiceID int64) error {
	_, err := queue.Dispatch(ctx, SendInvoice{InvoiceID: invoiceID})

	return err
}
```

## Why

- **Refactors and deploys do not drop queued work**
- **Set `JobName` before the first deploy**: the name a job was stored under is the name it must keep

Reference: `<docs>/queues.md` (Job names, Creating jobs, Dispatching jobs) · `<docs>/events.md` (Queue options) · `<docs>/workflows.md` (Defining workflows)
