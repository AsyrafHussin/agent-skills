---
title: Find Bare Goroutines That Use the Request or Can Panic
impact: MEDIUM
impactDescription: Catches work that fails silently after the response, and a single panic that stops the whole server
tags: laravel-go, audit, goroutines, panics, context, background, listeners
---

## Find Bare Goroutines That Use the Request or Can Panic

**Impact: MEDIUM (Catches work that fails silently after the response, and a single panic that stops the whole server)**

## Why It Matters

- **Risk**: Laravel recovers a panic in a handler or middleware and answers `500`, but "Laravel doesn't recover a panic in a goroutine that you start yourself, so that panic ends the whole process". Every request in flight on that server fails with it, and a request that can trigger the panic again can keep the server down
- **`r` ends with the response**: "If you pass `r`, the goroutine's queries fail as soon as the response is sent, because the request's context has ended by then". The failure usually lands in a log line nobody reads; the email, the search update or the audit entry never happens
- **It hides in calls that look synchronous**: `event.Dispatch` runs every listener in the calling goroutine, so `go event.Dispatch(r, ..)` runs listeners written for a request with a context that is about to end, and a panic in any of them ends the process
- **How to find it**:
  - `grep -rnE '(^|[{;])[[:space:]]*go [A-Za-z_(]' --include='*.go' . | grep -v _test.go` lists `go` statements, including generic calls such as `go refresh[Post](r)` (gofmt puts each statement on its own line, or after `{` in a one-line function). In each, look for `r` used as a context (`(r,`, `(r)`), `r.` calls after the handler returns, and calls into listeners, mail, the HTTP client or your own code that can panic (map writes, nil pointers, type assertions)
  - A goroutine with a `defer` that calls `recover()` and reports covers the panic only; if it uses `r` after the response, the context finding stands. One without `recover` is a panic finding if anything inside can panic
  - Prove the panic: a test that runs the handler in a child process (`exec.Command(os.Args[0], "-test.run=..")`) and checks that the child exits with `panic:`; prove the context: a listener or query in the goroutine that runs after the response returns `context canceled`
- **Tested on go.laravel.com v0.1.0**: with the Incorrect `Publish`, a listener that waited 50 ms and then read the post failed with `context canceled (SQL: select ...)`, and the app reported nothing (checked after the listener had failed); a listener that panicked ended the test process (`panic: search index is nil`, non-zero exit). With the Correct `Publish`, the same listener read the post, and the panic was logged as `level=ERROR msg="panic: search index is nil"` while the process went on to answer the next request. Another user got `403` from both versions

## Incorrect

```go
package posts

import (
	"log/slog"

	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/event"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type PostPublished struct {
	PostID int64 `json:"post_id"`
}

func Publish(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.UpdatePost(&post)); err != nil {
		return web.Fail(err)
	}
	if err := model.Update(r, &post, db.Values{"published": true}); err != nil {
		return web.Fail(err)
	}

	// ❌ The listeners get r, which ends with the response, and nothing recovers a panic here
	go func() {
		if err := event.Dispatch(r, PostPublished{PostID: post.ID}); err != nil {
			slog.ErrorContext(r, "post published listeners failed", "error", err)
		}
	}()

	return web.NoContent()
}
```

## Correct

```go
package posts

import (
	"context"

	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/event"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type PostPublished struct {
	PostID int64 `json:"post_id"`
}

func Publish(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.UpdatePost(&post)); err != nil {
		return web.Fail(err)
	}
	if err := model.Update(r, &post, db.Values{"published": true}); err != nil {
		return web.Fail(err)
	}

	// ✅ A ctx that outlives the response; errors and panics are reported
	r.Background(func(ctx context.Context) error {
		return event.Dispatch(ctx, PostPublished{PostID: post.ID})
	})

	return web.NoContent()
}
```

`models.UpdatePost` allows only the post's author.

## Why

- **`r.Background` gives the work a context the response does not end, recovers its panics and reports its errors**, and the server waits for it on shutdown, up to `SERVER_SHUTDOWN_TIMEOUT`
- **It is not a queue**: a crash or a deploy can still lose the work, so work that must happen belongs in a queued job or a queued listener
- **Code without a request** (jobs, commands, listeners) uses `laravel.Background(ctx, ..)`; the rules for writing it are in laravel-go-best-practices `run-background-not-go-func`

Reference: `<docs>/errors.md` (Panics) · `<docs>/context.md` (Background work) · `<docs>/events.md` (Dispatching events, Dispatching in the background, Queued listeners) · `<docs>/tasks.md` (Background work) · Internal: `audit-prove-with-tests`, `laravel-go-best-practices`
