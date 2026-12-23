---
title: Bound Structured Output in the Schema, and Handle InvalidOutput
impact: HIGH
impactDescription: Prevents out-of-range scores and oversized text from being stored, and a model's bad reply from becoming a 500
tags: laravel-rust, rust, ai, structured-output, validation, schema, invalid-output
---

## Bound Structured Output in the Schema, and Handle InvalidOutput

**Impact: HIGH (Prevents out-of-range scores and oversized text from being stored, and a model's bad reply from becoming a 500)**

## Why It Matters

- **Types are only the baseline**: "non-optional fields are marked `required` (while `Option<T>` fields are optional), numbers and booleans must match their types, and enums are restricted to their declared variants." A `u8` confidence accepts 250, and a `String` accepts any length
- **Add the bounds you rely on**: "Supported constraints are `min` (or `min_value`), `max` (or `max_value`), `min_length`, `max_length`, `min_items`, `max_items`, and `pattern`". An `Option<T>` field may be missing even when the instructions ask for it; handle `None`
- **One retry, then an error**: "If the model returns malformed JSON or violates a `#[validate(..)]` constraint, Laravel automatically appends the validation error and retries once when step budget remains. If the retry also fails, the call returns an `ai::InvalidOutput` error." Unhandled, that error becomes a `500`; decide what the feature does instead (skip, mark for review, retry later)
- **Model output is a suggestion, not a permission**: never let a field such as `approved` or `is_admin` decide what the user may do; check that in code, as for any input
- **Tested on laravel-rust 0.5.0**: a scripted reply with `confidence` 250 came back from the Incorrect agent as 250. With the Correct schema, the same reply was retried once; a valid second reply was returned, and a second invalid reply produced `InvalidOutput`, which the Correct function turned into `None` (unhandled, its status was `500`)

## Incorrect

```rust
use laravel::ai::{self, Schema};
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize, Schema)]
pub struct TicketSummary {
    // ❌ Any length, and any value from 0 to 255
    pub summary: String,
    pub confidence: u8,
}

pub async fn summarize(ticket: &str) -> laravel::Result<TicketSummary> {
    // ❌ An InvalidOutput error after the retry becomes a 500 for the caller
    let response = ai::agent("Summarize the support ticket and rate your confidence from 0 to 100.")
        .output::<TicketSummary>()
        .prompt(ticket)
        .await?;

    Ok(response.output)
}
```

## Correct

```rust
use laravel::ai::{self, InvalidOutput, Schema};
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize, Schema)]
pub struct TicketSummary {
    // ✅ The bounds the rest of the code relies on; a reply outside them is retried once
    #[validate(min_length = 5, max_length = 140)]
    pub summary: String,
    #[validate(min = 0, max = 100)]
    pub confidence: u8,
}

pub async fn summarize(ticket: &str) -> laravel::Result<Option<TicketSummary>> {
    let result = ai::agent("Summarize the support ticket and rate your confidence from 0 to 100.")
        .output::<TicketSummary>()
        .prompt(ticket)
        .await;

    match result {
        Ok(response) => Ok(Some(response.output)),
        // ✅ The model failed twice: the ticket goes to a person instead of failing the request
        Err(error) if error.downcast_ref::<InvalidOutput>().is_some() => {
            tracing::warn!(%error, "ticket summary failed validation");

            Ok(None)
        }
        Err(error) => Err(error),
    }
}
```

## Why

- **Stored values stay in range**: the schema the model sees and the check on its reply are the same constraints
- **A bad reply is an expected outcome**, handled like any other

Reference: `<docs>/ai.md` (Structured output, Validating model output) · Internal: `output-check-paused-and-stopped`
