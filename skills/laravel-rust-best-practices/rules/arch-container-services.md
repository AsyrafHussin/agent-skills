---
title: Register Clients as Container Services, and Keep Domain Actions as Plain Functions
impact: HIGH
impactDescription: Prevents per-user data leaking through shared services, 500s from services registered under the wrong type, and empty service structs
tags: laravel-rust, rust, container, inject, singleton, services, actions
---

## Register Clients as Container Services, and Keep Domain Actions as Plain Functions

**Impact: HIGH (Prevents per-user data leaking through shared services, 500s from services registered under the wrong type, and empty service structs)**

## Why It Matters

- **What belongs in the container**: "Reserve the container for types that hold configuration, external clients, shared state, or a trait contract you want to swap in tests." Register them with `#[singleton]` (one instance) or `#[bind]` (a fresh one each time) next to their code, and take them as `Inject<T>`
- **What does not**: "Stateless domain logic, such as placing an order or building an export, doesn't need an empty struct registered as a singleton. Write plain `pub async fn` functions", in `src/actions/` or a domain module
- **A singleton is shared by every request**: "a service's fields hold what every request shares, never anything about one request. Pass the current user and other per-request values to its methods instead." A field set by one request is read by another, from another user
- **Register `T`, not `Arc<T>`**: "`Inject<Stripe>` looks for it under `Stripe`." Registered as `Arc<Stripe>`, every request that injects `Stripe` fails with a server error
- **Built on first use**: "If a factory fails, such as when its server is down, the first request that needs the service fails", and the next request tries again

## Incorrect

```rust
use std::sync::Mutex;

use laravel::container::singleton;

use crate::models::User;

// ❌ Per-request data in a singleton: concurrent requests overwrite each other's user
pub struct Checkout {
    current_user: Mutex<Option<User>>,
}

#[singleton]
async fn checkout() -> laravel::Result<Checkout> {
    Ok(Checkout { current_user: Mutex::new(None) })
}

impl Checkout {
    pub fn set_user(&self, user: User) {
        *self.current_user.lock().expect("checkout lock") = Some(user);
    }

    pub fn customer_email(&self) -> Option<String> {
        self.current_user.lock().expect("checkout lock").as_ref().map(|u| u.email.clone())
    }
}
```

## Correct

```rust
use laravel::container::singleton;
use laravel::prelude::*;

use crate::models::User;

// ✅ The singleton holds only what every request shares; the user is an argument
pub struct Checkout {
    currency: String,
}

#[singleton]
async fn checkout() -> laravel::Result<Checkout> {
    Ok(Checkout { currency: "usd".to_owned() })
}

impl Checkout {
    pub fn describe(&self, user: &User, cents: i64) -> String {
        format!("{} pays {cents} {}", user.email, self.currency)
    }
}

pub async fn store(Authenticated(user): Authenticated<User>, checkout: Inject<Checkout>) -> String {
    checkout.describe(&user, 2_000)
}

// ✅ Stateless domain logic is a plain function, not a service
pub async fn publish(mut post: crate::models::Post) -> laravel::Result<crate::models::Post> {
    laravel::model::update!(post { published_at: laravel::now() }).await?;

    Ok(post)
}
```

In tests, replace a service before the first request that uses it, with a value of the same type: `let checkout = app.swap(Checkout::fake());`, where `Checkout::fake()` returns a `Checkout`. `swap` registers its argument under that argument's own type, so swapping in a separate `FakeCheckout` struct leaves handlers that take `Inject<Checkout>` on the real one. For a trait contract, handlers take `Inject<dyn Billing>` and tests use `app.swap_as(fake as Arc<dyn Billing>)`.

## Why

- **No cross-user leaks**: shared state holds only shared things
- **Less ceremony**: plain functions for domain steps can be called from handlers, jobs and commands, and tested directly

Reference: `<docs>/container.md` (Singletons and shared state, Registering services with attributes, Building a fresh service each time, Trait contracts) · `<docs>/testing.md` (Swapping services) · Internal: `arch-config-sections`
