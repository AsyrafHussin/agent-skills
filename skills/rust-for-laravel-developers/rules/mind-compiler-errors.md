---
title: Treat Compiler Errors as the Bugs PHP Found at Runtime
impact: CRITICAL
impactDescription: Stops fighting the compiler with clone, unwrap and casts until it is quiet, which hides the bug it found
tags: rust, php, laravel, compiler, cargo-check, mindset
---

## Treat Compiler Errors as the Bugs PHP Found at Runtime

**Impact: CRITICAL (Stops fighting the compiler with clone, unwrap and casts until it is quiet, which hides the bug it found)**

## In PHP

```php
function total(array $items): int
{
    return array_sum(array_column($items, 'price'));
}

$user = null;
echo $user->name();   // Error: Call to a member function name() on null, at runtime
```

PHP finds a missing method, a `null`, a wrong type or a missing array key when that line runs, in production if no test reached it. PHPStan finds some of them earlier.

## What Changes

- **The compiler is the first test run**: types, `null` (there is none: "Rust doesn't have the null feature that many other languages have"), mutability, thread safety and lifetimes are checked before anything runs. An error is usually a real bug in the design, not noise
- **Read the whole message**: the compiler names the line, explains the rule, and often prints the fix (`help: consider borrowing here`). `rustc --explain E0382` prints a longer explanation of any error code
- **`cargo check` is the fast loop**: it is "much faster than cargo build" because it skips producing a binary. Run `cargo clippy` for idiom and correctness lints on top
- **Quieting is not fixing**: `.clone()` to end a borrow error, `.unwrap()` to end an `Option` error and `as` to end a type error each compile, and each can turn a compile-time error into a runtime one. Fix the cause the message names

## Incorrect

```rust
// ❌ .clone() added wherever a move error might appear: every string is copied twice,
// though each value is used once and neither function needed ownership
pub fn greet(name: String) -> String {
    format!("Hello, {name}")
}

pub fn greet_all(names: Vec<String>) -> Vec<String> {
    let mut out = Vec::new();
    for name in names.clone() {
        out.push(greet(name.clone()));
    }
    out
}
```

## Correct

```rust
// ✅ Neither function needs ownership: take &str and &[String] instead
pub fn greet(name: &str) -> String {
    format!("Hello, {name}")
}

pub fn greet_all(names: &[String]) -> Vec<String> {
    names.iter().map(|name| greet(name)).collect()
}
```

## Why

- **The signature is the design review**: taking `&str` says "I only read this", which removed every clone
- **Fewer runtime surprises**: what the compiler accepts without workarounds does not fail in the ways PHP code does at runtime

Reference: The Rust Programming Language, chapters 1.3 (cargo check), 4 (ownership), 6.1 (no null) · `rustc --explain` · Internal: `own-borrow-before-clone`, `err-panic-unwrap-expect`
