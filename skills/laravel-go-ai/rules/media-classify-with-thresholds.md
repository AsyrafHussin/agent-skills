---
title: Act on Classification Only Above a Threshold, and Send the Unsure Middle to a Person
impact: MEDIUM
impactDescription: Prevents real comments, tickets or accounts being rejected on a coin-flip answer
tags: laravel-go, ai, classification, moderation, thresholds
---

## Act on Classification Only Above a Threshold, and Send the Unsure Middle to a Person

**Impact: MEDIUM (Prevents real comments, tickets or accounts being rejected on a coin-flip answer)**

## Why It Matters

- **The shorthand flips at 0.5**: `.Bool(ctx)` takes an optional `.Threshold(...)`, "or use the `ai.Decide` shorthand for a default `0.5` threshold". A probability of 0.55 is a guess, and `ai.Decide` answers `true`
- **Use the probability**: `ai.Classify(..).Decide(..).Run(ctx)` returns a `BooleanAnswer` with `IsTrueAbove(threshold)`. Act alone only when the model is nearly sure; put the middle band in a queue for a person
- **A failed check is not a yes**: when the call fails, hold the item for review instead of rejecting it or dropping the user's input
- **Ask several questions in one call** when you need them: `.Boolean`, `.Choice` and `.Score` on one `ai.Classify` share one request
- **Tested on go.laravel.com v0.5.0** (`TestMediaClassifyWithThresholds`, with `aitest.FakeClassification`): at probability 0.55 the Incorrect handler rejected the comment; the Correct handler published it, held one at 0.7 as `pending`, and rejected one at 0.97

## Incorrect

```go
package comments

import (
	"go.laravel.com/ai"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type CommentInput struct {
	Body string `json:"body"`
}

func (f *CommentInput) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Body, rule.Required, rule.Max(5000)))
}

// ❌ ai.Decide answers true from a probability of 0.5, so a coin flip rejects a real comment
func Store(r *web.Request) *web.Response {
	in, err := r.Validate[CommentInput]()
	if err != nil {
		return web.Fail(err)
	}
	spam, err := ai.Decide(r, "Is this comment spam?", in.Body)
	if err != nil {
		return web.Fail(err)
	}
	status := "published"
	if spam {
		status = "rejected"
	}
	comment := models.Comment{UserID: models.CurrentUser(r).ID, Body: in.Body, Status: status}
	if err := model.Create(r, &comment); err != nil {
		return web.Fail(err)
	}

	return web.Created(map[string]string{"status": status})
}
```

## Correct

```go
package comments

import (
	"log/slog"

	"go.laravel.com/ai"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type CommentInput struct {
	Body string `json:"body"`
}

func (f *CommentInput) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Body, rule.Required, rule.Max(5000)))
}

// ✅ Only a near-certain answer acts alone; the unsure middle goes to a moderator
func Store(r *web.Request) *web.Response {
	in, err := r.Validate[CommentInput]()
	if err != nil {
		return web.Fail(err)
	}
	status := "published"
	spam, err := ai.Classify(in.Body).Decide("Is this comment spam?").Run(r)
	switch {
	case err != nil:
		slog.WarnContext(r, "spam check failed", "error", err)
		status = "pending"
	case spam.Result.IsTrueAbove(0.9):
		status = "rejected"
	case spam.Result.IsTrueAbove(0.6):
		status = "pending"
	}
	comment := models.Comment{UserID: models.CurrentUser(r).ID, Body: in.Body, Status: status}
	if err := model.Create(r, &comment); err != nil {
		return web.Fail(err)
	}

	return web.Created(map[string]string{"status": status})
}
```

The route sits behind `auth.Authenticate`, so `models.CurrentUser(r)` is never nil here.

Pick the thresholds from your own data: what a wrong rejection costs, and how many items a person can review.

## Why

- **The middle band is where models are wrong**: a person looks at those, and the clear cases still need no one
- **Users keep what they wrote**: no answer, or an unsure one, never deletes it

Reference: `<docs>/ai.md` (Yes / no decisions, Asking multiple questions) · Internal: `test-prevent-stray-calls`
