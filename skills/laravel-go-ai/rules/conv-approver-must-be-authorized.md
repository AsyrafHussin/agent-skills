---
title: When a Manager Must Approve, Check the Approver, Not Just the Conversation
impact: CRITICAL
impactDescription: Prevents customers approving their own refunds or other actions that need staff sign-off
tags: laravel-go, ai, approvals, authorization, workflows
---

## When a Manager Must Approve, Check the Approver, Not Just the Conversation

**Impact: CRITICAL (Prevents customers approving their own refunds or other actions that need staff sign-off)**

## Why It Matters

- **Decide who approves each agent's calls**: the customer's yes is consent (`tools-approve-side-effects`); a refund the business must sign off needs a manager's yes, on an agent whose approvals only managers can send
- **The owner check answers whose conversation it is, not who may approve**: `Resume(id, decisions, owner)` makes sure the conversation is the owner's. If the owner may also post decisions, the person who asked for the refund approves it
- **The docs' manager flow checks the approver**: the workflow example returns `403` unless `user.IsManager`, and "Because a wait token is an identifier rather than a secret, protect the approval route with authorization or a signed URL."
- **The tool runs as the user in the context**: when a manager resumes the turn, `models.CurrentUser(ctx)` in the tool is the manager. Resume as the customer with `auth.WithUser`, as the docs do for workflows ("store the user's ID on the workflow struct and attach it inside each step with `auth.WithUser`")
- **Find without an owner only after your own check**: the manager is not the owner, so the lookup leaves it out
- **`Resume` does not check which agent paused the turn**: it loads the paused calls and runs the resuming agent's tool of the same name (`ai/loop.go`, `executeRun`; the paused state's `Agent` field is not compared). `conv.Agent` does not help: it is the agent that created the conversation (`ai/conversation.go`, `createConversationRow`), and any agent can `Continue` it and pause there. Every resume route checks the pausing agent with `agents.PausedBy(conv)`, from the paused state (`tools-approve-side-effects`). `PausedBy` and `Resume` read the row separately, so if another agent pauses the conversation in between, `Resume` loads that turn; the call-ID check (`409`) and unique tool names keep its call from running
- **Give every agent and every tool a name no other agent uses**: `ai.Agent` does not enforce unique names, and the `PausedBy` check compares them; an approved call runs whatever tool of that name the resuming agent has, so two agents with an `issue_refund` would run each other's paused refunds. Here the manager-approved tool is `request_refund` and Billing's is `issue_refund`
- **The manager must see the call**: `ai.Conversations().Find` returns `PendingState`, the paused state as JSON (its `pending` list holds each `call_id`, `tool_name` and `arguments`); the SDK has no typed reader for it. Decode it for the manager's page the way `PausedBy` reads `agent`, or save `res.PendingApprovals` in a table of your own when the turn pauses
- **Tested on go.laravel.com v0.7.0** (`TestConvApproverMustBeAuthorized`): through the Incorrect route the customer approved her own refund of `50000`. The Correct route gave her `403` and no refund; a manager's approval refunded her order, with the refund row under her user ID; a conversation of another agent gave `404`; the customer's Billing decision route (`conv-decisions-from-the-server`) gave `404` for a refunds conversation, and both routes gave `404` for a conversation one agent created and the other continued and paused (`TestConvResumeChecksTheAgent`). `Resume` by one agent of a turn another agent paused ran the resuming agent's tool of the same name (`TestResumeDoesNotCheckTheAgent`)

## Incorrect

```go
package refundchat

import (
	"go.laravel.com/ai"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/agents/refunds"
)

type DecideInput struct {
	CallID  string `json:"call_id"`
	Approve bool   `json:"approve"`
}

func (f *DecideInput) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.CallID, rule.Required, rule.Max(100)))
}

// ❌ Refunds need a manager's approval, but the customer who asked approves here
func Decide(r *web.Request) *web.Response {
	in, err := r.Validate[DecideInput]()
	if err != nil {
		return web.Fail(err)
	}
	decisions := ai.Deny(in.CallID, "The refund was declined.")
	if in.Approve {
		decisions = ai.Approve(in.CallID)
	}
	id := ai.ConversationID(r.PathValue("conversation"))
	res, err := refunds.Refunds.Resume(id, decisions, ai.OwnerFromContext(r)).Run(r)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]any{"answer": res.Text, "pending_approvals": res.PendingApprovals})
}
```

## Correct

The agent, in `agents/refunds/refunds.go`:

```go
package refunds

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

// Refunds of any size up to the order total; a manager approves each one.
// Customers start the turn with Refunds.Prompt(..).ForUser(ai.OwnerFromContext(r)).
var RequestRefund = ai.Function("request_refund", "Ask a manager to refund one of the customer's orders.",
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

var Refunds = ai.Agent("refunds").
	Instructions("Help customers ask for refunds. A manager reviews each one.").
	Tools(RequestRefund)
```

The decision route:

```go
package refundchat

import (
	"net/http"

	"go.laravel.com/ai"
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/agents"
	"app/agents/refunds"
	"app/models"
)

type DecideInput struct {
	CallID  string `json:"call_id"`
	Approve bool   `json:"approve"`
}

func (f *DecideInput) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.CallID, rule.Required, rule.Max(100)))
}

// ✅ Only managers reach the decision. The conversation is found without an owner
// (managers decide for every customer), then the turn resumes as the customer,
// so the tool still only finds that customer's orders.
func ManagerDecide(r *web.Request) *web.Response {
	manager := models.CurrentUser(r)
	if manager == nil || !manager.IsManager {
		return web.Abort(http.StatusForbidden)
	}
	in, err := r.Validate[DecideInput]()
	if err != nil {
		return web.Fail(err)
	}
	id := ai.ConversationID(r.PathValue("conversation"))
	conv, err := ai.Conversations().Find(r, id)
	if err != nil {
		return web.Fail(err)
	}
	// Resume does not check which agent paused the turn, so this route does
	if agents.PausedBy(conv) != refunds.Refunds.Name() || conv.UserID == nil {
		return web.Abort(http.StatusNotFound)
	}
	customer, err := model.Query[models.User]().WhereEq("id", *conv.UserID).First(r)
	if err != nil {
		return web.Fail(err)
	}
	decisions := ai.Deny(in.CallID, "A manager declined this refund.")
	if in.Approve {
		decisions = ai.Approve(in.CallID)
	}
	res, err := refunds.Refunds.Resume(id, decisions, ai.OwnerForUser(customer)).
		Run(auth.WithUser(r, &customer))
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]any{"answer": res.Text, "pending_approvals": res.PendingApprovals})
}
```

Register only `ManagerDecide` for this agent, behind `auth.Authenticate`. The `agents.Billing` agent of `tools-approve-side-effects` is different on purpose: its refunds are capped at 50.00 and the customer approves them as consent; anything larger goes through this agent. For approvals that wait hours or days, the docs pair `ApprovalToken` with a workflow and `run.WaitFor`; the same check belongs on the route that calls `workflow.Resume`.

## Why

- **Two people, two checks**: the customer asks, the manager decides; each route checks its own person
- **The tool's own checks still run as the customer**, so a manager's approval cannot reach another customer's orders

Reference: `<docs>/ai.md` (Inspecting and resuming approvals, Combining approvals with workflows, Accessing services and the database) · Internal: `conv-decisions-from-the-server`, `conv-pass-the-owner`
