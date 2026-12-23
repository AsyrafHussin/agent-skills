---
title: Scope Every Record a Tool Loads to the Current User
impact: CRITICAL
impactDescription: Prevents an agent from reading or changing another user's records when the model names their ID
tags: laravel-rust, rust, ai, tools, authorization, idor, prompt-injection
---

## Scope Every Record a Tool Loads to the Current User

**Impact: CRITICAL (Prevents an agent from reading or changing another user's records when the model names their ID)**

## Why It Matters

- **Tool arguments come from the model, and the model follows text**: the user's prompt (asking about order 7), a document or web page the agent read, or an earlier tool result can all steer which ID the model passes. Treat every tool argument like a request parameter from an untrusted client
- **The docs' first tool example loads by ID alone**: `Order::find_or_fail(order_id as i64)` in the "Defining tools" section returns any order. A tool "runs inside the active Laravel application context, so it can query your database and models directly", with no user scope unless you add one
- **Carry the user on the agent**: tools can "borrow the running agent instance as a leading `&MyAgent` parameter", and that parameter is not in the schema the model sees. Put the user's ID on the agent struct when the handler builds it from `Authenticated<User>`, and filter by it in every tool
- **Not found, not forbidden**: return `404` for a record the user does not own, so the model (and the user) cannot tell other users' IDs exist. A `4xx` error "and argument validation errors are returned to the model as a failed tool result so the model can recover" (see `tools-model-visible-errors`)
- **Tested on laravel-rust 0.5.0**: with a scripted tool call for another user's order, the Incorrect tool returned that order's status to the model; the Correct tool returned a failed tool result with the not-found message and no status

## Incorrect

```rust
use laravel::ai::{self, Agent, Tools};
use serde_json::{Value, json};

use crate::models::Order;

pub struct SupportAgent {
    pub user_id: u64,
}

/// Look up an order's current status.
#[ai::tool]
async fn lookup_order(
    /// Numeric order ID to inspect.
    #[validate(min = 1)]
    order_id: u64,
) -> laravel::Result<Value> {
    // ❌ Any order: the model picks order_id, and a prompt or a document it read can pick someone else's
    let order = Order::find_or_fail(order_id).await?;

    Ok(json!({ "order_id": order.id, "status": order.status }))
}

#[ai::agent(max_steps = 4)]
impl Agent for SupportAgent {
    fn instructions(&self) -> String {
        "Answer questions about the customer's orders.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![lookup_order]
    }
}
```

## Correct

```rust
use laravel::ai::{self, Agent, Tools};
use serde_json::{Value, json};

use crate::models::Order;

pub struct SupportAgent {
    pub user_id: u64,
}

/// Look up one of the customer's orders.
#[ai::tool]
async fn lookup_order(
    agent: &SupportAgent,
    /// Numeric order ID to inspect.
    #[validate(min = 1)]
    order_id: u64,
) -> laravel::Result<Value> {
    // ✅ Only the user's own orders; any other ID is a 404 the model sees as a failed tool call
    let order = Order::query()
        .filter(Order::id.eq(order_id) & Order::user_id.eq(agent.user_id))
        .first_or_fail()
        .await?;

    Ok(json!({ "order_id": order.id, "status": order.status }))
}

#[ai::agent(max_steps = 4)]
impl Agent for SupportAgent {
    fn instructions(&self) -> String {
        "Answer questions about the customer's orders.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![lookup_order]
    }
}
```

Build the agent from the authenticated user, never from input: `SupportAgent { user_id: user.id }` in a handler that takes `Authenticated(user): Authenticated<User>`. Sub-agents get the same treatment: capture the ID in the closure passed to `tools::agent` ("capture context from the parent agent (such as a `tenant_id` or `user_id`) and forward it to the specialist").

## Why

- **The scope lives in code the model cannot change**: the user ID comes from the agent struct, not from the tool's arguments
- **Prompt injection cannot widen access**: whatever ID the model is talked into, the query only finds the user's own rows

Reference: `<docs>/ai.md` (Defining tools, Injecting the agent and services, Concurrency and errors, Sub-agents) · Internal: `tools-approve-side-effects`, `rag-scope-search-to-user`, `tools-return-only-needed-fields`
