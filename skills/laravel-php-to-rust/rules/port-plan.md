---
title: Port Feature by Feature, Against the Docs and With Tests
impact: CRITICAL
impactDescription: Keeps a port from carrying PHP habits and guessed APIs into code that compiles but behaves differently
tags: laravel-rust, laravel-php, porting, method, testing, docs
---

## Port Feature by Feature, Against the Docs and With Tests

**Impact: CRITICAL (Keeps a port from carrying PHP habits and guessed APIs into code that compiles but behaves differently)**

## Why It Matters

- **Same names, different framework**: Laravel for Rust keeps Laravel's ideas (routes, models, policies, queues, Inertia), but not its PHP APIs. A new app's `AGENTS.md` tells agents never to guess Laravel for Rust APIs from Laravel PHP or other Rust frameworks. The bundled docs never mention PHP, so there is no official porting guide: this skill fills that gap, and every Rust API in it was compiled against `laravel-rust` 0.4.0
- **The compiler catches names, not behaviour**: A port can compile and still differ: a `PATCH` that clears columns, a job dropped on rollback, a scheduler that runs in UTC. The rules in this skill list those differences
- **Beta**: Laravel for Rust is pre-1.0. Check every API against the docs bundled with the version you install

## Steps

1. **Start from a new Laravel for Rust app**, not from an empty crate: `laravel new example-app --rust`. The `laravel` command must be the one from `https://laravel.com/install.sh` (installed in `~/.laravel/bin`): Herd and the Composer `laravel/installer` also provide a `laravel` command, which does not offer `--rust`. Check with `which -a laravel` and put `~/.laravel/bin` first in `PATH`. It comes with `AGENTS.md`, the eight skills in `.agents/skills/` (one of them, `upgrading-laravel-rust`, walks an agent through moving the app to a new `laravel-rust` release), Inertia, React, TypeScript and Tailwind. The React pages of an Inertia app usually move over with few changes; the PHP side is rewritten.
2. **Read the docs for the installed version.** Run `node .agents/skills/writing-laravel-rust-apps/scripts/docs-path.mjs` (apps made before 0.3 had `scripts/docs-path.sh`) and keep `<docs>/documentation.md` open. Before writing each piece, read the guide for it.
3. **Inventory the PHP app.** List routes (`php artisan route:list --json`), models and relationships, form requests, policies, jobs, listeners, scheduled tasks, mail, notifications, commands, config files and packages (`composer.json`). Mark each with the rule in this skill that covers it, and with `port-missing-features` when Laravel for Rust has no equivalent.
4. **Port in layers**: migrations and models first, then policies, then routes with their handlers and input structs, then jobs, events and the schedule, then mail and notifications.
5. **Port the tests with the code.** For each route, write a `#[laravel::test]` that sends the same request the PHP feature test sends and asserts the same status, redirect, JSON and database rows. A behaviour the PHP test pinned down is the fastest way to catch a difference (`test-pest-to-laravel-test`).
6. **Run the checks the app ships with**: `cargo test`, `cargo clippy --all-targets`, `npm run types:check`, `npm run check`.

## Incorrect

```rust
// ❌ Ported from memory of Laravel PHP: none of these exist in Laravel for Rust
// Route::get('/posts', [PostController::class, 'index'])->name('posts.index');
// $request->input('title');
// Post::where('published', true)->get();
```

## Correct

```rust
// ✅ Written from the docs for the installed version, and covered by a test
use app::models::{Post, User};
use laravel::testing::prelude::*;

#[laravel::test]
async fn the_post_page_shows_the_post(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;
    let post = Post::factory().for_(Post::user, &user).create().await?;

    app.get(format!("/posts/{}", post.id))
        .acting_as(&user)
        .await
        .assert_ok()
        .assert_inertia()
        .component("Posts/Show")
        .equals("post.id", post.id)
        .equals("post.title", &post.title);

    Ok(())
}
```

## Why

- **Behaviour, not syntax**: The PHP feature tests describe what the app must do; porting them first turns every difference into a failing test
- **One layer at a time**: Models compile before handlers can use them, and the compiler then points at every place a renamed column or relationship is used

Reference: `<docs>/installation.md` · `<docs>/development.md` (Developing with AI agents) · `<docs>/testing.md` · Internal: `port-missing-features`, `test-pest-to-laravel-test`
