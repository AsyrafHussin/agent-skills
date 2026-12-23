---
title: Gate Tools That Change Things Behind an Approval
impact: CRITICAL
impactDescription: Prevents a model, or text it read, from issuing refunds, deleting data or sending email on its own
tags: laravel-rust, rust, ai, tools, approvals, prompt-injection, side-effects
---

## Gate Tools That Change Things Behind an Approval

**Impact: CRITICAL (Prevents a model, or text it read, from issuing refunds, deleting data or sending email on its own)**

## Why It Matters

- **A tool runs as soon as the model asks**: "When the model calls `lookup_order`, Laravel validates the arguments, runs the function, feeds the tool's output back to the model". For a tool that refunds, deletes or sends, that means the model alone decides
- **The model reads untrusted text**: user messages, uploaded files, web pages (`web_fetch`), retrieved documents and tool results can all contain instructions. An agent that reads such content and holds tools that act with the user's authority can be talked into acting. Give it read-only tools, or gate every tool that acts
- **Approval pauses the run**: "Add `approve` to `#[ai::tool]` to always require approval before the tool executes", or pass `approve = predicate` so "Returning `None` runs the tool immediately, while returning `Some(Approval::required(..))` pauses the step loop". The paused response has `is_awaiting_approval()` true and lists `pending_approvals`; returned from a handler it is "`202 Accepted` JSON containing `pending_approvals`"
- **Other calls in the same step still run**: only the gated call waits; calls in the same step that need no approval run straight away (source: `laravel-rust-ai-0.5.0/src/ai/loop_runner.rs:1357-1366`)
- **A predicate sees one call at a time**: `approve = predicate` gets the arguments of a single call. Three refunds of $50 each pass an over-$50 check, in one step or across turns, and add up to more than the order. Enforce totals inside the tool, in a transaction with the order row locked
- **Who approves matters**: see `conv-approvals-by-authorized-reviewer`. The predicate only runs on the model's proposed arguments, not on arguments edited during approval
- **Tested on laravel-rust 0.5.0**: with a scripted `issue_refund` call for 9,000 cents, the Incorrect tool wrote the refund row and the run finished; the Correct tool paused with one pending approval for `issue_refund` and wrote nothing. Three scripted 5,000-cent calls on a 9,000-cent order all paused; approving all three wrote 5,000 and 4,000 cents and returned the `409` message for the third. Approving the same call twice wrote one refund, also after the order was fully refunded. On separate (unpinned) database connections, two concurrent approvals of different 5,000-cent calls on a 9,000-cent order wrote 5,000 and 4,000 with the Correct tool, and 5,000 and 5,000 with `lock_for_update` removed

## Incorrect

```rust
use laravel::ai::{self, Agent, Tools};
use laravel::model::create;

use crate::models::{Order, Refund};

pub struct BillingAgent {
    pub user_id: u64,
}

/// Refund part or all of one of the customer's orders.
#[ai::tool]
async fn issue_refund(
    agent: &BillingAgent,
    #[validate(min = 1)] order_id: u64,
    #[validate(min = 1)] amount_cents: i64,
) -> laravel::Result<String> {
    let order = Order::query()
        .filter(Order::id.eq(order_id) & Order::user_id.eq(agent.user_id))
        .first_or_fail()
        .await?;

    let amount = amount_cents.min(order.total_cents);

    // ❌ Runs the moment the model asks
    create!(Refund { order_id: order.id, amount_cents: amount }).await?;

    Ok(format!("Refunded {amount} cents on order #{order_id}."))
}

#[ai::agent(max_steps = 4)]
impl Agent for BillingAgent {
    fn instructions(&self) -> String {
        "Help the customer with refunds.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![issue_refund]
    }
}
```

## Correct

```rust
use laravel::ai::{self, Agent, ToolContext, Tools};
use laravel::db::{self, values};

use crate::models::Order;

pub struct BillingAgent {
    pub user_id: u64,
}

/// Refund part or all of one of the customer's orders.
// ✅ Every refund pauses until someone approves it
#[ai::tool(approve)]
async fn issue_refund(
    agent: &BillingAgent,
    ctx: ToolContext,
    #[validate(min = 1)] order_id: u64,
    #[validate(min = 1)] amount_cents: i64,
) -> laravel::Result<String> {
    let user_id = agent.user_id;

    db::transaction(async |_| {
        // ✅ The order row stays locked until the commit, so two refunds cannot both see the same balance
        let order = Order::query()
            .filter(Order::id.eq(order_id) & Order::user_id.eq(user_id))
            .lock_for_update()
            .first_or_fail()
            .await?;

        // ✅ One refund per tool call: approving the same call again issues nothing
        let already_issued = db::table("refunds")
            .filter(db::col("order_id").eq(order.id) & db::col("tool_call_id").eq(ctx.tool_call_id.as_str()))
            .exists()
            .await?;

        if already_issued {
            return Ok("This refund was already issued.".to_owned());
        }

        let refunded: i64 = db::table("refunds")
            .filter(db::col("order_id").eq(order.id))
            .sum("amount_cents")
            .await?
            .unwrap_or(0);

        // ✅ Never more than what is left, however many calls the model makes
        let amount = amount_cents.min(order.total_cents - refunded);

        if amount <= 0 {
            return Err(laravel::abort_with(409, "This order is already fully refunded."));
        }

        let now = laravel::now();
        db::table("refunds")
            .insert(values! {
                order_id: order.id,
                tool_call_id: ctx.tool_call_id.as_str(),
                amount_cents: amount,
                created_at: now.clone(),
                updated_at: now,
            })
            .await?;

        Ok(format!("Refunded {amount} cents on order #{order_id}."))
    })
    .await
}

#[ai::agent(max_steps = 4)]
impl Agent for BillingAgent {
    fn instructions(&self) -> String {
        "Help the customer with refunds.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![issue_refund]
    }
}
```

The `refunds` table has a unique index on `(order_id, tool_call_id)` (`table.unique(["order_id", "tool_call_id"])`), so a write that slips past the check fails instead of refunding twice. The key is only as good as the provider's tool call IDs: when an OpenAI-compatible endpoint (such as Ollama) sends none, the SDK uses `call_0`, `call_1`, .. or an empty ID (source: `laravel-rust-ai-0.5.0/src/ai/providers/openai_compatible.rs:560`, `:673`), and two different calls can share a key; with such a provider, do not rely on it. An `approve = predicate` (such as the docs' `requires_manager_approval`) is fine for actions where splitting cannot add up, such as a read-only export; for money, gate every call. Inside a transaction Laravel does not rerun a statement after a lost connection; see `jobs-payloads-retries-idempotency` in `laravel-rust-best-practices` for writes outside one.

## Why

- **A person sees the arguments before anything happens**: `pending_approvals` carries the tool name, the proposed arguments and the reason
- **The total is enforced where the money moves**: approvals, retries and split calls cannot refund more than the order

Reference: `<docs>/ai.md` (Requiring approval, Inspecting and resuming approvals, Returning responses from handlers) · Internal: `conv-approvals-by-authorized-reviewer`, `output-check-paused-and-stopped`
