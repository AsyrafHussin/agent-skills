---
title: Make an Approved Call Run Once: Resume Stored Turns, and Key the Tool's Write
impact: HIGH
impactDescription: Prevents a double click, a retry or a copied token from running an approved action twice
tags: laravel-go, ai, approvals, idempotency, approval-token
---

## Make an Approved Call Run Once: Resume Stored Turns, and Key the Tool's Write

**Impact: HIGH (Prevents a double click, a retry or a copied token from running an approved action twice)**

## Why It Matters

- **A token proves it was not changed, not that it was not used**: the turn's state is "a sealed `res.ApprovalToken` encrypted and authenticated with `APP_KEY` so clients cannot tamper with pending tool arguments or history". Nothing records that it was resumed, so the same token and decision resume the turn again, and the token names no user (`ai/conversation.go`, `pausedApprovalState`)
- **A stored turn is cleared when resumed**: for a turn started with `ForUser`, "Laravel saves the pending state on the conversation row and expects you to resume via `Resume(conversationID, decisions, owner)`". After the approved tools run, the pending state is set to null (`ai/loop.go`), so a second resume gets `*ai.ApprovalMismatchError` (`409`); the Correct route's check of the pausing agent answers `404` first
- **Two resumes at the same moment both run**: the state is cleared after the tools run, not before, so a double submit runs the approved tool twice and adds a second tool result and reply to the conversation
- **So the tool's write needs a key of its own**: a unique key the server trusts, for what the write is for. `agents.Billing` keys its refund on the order (`model.FirstOrCreate` with the user in the lookup; see `laravel-go-best-practices`, `data-side-effects-after-commit`), so a repeat adds no second refund. A side effect without such a key, such as an email, still happens twice
- **Tested on go.laravel.com v0.5.0** (`TestConvApprovalsRunOnce`, `TestConvConcurrentResume`): posting the same approval token twice to the Incorrect handler ran `issue_refund` twice (the second run answered from the order key, so one refund row). The Correct handler ran it once and answered `404` to the second post (nothing paused). Two concurrent resumes of the Correct turn both succeeded and both ran the tool; the order key left one refund, and the conversation stored a second tool result and reply

## Incorrect

```go
package billingapi

import (
	"go.laravel.com/ai"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/agents"
)

// Start runs a stateless turn: a paused call comes back as a sealed approval token
func Start(r *web.Request) *web.Response {
	in, err := r.Validate[agents.ChatInput]()
	if err != nil {
		return web.Fail(err)
	}
	res, err := agents.Billing.Prompt(in.Message).Run(r)
	if err != nil {
		return web.Fail(err)
	}
	if res.AwaitingApproval() {
		return web.JSON(map[string]any{
			"approval_token":    res.ApprovalToken.Data,
			"pending_approvals": res.PendingApprovals,
		})
	}

	return web.JSON(map[string]string{"answer": res.Text})
}

type ApproveInput struct {
	ApprovalToken ai.ApprovalToken `json:"approval_token"`
	CallID        string           `json:"call_id"`
}

func (f *ApproveInput) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.CallID, rule.Required, rule.Max(100)))
}

// ❌ The sealed token works every time it comes back, so a double click or a
// retried request runs the approved call again
func Approve(r *web.Request) *web.Response {
	in, err := r.Validate[ApproveInput]()
	if err != nil {
		return web.Fail(err)
	}
	res, err := agents.Billing.ContinueWith(in.ApprovalToken, ai.Approve(in.CallID)).Run(r)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"answer": res.Text})
}
```

## Correct

```go
package billingapi

import (
	"net/http"

	"go.laravel.com/ai"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/agents"
)

type ApproveInput struct {
	CallID string `json:"call_id"`
}

func (f *ApproveInput) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.CallID, rule.Required, rule.Max(100)))
}

// ✅ The turn started in agents.Chat with ForUser, so it is stored on the user's
// conversation. Resume clears it, so a second approval finds nothing paused: 404
func Approve(r *web.Request) *web.Response {
	in, err := r.Validate[ApproveInput]()
	if err != nil {
		return web.Fail(err)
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
	res, err := agents.Billing.Resume(id, ai.Approve(in.CallID), owner).Run(r)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"answer": res.Text})
}
```

`agents.Billing` and `agents.ChatInput` are from `tools-approve-side-effects`. If you key a write by the tool call instead, note that `ai.ToolContextFrom` returns the context and an `ok` flag (`ai/tool.go`); the docs' one-value form (`tc := ai.ToolContextFrom(ctx)`) does not compile on 0.5.0.

## Why

- **The database remembers what the token cannot**: a cleared pending state and a unique key both survive restarts and other servers, and the unique key also covers the double submit
- **Stateless tokens still have a place**: inside a workflow, where `run.Step` records the result, as the docs show; resume it only from a route that checks the approver (`conv-approver-must-be-authorized`)

Reference: `<docs>/ai.md` (Inspecting and resuming approvals, Tool context, Combining approvals with workflows) · Internal: `conv-decisions-from-the-server`, `tools-approve-side-effects`
