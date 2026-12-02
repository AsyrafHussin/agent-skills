---
title: Keep unwrap, expect and panic for Bugs, Not for Input
impact: HIGH
impactDescription: Prevents request data, missing rows and API failures from crashing a handler with a 500
tags: rust, php, laravel, panic, unwrap, expect, clippy
---

## Keep unwrap, expect and panic for Bugs, Not for Input

**Impact: HIGH (Prevents request data, missing rows and API failures from crashing a handler with a 500)**

## In PHP

```php
$user = User::findOrFail($id);   // throws ModelNotFoundException -> 404
$port = (int) env('PORT');        // silently 0 if missing
```

## What Changes

- **`unwrap()` and `expect()` panic on `None` or `Err`**: a panic is not an exception to catch: `std::panic::catch_unwind` exists for boundaries such as a web framework, not for control flow, and with `panic = "abort"` the whole process stops. In a Laravel for Rust handler it becomes a `500` ("Laravel catches the panic, logs the file and line where it happened, and renders a 500 response")
- **When panicking is right**: "In situations such as examples, prototype code, and tests, it's more appropriate to write code that panics", and when a failure means a bug: a value the code itself guarantees, or a broken invariant
- **When it is not**: "when failure is expected, it's more appropriate to return a `Result`": user input, a row that may be missing, a network call, a file
- **Prefer `expect` with a reason over `unwrap`**: "In production-quality code, most Rustaceans choose `expect` rather than `unwrap` and give more context." Write the reason as what you expected: `.expect("the regex is a valid literal")`
- **Let clippy find them**: `clippy::unwrap_used` and `clippy::expect_used` are in the restriction group (off by default); turn them on with `cargo clippy -- -W clippy::unwrap_used -W clippy::expect_used` to list every call in the checked code
- **Indexing panics too**: `v[i]`, `map[key]` and string slicing all panic out of range; prefer `get`

## Incorrect

```rust
use std::collections::HashMap;

// ❌ unwrap on configuration: a missing or bad value is a crash
pub fn port(env: &HashMap<String, String>) -> u16 {
    env.get("PORT").unwrap().parse().unwrap()
}
```

## Correct

```rust
use std::collections::HashMap;

// ✅ Missing or invalid configuration is an error the caller can report
pub fn port(env: &HashMap<String, String>) -> Result<u16, String> {
    let raw = env.get("PORT").ok_or("PORT is not set")?;

    raw.parse().map_err(|_| format!("PORT is not a valid port number: {raw}"))
}

// ✅ expect for something the code itself guarantees
pub fn max_of(values: &[i32]) -> i32 {
    assert!(!values.is_empty(), "max_of needs at least one value");

    *values.iter().max().expect("checked non-empty above")
}
```

## Why

- **Input errors stay errors**: they become validation messages or `4xx` responses, not crashes
- **Panics point at bugs**: every remaining `expect` says why the author believed it could not fail

Reference: The Rust Programming Language, chapters 9.2, 9.3 · Clippy `unwrap_used`, `expect_used`, `indexing_slicing` · Laravel for Rust docs, `errors.md` (Panics) · Internal: `err-exceptions-to-result`
