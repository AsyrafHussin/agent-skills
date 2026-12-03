---
title: Find Background Work That Never Runs, and Jobs That Act on IDs Nobody Authorized
impact: HIGH
impactDescription: Catches listeners that silently never run, and queued jobs that let any user change any record
tags: laravel-go, audit, queues, jobs, listeners, commands, workflows, authorization
---

## Find Background Work That Never Runs, and Jobs That Act on IDs Nobody Authorized

**Impact: HIGH (Catches listeners that silently never run, and queued jobs that let any user change any record)**

## Why It Matters

- **Nothing is discovered**: "A listener runs only once you register it". Jobs go in `jobs.All` "so a worker can find a job's type when it runs", commands in `commands.All`, workflows in `workflows.All`, and the lists reach the app through `bootstrap.Options`. A listener left out compiles, passes `go vet`, and `event.Dispatch` returns `nil` without running it: a receipt or audit entry that never happens, with no error anywhere. A job left out fails loudly at dispatch, so it shows up as soon as a test or a request reaches that code
- **A job has no user**: a job's `ctx` reaches the database and the queue, "though there is no HTTP request, session, or logged-in user". "A job runs without the user who dispatched it, so give the job the user in a model field when it needs them". Whatever the job does with the IDs it carries is authorized only if someone checks them: the handler before it dispatches, or the job itself, given the user in a model field and logged in with `auth.WithUser` before `auth.Authorize`. A handler that copies a `post_id` from the request body into a job that does neither hands that ID to code that never asks who sent it
- **Commands and scheduled tasks** also run with no user; an ID passed on the command line is the operator's choice, which is not a finding. A command or task that reads IDs from user-controlled data (an import file, a table users write to) needs the same checks as a handler
- **How to find it**:
  - Listeners: `grep -rnE '^func [A-Z][A-Za-z]*\(ctx context\.Context, [a-z]+ [a-z.]*[A-Z][A-Za-z]*\) error' --include='*.go' listeners` and compare with the `laravel.Listen(`, `laravel.ListenAtDispatch(` and `laravel.ListenQueued(` lines in `listeners/listeners.go` (and any other list passed to `Listeners:`)
  - Jobs and workflows: `grep -rnE 'Handle\(ctx context\.Context\) error|Handle\(run \*workflow\.Run\)' --include='*.go' .` and compare with `jobs.All` and `workflows.All` (not the job of a queued listener: "Laravel adds the job type of each queued listener to your queue's jobs, so you don't list it in `jobs.All`"); commands: `grep -rn 'Run(ctx context.Context, c \*console.Console)' --include='*.go' .` against `commands.All`
  - Jobs from requests: `grep -rnE '\.(Dispatch|DispatchSync|Start|StartOnce)\(r[,)]' --include='*.go' .` (this also catches `queue.OnQueue(..).Dispatch(r, ..)`, `queue.Delay(..).Dispatch(r, ..)`, `workflow.OnConnection(..).Start(r, ..)`, and `queue.NewChain(..).Dispatch(r)` and `queue.NewBatch(..).Dispatch(r)`, whose jobs are listed in the `NewChain` or `NewBatch` call). For each, trace every ID field the job gets: from `model.FromRoute` after `auth.Authorize` is fine; from `r.Bind`, `r.BindInto`, `r.Validate` or a query parameter with no `auth.Authorize` on the loaded record is a candidate. Then read the job's `Handle`: it is a finding unless the job carries the user and authorizes the record itself
- **Tested on go.laravel.com v0.1.0**: with the Incorrect `listeners.All`, dispatching `OrderPlaced` returned `nil`, the warehouse job ran once and no receipt was sent (mail fake empty); with the Correct list the receipt was sent once. Dispatching a job missing from `Options.Jobs` failed with "queue: posts.ArchivePost isn't a job the application knows: add posts.ArchivePost{} to laravel.Options.Jobs". With the Incorrect `Archive` on `POST /posts/archive`, another user sent the owner's `post_id`, got `204`, and the sync queue set the post's status to `archived`; with the Correct `Archive` on `POST /posts/{post}/archive`, the other user got `403` and the post stayed `published`, and the owner got `204` and the post was archived

## Incorrect

```go
package listeners

import (
	"context"

	laravel "go.laravel.com"
	"go.laravel.com/mail"
	"go.laravel.com/model"
	"go.laravel.com/queue"

	"app/events"
	"app/jobs"
	"app/mails"
	"app/models"
)

// ❌ SendReceipt is written, compiles and is never called: it is not in the list
var All = []laravel.Listener{
	laravel.Listen(QueueWarehouse),
}

func QueueWarehouse(ctx context.Context, e events.OrderPlaced) error {
	_, err := queue.Dispatch(ctx, jobs.NotifyWarehouse{OrderID: e.OrderID})
	return err
}

func SendReceipt(ctx context.Context, e events.OrderPlaced) error {
	order, err := model.Find[models.Order](ctx, e.OrderID)
	if err != nil {
		return err
	}

	return mail.To(mail.Addr(e.Email)).Send(ctx, mails.OrderReceipt{Order: order})
}
```

```go
package posts

import (
	"context"

	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/queue"
	"go.laravel.com/web"

	"app/models"
)

// ArchivePost runs on a worker, with no logged-in user to check
type ArchivePost struct {
	PostID int64 `json:"post_id"`
}

func (j ArchivePost) Handle(ctx context.Context) error {
	post, err := model.Find[models.Post](ctx, j.PostID)
	if err != nil {
		return err
	}

	return model.Update(ctx, &post, db.Values{"status": "archived"})
}

// ❌ Any logged-in user queues the archive of any post ID they send
func Archive(r *web.Request) *web.Response {
	var form struct {
		PostID int64 `json:"post_id"`
	}
	if err := r.BindInto(&form); err != nil {
		return web.Fail(err)
	}
	if _, err := queue.Dispatch(r, ArchivePost{PostID: form.PostID}); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Correct

```go
package listeners

import (
	"context"

	laravel "go.laravel.com"
	"go.laravel.com/mail"
	"go.laravel.com/model"
	"go.laravel.com/queue"

	"app/events"
	"app/jobs"
	"app/mails"
	"app/models"
)

// ✅ Every listener in the package is listed
var All = []laravel.Listener{
	laravel.Listen(QueueWarehouse),
	laravel.Listen(SendReceipt),
}

func QueueWarehouse(ctx context.Context, e events.OrderPlaced) error {
	_, err := queue.Dispatch(ctx, jobs.NotifyWarehouse{OrderID: e.OrderID})
	return err
}

func SendReceipt(ctx context.Context, e events.OrderPlaced) error {
	order, err := model.Find[models.Order](ctx, e.OrderID)
	if err != nil {
		return err
	}

	return mail.To(mail.Addr(e.Email)).Send(ctx, mails.OrderReceipt{Order: order})
}
```

```go
package posts

import (
	"context"

	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/queue"
	"go.laravel.com/web"

	"app/models"
)

// ArchivePost runs on a worker, with no logged-in user to check
type ArchivePost struct {
	Post models.Post `queue:"model"`
}

func (j ArchivePost) Handle(ctx context.Context) error {
	return model.Update(ctx, &j.Post, db.Values{"status": "archived"})
}

// ✅ The handler authorizes the post before it queues the job
func Archive(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.UpdatePost(&post)); err != nil {
		return web.Fail(err)
	}
	if _, err := queue.Dispatch(r, ArchivePost{Post: post}); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

Both `ArchivePost` types are listed in `jobs.All`. `models.UpdatePost` allows only the post's author.

## Why

- **A list per kind of work**: compare each list with the files on disk; a test that dispatches the event and asserts each listener's effect keeps it that way
- **Authorize where the user is**: the handler has the user, so it loads the record from the route and checks it before queuing; a `queue:"model"` field then carries that record, and the worker reads it again before `Handle` runs. If the job must check an ability itself, give it the user in a model field and log them in with `auth.WithUser`
- **The queue store is trusted**: the worker runs whatever payload is on the queue, so anyone who can write to the jobs table or Redis can run jobs; grade that with the infrastructure, not the app

Reference: `<docs>/events.md` (Registering listeners, Dispatching events) · `<docs>/queues.md` (Creating jobs, Models in jobs, Services in jobs) · `<docs>/console.md` (Registering commands) · `<docs>/workflows.md` (Setup, Defining workflows) · `<docs>/authentication.md` (Retrieving the logged-in user) · Internal: `access-authorize-records`, `test-fakes-and-determinism`, `laravel-go-best-practices`
