---
title: Check Why the Run Stopped Before Using Its Output
impact: HIGH
impactDescription: Prevents saving a schema placeholder or an empty answer as if the model had produced it
tags: laravel-rust, rust, ai, structured-output, approvals, max-steps, stopped-by
---

## Check Why the Run Stopped Before Using Its Output

**Impact: HIGH (Prevents saving a schema placeholder or an empty answer as if the model had produced it)**

## Why It Matters

- **`.await?` succeeds even when the model did not answer**: a run that pauses for approval or stops at its step limit returns `Ok`. "`response.stopped_by` tells you why the loop ended (for example, `StoppedBy::Model`, `StoppedBy::MaxSteps`, or `StoppedBy::Approval`)"
- **A paused structured run returns a placeholder**: in 0.5.0, when a structured-output agent pauses for approval (or is stopped by middleware) before writing its answer, `output` is an example value built from the schema: `"example"` for strings, `false` for booleans, the first enum variant (source: `laravel-rust-ai-0.5.0/src/ai/loop_runner.rs:1219-1230`, `schema.rs:234`)
- **A plain-text run that hits `max_steps` returns the last step's text**, which is empty when that step was a tool call
- **Only `StoppedBy::Model` is a finished answer**; for `Approval`, tell the user the action is waiting (store the run with `.for_user(..)` so it can resume), and treat `MaxSteps` or `StopCondition` as "no answer"
- **Tested on laravel-rust 0.5.0**: with a scripted call to an approval-gated tool, the Incorrect function stored a triage row with summary `example` and `urgent` false; the Correct one stored nothing and returned `StoppedBy::Approval`. A plain-text agent with `max_steps = 4` given five scripted tool calls returned `Ok` with `StoppedBy::MaxSteps` and an empty `output`

## Incorrect

```rust
use laravel::ai::{self, Agent, Schema, Tools};
use laravel::model::create;
use serde::{Deserialize, Serialize};

use crate::models::{TicketTriage, User};

#[derive(Debug, Clone, Serialize, Deserialize, Schema)]
pub struct Triage {
    pub urgent: bool,
    #[validate(min_length = 5, max_length = 140)]
    pub summary: String,
}

pub struct TriageAgent {
    pub user_id: u64,
}

/// Page the on-call engineer about an outage.
#[ai::tool(approve)]
async fn page_on_call(agent: &TriageAgent, summary: String) -> laravel::Result<String> {
    tracing::warn!(user_id = agent.user_id, %summary, "paging on-call");

    Ok("Paged.".into())
}

#[ai::agent(max_steps = 4)]
impl Agent for TriageAgent {
    type Output = Triage;

    fn instructions(&self) -> String {
        "Triage the customer's support ticket.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![page_on_call]
    }
}

pub async fn triage(user: &User, ticket: &str) -> laravel::Result<()> {
    let triage = TriageAgent { user_id: user.id }.prompt(ticket).await?.output;

    // ❌ If the run paused for approval, this is a placeholder: urgent false, summary "example"
    create!(TicketTriage { user_id: user.id, urgent: triage.urgent, summary: triage.summary }).await?;

    Ok(())
}
```

## Correct

```rust
use laravel::ai::{self, Agent, Schema, StoppedBy, Tools};
use laravel::model::create;
use serde::{Deserialize, Serialize};

use crate::models::{TicketTriage, User};

#[derive(Debug, Clone, Serialize, Deserialize, Schema)]
pub struct Triage {
    pub urgent: bool,
    #[validate(min_length = 5, max_length = 140)]
    pub summary: String,
}

pub struct TriageAgent {
    pub user_id: u64,
}

/// Page the on-call engineer about an outage.
#[ai::tool(approve)]
async fn page_on_call(agent: &TriageAgent, summary: String) -> laravel::Result<String> {
    tracing::warn!(user_id = agent.user_id, %summary, "paging on-call");

    Ok("Paged.".into())
}

#[ai::agent(max_steps = 4)]
impl Agent for TriageAgent {
    type Output = Triage;

    fn instructions(&self) -> String {
        "Triage the customer's support ticket.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![page_on_call]
    }
}

pub async fn triage(user: &User, ticket: &str) -> laravel::Result<StoppedBy> {
    // ✅ Stored with the user so a paused run can resume after approval
    let response = TriageAgent { user_id: user.id }.for_user(user).prompt(ticket).await?;

    // ✅ Only a run the model finished has a real answer
    if response.stopped_by == StoppedBy::Model {
        let triage = response.output;

        create!(TicketTriage { user_id: user.id, urgent: triage.urgent, summary: triage.summary }).await?;
    }

    Ok(response.stopped_by)
}
```

A handler that returns `ai::Response<T>` directly already gets this right for approvals ("a response paused for tool approval returns `202 Accepted` JSON containing `pending_approvals`"), but not for `MaxSteps`.

## Why

- **No made-up rows**: placeholders and empty answers never reach the database
- **The caller can say what happened**: waiting for approval, or out of steps

Reference: `<docs>/ai.md` (Token usage and steps, Returning responses from handlers, Preparing steps and stop conditions) · Internal: `tools-approve-side-effects`, `output-validate-and-handle-invalid`, `cost-bound-steps-and-history`
