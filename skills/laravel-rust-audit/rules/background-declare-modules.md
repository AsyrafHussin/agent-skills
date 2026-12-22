---
title: Declare Every Module That Holds a Job, Listener, Schedule or Command
impact: HIGH
impactDescription: Catches background work that exists in the repository but never runs, with no warning
tags: laravel-rust, audit, queues, events, listeners, scheduling, modules
---

## Declare Every Module That Holds a Job, Listener, Schedule or Command

**Impact: HIGH (Catches background work that exists in the repository but never runs, with no warning)**

## Why It Matters

- **Risk**: Laravel discovers `#[job]`, `#[workflow]`, `#[listener]`, `#[command]` and `#[schedule::tasks]` items only in modules Rust compiles. A file under `src/listeners/` with no `mod` line pointing at it is never compiled: no error, no warning, and nothing in it ever runs
- **Impact**: Receipts never sent, audit logs never written, a nightly cleanup that never happens, while the code looks complete in review
- **How to find it**: `cargo build` will not complain, so compare the files under `src/` with the files the compiler actually read. This lists every source file the library never compiles (`src/main.rs` also shows, because it belongs to the binary):

```bash
out=$(mktemp -d)
cargo rustc -q --lib -- --emit=dep-info="$out/lib.d"
head -1 "$out/lib.d" | cut -d: -f2- | tr ' ' '\n' | grep '\.rs$' | sort -u > "$out/compiled.txt"
find src -name '*.rs' | sort | comm -13 "$out/compiled.txt" -
```

A module included with `#[path = "../.."]` is recorded under its unresolved path and is listed too; check those by hand. For listeners, `laravel event:list` (0.4.0 and later) lists every registered listener under its event. A listener missing from it is not registered: its module may not be compiled (the command above tells you), or it lives in a crate that does not opt into discovery, or a listener meant for `events.listen` was never passed to it.

## Incorrect

```rust
// src/listeners/mod.rs
// ❌ send_receipt.rs sits next to this file, but nothing declares it
use laravel::cache;
use laravel::event::{Event, listener};
use laravel::time::ToSpan;

use crate::events::OrderPlaced;

#[listener]
pub async fn record_order(event: Event<OrderPlaced>) -> laravel::Result<()> {
    cache::put(&format!("order:{}:recorded", event.order_id), true, 10.minutes()).await?;

    Ok(())
}
```

```rust
// src/listeners/send_receipt.rs — never compiled
use laravel::cache;
use laravel::event::{Event, listener};
use laravel::time::ToSpan;

use crate::events::OrderPlaced;

#[listener]
pub async fn send_receipt(event: Event<OrderPlaced>) -> laravel::Result<()> {
    cache::put(&format!("order:{}:receipt", event.order_id), true, 10.minutes()).await?;

    Ok(())
}
```

Tested on laravel-rust 0.5.0: `cargo build` and `cargo clippy --all-targets` passed with no warnings. Dispatching `OrderPlaced` ran `record_order` and never ran `send_receipt`, the command above listed the undeclared `send_receipt.rs`, and `laravel event:list` showed only `record_order` under `OrderPlaced`. With the `mod` line, both listeners ran and both were listed.

## Correct

```rust
// src/listeners/mod.rs
// ✅ Declared, so Rust compiles it and Laravel discovers the listener
mod send_receipt;

pub use send_receipt::send_receipt;
```

Keep `pub mod listeners;` (and `jobs`, `workflows`, `console`, `events`) in `src/lib.rs`, and make items `pub` so tests can import them.

## Why

- **Discovery needs compilation**: The attribute registers the item only when the module is compiled into the `app` crate
- **Prove it**: A test that dispatches the event and asserts the listener's effect catches the missing `mod` line

Reference: `<docs>/events.md` · `<docs>/queues.md` · `<docs>/scheduling.md` · Internal: `test-bind-fakes`
