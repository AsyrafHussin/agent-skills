---
title: Prevent Stray Prompts, or the Fake Makes Up Replies
impact: HIGH
impactDescription: Prevents tests that pass on an invented `Fake response.` or schema example instead of a scripted reply
tags: laravel-rust, rust, ai, testing, fakes, prevent-stray
---

## Prevent Stray Prompts, or the Fake Makes Up Replies

**Impact: HIGH (Prevents tests that pass on an invented `Fake response.` or schema example instead of a scripted reply)**

## Why It Matters

- **An unscripted prompt still gets an answer**: without `.prevent_stray_prompts()`, a prompt with no queued reply is answered with the text `Fake response.`, or for a structured agent with an example built from its schema (`"example"` for strings, `false` for booleans) (source: `laravel-rust-ai-0.5.0/src/ai/fake.rs:242-251`). A second turn, a second agent or a sub-agent you forgot to script passes the test with that invented reply
- **`prevent_stray_prompts()` turns it into a failure**: "Calling `.prevent_stray_prompts()` fails any prompt that does not have a scripted reply". Queue one reply (or script) per prompt the code makes, and assert how many there were
- **The other fakes behave the same way**: the embeddings and classification fakes return deterministic or neutral values for unqueued calls ("Without scripted replies, the fake returns neutral defaults matching each question's type"), and their `.prevent_stray_embeddings()` / `.prevent_stray_classifications()` fail any call without a queued `.reply(..)`. A `.reply_with(..)` callback stays queued and answers every later call (source: `classification_fake.rs:257-262`, `embedding_fake.rs:87-91`), so it never runs out
- **Tested on laravel-rust 0.5.0**: the Incorrect test passed, its second turn answered with `Fake response.`; the Correct test passed with the scripted second reply, and with only one reply queued its second turn failed with an error. An unscripted prompt to a structured agent returned the summary `example`, and `prevent_stray_embeddings()` with no queued reply failed an `ai::embed` call

## Incorrect

```rust
use app::ai::agents::SupportAgent;
use app::models::User;
use laravel::ai::Agent;
use laravel::testing::prelude::*;

#[laravel::test]
async fn support_agent_answers_a_follow_up(_app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    // ❌ One reply for two prompts, and nothing fails the unscripted one
    let _fake = SupportAgent::fake().reply("Your order is on its way.");

    let first = SupportAgent { user_id: user.id }.for_user(&user).prompt("Where is my order?").await?;
    let conversation = first.conversation_id.expect("stored");

    let second = SupportAgent { user_id: user.id }
        .for_user(&user)
        .resume(&conversation)
        .prompt("When will it arrive?")
        .await?;

    // Passes on the fake's made-up "Fake response."
    assert!(!second.output.is_empty());

    Ok(())
}
```

## Correct

```rust
use app::ai::agents::SupportAgent;
use app::models::User;
use laravel::ai::Agent;
use laravel::testing::prelude::*;

#[laravel::test]
async fn support_agent_answers_a_follow_up(_app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    // ✅ A reply per prompt, and any other prompt fails the test
    let fake = SupportAgent::fake()
        .reply("Your order is on its way.")
        .reply("It arrives tomorrow.")
        .prevent_stray_prompts();

    let first = SupportAgent { user_id: user.id }.for_user(&user).prompt("Where is my order?").await?;
    let conversation = first.conversation_id.expect("stored");

    let second = SupportAgent { user_id: user.id }
        .for_user(&user)
        .resume(&conversation)
        .prompt("When will it arrive?")
        .await?;

    assert_eq!(second.output, "It arrives tomorrow.");
    fake.assert_prompted_times(2);

    Ok(())
}
```

## Why

- **A missing script is a failing test**, not a test that checks an invented answer
- **Assertions compare against what you scripted**, so a change in how many prompts the code makes shows up

Reference: `<docs>/ai.md` (Testing agents, Testing embeddings, Testing classification) · Internal: `test-script-tool-calls`
