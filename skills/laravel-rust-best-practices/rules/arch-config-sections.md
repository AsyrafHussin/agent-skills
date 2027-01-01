---
title: Read Settings Through Config Sections, Never std::env::var
impact: HIGH
impactDescription: Catches missing settings at boot instead of as a 500, and keeps tests' settings visible to the code
tags: laravel-rust, rust, configuration, env, section, testing
---

## Read Settings Through Config Sections, Never std::env::var

**Impact: HIGH (Catches missing settings at boot instead of as a 500, and keeps tests' settings visible to the code)**

## Why It Matters

- **The practice**: give each service's settings a struct that derives `Section`, with each field naming its variable: "a struct that derives `Section`, with each field naming the environment variable it reads". Handlers take `Section<T>`; jobs and commands read `laravel::config().section::<T>()`
- **Checked at boot**: with `required`, "your application won't start without it", and an invalid value such as `APP_DEBUG=maybe` lists every problem before the server starts
- **What goes wrong with `std::env::var`**: it works in production (since 0.7.0 the app loads `.env` into the process environment before it is built, without replacing variables already set), but a missing key surfaces only when a request reaches it, as a panic or an error and a `500`. In tests it ignores the test's settings: the test app reads `.env`, `.env.testing` and `with_env` into its own configuration and leaves the process environment unchanged, so those values never reach `std::env::var`
- **Not every value**: framework settings (database, cache, mail) already have sections; add your own for your services
- **Tested on laravel-rust 0.7.0**: in a test app built with `.with_env("STRIPE_KEY", ..)`, the `std::env::var` handler returned `500` and the `Section` handler saw the test's key

## Incorrect

```rust
// ❌ Read from the process environment: unchecked at boot, invisible to the test's settings
pub async fn store() -> laravel::Result<String> {
    let key = std::env::var("STRIPE_KEY").expect("STRIPE_KEY is set");

    Ok(format!("charging with a key of {} characters", key.len()))
}
```

## Correct

```rust
// src/config/services.rs
use laravel::config::Section;
use laravel::time::ExactDuration;

#[derive(Clone, Section)]
pub struct Stripe {
    #[env("STRIPE_KEY", required)]
    pub key: String,
    #[env("STRIPE_TIMEOUT", seconds, default = 10)]
    pub timeout: ExactDuration,
}

// ✅ A handler takes the section; the app refuses to start without STRIPE_KEY
pub async fn store(stripe: Section<Stripe>) -> laravel::Result<String> {
    Ok(format!("charging with {} (timeout {:?})", stripe.key.len(), stripe.timeout))
}

// ✅ A job or command reads the same section
pub fn stripe_key() -> String {
    laravel::config().section::<Stripe>().key.clone()
}
```

In a test, set the value with an app factory: `app::testing::configure().with_env("STRIPE_KEY", "test-key").create()`, and the handler sees it.

## Why

- **Fail fast**: a missing or invalid setting stops the deploy, not a customer's request
- **One source of truth**: every setting has a name, a type and a default in one struct, and tests can change it

Reference: `<docs>/configuration.md` (Your own configuration sections, Reading environment variables, Configuration in tests) · `<docs>/testing.md` · Internal: `arch-container-services`
