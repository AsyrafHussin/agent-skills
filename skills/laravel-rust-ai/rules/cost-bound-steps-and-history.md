---
title: Bound Steps, Tokens and History on Agents with Tools
impact: HIGH
impactDescription: Prevents long tool loops from resending ever-growing context and running up provider bills
tags: laravel-rust, rust, ai, cost, max-steps, stop-conditions, token-budget, pruning
---

## Bound Steps, Tokens and History on Agents with Tools

**Impact: HIGH (Prevents long tool loops from resending ever-growing context and running up provider bills)**

## Why It Matters

- **Every step resends the conversation so far**: instructions, the prompt, and every earlier tool call and result. "Long tool-calling loops can accumulate bulky tool outputs and reasoning blocks that inflate input token costs or crowd the model's context window"
- **The default step limit grows with the tools**: without `max_steps`, 0.5.0 allows 5 steps for an agent with up to three tools and one and a half steps per tool (rounded down) for more, at most 25, plus one when `repair_unknown_tools` is on (source: `laravel-rust-ai-0.5.0/src/ai/loop_runner.rs:1272-1278`). A large explicit `max_steps` with nothing else is a large bill when the model loops
- **Cap tokens as well as steps**: a step limit alone does not bound cost, because later steps are the expensive ones; add `Stop::on_token_budget` and prune old tool payloads (the Correct example)
- **Stored conversations load 100 messages by default**: "When resuming a conversation, Laravel loads the most recent 100 messages by default", tool results included. Lower `max_conversation_messages` for chats with large tool results
- **A stopped run is not an answer**: check `response.stopped_by` (see `output-check-paused-and-stopped`)
- **Tested on laravel-rust 0.5.0**: with each scripted step reporting 30,000 tokens, the Incorrect agent ran all six scripted steps; the Correct agent stopped after the second step with `StoppedBy::StopCondition`. An agent with one tool and no `max_steps` stopped after five steps with `StoppedBy::MaxSteps`.

## Incorrect

```rust
use laravel::ai::{self, Agent, Tools};
use serde_json::{Value, json};

use crate::models::Order;

pub struct ResearchAgent {
    pub user_id: u64,
}

/// Look up one of the customer's orders.
#[ai::tool]
async fn lookup_order(agent: &ResearchAgent, #[validate(min = 1)] order_id: u64) -> laravel::Result<Value> {
    let order = Order::query()
        .filter(Order::id.eq(order_id) & Order::user_id.eq(agent.user_id))
        .first_or_fail()
        .await?;

    Ok(json!({ "order_id": order.id, "status": order.status }))
}

// ❌ Up to 50 steps, each resending every earlier tool result, with no token limit
#[ai::agent(max_steps = 50)]
impl Agent for ResearchAgent {
    fn instructions(&self) -> String {
        "Investigate the customer's order history and summarize it.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![lookup_order]
    }
}
```

## Correct

```rust
use laravel::ai::{self, Agent, Keep, PendingStep, Prune, Stop, Tools};
use serde_json::{Value, json};

use crate::models::Order;

pub struct ResearchAgent {
    pub user_id: u64,
}

/// Look up one of the customer's orders.
#[ai::tool]
async fn lookup_order(agent: &ResearchAgent, #[validate(min = 1)] order_id: u64) -> laravel::Result<Value> {
    let order = Order::query()
        .filter(Order::id.eq(order_id) & Order::user_id.eq(agent.user_id))
        .first_or_fail()
        .await?;

    Ok(json!({ "order_id": order.id, "status": order.status }))
}

#[ai::agent(max_steps = 8)]
impl Agent for ResearchAgent {
    fn instructions(&self) -> String {
        "Investigate the customer's order history and summarize it.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![lookup_order]
    }

    // ✅ Old tool results are trimmed from what is sent once the history grows
    async fn prepare_step(&self, step: PendingStep) -> laravel::Result<PendingStep> {
        if step.messages().len() > 20 {
            let pruned = ai::prune_messages(step.messages(), &Prune::default().tool_calls(Keep::LastMessages(4)));

            return Ok(step.replace_history(pruned));
        }

        Ok(step)
    }

    // ✅ The run ends at a token budget as well as a step count
    fn stop_when(&self) -> Vec<Stop> {
        vec![Stop::after_steps(8), Stop::on_token_budget(40_000)]
    }
}
```

## Why

- **Cost has a ceiling per run**: steps and tokens are both bounded
- **Context stays small**: the model sees recent tool results, and the provider is not sent the whole history every step

Reference: `<docs>/ai.md` (Preparing steps and stop conditions, Pruning messages, Limiting loaded messages, Token usage and steps) · Internal: `output-check-paused-and-stopped`
