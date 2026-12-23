---
title: Do Not Rely on on_finish for Work That Must Happen After a Stream
impact: HIGH
impactDescription: Prevents losing the usage and history of every finished step when the browser disconnects mid-stream
tags: laravel-rust, rust, ai, streaming, sse, conversations, broadcasting
---

## Do Not Rely on on_finish for Work That Must Happen After a Stream

**Impact: HIGH (Prevents losing the usage and history of every finished step when the browser disconnects mid-stream)**

## Why It Matters

- **A disconnect cancels the run**: "When a browser disconnects mid-stream, Laravel drops the stream receiver and cancels the upstream provider request immediately so you stop paying for unused tokens." The stream's `on_finish` callback does not run when the client disconnects and drops the stream early (source: `laravel-rust-ai-0.5.0/src/ai/stream.rs:221-225`); `on_abort` runs instead, with no response
- **So `on_finish` is the wrong place for records you need**: usage counted for billing, the assistant's reply saved to your own table. A user who closes the tab before the end gets an answer you never stored, and tokens you never counted
- **Stored conversations save as they go**: "Laravel saves each message as soon as its step finishes rather than waiting until the entire turn completes", and each assistant message row has a `usage` column with its token counts. Stream with `.for_user(&user)` and read history and usage from those tables
- **Broadcast only on private channels**: `.broadcast(..)` publishes every event, prompt output included, to the channel you give it; use `Channel::private(..)` with a channel authorization callback that checks the user (as the docs' `Channel::private("reports.42")?`), never a public channel
- **Tested on laravel-rust 0.5.0**: reading the Incorrect handler's SSE response to the end ran `on_finish` and wrote the usage row; with a stream whose run was still inside a tool call, dropping the response after the first frame skipped `on_finish` and ran `on_abort`. The Correct stream, read to the end, stored the prompt and the assistant reply, the reply with its `usage`, and a `conversation_id` stored by another agent, or owned by another user, got `404`. Agent struct names must be unique for that check: two `BillingAgent` structs in different modules had the same `name()`

## Incorrect

```rust
use laravel::ai::{Agent, Stream};
use laravel::model::create;
use laravel::prelude::*;

use crate::ai::agents::SupportAgent;
use crate::models::{AiUsage, User};

#[laravel::input]
#[validate(authenticated)]
pub struct ChatMessage {
    #[validate(required, max_length(2000))]
    pub message: String,
}

pub async fn chat(Authenticated(user): Authenticated<User>, Valid(input): Valid<ChatMessage>) -> Stream<String> {
    let user_id = user.id;

    SupportAgent { user_id }
        .prompt(input.message)
        .stream()
        // ❌ Skipped when the browser disconnects before the end
        .on_finish(move |response| async move {
            create!(AiUsage { user_id, tokens: response.usage.total_tokens() as i64 }).await?;

            Ok(())
        })
}
```

## Correct

```rust
use laravel::ai::{Agent, Participant, Stream};
use laravel::db;
use laravel::prelude::*;

use crate::ai::agents::SupportAgent;
use crate::models::User;

#[laravel::input]
#[validate(authenticated)]
pub struct ChatMessage {
    #[validate(required, max_length(2000))]
    pub message: String,
    pub conversation_id: Option<String>,
}

pub async fn chat(
    Authenticated(user): Authenticated<User>,
    Valid(input): Valid<ChatMessage>,
) -> laravel::Result<Stream<String>> {
    let agent = SupportAgent { user_id: user.id };

    // Only the user's own conversation, stored by this agent (see conv-approvals-by-authorized-reviewer)
    if let Some(id) = &input.conversation_id {
        let (participant_type, participant_id) = (&user).participant_identity();

        let owned = db::table("agent_conversations")
            .filter(
                db::col("id").eq(id)
                    & db::col("participant_type").eq(participant_type)
                    & db::col("participant_id").eq(participant_id),
            )
            .exists()
            .await?;

        let other_agent = db::table("agent_conversation_messages")
            .filter(db::col("conversation_id").eq(id) & db::col("agent").ne(agent.name()))
            .exists()
            .await?;

        if !owned || other_agent {
            laravel::abort!(404);
        }
    }

    // ✅ Each finished step is saved with its usage, even if the browser leaves early
    Ok(agent.for_user(&user).conversation(input.conversation_id).prompt(input.message).stream())
}
```

To list a user's chats and their usage, query the conversation tables with the owner check from `conv-resume-through-owner`.

## Why

- **Every finished step is recorded**: per step, not at the end of a stream that may not end. The step running at the disconnect is cancelled and never stored
- **The history survives a closed tab**: the user's prompt and every finished step are already stored

Reference: `<docs>/ai.md` (HTTP streams, Consuming streams in Rust, Broadcasting streams, Storing conversations, Database tables) · `<docs>/broadcasting.md` (Authorizing subscriptions) · Internal: `conv-resume-through-owner`
