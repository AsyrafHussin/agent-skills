---
title: Script Tool Calls So Your Real Tools Run in Tests
impact: HIGH
impactDescription: Prevents tests that pass while the tool's authorization is broken
tags: laravel-rust, rust, ai, testing, tools, fakes, authorization
---

## Script Tool Calls So Your Real Tools Run in Tests

**Impact: HIGH (Prevents tests that pass while the tool's authorization is broken)**

## Why It Matters

- **`.reply(..)` skips the tools**: it answers the prompt in one step, so no tool runs. A test that only checks the reply text passes whatever the tools do
- **`.script([..])` runs them**: "`Reply::call(tool_name, arguments)` makes the fake request a single tool call on that step, causing Laravel to run your actual tool function with those JSON arguments." Script the call an attacker would cause (another user's ID, an amount over the limit) and assert what the tool did: `fake.assert_tool_called(..)`, the failed tool result in `response.messages`, the rows in the database, `is_awaiting_approval()` for gated tools
- **Tools can also be tested alone**: "Because `#[ai::tool]` leaves your original `async fn` intact, you can also call `lookup_order(42).await` directly in a unit test without involving a model"
- **Tested on laravel-rust 0.5.0**: a `.reply(..)` test like the Incorrect one passed against both the scoped and the unscoped `lookup_order` agent from `tools-scope-records-to-user`, with no tool called; the Correct test passed against the scoped agent and failed against the unscoped one

## Incorrect

```rust
use app::ai::agents::SupportAgent;
use app::models::User;
use laravel::ai::Agent;
use laravel::testing::prelude::*;

#[laravel::test]
async fn support_agent_reports_order_status(_app: Application) -> laravel::Result<()> {
    let me = User::factory().create().await?;

    // ❌ One step, no tool call: lookup_order never runs, so its user scope is never tested
    let fake = SupportAgent::fake().reply("Order #7 was delivered.").prevent_stray_prompts();

    let response = SupportAgent { user_id: me.id }.prompt("Where is order 7?").await?;

    assert_eq!(response.output, "Order #7 was delivered.");
    fake.assert_prompted_times(1);

    Ok(())
}
```

## Correct

```rust
use app::ai::agents::SupportAgent;
use app::models::{Order, User};
use laravel::ai::{Agent, Reply};
use laravel::model::create;
use laravel::testing::prelude::*;

#[laravel::test]
async fn support_agent_cannot_read_another_users_order(_app: Application) -> laravel::Result<()> {
    let me = User::factory().create().await?;
    let other = User::factory().create().await?;
    let theirs = create!(Order { user_id: other.id, status: "shipped", total_cents: 1_000 }).await?;

    // ✅ The fake asks for the call a prompt injection would cause; the real tool runs
    let fake = SupportAgent::fake()
        .script([
            Reply::call("lookup_order", json!({ "order_id": theirs.id })),
            Reply::text("I can't find that order."),
        ])
        .prevent_stray_prompts();

    let response = SupportAgent { user_id: me.id }.prompt(format!("Where is order {}?", theirs.id)).await?;

    fake.assert_tool_called("lookup_order");

    let results: Vec<_> = response.messages.iter().flat_map(|m| m.tool_results_iter()).collect();
    assert_eq!(results.len(), 1);
    assert!(results[0].failed);

    Ok(())
}
```

## Why

- **The test exercises the code that protects users**: the tool, its scope and its error
- **Attacks become regression tests**: the scripted call is the prompt injection you are defending against

Reference: `<docs>/ai.md` (Scripting multi-step tool runs, Defining tools) · Internal: `tools-scope-records-to-user`, `test-prevent-made-up-replies`
