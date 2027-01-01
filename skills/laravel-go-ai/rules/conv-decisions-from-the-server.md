---
title: Build Approval Decisions on the Server From a Call ID and a Yes or No
impact: CRITICAL
impactDescription: Prevents a client from approving a different call than the one the user was shown
tags: laravel-go, ai, approvals, decisions, mass-assignment
---

## Build Approval Decisions on the Server From a Call ID and a Yes or No

**Impact: CRITICAL (Prevents a client from approving a different call than the one the user was shown)**

## Why It Matters

- **A decision can replace the arguments**: "Build decisions with `ai.Approve(callID)`, `ai.ApproveWith(callID, editedArgs)`, `ai.Deny(callID, reason)`, and `ai.AlwaysApprove(callID)`". `ai.Decisions` still decodes from JSON (`ai/tool.go`, `UnmarshalJSON`), and an `approve` with an `arguments` field is an `ApproveWith`: the tool runs with those arguments instead of the stored ones (`ai/loop.go`, `preflight`)
- **The docs now build decisions on the server**: since v0.7.0 the decision route takes a `true` or `false` per call ID, then says to "Read whether the user approved each call, build the `ai.Decisions`, and pass them to `agent.Resume(conversationID, decisions, owner)`". Code written from the older docs, which bound `ai.Decisions` from the request, still takes the client's arguments
- **A client can also approve the tool for the rest of the turn**: `"action":"always_approve"` in JSON is `ai.AlwaysApprove`, which runs later calls of that tool in the resumed turn without pausing (`ai/loop.go`, `preflight`). The Correct handler can only send `ai.Approve` or `ai.Deny`
- **The edited call is not checked again**: the tool's schema still applies, but `NeedsApprovalWhen` is not asked about the new arguments, and the user approved the old ones
- **Binding `ai.Decisions` through `r.Validate` still does not work on 0.7.0**: a JSON array is rejected with `422` ("must be an array") and a single object binds as an empty set, which `Resume` then rejects with `409`. Decoding the body with `r.JSON` works, and is the version that honors client `arguments`
- **The agent is not checked**: `Resume` runs a conversation paused by any agent with the resuming agent's tools, so the route finds the conversation with the owner and checks the pausing agent with `agents.PausedBy` (`conv.Agent` is only the agent that created it). The check and `Resume` read the row separately; the call-ID check and unique tool names cover a pause in between (`conv-approver-must-be-authorized`)
- **The call IDs are checked**: "Laravel validates the entire `Decisions` set against every pending call before executing any approved tool. If a call ID is missing, unknown, or the token was tampered with, Laravel returns `*ai.ApprovalMismatchError` (HTTP `409 Conflict`) without executing a single tool." That protects the set of calls, not their arguments
- **Tested on go.laravel.com v0.7.0** (`TestConvDecisionsFromTheServer`): the user was shown a refund of `1000`; posting `approve` with `"amount_cents": 5000` to the Incorrect handler refunded `5000`. The Correct handler ignored the extra fields and refunded `1000`. A tool that pauses at `amount >= 100` ran with `99999` after `ai.ApproveWith`, without pausing again. `r.Validate` gave `422` for an array of decisions and an empty set for one object, and `Resume` with an empty set returned `*ai.ApprovalMismatchError` (`409`)

## Incorrect

```go
package refundchat

import (
	"go.laravel.com/ai"
	"go.laravel.com/web"

	"app/agents"
)

type DecideInput struct {
	Decisions ai.Decisions `json:"decisions"`
}

// ❌ The client's decisions may carry "arguments", which replace the call the user was shown
func Decide(r *web.Request) *web.Response {
	in, err := r.JSON[DecideInput]()
	if err != nil {
		return web.Fail(err)
	}
	id := ai.ConversationID(r.PathValue("conversation"))
	res, err := agents.Billing.Resume(id, in.Decisions, ai.OwnerFromContext(r)).Run(r)
	if err != nil {
		return web.Fail(err)
	}
	if res.AwaitingApproval() {
		return web.JSON(map[string]any{"pending_approvals": res.PendingApprovals})
	}

	return web.JSON(map[string]string{"answer": res.Text})
}
```

## Correct

```go
package refundchat

import (
	"net/http"

	"go.laravel.com/ai"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/agents"
)

type DecideInput struct {
	CallID  string `json:"call_id"`
	Approve bool   `json:"approve"`
}

func (f *DecideInput) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.CallID, rule.Required, rule.Max(100)))
}

// ✅ The client says yes or no to a call ID; the server builds the decision,
// so the stored arguments are the ones that run
func Decide(r *web.Request) *web.Response {
	in, err := r.Validate[DecideInput]()
	if err != nil {
		return web.Fail(err)
	}
	decisions := ai.Deny(in.CallID, "The customer declined this refund.")
	if in.Approve {
		decisions = ai.Approve(in.CallID)
	}
	id := ai.ConversationID(r.PathValue("conversation"))
	owner := ai.OwnerFromContext(r)
	conv, err := ai.Conversations().Find(r, id, owner)
	if err != nil {
		return web.Fail(err)
	}
	// Resume does not check which agent paused the turn, so this route does
	if agents.PausedBy(conv) != agents.Billing.Name() {
		return web.Abort(http.StatusNotFound)
	}
	res, err := agents.Billing.Resume(id, decisions, owner).Run(r)
	if err != nil {
		return web.Fail(err)
	}
	if res.AwaitingApproval() {
		return web.JSON(map[string]any{"pending_approvals": res.PendingApprovals})
	}

	return web.JSON(map[string]string{"answer": res.Text})
}
```

`agents.Billing` is the Correct agent from `tools-approve-side-effects`, whose capped self-service refunds the customer approves; a refund that needs a manager uses the route in `conv-approver-must-be-authorized`. When one step pauses two calls, this form decides one of them and `Resume` answers `409` (a decision is missing); if your agent asks for several at once, take a map of call ID to yes or no, as the docs' decision route does, and build each decision the same way.

## Why

- **The user approves what they saw**: the stored arguments are the ones on the screen
- **An edit is a new request**: if users may change an amount, take the new amount as a validated field, check it like any other input, and start a new turn with it

Reference: `<docs>/ai.md` (Inspecting and resuming approvals, Complete approval flow) · Internal: `tools-approve-side-effects`, `conv-approver-must-be-authorized`, `conv-approvals-run-once`
