---
title: Mark Tools That Check Then Write as Sequential
impact: HIGH
impactDescription: Prevents two tool calls in one step from both passing a limit check and both writing
tags: laravel-rust, rust, ai, tools, concurrency, race-condition, sequential
---

## Mark Tools That Check Then Write as Sequential

**Impact: HIGH (Prevents two tool calls in one step from both passing a limit check and both writing)**

## Why It Matters

- **Calls in one step run at the same time**: "When a model requests several tool calls in one step, Laravel runs them concurrently and returns their results in the order the model requested them." A tool that reads a count, checks a limit and then inserts can run twice side by side: both reads see the old count, and both insert
- **`sequential` stops the overlap**: "To force a specific tool to run alone without overlapping other tool calls in the same step, mark it `sequential`." In 0.5.0, one sequential call in a step makes every call in that step run one at a time (source: `laravel-rust-ai-0.5.0/src/ai/loop_runner.rs:1378-1385`). `tool_call_concurrency` only caps how many run together
- **It covers one run only**: two requests (two runs) can still overlap. A limit that must hold across requests needs a database guarantee as well, such as a unique index or a row lock in a transaction (see `data-transactions` in `laravel-rust-best-practices`)
- **Tested on laravel-rust 0.5.0**: with a scripted step asking for two `reserve_seat` calls and a limit of one seat per user, the Incorrect tool stored two seats; the Correct tool stored one, and the second call returned the `409` message to the model

## Incorrect

```rust
use laravel::ai::{self, Agent, Tools};
use laravel::model::create;

use crate::models::Seat;

pub struct BookingAgent {
    pub user_id: u64,
}

const SEATS_PER_USER: u64 = 1;

/// Reserve a seat at an event for the customer.
#[ai::tool]
async fn reserve_seat(
    agent: &BookingAgent,
    /// Event name.
    event: String,
) -> laravel::Result<String> {
    // ❌ Two calls in one step both count 0 here, then both insert
    let taken = Seat::query().filter(Seat::user_id.eq(agent.user_id)).count().await?;

    if taken >= SEATS_PER_USER {
        return Err(laravel::abort_with(409, "You already have a seat."));
    }

    create!(Seat { user_id: agent.user_id, event: event.clone() }).await?;

    Ok(format!("Reserved a seat at {event}."))
}

#[ai::agent(max_steps = 4)]
impl Agent for BookingAgent {
    fn instructions(&self) -> String {
        "Help the customer book event seats.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![reserve_seat]
    }
}
```

## Correct

```rust
use laravel::ai::{self, Agent, Tools};
use laravel::model::create;

use crate::models::Seat;

pub struct BookingAgent {
    pub user_id: u64,
}

const SEATS_PER_USER: u64 = 1;

/// Reserve a seat at an event for the customer.
// ✅ Calls in the same step run one after another, so the second sees the first seat
#[ai::tool(sequential)]
async fn reserve_seat(
    agent: &BookingAgent,
    /// Event name.
    event: String,
) -> laravel::Result<String> {
    let taken = Seat::query().filter(Seat::user_id.eq(agent.user_id)).count().await?;

    if taken >= SEATS_PER_USER {
        return Err(laravel::abort_with(409, "You already have a seat."));
    }

    create!(Seat { user_id: agent.user_id, event: event.clone() }).await?;

    Ok(format!("Reserved a seat at {event}."))
}

#[ai::agent(max_steps = 4)]
impl Agent for BookingAgent {
    fn instructions(&self) -> String {
        "Help the customer book event seats.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![reserve_seat]
    }
}
```

## Why

- **Read-check-write stays in order within a run**: the model cannot get past a limit by asking for several calls at once
- **Read-only tools stay concurrent**: mark only the tools that need it

Reference: `<docs>/ai.md` (Concurrency and errors) · Internal: `tools-approve-side-effects`
