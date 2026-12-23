---
title: Put the Limits in the Output Schema and Handle the Invalid Output Error
impact: HIGH
impactDescription: Prevents out-of-range or made-up values from being stored, and lost user input when the model fails twice
tags: laravel-go, ai, structured-output, validation, schema
---

## Put the Limits in the Output Schema and Handle the Invalid Output Error

**Impact: HIGH (Prevents out-of-range or made-up values from being stored, and lost user input when the model fails twice)**

## Why It Matters

- **A Go type is not a range**: an `int64` field accepts `42` when you meant 1 to 5, and a `string` accepts any category. The `description` tag only asks the model nicely
- **Tags make limits that are checked**: `ai:"enum=a|b|c"`, `ai:"min=N,max=N"`, `ai:"min_len=N,max_len=N"`, `ai:"pattern=REGEX"`. "Laravel validates the model's raw JSON against your schema constraints before decoding into Go. If the first response violates a constraint or contains invalid JSON, Laravel automatically runs one repair retry that feeds the validation error back to the model. If the repaired response still fails validation, `Run` returns `*ai.InvalidOutputError`."
- **That error is a 500 unless you handle it**: `*ai.InvalidOutputError` has no status code, so `web.Fail` renders `500` and the user's ticket is lost. Save the input with a fallback, or answer with a message
- **Pointer and `omitempty` fields are optional**: "pointer fields and `omitempty`/`omitzero` fields default to optional", so check for nil
- **Model output is input**: never let it decide authorization (who may see or change what); treat it like any other untrusted field
- **Tested on go.laravel.com v0.5.0** (`TestOutputValidateInTheSchema`): the answer `{"category":"URGENT!!","priority":42}` was stored as is by the Incorrect handler. With the tags the agent asked twice (the second request carried "failed schema validation"), returned `*ai.InvalidOutputError`, and the Correct handler saved the ticket as `unsorted` with priority 3; when the retry answered `bug`/`5`, that was stored

## Incorrect

```go
package triage

import (
	"go.laravel.com/ai"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

// ❌ Only the types are checked: any string is a category and any number a priority
type Triage struct {
	Category string `json:"category"`
	Priority int64  `json:"priority" description:"Urgency from 1 (low) to 5 (critical)"`
}

var Triager = ai.AgentOf[Triage]("triager").Instructions("Classify the support ticket.")

type TicketInput struct {
	Body string `json:"body"`
}

func (f *TicketInput) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Body, rule.Required, rule.Max(5000)))
}

func Store(r *web.Request) *web.Response {
	in, err := r.Validate[TicketInput]()
	if err != nil {
		return web.Fail(err)
	}
	res, err := Triager.Prompt(in.Body).Run(r)
	if err != nil {
		return web.Fail(err)
	}
	ticket := models.Ticket{
		UserID:   models.CurrentUser(r).ID,
		Body:     in.Body,
		Category: res.Output.Category,
		Priority: res.Output.Priority,
	}
	if err := model.Create(r, &ticket); err != nil {
		return web.Fail(err)
	}

	return web.Created(map[string]int64{"id": ticket.ID})
}
```

## Correct

```go
package triage

import (
	"errors"

	"go.laravel.com/ai"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

// ✅ The schema says what a valid answer is; Laravel checks it and asks once more if it is not
type Triage struct {
	Category string `json:"category" ai:"enum=billing|bug|feature|other"`
	Priority int64  `json:"priority" description:"Urgency from 1 (low) to 5 (critical)" ai:"min=1,max=5"`
}

var Triager = ai.AgentOf[Triage]("triager").Instructions("Classify the support ticket.")

type TicketInput struct {
	Body string `json:"body"`
}

func (f *TicketInput) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Body, rule.Required, rule.Max(5000)))
}

func Store(r *web.Request) *web.Response {
	in, err := r.Validate[TicketInput]()
	if err != nil {
		return web.Fail(err)
	}
	// A ticket the model could not sort is still saved, for a person to sort
	triage := Triage{Category: "unsorted", Priority: 3}
	res, err := Triager.Prompt(in.Body).Run(r)
	var invalid *ai.InvalidOutputError
	switch {
	case err == nil:
		triage = res.Output
	case !errors.As(err, &invalid):
		return web.Fail(err)
	}
	ticket := models.Ticket{
		UserID:   models.CurrentUser(r).ID,
		Body:     in.Body,
		Category: triage.Category,
		Priority: triage.Priority,
	}
	if err := model.Create(r, &ticket); err != nil {
		return web.Fail(err)
	}

	return web.Created(map[string]int64{"id": ticket.ID})
}
```

The route sits behind `auth.Authenticate`, so `models.CurrentUser(r)` is never nil here.

## Why

- **Each retry costs a model call**: the schema says what a valid answer is once, instead of checks scattered after the call
- **The user's input survives a bad answer**: a person can sort the ticket later

Reference: `<docs>/ai.md` (Structured output, Enums and field descriptions, Validating model output) · Internal: `output-response-sends-tool-results`
