---
title: Bound the Step Loop With Few Steps, a Token Budget and Pruned Messages
impact: HIGH
impactDescription: Prevents one question from running dozens of paid model calls, each re-sending every earlier tool result
tags: laravel-go, ai, cost, max-steps, stop-conditions, tokens
---

## Bound the Step Loop With Few Steps, a Token Budget and Pruned Messages

**Impact: HIGH (Prevents one question from running dozens of paid model calls, each re-sending every earlier tool result)**

## Why It Matters

- **Each tool call is another model call**: a step calls the model, runs the tools it asked for, and repeats. The default is 10 steps (`ai/agent.go`, `defaultMaxSteps`); a large `MaxSteps` lets a model that keeps searching run that many paid calls
- **Each step re-sends the turn so far**: "Long tool loops can accumulate large tool outputs and reasoning blocks that inflate token costs or crowd the context window." `ai.PruneMessages` in `PrepareStep` keeps the in-memory messages short
- **Stop on cost, not only on count**: `StopWhen(ai.TokenBudgetExceeds(n))` ends the turn once the steps so far used more than `n` tokens (`ai/step.go`, `TokenBudgetExceeds`), with `res.StoppedBy == ai.StoppedCondition`
- **Hitting the step limit is an error**: "If the loop reaches `.MaxSteps(n)` without finishing naturally or matching a stop condition, `Run` returns `*ai.TooManyStepsError`." Unhandled, that is a `500`
- **Tested on go.laravel.com v0.5.0** (`TestCostBoundTheLoop`): a scripted model that always searched again (6,000 tokens a step) made 50 model calls through the Incorrect handler, which then answered `500`. The Correct agent stopped after 4 calls (past 20,000 tokens) with `StoppedCondition`; with cheap steps it stopped at `MaxSteps(6)` with `*ai.TooManyStepsError`, and the handler answered `200` with a message both times

## Incorrect

```go
package research

import (
	"context"

	"go.laravel.com/ai"
	"go.laravel.com/db"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

var SearchNotes = ai.SimilaritySearchUsing("find_in_notes", "Search the user's notes.",
	func(ctx context.Context, query string) ([]string, error) {
		user := models.CurrentUser(ctx)
		if user == nil {
			return nil, nil
		}
		return db.Table("notes").
			WhereEq("user_id", user.ID).
			WhereVectorSimilarTo("embedding", query, 0.5).
			Limit(5).
			Pluck[string](ctx, "body")
	},
)

// ❌ Up to 50 model calls per question, each one sending every earlier tool result again
var Researcher = ai.Agent("researcher").
	Instructions("Answer the question from the user's notes. Search as often as you need.").
	Tools(SearchNotes).
	MaxSteps(50)

type AskInput struct {
	Question string `json:"question"`
}

func (f *AskInput) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Question, rule.Required, rule.Max(2000)))
}

func Ask(r *web.Request) *web.Response {
	in, err := r.Validate[AskInput]()
	if err != nil {
		return web.Fail(err)
	}
	res, err := Researcher.Prompt(in.Question).Run(r)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"answer": res.Text})
}
```

## Correct

```go
package research

import (
	"context"
	"errors"

	"go.laravel.com/ai"
	"go.laravel.com/db"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

var SearchNotes = ai.SimilaritySearchUsing("find_in_notes", "Search the user's notes.",
	func(ctx context.Context, query string) ([]string, error) {
		user := models.CurrentUser(ctx)
		if user == nil {
			return nil, nil
		}
		return db.Table("notes").
			WhereEq("user_id", user.ID).
			WhereVectorSimilarTo("embedding", query, 0.5).
			Limit(5).
			Pluck[string](ctx, "body")
	},
)

// ✅ A few steps, a token budget for the whole turn, and old tool results dropped
var Researcher = ai.Agent("researcher").
	Instructions("Answer the question from the user's notes. Search at most three times.").
	Tools(SearchNotes).
	MaxSteps(6).
	StopWhen(ai.TokenBudgetExceeds(20_000)).
	PrepareStep(func(ctx context.Context, step *ai.PendingStep) error {
		step.Messages = ai.PruneMessages(step.Messages, ai.PruneOptions{
			KeepLastMessages:      12,
			DropToolResultsBefore: 4,
		})
		return nil
	})

type AskInput struct {
	Question string `json:"question"`
}

func (f *AskInput) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Question, rule.Required, rule.Max(2000)))
}

func Ask(r *web.Request) *web.Response {
	in, err := r.Validate[AskInput]()
	if err != nil {
		return web.Fail(err)
	}
	res, err := Researcher.Prompt(in.Question).Run(r)
	var tooMany *ai.TooManyStepsError
	if errors.As(err, &tooMany) {
		return web.JSON(map[string]string{"answer": "I could not finish that. Try a narrower question."})
	}
	if err != nil {
		return web.Fail(err)
	}
	if res.StoppedBy != ai.StoppedNatural {
		return web.JSON(map[string]string{"answer": "I could not finish that. Try a narrower question."})
	}

	return web.JSON(map[string]string{"answer": res.Text})
}
```

## Why

- **A budget is a promise about cost**: whatever the model does, one question costs at most about the budget plus one step
- **The user gets an answer either way**: a stopped turn says so instead of failing

Reference: `<docs>/ai.md` (Preparing steps and stop conditions, Pruning messages, Token usage and steps) · Internal: `conv-limit-and-prune-history`, `cost-user-keys-without-fallback`
