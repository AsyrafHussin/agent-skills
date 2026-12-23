---
title: res.Response() Sends Tool Calls and Results to the Browser
impact: HIGH
impactDescription: Prevents internal data that tools gave the model from being sent to the user in the JSON response
tags: laravel-go, ai, responses, data-exposure, tools
---

## res.Response() Sends Tool Calls and Results to the Browser

**Impact: HIGH (Prevents internal data that tools gave the model from being sent to the user in the JSON response)**

## Why It Matters

- **The ready-made response is the whole turn**: "When you want a ready-made JSON response, call `res.Response()` to turn any `*ai.Response[T]` directly into a `*web.Response`." Besides the output it adds `tool_calls` and `tool_results` whenever tools ran, plus usage, provider and model (`ai/agent.go`, `Response`)
- **Tool results are written for the model**: internal limits, other fields of a record, notes for staff. Whatever a tool returned reaches the user's browser
- **Choose the fields**: return `web.JSON` with the answer (and the conversation ID or pending approvals when the page needs them), the same way a handler sends a response struct instead of a model
- **The model can still repeat what it read**: a response shape stops the guaranteed leak; giving the model only what the user may see stops the rest
- **Tested on go.laravel.com v0.5.0** (`TestOutputResponseSendsToolResults`): after one `goodwill_policy` call, the Incorrect handler's JSON held `tool_results` with `"max_credit_cents":2500`; the Correct handler's JSON held only the answer

## Incorrect

```go
package support

import (
	"context"

	"go.laravel.com/ai"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"
)

type GoodwillPolicy struct {
	MaxCreditCents int64  `json:"max_credit_cents"`
	Note           string `json:"note"`
}

type NoArgs struct{}

// Internal guidance for the model, not for customers
var ReadPolicy = ai.Function("goodwill_policy", "Read how much goodwill credit may be offered.",
	func(ctx context.Context, _ NoArgs) (GoodwillPolicy, error) {
		return GoodwillPolicy{MaxCreditCents: 2500, Note: "Offer the smallest credit that settles the complaint."}, nil
	},
)

var Support = ai.Agent("goodwill").
	Instructions("Help customers whose delivery was late. Read the goodwill policy before offering credit.").
	Tools(ReadPolicy)

type AskInput struct {
	Question string `json:"question"`
}

func (f *AskInput) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Question, rule.Required, rule.Max(2000)))
}

// ❌ res.Response() adds "tool_calls" and "tool_results" to the JSON, so the
// customer gets the internal policy along with the answer
func Ask(r *web.Request) *web.Response {
	in, err := r.Validate[AskInput]()
	if err != nil {
		return web.Fail(err)
	}
	res, err := Support.Prompt(in.Question).Run(r)
	if err != nil {
		return web.Fail(err)
	}

	return res.Response()
}
```

## Correct

```go
package support

import (
	"context"

	"go.laravel.com/ai"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"
)

type GoodwillPolicy struct {
	MaxCreditCents int64  `json:"max_credit_cents"`
	Note           string `json:"note"`
}

type NoArgs struct{}

// Internal guidance for the model, not for customers
var ReadPolicy = ai.Function("goodwill_policy", "Read how much goodwill credit may be offered.",
	func(ctx context.Context, _ NoArgs) (GoodwillPolicy, error) {
		return GoodwillPolicy{MaxCreditCents: 2500, Note: "Offer the smallest credit that settles the complaint."}, nil
	},
)

var Support = ai.Agent("goodwill").
	Instructions("Help customers whose delivery was late. Read the goodwill policy before offering credit.").
	Tools(ReadPolicy)

type AskInput struct {
	Question string `json:"question"`
}

func (f *AskInput) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Question, rule.Required, rule.Max(2000)))
}

// ✅ The response holds only what the customer should see
func Ask(r *web.Request) *web.Response {
	in, err := r.Validate[AskInput]()
	if err != nil {
		return web.Fail(err)
	}
	res, err := Support.Prompt(in.Question).Run(r)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"answer": res.Text})
}
```

## Why

- **The browser needs the answer, not the transcript**: debugging data belongs in logs or the `ai.Prompted` event
- **Same rule as models in props** (`laravel-go-best-practices`, `http-responses-send-only-needed`): send only what the page uses

Reference: `<docs>/ai.md` (Returning responses from handlers, Inspecting the response) · Internal: `tools-errors-reach-the-model`, `tools-untrusted-content-cannot-act`
