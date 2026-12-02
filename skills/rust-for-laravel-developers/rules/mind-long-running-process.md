---
title: Remember the Server Never Restarts Between Requests
impact: CRITICAL
impactDescription: Prevents data leaking between users and memory growing forever through statics and shared state
tags: rust, php, laravel, php-fpm, octane, state, statics
---

## Remember the Server Never Restarts Between Requests

**Impact: CRITICAL (Prevents data leaking between users and memory growing forever through statics and shared state)**

## In PHP

```php
class Cart
{
    public static array $items = [];   // under PHP-FPM, each request starts with this empty
}
```

Under PHP-FPM, each request runs a fresh copy of your script, so statics and globals start over. Laravel's Octane docs describe what changes when that stops: "Octane boots your application once, keeps it in memory, and then feeds it requests", and "adding data to a statically maintained array will result in a memory leak".

## What Changes

- **A Rust web app is always like Octane**: each server process handles many requests, from many users, until it is restarted. A `static`, a value in shared state, or a container singleton lives as long as its process (and is not shared with other processes or servers)
- **Per-user data never goes in shared state**: keep it in the request (handler arguments, the session, the database). Laravel for Rust's docs say: "A singleton serves every request for as long as your application runs ... So a service's fields hold what every request shares, never anything about one request"
- **Shared mutable state needs synchronization**: in edition 2024, taking a reference to a `static mut` is an error (the `static_mut_refs` lint is "deny by default"), and any access needs `unsafe`. Shared counters use atomics; shared maps use a lock (`async-shared-state`)
- **Memory is reclaimed only when values are dropped**: a cache that is never trimmed grows until the process is restarted

## Incorrect

```rust
use std::sync::Mutex;

// ❌ A PHP-style static cart: every user shares it, and it never empties
static CART: Mutex<Vec<String>> = Mutex::new(Vec::new());

pub fn add_to_cart(item: &str) -> usize {
    let mut cart = CART.lock().expect("cart lock");
    cart.push(item.to_owned());
    cart.len()
}
```

## Correct

```rust
// ✅ The cart belongs to one request (or one session); nothing is shared between users
#[derive(Default)]
pub struct Cart {
    items: Vec<String>,
}

impl Cart {
    pub fn new() -> Self {
        Self { items: Vec::new() }
    }

    pub fn add(&mut self, item: &str) -> usize {
        self.items.push(item.to_owned());
        self.items.len()
    }
}
```

In a Laravel for Rust app, keep the cart in the database or the session, not in the process. Two requests for the same cart can run at the same time, and Laravel for Rust reads the session when a request starts and writes all of it back when the request ends, so a cart loaded at the start and saved at the end can overwrite an item the other request added. Store each item as its own row (one insert per add), or change the cart in one atomic database update.

## Why

- **No cross-user leaks**: each request builds its own state, as PHP-FPM gave you for free
- **No growth across requests**: values owned by the request are dropped when it ends

Reference: Laravel 13 docs (Octane) · The Edition Guide, Rust 2024 (static mut references) · Laravel for Rust docs, `container.md` · Internal: `async-shared-state`
