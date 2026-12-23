---
title: Keep Internal Details Out of 4xx Tool Errors
impact: HIGH
impactDescription: Prevents fraud rules, internal notes and upstream error bodies from reaching the user through the model
tags: laravel-rust, rust, ai, tools, errors, data-exposure
---

## Keep Internal Details Out of 4xx Tool Errors

**Impact: HIGH (Prevents fraud rules, internal notes and upstream error bodies from reaching the user through the model)**

## Why It Matters

- **4xx messages go to the model word for word**: errors with a `4xx` status (such as `laravel::abort_with(409, ..)`) "and argument validation errors are returned to the model as a failed tool result so the model can recover". The tool result is the error's message, and the model can repeat it to the user
- **5xx is masked**: "Any `5xx` or unexpected error is reported through `laravel::report`" and the model gets `The tool call failed.` instead. So a database error with `?` is safe to return; a `4xx` you build with `format!` is not
- **Write 4xx messages for the user**: say what happens next (for example, that the order needs a manual review), and log the details with `tracing` for your team
- **Tested on laravel-rust 0.5.0**: the Incorrect tool's failed tool result contained the order's internal note; the Correct tool's contained only the generic message. A tool returning a `500` error produced the tool result `The tool call failed.`

## Incorrect

```rust
use laravel::ai::{self, Agent, Tools};

use crate::models::Order;

pub struct BillingAgent {
    pub user_id: u64,
}

/// Check whether one of the customer's orders can be refunded.
#[ai::tool]
async fn check_refund(agent: &BillingAgent, #[validate(min = 1)] order_id: u64) -> laravel::Result<String> {
    let order = Order::query()
        .filter(Order::id.eq(order_id) & Order::user_id.eq(agent.user_id))
        .first_or_fail()
        .await?;

    if let Some(note) = order.internal_note {
        // ❌ The model sees the internal note and can quote it to the customer
        return Err(laravel::abort_with(409, format!("Refund blocked: {note}")));
    }

    Ok("The order can be refunded.".into())
}

#[ai::agent(max_steps = 4)]
impl Agent for BillingAgent {
    fn instructions(&self) -> String {
        "Help the customer with refunds.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![check_refund]
    }
}
```

## Correct

```rust
use laravel::ai::{self, Agent, Tools};

use crate::models::Order;

pub struct BillingAgent {
    pub user_id: u64,
}

/// Check whether one of the customer's orders can be refunded.
#[ai::tool]
async fn check_refund(agent: &BillingAgent, #[validate(min = 1)] order_id: u64) -> laravel::Result<String> {
    let order = Order::query()
        .filter(Order::id.eq(order_id) & Order::user_id.eq(agent.user_id))
        .first_or_fail()
        .await?;

    if order.internal_note.is_some() {
        // ✅ The details stay in the logs; the model gets a message it can pass on
        tracing::info!(order_id = order.id, "refund held for manual review");

        return Err(laravel::abort_with(409, "This order needs a manual review before a refund."));
    }

    Ok("The order can be refunded.".into())
}

#[ai::agent(max_steps = 4)]
impl Agent for BillingAgent {
    fn instructions(&self) -> String {
        "Help the customer with refunds.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![check_refund]
    }
}
```

## Why

- **The model can recover without learning internals**: it still knows the refund is not possible right now
- **Unexpected failures stay masked and reported**: let them bubble up with `?` instead of wrapping them in a `4xx`

Reference: `<docs>/ai.md` (Concurrency and errors) · Internal: `tools-return-only-needed-fields`
