---
title: Pass the Owner to Every Conversation Call, From a Signed-In Route
impact: CRITICAL
impactDescription: Prevents one user reading or continuing another user's stored conversation by its ID
tags: laravel-go, ai, conversations, authorization, owner
---

## Pass the Owner to Every Conversation Call, From a Signed-In Route

**Impact: CRITICAL (Prevents one user reading or continuing another user's stored conversation by its ID)**

## Why It Matters

- **Ownership is checked only when you pass an owner**: "When you pass an `ai.Owner` (`ai.OwnerFromContext(r)`, `ai.OwnerFor(user.ID)`, or `ai.OwnerForUser(user)`), Laravel enforces ownership on every read, continuation, and deletion." `Continue`, `Resume` and the store methods take the owner as an optional last argument
- **Without it, the ID is the only key**: "The `owner` argument on `Find`, `Messages`, `RecentMessages`, and `Delete` is optional." and omitting it "lets admin tools or background jobs look up or delete a conversation by ID alone". Conversation IDs travel in URLs, logs and browser history
- **A guest's owner is empty, and an empty owner checks nothing**: `OwnerFromContext` returns an "empty [Owner] if no user is authenticated" (`ai/conversation.go`), and `Continue` ignores an owner whose `UserID` is empty. Put conversation routes behind `auth.Authenticate`
- **Tested on go.laravel.com v0.5.0** (`TestConvPassTheOwner`): Bob continued Alice's conversation through the Incorrect handler, and her earlier message ("My therapist appointment is on Tuesday.") was sent to the model with his turn; the Incorrect history route returned it to him. The Correct routes answered `404` and sent nothing to the model. The Correct handler on a route without `auth.Authenticate` loaded Alice's history for a guest

## Incorrect

```go
package chat

import (
	"go.laravel.com/ai"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"
)

var Assistant = ai.Agent("assistant").Instructions("Help the user plan their week.")

type ReplyInput struct {
	Message string `json:"message"`
}

func (f *ReplyInput) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Message, rule.Required, rule.Max(2000)))
}

// ❌ No owner: any signed-in user who has the ID continues the conversation and reads it
func Reply(r *web.Request) *web.Response {
	in, err := r.Validate[ReplyInput]()
	if err != nil {
		return web.Fail(err)
	}
	id := ai.ConversationID(r.PathValue("conversation"))
	res, err := Assistant.Prompt(in.Message).Continue(id).Run(r)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"answer": res.Text})
}

// ❌ No owner here either
func History(r *web.Request) *web.Response {
	messages, err := ai.Conversations().Messages(r, ai.ConversationID(r.PathValue("conversation")))
	if err != nil {
		return web.Fail(err)
	}
	lines := make([]map[string]string, 0, len(messages))
	for _, m := range messages {
		lines = append(lines, map[string]string{"role": string(m.Role), "text": m.Text()})
	}

	return web.JSON(lines)
}
```

## Correct

```go
package chat

import (
	"go.laravel.com/ai"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"
)

var Assistant = ai.Agent("assistant").Instructions("Help the user plan their week.")

type ReplyInput struct {
	Message string `json:"message"`
}

func (f *ReplyInput) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Message, rule.Required, rule.Max(2000)))
}

// ✅ Both routes sit behind auth.Authenticate, and every call passes the owner.
// Another user's conversation ID returns *ai.ConversationNotFoundError, a 404.
func Reply(r *web.Request) *web.Response {
	in, err := r.Validate[ReplyInput]()
	if err != nil {
		return web.Fail(err)
	}
	id := ai.ConversationID(r.PathValue("conversation"))
	res, err := Assistant.Prompt(in.Message).Continue(id, ai.OwnerFromContext(r)).Run(r)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"answer": res.Text})
}

func History(r *web.Request) *web.Response {
	id := ai.ConversationID(r.PathValue("conversation"))
	messages, err := ai.Conversations().Messages(r, id, ai.OwnerFromContext(r))
	if err != nil {
		return web.Fail(err)
	}
	lines := make([]map[string]string, 0, len(messages))
	for _, m := range messages {
		lines = append(lines, map[string]string{"role": string(m.Role), "text": m.Text()})
	}

	return web.JSON(lines)
}
```

For a chat that may start or continue, `.Conversation(id, ai.OwnerFromContext(r))` starts a conversation when `id` is empty and continues it with the owner check otherwise.

## Why

- **The 404 says nothing**: `*ai.ConversationNotFoundError` is the same for a missing ID and someone else's
- **Leave the owner out only on purpose**: in an admin tool or a job that has already checked who may see the conversation (`conv-approver-must-be-authorized`)

Reference: `<docs>/ai.md` (Storing conversations, Managing conversations) · Internal: `conv-approver-must-be-authorized`, `conv-limit-and-prune-history`
