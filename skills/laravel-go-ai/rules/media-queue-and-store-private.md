---
title: Generate Media in a Queued Job and Store It on a Private Disk
impact: MEDIUM
impactDescription: Prevents requests held while an image is generated, and users' images readable by anyone
tags: laravel-go, ai, images, audio, queues, storage
---

## Generate Media in a Queued Job and Store It on a Private Disk

**Impact: MEDIUM (Prevents requests held while an image is generated, and users' images readable by anyone)**

## Why It Matters

- **Images are slow**: "Because image generation can take longer than a text call, `.Timeout(...)` defaults to 120 seconds" and "Because image generation can take several seconds, consider dispatching it from a queued job rather than blocking an HTTP request." Speech and long agent runs are the same
- **A job's default timeout is shorter than the image call's**: a job attempt gets "Maximum duration for a single attempt" of 60 seconds by default (`<docs>/queues.md`), so a job that waits for a 120-second image is ended first. Give the job a longer `Timeout` than the call
- **A retry pays again**: jobs run once by default; add `Tries` only if paying for a second image is acceptable
- **`ai.Disk("public")` makes the file public**: the `public` disk is served under `/storage`. Store users' media on the default `local` disk (`storage/app/private`) and serve it from a handler that checks the owner (`laravel-go-best-practices`, `ops-private-files`)
- **Tested on go.laravel.com v0.5.0** (`TestMediaQueueAndStorePrivate`, with `aitest.FakeImages` and `queuetest`): the Incorrect handler generated the image during the request and wrote it to the public disk. The Correct handler generated nothing during the request and pushed one `GeneratePoster` job; running the job generated the image, stored it under `posters/` on the default disk (not the public one) and saved the path; running the job again generated nothing. The timeouts are from source (`ai/image.go`, `queue/job.go`)

## Incorrect

```go
package posters

import (
	"go.laravel.com/ai"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"
)

type PosterInput struct {
	Prompt string `json:"prompt"`
}

func (f *PosterInput) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Prompt, rule.Required, rule.Max(1000)))
}

// ❌ The request waits for the image (the call's timeout is 120 seconds), and the file
// goes on the public disk, where anyone with the path can fetch it
func Create(r *web.Request) *web.Response {
	in, err := r.Validate[PosterInput]()
	if err != nil {
		return web.Fail(err)
	}
	img, err := ai.Image(in.Prompt).Portrait().Run(r)
	if err != nil {
		return web.Fail(err)
	}
	path, err := img.Store(r, "posters", ai.Disk("public"))
	if err != nil {
		return web.Fail(err)
	}

	return web.Created(map[string]string{"path": path})
}
```

## Correct

```go
package posters

import (
	"context"
	"fmt"
	"time"

	"go.laravel.com/ai"
	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/queue"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type PosterInput struct {
	Prompt string `json:"prompt"`
}

func (f *PosterInput) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Prompt, rule.Required, rule.Max(1000)))
}

// ✅ The request saves the prompt and queues the work
func Create(r *web.Request) *web.Response {
	in, err := r.Validate[PosterInput]()
	if err != nil {
		return web.Fail(err)
	}
	poster := models.Poster{UserID: models.CurrentUser(r).ID, Prompt: in.Prompt}
	if err := model.Create(r, &poster); err != nil {
		return web.Fail(err)
	}
	if _, err := queue.Dispatch(r, GeneratePoster{PosterID: poster.ID}); err != nil {
		return web.Fail(err)
	}

	return web.Created(map[string]int64{"id": poster.ID})
}

// GeneratePoster is registered in jobs.All. It runs once (a retry would pay for
// another image), with a timeout longer than the image call's.
type GeneratePoster struct {
	PosterID int64 `json:"poster_id"`
}

func (GeneratePoster) JobOptions() queue.Options {
	return queue.Options{Timeout: 3 * time.Minute}
}

func (j GeneratePoster) Handle(ctx context.Context) error {
	poster, err := model.Query[models.Poster]().WhereEq("id", j.PosterID).First(ctx)
	if err != nil {
		return err
	}
	if poster.Path != nil {
		return nil // already generated: a second run of the job pays for nothing
	}
	img, err := ai.Image(poster.Prompt).Portrait().Timeout(2 * time.Minute).Run(ctx)
	if err != nil {
		return err
	}
	// The default disk is "local" (storage/app/private); a handler that checks
	// the owner serves the file
	path, err := img.Store(ctx, fmt.Sprintf("posters/%d", poster.UserID))
	if err != nil {
		return err
	}

	return model.Update(ctx, &poster, db.Values{"path": path})
}
```

The route sits behind `auth.Authenticate`, so `models.CurrentUser(r)` is never nil here.

## Why

- **The request answers at once**: the page can poll the poster or listen for a broadcast
- **Private by default**: a generated image of a user's photo is the user's data

Reference: `<docs>/ai.md` (Generating and editing images, Storing images, Testing images) · `<docs>/queues.md` (Retries and timeouts) · Internal: `rag-attachments-from-trusted-paths`
