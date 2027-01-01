---
title: Pause Tools That Change Things for the User's Approval
impact: CRITICAL
impactDescription: Prevents refunds, deletions and messages sent because the model misread a request or obeyed injected text
tags: laravel-go, ai, tools, approvals, side-effects
---

## Pause Tools That Change Things for the User's Approval

**Impact: CRITICAL (Prevents refunds, deletions and messages sent because the model misread a request or obeyed injected text)**

## Why It Matters

- **A tool runs as soon as the model asks**: "When a model requests a tool call, Laravel validates the arguments, runs your Go handler, feeds the JSON result back to the model". Nothing asks the user first unless the tool says so
- **Approval is built in**: "Some tools carry real-world consequences, such as issuing refunds, deleting records, or deploying releases. Mark those tools for human approval so Laravel pauses the agent loop before executing them and resumes only after a person approves or denies each call." `.NeedsApproval()` always pauses; `.NeedsApprovalWhen(fn)` decides from the arguments
- **A predicate reads arguments the model chose**: a check such as `in.AmountCents >= 2000` is a cost control, not a security boundary, because the model can ask for several smaller refunds. Keep the limits that matter inside the tool (the order belongs to the user, the amount is at most the total, one refund per order)
- **Approval is not authorization**: "Approving a tool call doesn't check that the user is allowed to perform the action, so authorize the action inside the tool, as you would in a route handler." The approved call runs the tool's own checks, so keep them
- **Sub-agents pause too**: since v0.7.0, when a tool of an agent given to another agent with `ai.AgentTool` needs approval, the parent turn pauses and lists the call in its own `res.PendingApprovals`; approving it through the parent runs the sub-agent's tool. Check the parent's name when you resume (`PausedBy` below reads it)
- **Tested on go.laravel.com v0.7.0** (`TestToolsApproveSideEffects`): a scripted `issue_refund` call after "Where is my parcel?" created a refund at once with the Incorrect tool (a cancelled order got `order not found`); with `.NeedsApproval()` the handler returned the pending call with its arguments (`"amount_cents":3000`) and no refund row was written. With `agents.Billing` as a sub-agent, the parent paused on `issue_refund` with no refund written, and approving through the parent wrote it

## Incorrect

```go
package agents

import (
	"context"
	"errors"

	"go.laravel.com/ai"
	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

type RefundInput struct {
	OrderID     int64 `json:"order_id" ai:"min=1"`
	AmountCents int64 `json:"amount_cents" ai:"min=1"`
}

// ❌ The refund runs the moment the model asks for it
var IssueRefund = ai.Function("issue_refund", "Refund up to 50.00 of one of the customer's orders.",
	func(ctx context.Context, in RefundInput) (string, error) {
		user := models.CurrentUser(ctx)
		if user == nil {
			return "", errors.New("sign in required")
		}
		order, err := model.Query[models.Order]().
			WhereEq("id", in.OrderID).
			WhereEq("user_id", user.ID).
			WhereEq("status", "paid").
			First(ctx)
		if err != nil {
			return "", errors.New("order not found")
		}
		if in.AmountCents > order.TotalCents {
			return "", errors.New("the amount is more than the order total")
		}
		if in.AmountCents > 5000 {
			return "", errors.New("refunds over 50.00 need a manager; ask the customer to contact support")
		}
		_, created, err := model.FirstOrCreate[models.Refund](ctx,
			db.Values{"order_id": order.ID, "user_id": user.ID},
			db.Values{"amount_cents": in.AmountCents},
		)
		if err != nil {
			return "", errors.New("the refund could not be issued")
		}
		if !created {
			return "The refund for this order is recorded.", nil
		}

		return "Refund issued.", nil
	},
)

var Billing = ai.Agent("billing").
	Instructions("Help customers with their orders. Issue refunds when they ask.").
	Tools(IssueRefund)
```

## Correct

```go
package agents

import (
	"context"
	"encoding/json"
	"errors"

	"go.laravel.com/ai"
	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type RefundInput struct {
	OrderID     int64 `json:"order_id" ai:"min=1"`
	AmountCents int64 `json:"amount_cents" ai:"min=1"`
}

// ✅ Every refund waits for the customer to approve the exact call
var IssueRefund = ai.Function("issue_refund", "Refund up to 50.00 of one of the customer's orders.",
	func(ctx context.Context, in RefundInput) (string, error) {
		user := models.CurrentUser(ctx)
		if user == nil {
			return "", errors.New("sign in required")
		}
		order, err := model.Query[models.Order]().
			WhereEq("id", in.OrderID).
			WhereEq("user_id", user.ID).
			WhereEq("status", "paid").
			First(ctx)
		if err != nil {
			return "", errors.New("order not found")
		}
		if in.AmountCents > order.TotalCents {
			return "", errors.New("the amount is more than the order total")
		}
		if in.AmountCents > 5000 {
			return "", errors.New("refunds over 50.00 need a manager; ask the customer to contact support")
		}
		_, created, err := model.FirstOrCreate[models.Refund](ctx,
			db.Values{"order_id": order.ID, "user_id": user.ID},
			db.Values{"amount_cents": in.AmountCents},
		)
		if err != nil {
			return "", errors.New("the refund could not be issued")
		}
		if !created {
			return "The refund for this order is recorded.", nil
		}

		return "Refund issued.", nil
	},
).NeedsApproval()

var Billing = ai.Agent("billing").
	Instructions("Help customers with their orders. Issue refunds when they ask.").
	Tools(IssueRefund)

type ChatInput struct {
	Message string `json:"message"`
}

func (f *ChatInput) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Message, rule.Required, rule.Max(2000)))
}

// Chat runs behind auth.Authenticate. A paused turn is stored on the user's conversation.
func Chat(r *web.Request) *web.Response {
	in, err := r.Validate[ChatInput]()
	if err != nil {
		return web.Fail(err)
	}
	res, err := Billing.Prompt(in.Message).ForUser(ai.OwnerFromContext(r)).Run(r)
	if err != nil {
		return web.Fail(err)
	}
	if res.AwaitingApproval() {
		return web.JSON(map[string]any{
			"conversation_id":   res.ConversationID,
			"pending_approvals": res.PendingApprovals,
		})
	}

	return web.JSON(map[string]any{"conversation_id": res.ConversationID, "answer": res.Text})
}

// PausedBy names the agent whose turn in conv waits for approval, or "" when none does.
// Resume does not check it, and conv.Agent is the agent that created the conversation,
// which another agent may have continued since. While approved calls run, the paused
// state sits under a "running" key; reading it there lets Resume answer 409, not 404.
func PausedBy(conv ai.Conversation) string {
	if conv.PendingState == nil {
		return ""
	}
	var state struct {
		Agent   string `json:"agent"`
		Running *struct {
			Agent string `json:"agent"`
		} `json:"running"`
	}
	if err := json.Unmarshal([]byte(*conv.PendingState), &state); err != nil {
		return ""
	}
	if state.Running != nil {
		return state.Running.Agent
	}

	return state.Agent
}
```

This file is `agents/billing.go`; the `conv-*` rules resume its paused turns and use `PausedBy` to check which agent paused them. Here the customer approves: the refund is of their own paid order, at most its total and at most 50.00, once per order, so the approval is the customer's consent to the exact call, not a business sign-off. A refund that needs staff sign-off goes through an agent only managers can resume (`conv-approver-must-be-authorized`). A unique index on `refunds.order_id` makes `model.FirstOrCreate` a no-op for a second refund of the same order; the message for that case stays neutral, because it can also be the tool's own write retried after a lost connection (see `laravel-go-best-practices`, `data-side-effects-after-commit`, for writes that must happen once).

## Why

- **The user sees the exact call**: `res.PendingApprovals` holds the tool name and arguments, so the page can show the order and the amount before the user says yes
- **The stored turn is the source of truth**: the paused state lives on the user's conversation, and the next rules resume it safely

Reference: `<docs>/ai.md` (Tools, Requiring approval, Inspecting and resuming approvals, Sub-agents) · Internal: `conv-decisions-from-the-server`, `conv-approver-must-be-authorized`, `conv-approvals-run-once`
