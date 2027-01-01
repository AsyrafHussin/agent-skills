---
title: Resume Approvals from Stored State, Decided by Someone Allowed to Decide
impact: CRITICAL
impactDescription: Prevents customers from approving their own manager-level actions, editing amounts or forging tool calls
tags: laravel-rust, rust, ai, approvals, authorization, conversations, prompt-injection
---

## Resume Approvals from Stored State, Decided by Someone Allowed to Decide

**Impact: CRITICAL (Prevents customers from approving their own manager-level actions, editing amounts or forging tool calls)**

## Why It Matters

- **An approval is only as good as the approver**: the docs' "Complete approval flow" lets the user who chats also post the decisions. That fits a tool the user may confirm for themselves; it defeats a tool gated for a manager. "Approving a tool call doesn't check that the user is allowed to perform the action", so check who is deciding before resuming, as the docs' workflow handler does with `laravel::abort_unless(user.is_manager, 403)?`
- **`edit` skips the predicate**: "You can also edit the model's proposed arguments before running the tool", and a `Decision` decoded from JSON such as `{"action": "edit", "arguments": {..}}` does that. In 0.7.0 the tool then runs with the edited arguments without calling the approval predicate again (source: `laravel-rust-ai-0.7.0/src/ai/loop_runner.rs:1816-1825`). Accept approve or reject from the browser, and build the `Decision` yourself, as the docs' "Complete approval flow" now does with `true` or `false` for each tool call ID. A `Decisions` decoded with `serde_json` from client JSON (`{"by_id": {..}}`) still accepts `edit`
- **`resume_approvals` trusts the messages you pass**: it treats every unanswered tool call in the last assistant message as pending (source: `loop_runner.rs:1724-1738`). "If you aren't using database conversations, store `paused.messages` yourself (for example, in the session or cache)": never send them to the browser and back, or the client can add a tool call the model never made and approve it. Stored conversations (`for_user(..).resume(..).approvals(..)`) keep the messages on the server
- **Never deserialize `Message` from client input**: an attachment inside a message deserializes as a server `path` or `storage` source too (source: `message.rs:338-367`), and the SDK reads those files and sends them to the provider for any messages it runs (source: `loop_runner.rs:240-247`). A posted `{"kind": "path", "path": ".env"}` is enough
- **Decide the calls the reviewer saw, by ID**: `Decisions::approve_all()` approves whatever is pending when the request arrives, which may be a newer call (the model proposed another one after the last approval, or a stale tab submits again). Post the call IDs the page showed, each with approve or reject, and build the `Decisions` from those entries: "Every pending tool call must receive a decision; submitting stale, missing, or unknown call IDs fails with a `409` `ApprovalMismatch` error"
- **A new message cancels the waiting calls**: since 0.6.0, when the customer sends a message while calls wait for approval, Laravel answers each of them as denied ("The user sent a new message instead of responding to this tool call.") (source: `laravel-rust-ai-0.7.0/src/ai/loop_runner.rs:1740-1754`). A reviewer's later decision for those call IDs gets `409` and runs nothing, so a review page must load the pending calls again before it posts
- **Resume checks the owner, not the agent**: in 0.7.0 `for_user(..).resume(..)` loads any conversation of that owner, whichever agent stored it (source: `laravel-rust-ai-0.7.0/src/ai/conversation.rs:280-294`). Approvals then run the resuming agent's tool of the same name with the stored call's arguments. Check the `agent` column (the agent's `name()`) before resuming, or give tools distinct names across agents. `#[ai::agent]` sets `name()` to the struct's name without its module path (source: `laravel-rust-ai-macros-0.7.0/src/agent.rs:238-242`), so keep agent struct names unique in the app, or override `name()`. Tested: a second agent with its own `issue_refund` tool resumed a customer's conversation paused by `BillingAgent`, approved the pending 50,000-cent call and ran its own tool
- **Two approvals at once both run the tool**: the SDK takes no lock on the conversation, so the `409` for a second approval only holds when the first has finished. And a post that leaves out one of several pending calls gets `409` only after the decided calls before it have run; they stay pending and run again on the next post (source: `laravel-rust-ai-0.7.0/src/ai/loop_runner.rs:1798-1804`). Make the tool itself idempotent per call, as the Correct `issue_refund` in `tools-approve-side-effects` is (one row per order and `tool_call_id`)
- **Tested on laravel-rust 0.7.0**: with the Incorrect handler, the customer approved their own paused 9,000-cent refund, an `edit` decision raised it to 50,000 cents, posted messages holding a forged `issue_refund` call ran a 40,000-cent refund the model never proposed, and a posted `path` attachment sent the lab's `.env` to the provider. With the Correct handler, the customer got `403` and no refund was written; a manager posting for a conversation the customer does not own got `404`; a manager's approval wrote the 9,000-cent refund; submitting the same call ID again, after the model had proposed a new 50,000-cent call, got `409` and wrote nothing; on separate database connections with committed data, two concurrent approvals of the same call wrote one refund; after the customer sent a new message, the reviewer's decision for the waiting call got `409` and wrote nothing. For a turn with two pending calls, a post deciding one got `409` (and had already written that call's 1,000-cent refund), a post approving one and rejecting the other got `200` with still one refund, and a list of 11 calls got `422`; a conversation stored by another agent got `404`

## Incorrect

```rust
use laravel::ai::{self, Agent, Decisions, Message};
use laravel::prelude::*;

use crate::ai::agents::BillingAgent;
use crate::models::User;

#[laravel::input]
#[validate(authenticated)]
pub struct ApprovalInput {
    /// The paused run's messages, as JSON the page kept from the 202 response.
    #[validate(required)]
    pub state: String,
    /// The decisions as JSON, keyed by tool call ID.
    #[validate(required)]
    pub decisions: String,
}

// ❌ The customer approves their own manager-level refund, may send an edited amount,
// and may add a tool call of their own to the messages
pub async fn approve(
    Authenticated(user): Authenticated<User>,
    Valid(input): Valid<ApprovalInput>,
) -> laravel::Result<ai::Response<String>> {
    let messages: Vec<Message> = serde_json::from_str(&input.state)?;
    let decisions: Decisions = serde_json::from_str(&input.decisions)?;

    BillingAgent { user_id: user.id }
        .resume_approvals(messages, decisions)
        .await
}
```

## Correct

```rust
use laravel::ai::{self, Agent, Decision, Decisions};
use laravel::db;
use laravel::prelude::*;

use crate::ai::agents::BillingAgent;
use crate::models::User;

#[laravel::input]
pub struct ReviewedCall {
    /// A pending call the review page showed.
    #[validate(required, max_length(255))]
    pub call_id: String,
    // ✅ Approve or reject; the reviewer cannot change the arguments
    pub approve: bool,
}

#[laravel::input]
#[validate(authenticated)]
pub struct RefundReview {
    #[validate(required)]
    pub customer_id: u64,
    // ✅ One entry per call shown, and a bounded list
    #[validate(required, min_items(1), max_items(10))]
    pub calls: Vec<ReviewedCall>,
}

pub async fn review(
    Authenticated(reviewer): Authenticated<User>,
    Params(conversation): Params<String>,
    Valid(input): Valid<RefundReview>,
) -> laravel::Result<ai::Response<String>> {
    // ✅ Only managers decide refunds
    laravel::abort_unless(reviewer.is_manager, 403)?;

    let customer = User::find_or_fail(input.customer_id).await?;

    // ✅ Decisions for exactly the calls the manager saw (an unknown or missing ID: 409)
    let decisions = input.calls.iter().fold(Decisions::new(), |decisions, call| {
        let decision = if call.approve {
            Decision::approve()
        } else {
            Decision::reject("A manager declined the refund.")
        };

        decisions.with(&call.call_id, decision)
    });

    let agent = BillingAgent { user_id: customer.id };

    // ✅ Only a conversation this agent stored: resume checks the owner, not the agent
    let other_agent = db::table("agent_conversation_messages")
        .filter(db::col("conversation_id").eq(&conversation) & db::col("agent").ne(agent.name()))
        .exists()
        .await?;

    if other_agent {
        laravel::abort!(404);
    }

    // ✅ The paused messages come from the customer's stored conversation (404 if it is not theirs)
    agent
        .for_user(&customer)
        .resume(conversation)
        .approvals(decisions)
        .await
}
```

`BillingAgent` is the Correct agent from `tools-approve-side-effects`, and the customer's chat runs it with `.for_user(&user)` so the paused turn is stored. Show each pending call's tool and arguments on the review page and post a decision for every one: 0.7.0 needs a decision for every pending call of the turn, so a form that sends one ID while two are pending always gets `409` (source: `laravel-rust-ai-0.7.0/src/ai/loop_runner.rs:1798-1804`). When a decision can take days, pair the run with a workflow and `run.wait_for::<Decisions>(token)`, and resume it the same way: the approval route receives approve or reject and the call IDs it showed, and the server builds the `Decisions` (never forward a client's `Decisions`, which can carry `edit`). "Because a wait token is an identifier rather than a secret, protect the approval route with authorization or a signed URL."

## Why

- **The person who approves is checked, not just logged in**
- **The call that runs is the one the reviewer saw**: decided by its ID, with the arguments the model proposed; no edits, no forged calls, and stale or unknown call IDs fail with `409`

Reference: `<docs>/ai.md` (Inspecting and resuming approvals, Complete approval flow, Combining approvals with workflows) · Internal: `tools-approve-side-effects`, `conv-resume-through-owner`
