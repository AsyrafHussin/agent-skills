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
- **A stored turn runs its approved calls once**: for a turn started with `ForUser`, "Laravel saves the pending state on the conversation row and expects you to resume via `Resume(conversationID, decisions, owner)`". Since v0.7.0 the resume claims that state before any tool runs (it swaps the row's `pending_state` for a copy under a `running` key, only if the row still holds the state it read; `ai/loop.go`, `executeRun`), so "Laravel now runs an approved tool call only once, even if two requests approve it." A second resume, at the same moment or later, gets `*ai.ApprovalMismatchError` (`409`); after the turn finishes, the Correct route's check of the pausing agent answers `404` first
- **A tool stopped mid-run leaves the conversation stuck**: "If your server stops while the tool is running, or your database can't save the tool's result, Laravel can't tell whether the tool finished, so the conversation returns a `409` for every new message." To reopen it, the docs say to "check whether the tool did its work. Then replace the conversation's `pending_state` in `agent_conversations` with the JSON under its `running` key, and deny the call if the tool already ran." Plan that check before you need it
- **So the tool's write still needs a key of its own**: a unique key the server trusts, for what the write is for. `agents.Billing` keys its refund on the order (`model.FirstOrCreate` with the user in the lookup; see `laravel-go-best-practices`, `data-side-effects-after-commit`), so a repeat adds no second refund, and checking whether the tool ran is a lookup of that key. The key also covers the sealed token, which still resumes twice, and Laravel's retry of a write after a lost connection. A side effect without such a key, such as an email, can still happen twice through a token, and cannot be checked after a crash
- **Tested on go.laravel.com v0.7.0** (`TestConvApprovalsRunOnce`): posting the same approval token twice to the Incorrect handler ran `issue_refund` twice (the second run answered from the order key, so one refund row). The Correct handler ran it once and answered `404` to the second post (nothing paused). Of two concurrent `Resume` calls on one stored turn, one succeeded and the other returned `*ai.ApprovalMismatchError`; the tool ran once. With `pending_state` left under `running`, as a crash mid-tool leaves it, a new message, `Resume` and the Correct route all answered `409`; after the state was put back from the `running` key and the call denied, the conversation continued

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

`agents.Billing` and `agents.ChatInput` are from `tools-approve-side-effects`. If you key a write by the tool call instead, note that `ai.ToolContextFrom` returns the context and an `ok` flag (`ai/tool.go`); the docs' one-value form (`tc := ai.ToolContextFrom(ctx)`) does not compile on 0.7.0.

## Why

- **The database remembers what the token cannot**: a claimed pending state and a unique key both survive restarts and other servers, and the unique key also tells you whether a tool that was stopped mid-run did its work
- **Stateless tokens still have a place**: inside a workflow, where `run.Step` records the result, as the docs show; resume it only from a route that checks the approver (`conv-approver-must-be-authorized`)

Reference: `<docs>/ai.md` (Inspecting and resuming approvals, Tool context, Combining approvals with workflows) · `<docs>/upgrade.md` (v0.7.0) · Internal: `conv-decisions-from-the-server`, `tools-approve-side-effects`
