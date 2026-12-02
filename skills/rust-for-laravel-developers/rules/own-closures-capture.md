---
title: Closures Capture by Use, Not by a use() List
impact: HIGH
impactDescription: Explains closure borrow errors, and when async move with an owned copy is required
tags: rust, php, laravel, closures, move, async, capture
---

## Closures Capture by Use, Not by a use() List

**Impact: HIGH (Explains closure borrow errors, and when async move with an owned copy is required)**

## In PHP

```php
$x = 1;
$byValue = function () use ($x) { return $x; };   // value from when the closure was defined
$byRef   = function () use (&$x) { return $x; };  // reference
$arrow   = fn () => $x;                            // by value, automatically
$x = 2;
// $byValue() is 1, $byRef() is 2, $arrow() is 1
```

The manual: "Inherited variable's value is from when the function is defined, not when called", and arrow functions "use by-value variable binding ... it is not possible to modify any values from the outer scope."

## What Changes

- **Capture is inferred from the body**: "Closures can capture values from their environment in three ways ... borrowing immutably, borrowing mutably, and taking ownership." A closure that only reads borrows; one that pushes to a `Vec` borrows mutably
- **A borrowing closure must not outlive what it borrows**: `thread::spawn` and `tokio::spawn` need `'static` closures and futures: they cannot keep a borrow of the caller's local variables, so they own what they use (or borrow only `'static` data, such as a string literal), and a closure returned or stored for later can borrow only what outlives it; `move` makes the closure take ownership. Closures that run before the borrow ends (`thread::scope`, an awaited `join!`, iterator adapters) can borrow. `move` on a reference moves the reference, not the value, so it does not make the borrow last longer
- **`move` moves**: after `move || ..`, the captured values belong to the closure. Copy what the rest of the function still needs before the closure (an ID, a cloned `String`)
- **Laravel for Rust callbacks run later**: Inertia prop callbacks "can't borrow local variables from the handler. Capture owned values with `async move`"

## Incorrect

```rust
use std::thread;

// ❌ PHP habit: assume the closure gets its own copy of $greeting, as use ($greeting) would
pub fn greet_later(name: String) -> thread::JoinHandle<String> {
    let greeting = format!("Hello, {name}");
    let handle = thread::spawn(move || greeting);
    // println!("{greeting}"); // error[E0382]: borrow of moved value: `greeting`
    handle
}
```

The commented line does not compile: `move` took `greeting`, unlike PHP's `use ($greeting)`, which left the outer variable usable.

## Correct

```rust
use std::thread;

// ✅ Give the closure its own copy, keep the original
pub fn greet_later(name: String) -> (String, thread::JoinHandle<String>) {
    let greeting = format!("Hello, {name}");
    let for_thread = greeting.clone();
    let handle = thread::spawn(move || for_thread);

    (greeting, handle)
}
```

## Why

- **The compiler enforces what PHP left implicit**: who owns the value while the closure runs later
- **Copy small things**: an `i64` ID is `Copy`, so `let id = user.id;` before `async move` costs nothing

Reference: The Rust Programming Language, chapter 13.1 (Closures) · PHP manual: Anonymous functions, Arrow functions · Laravel for Rust docs, `inertia.md` · Internal: `own-move-not-copy`, `async-futures-await`
