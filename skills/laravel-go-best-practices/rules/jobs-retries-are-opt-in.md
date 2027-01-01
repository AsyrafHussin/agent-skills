---
title: Jobs Run Once by Default: Set Tries or RetryFor
impact: HIGH
impactDescription: Prevents one temporary failure sending a job straight to failed_jobs, and self-releasing jobs that fail instead of waiting
tags: laravel-go, queues, jobs, retries, backoff, release
---

## Jobs Run Once by Default: Set Tries or RetryFor

**Impact: HIGH (Prevents one temporary failure sending a job straight to failed_jobs, and self-releasing jobs that fail instead of waiting)**

## Why It Matters

- **No retries unless you ask**: "By default, a job that returns an error or panics is attempted once and not retried. A job that calls another service may succeed on a second try, so you may configure retries, backoff delays, and execution timeouts in a `JobOptions` method"
- **Other parts of Laravel do retry**, which makes jobs easy to misjudge: queued mail ("A worker tries to send each queued email three times") and workflow steps ("By default, Laravel tries a failing step up to three times") retry on their own; your own jobs do not
- **A release is an attempt**: `Tries` is the "Maximum number of attempts, including releases", default `1`. A job that calls `queue.Release` to wait for something (an upload, a rate limit) fails on its second attempt unless it has more tries, or `RetryFor` ("Time window after dispatch during which the job may be retried, replacing `Tries`")
- **Retries need a safe `Handle`**: a retried job runs again from the top, so its side effects must be safe to repeat (`run-http-client`). A database write outside a transaction can also apply twice after a dropped connection (`data-side-effects-after-commit`)
- **Tested on go.laravel.com v0.7.0** (database queue on PostgreSQL 18, `queue:work --stop-when-empty`): a job whose call failed once went to `failed_jobs` after one attempt with the default options; with `Tries: 3` and the backoff it was still queued 5 seconds after the failure and succeeded once the clock passed 10 seconds; a job that released itself once failed with "attempted more than its 1 Tries allow", and ran again with `RetryFor`

## Incorrect

```go
package jobs

import (
	"context"

	"go.laravel.com/httpclient"
)

type SyncContacts struct {
	TeamID int64 `json:"team_id"`
}

// ❌ One 502 from the CRM and the job is in failed_jobs: there is no second attempt
func (j SyncContacts) Handle(ctx context.Context) error {
	_, err := httpclient.JSON(map[string]int64{"team_id": j.TeamID}).
		EnsureSuccessful().
		Put(ctx, "https://crm.example.com/contacts/sync")

	return err
}
```

## Correct

```go
package jobs

import (
	"context"
	"time"

	"go.laravel.com/httpclient"
	"go.laravel.com/queue"
)

type SyncContacts struct {
	TeamID int64 `json:"team_id"`
}

// ✅ Three attempts, 10 seconds and then a minute apart
func (SyncContacts) JobOptions() queue.Options {
	return queue.Options{
		Tries:   3,
		Backoff: []time.Duration{10 * time.Second, time.Minute},
	}
}

// The PUT replaces the team's contact list, so running it again is safe
func (j SyncContacts) Handle(ctx context.Context) error {
	_, err := httpclient.JSON(map[string]int64{"team_id": j.TeamID}).
		EnsureSuccessful().
		Put(ctx, "https://crm.example.com/contacts/sync")

	return err
}
```

A job that releases itself while it waits uses a window instead of a count: `queue.Options{RetryFor: time.Hour, MaxErrors: 3}` keeps releasing for an hour but fails after three real errors ("Pair `RetryFor` with `MaxErrors`"). Workers count those errors in the cache, so this needs a shared cache store (`ops-shared-cache-store`).

## Why

- **Temporary failures heal on their own**, and only real failures reach `failed_jobs`
- **Every job's `JobOptions` is a decision**: how many tries, how far apart, and whether its `Handle` is safe to repeat

Reference: `<docs>/queues.md` (Retries and timeouts, Limiting errors, Releasing, deleting, and failing) · `<docs>/mail.md` (Queueing mail) · `<docs>/workflows.md` (Retries and timeouts) · Internal: `run-http-client`, `jobs-missing-models`, `data-side-effects-after-commit`
