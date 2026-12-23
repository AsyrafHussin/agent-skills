---
title: Use an Explicit Threshold Before Acting on a Classification
impact: MEDIUM
impactDescription: Prevents a 51% spam guess from deleting a real customer's comment
tags: laravel-rust, rust, ai, classification, moderation, thresholds
---

## Use an Explicit Threshold Before Acting on a Classification

**Impact: MEDIUM (Prevents a 51% spam guess from deleting a real customer's comment)**

## Why It Matters

- **The bare boolean is a coin-flip cut-off**: the prelude's `.decide(...)` "returns a plain `bool` (using a `0.5` threshold by default)", and `is_true()` is true at a probability of 0.5 or more (source: `laravel-rust-ai-0.5.0/src/ai/classification.rs:582-596`). Classification models "return calibrated probabilities directly": use them
- **Pick the threshold by the cost of being wrong**: `is_true_above(threshold)`, or `.threshold(...)` on the prelude call. Hold or flag for a person in the uncertain band instead of taking an action you cannot undo
- **Ask related questions in one call**: "When you want to evaluate several criteria against the same input in one request, chain `.boolean`, `.choice`, and `.score` questions"
- **Tested on laravel-rust 0.5.0**: with the classification fake replying 0.55, the Incorrect handler deleted the comment; the Correct handler kept it and did not hold it, and at 0.95 it held it for review

## Incorrect

```rust
use laravel::prelude::*;

use crate::models::Comment;

pub async fn moderate(comment: Comment) -> laravel::Result<()> {
    // ❌ true at 0.5: half-sure is enough to delete
    if comment.body.decide("Is this comment spam?").await? {
        comment.delete().await?;
    }

    Ok(())
}
```

## Correct

```rust
use laravel::ai;
use laravel::model::update;

use crate::models::Comment;

pub async fn moderate(mut comment: Comment) -> laravel::Result<()> {
    let spam = ai::classify(&comment.body).decide("Is this comment spam?").await?;

    // ✅ Only a confident answer acts, and the action can be undone by a moderator
    if spam.is_true_above(0.9) {
        update!(comment { held: true }).await?;
    }

    Ok(())
}
```

## Why

- **Mistakes are rare and reversible**: an uncertain answer changes nothing, and a confident one holds the comment instead of deleting it
- **The threshold is visible in code review**, instead of hidden in a default

Reference: `<docs>/ai.md` (Yes / no decisions, Asking multiple questions, Testing classification) · Internal: `test-prevent-made-up-replies`
