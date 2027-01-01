---
title: Port Artisan Commands, Logging and Carbon
impact: MEDIUM
impactDescription: Avoids dates printed as literal format letters, times in the wrong zone, and commands that are never discovered
tags: laravel-rust, laravel-php, porting, console, artisan, logging, time, carbon
---

## Port Artisan Commands, Logging and Carbon

**Impact: MEDIUM (Avoids dates printed as literal format letters, times in the wrong zone, and commands that are never discovered)**

## In Laravel PHP

```php
// app/Console/Commands/PublishPost.php
protected $signature = 'posts:publish {id} {--force}';

Log::info('Post published', ['post' => $post->id]);

now()->format('Y-m-d');
now()->addWeek()->diffForHumans();
config('app.timezone'); // 'Asia/Kuala_Lumpur'
```

## What Changes

- **Commands are functions**: `#[command("posts:publish")] pub async fn publish_post(id: i64, #[arg(long)] force: bool, console: &mut Console)`. Arguments and options are typed clap arguments; there is no `$signature` string. The doc comment becomes the description. Like jobs and listeners, they are discovered only in modules Rust compiles
- **`Isolatable` is an attribute** (0.4.0): `#[command("posts:publish", isolatable)]` adds the `--isolated` option, as PHP's `Isolatable` interface does, and `isolated` instead takes the lock on every run. A second run prints `The [posts:publish] command is already running.` and exits `0`. The lock is in the default cache store, and "The default `memory` store only coordinates runs within a single process". PHP's `isolationLockExpiresAt()` is `isolated_for = 10.minutes()` in the attribute (0.6.0), or an `isolated_for` method on a command struct; without it, "the lock expires automatically after one hour"
- **Prompts**: Laravel Prompts' `search()` is `console.search("Which user?", |query: String| async move { .. })` (0.4.0), whose closure returns `Choice` items and which returns the picked value. "Because a search prompt can't define a default value, it fails with `PromptError::NonInteractive`" when the command runs unattended, so take the value as an argument too. Tests answer it with `.expects_search("Which user?", "tay", 1)` on `app.command(..)`
- **Generators**: only `make:migration` exists (the app's `list` command shows every command); write other files by hand, following sibling files
- **Logging is `tracing`**: `tracing::info!(post.id = post.id, "Post published")`. Channels are `stderr`, `stdout` and `daily` (`LOG_CHANNEL=stderr,daily`); "Laravel doesn't write log files unless you enable the `daily` channel". Other destinations need a `tracing` layer
- **Time is Jiff, in UTC**: `laravel::now()` returns a `ZonedDateTime`. "Laravel has no application-wide timezone setting"; convert with `in_tz("Asia/Kuala_Lumpur")` when displaying. Formats use strftime (`%Y-%m-%d`), not PHP's letters; an invalid format panics
- **Read the time through Laravel**: `laravel::now()`, not `ZonedDateTime::now()` or `SystemTime::now()`, so tests can travel

## Incorrect

```rust
use laravel::prelude::*;

// ❌ PHP format letters: these are not strftime directives
pub async fn today() -> String {
    laravel::now().format("Y-m-d").to_string()
}
```

Tested on laravel-rust 0.7.0: this returned the text `Y-m-d`; the version below returned a `YYYY-MM-DD` date.

## Correct

```rust
use laravel::prelude::*;

// ✅ strftime directives, converted to the user's timezone for display
pub async fn today() -> laravel::Result<String> {
    let local = laravel::now().in_tz("Asia/Kuala_Lumpur")?;

    Ok(local.format("%Y-%m-%d").to_string())
}
```

## Why

- **Correct dates**: `%Y-%m-%d` is the strftime form of PHP's `Y-m-d`; without the `%`, the letters are printed as they are
- **UTC everywhere else**: storing and calculating in UTC, and converting only for display, matches what the scheduler and tests use

Reference: `<docs>/console.md` (Isolatable commands, Searching) · `<docs>/logging.md` · `<docs>/time.md` · Internal: `async-events-and-scheduling`, `laravel-rust-audit` (rule background-declare-modules)
