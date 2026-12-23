---
title: Limit the History Each Turn Sends, and Prune Old Conversations
impact: MEDIUM
impactDescription: Prevents long chats from re-sending a hundred messages every turn and stored chats from piling up forever
tags: laravel-go, ai, conversations, cost, retention, scheduling
---

## Limit the History Each Turn Sends, and Prune Old Conversations

**Impact: MEDIUM (Prevents long chats from re-sending a hundred messages every turn and stored chats from piling up forever)**

## Why It Matters

- **The default window is a cost, measured**: the shipped `ai-sdk` skill lists the 100-message default and `MaxConversationMessages`; what it costs is that a long chat sends a hundred stored messages as input tokens on every turn, so turn 200 costs far more than turn 2
- **Retention is a privacy decision**: stored conversations keep what users typed and what tools returned (orders, notes, documents). Nothing deletes them until you schedule `ai.PruneConversations`; pick the period from your privacy policy, and include conversations when a user asks to be deleted (`ai.Conversations().Delete`)
- **Tested on go.laravel.com v0.5.0** (`TestConvLimitAndPruneHistory`): after 75 turns (150 stored messages), the next turn sent 101 messages with the Incorrect agent and 21 with `MaxConversationMessages(20)`. After `client.Travel` of 91 days, `PruneConversations(ctx, 90*24*time.Hour)` deleted the conversation and all its messages

## Incorrect

```go
package planner

import (
	"context"

	"go.laravel.com/ai"
	"go.laravel.com/schedule"
)

// ❌ Each turn of a long conversation sends the last 100 stored messages again
var Planner = ai.Agent("planner").Instructions("Help the user plan their week.")

// ❌ Nothing ever deletes old conversations, so every chat stays in the database
func Schedule(ctx context.Context, s *schedule.Schedule) {
	s.Command("inspire").Hourly()
}
```

## Correct

```go
package planner

import (
	"context"
	"time"

	"go.laravel.com/ai"
	"go.laravel.com/schedule"
)

// ✅ Each turn sends at most the last 20 stored messages
var Planner = ai.Agent("planner").
	Instructions("Help the user plan their week.").
	MaxConversationMessages(20)

// ✅ Conversations untouched for 90 days are deleted with their messages
func Schedule(ctx context.Context, s *schedule.Schedule) {
	s.Command("inspire").Hourly()
	s.Call("prune-ai-conversations", func(ctx context.Context) error {
		_, err := ai.PruneConversations(ctx, 90*24*time.Hour)
		return err
	}).Daily()
}
```

`Schedule` is the app's `commands/schedule.go`. Choose the window and the retention from what users expect to see and your privacy policy.

## Why

- **Cost grows with the window, not the chat**: a fixed window keeps the cost of turn 200 close to turn 20
- **Retention is a choice**: pruning on a schedule makes it one, instead of keeping everything by default

Reference: `<docs>/ai.md` (Limiting loaded messages, Pruning old conversations, Managing conversations) · Internal: `conv-pass-the-owner`, `cost-bound-the-loop`
