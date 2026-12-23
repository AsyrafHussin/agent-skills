---
title: Scope Every ID a Tool Receives to the Signed-In User
impact: CRITICAL
impactDescription: Prevents the model, steered by a user or by text it reads, from fetching or changing another user's records
tags: laravel-go, ai, tools, authorization, prompt-injection
---

## Scope Every ID a Tool Receives to the Signed-In User

**Impact: CRITICAL (Prevents the model, steered by a user or by text it reads, from fetching or changing another user's records)**

## Why It Matters

- **The arguments are attacker-controlled**: the model fills them in, and it takes orders from text. A user can type any order number, and a document or comment the model reads can ask for one too. A tool's `In` struct is input from outside, like a form
- **The tool knows who is asking**: "Every tool handler receives the active `context.Context` from `Run(ctx)` or `Stream(ctx)`", so `models.CurrentUser(ctx)` inside the tool is the user of the request. Limit every query by that user, the same way a handler would
- **Pass `r`, not `context.Background()`**: the user and the database scope travel in the context. A job or workflow step attaches the user with `auth.WithUser` first ("attach the user to the context with `auth.WithUser` before running the agent if your tools read `auth.ID(ctx)`")
- **Tested on go.laravel.com v0.5.0** (`TestToolsScopeIDsToTheUser`): with Alice signed in, a scripted `lookup_order` call for Bob's order returned Bob's total to the model with the Incorrect tool; with the Correct tool the model got `order not found` and the total never appeared in any request

## Incorrect

```go
package orderbot

import (
	"context"
	"errors"

	"go.laravel.com/ai"
	"go.laravel.com/model"

	"app/models"
)

type OrderInput struct {
	OrderID int64 `json:"order_id" description:"The order number." ai:"min=1"`
}

type OrderStatus struct {
	ID         int64  `json:"id"`
	Status     string `json:"status"`
	TotalCents int64  `json:"total_cents"`
}

// ❌ The model picks order_id, so any order in the table can come back
var LookupOrder = ai.Function("lookup_order", "Look up one of the customer's orders.",
	func(ctx context.Context, in OrderInput) (OrderStatus, error) {
		order, err := model.Query[models.Order]().WhereEq("id", in.OrderID).First(ctx)
		if err != nil {
			return OrderStatus{}, errors.New("order not found")
		}

		return OrderStatus{ID: order.ID, Status: order.Status, TotalCents: order.TotalCents}, nil
	},
)

var Support = ai.Agent("support").
	Instructions("Answer questions about the customer's orders.").
	Tools(LookupOrder)
```

## Correct

```go
package orderbot

import (
	"context"
	"errors"

	"go.laravel.com/ai"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type OrderInput struct {
	OrderID int64 `json:"order_id" description:"The order number." ai:"min=1"`
}

type OrderStatus struct {
	ID         int64  `json:"id"`
	Status     string `json:"status"`
	TotalCents int64  `json:"total_cents"`
}

// ✅ The signed-in user comes from ctx, and the query only finds their orders
var LookupOrder = ai.Function("lookup_order", "Look up one of the customer's orders.",
	func(ctx context.Context, in OrderInput) (OrderStatus, error) {
		user := models.CurrentUser(ctx)
		if user == nil {
			return OrderStatus{}, errors.New("sign in required")
		}
		order, err := model.Query[models.Order]().
			WhereEq("id", in.OrderID).
			WhereEq("user_id", user.ID).
			First(ctx)
		if err != nil {
			return OrderStatus{}, errors.New("order not found")
		}

		return OrderStatus{ID: order.ID, Status: order.Status, TotalCents: order.TotalCents}, nil
	},
)

var Support = ai.Agent("support").
	Instructions("Answer questions about the customer's orders.").
	Tools(LookupOrder)

type AskInput struct {
	Question string `json:"question"`
}

func (f *AskInput) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Question, rule.Required, rule.Max(2000)))
}

// Ask runs behind auth.Authenticate and passes r, so the tool sees the user.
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

The route sits behind `auth.Authenticate`. The `ai:"min=1"` tag and the `json` tag shape the arguments; only the `user_id` condition decides what the user may read.

## Why

- **Same rules as a handler**: a tool is an endpoint the model calls on the user's behalf, so it gets the same ownership checks (`laravel-go-best-practices`, `auth-scope-nested-routes`)
- **The not-found message is safe to repeat**: it says nothing about whether the order exists for someone else

Reference: `<docs>/ai.md` (Defining tools, Accessing services and the database) · Internal: `tools-untrusted-content-cannot-act`, `test-script-tool-calls`
