---
title: Test Commands on the Right Stream, and Scheduled Work Through Its Function
impact: MEDIUM
impactDescription: Avoids command tests that check the wrong output stream, tests with real side effects, and untestable scheduled closures
tags: laravel-rust, testing, console, commands, scheduling, ticks
---

## Test Commands on the Right Stream, and Scheduled Work Through Its Function

**Impact: MEDIUM (Avoids command tests that check the wrong output stream, tests with real side effects, and untestable scheduled closures)**

## Why It Matters

- **Commands**: `app.command("posts:publish 42").await` returns a result to assert: `assert_successful()`, the exit code, and the output. Status messages such as `console.success(..)` go to standard error, so check them with `assert_error_output_contains`, not `assert_output_contains`
- **Prompts**: "Once you script any answer, you must script every prompt". For a `console.search` prompt (new in 0.4.0), `.expects_search(prompt, query, value)` runs the search with that query and fails the test if the value isn't among the results
- **Real side effects**: "Commands execute their real side effects in tests"; for example `key:generate` without `--show` changes `.env`. Fake what the command touches
- **Background work**: "Tests do not wait for a command's background work", so assert it by testing the function the task runs
- **The schedule**: tests "don't need to run" the scheduler, and "An inline closure in `schedule` can't be called from a test". Schedule a named function or a job and test that directly; travel the clock first when the function reads the date
- **Ticks**: "Tests do not run ticks on a timer"; `app.tick("name").await?` runs one directly (it panics on an unknown name, and its `Result` must be checked)
- **Tested on laravel-rust 0.5.0**: for a `drafts:prune` command that ends with `console.success("Pruned stale drafts.")`, `assert_output_contains("Pruned")` failed and `assert_error_output_contains("Pruned")` passed; a command's `task::background` work had not run when `app.command(..)` returned, and had after a short wait; `expects_search("Which user?", "Tay", user.id)` passed for a matching user and failed with a query that did not find them

## Incorrect

```rust
use laravel::testing::prelude::*;

// ❌ The success message is on stderr, so this fails although the command worked
#[laravel::test]
async fn the_prune_command_reports(app: Application) {
    app.command("drafts:prune").await.assert_output_contains("Pruned");
}
```

## Correct

```rust
use app::models::Post;
use laravel::testing::prelude::*;

// ✅ The exit status and the status message on stderr
#[laravel::test]
async fn the_prune_command_reports(app: Application) {
    app.command("drafts:prune").await.assert_successful().assert_error_output_contains("Pruned");
}

// ✅ The scheduled work tested as a function, with the clock moved first;
// a fresh draft and an old published post must survive
#[laravel::test]
async fn stale_drafts_are_pruned(app: Application) -> laravel::Result<()> {
    let stale_draft = Post::factory().create().await?;
    let old_published = Post::factory().published().create().await?;

    app.travel(31.days());
    let fresh_draft = Post::factory().create().await?;
    app::console::prune_stale_drafts().await?;

    app.assert_model_missing(&stale_draft).await;
    app.assert_model_exists(&old_published).await;
    app.assert_model_exists(&fresh_draft).await;

    Ok(())
}
```

## Why

- **Commands are tested as users see them**: exit code and messages
- **Scheduled logic is reachable** from a test without the scheduler
- **The test pins what is kept**: a prune that deletes every post, or ignores the age or the published state, fails

Reference: `<docs>/console.md` (Testing commands) · `<docs>/scheduling.md` (Testing) · `<docs>/tasks.md` (Ticks) · Internal: `bg-background-tasks`, `time-travel`
