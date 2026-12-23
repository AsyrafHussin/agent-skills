---
title: Load Conversations Only Through Their Owner
impact: CRITICAL
impactDescription: Prevents one user from reading or continuing another user's chat by its ID
tags: laravel-rust, rust, ai, conversations, authorization, idor
---

## Load Conversations Only Through Their Owner

**Impact: CRITICAL (Prevents one user from reading or continuing another user's chat by its ID)**

## Why It Matters

- **The SDK checks the owner on the prompt path**: continue a chat with `.for_user(&user).resume(&conversation_id)`; "Laravel verifies that the stored conversation's `(participant_type, participant_id)` matches the caller before loading any messages. If another user tries to resume someone else's conversation ID, Laravel aborts with `404 Not Found`." Always pass the authenticated user, never an owner taken from the request
- **Your own queries get no check**: the conversation tables are yours to "query directly (for example, to render a user's conversation sidebar, inspect token usage, or find turns awaiting approval)". A query by conversation ID alone serves any conversation to anyone who has the ID, and an ID is not a secret (it travels in URLs, logs and the browser's history)
- **Use the SDK's own identity**: `Participant::participant_identity` returns the same `(participant_type, participant_id)` pair that `for_user(&user)` stores, so your check matches the SDK's
- **Tested on laravel-rust 0.5.0**: another logged-in user got `200` and the messages of a stored conversation from the Incorrect handler, and `404` from the Correct one, while the owner got `200` from both; resuming that conversation with `.for_user(&other)` returned `404`

## Incorrect

```rust
use laravel::db;
use laravel::prelude::*;
use serde::Serialize;

use crate::models::User;

#[derive(Serialize, db::FromRow)]
pub struct ChatMessage {
    pub role: String,
    pub content: String,
}

pub async fn index(
    Authenticated(_user): Authenticated<User>,
    Params(conversation): Params<String>,
) -> laravel::Result<Json<Vec<ChatMessage>>> {
    // ❌ Any logged-in user who has the ID reads the whole chat
    let messages = db::table("agent_conversation_messages")
        .select(["role", "content"])
        .filter(db::col("conversation_id").eq(&conversation))
        .order_by(db::col("id"))
        .get()
        .await?;

    Ok(Json(messages))
}
```

## Correct

```rust
use laravel::ai::Participant;
use laravel::db;
use laravel::prelude::*;
use serde::Serialize;

use crate::models::User;

#[derive(Serialize, db::FromRow)]
pub struct ChatMessage {
    pub role: String,
    pub content: String,
}

pub async fn index(
    Authenticated(user): Authenticated<User>,
    Params(conversation): Params<String>,
) -> laravel::Result<Json<Vec<ChatMessage>>> {
    // ✅ The same owner pair that for_user(&user) stores
    let (participant_type, participant_id) = (&user).participant_identity();

    let owned = db::table("agent_conversations")
        .filter(
            db::col("id").eq(&conversation)
                & db::col("participant_type").eq(participant_type)
                & db::col("participant_id").eq(participant_id),
        )
        .exists()
        .await?;

    if !owned {
        laravel::abort!(404);
    }

    // ✅ The user's and the assistant's turns only: tool rows hold raw tool results
    let messages = db::table("agent_conversation_messages")
        .select(["role", "content"])
        .filter(db::col("conversation_id").eq(&conversation) & db::col("role").is_in(["user", "assistant"]))
        .order_by(db::col("id"))
        .get()
        .await?;

    Ok(Json(messages))
}
```

To continue the chat, call the agent the same way: `SupportAgent { user_id: user.id }.for_user(&user).resume(&conversation)` (or `.conversation(input.conversation_id)` after `for_user` when the ID is optional). The owner check does not cover which agent stored the conversation; where several agents store conversations for the same users, check the `agent` column too (see `conv-approvals-by-authorized-reviewer`).

## Why

- **One owner check for every read**: the sidebar, the history page and the prompt all agree on who owns a conversation
- **Wrong IDs look missing**: `404` does not confirm that a conversation exists

Reference: `<docs>/ai.md` (Storing conversations, Database tables) · Internal: `conv-approvals-by-authorized-reviewer`
