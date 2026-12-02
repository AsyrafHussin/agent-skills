---
title: Replace config(), env() and the Container With Typed Sections and Inject
impact: HIGH
impactDescription: Avoids settings read at runtime that the app never validates, and singletons that leak data between requests
tags: laravel-rust, laravel-php, porting, configuration, env, container, facades
---

## Replace config(), env() and the Container With Typed Sections and Inject

**Impact: HIGH (Avoids settings read at runtime that the app never validates, and singletons that leak data between requests)**

## In Laravel PHP

```php
// config/services.php
'stripe' => ['key' => env('STRIPE_KEY'), 'timeout' => env('STRIPE_TIMEOUT', 10)],

// AppServiceProvider
$this->app->singleton(Stripe::class, fn () => new Stripe(config('services.stripe.key')));

// Anywhere
$key = config('services.stripe.key');
app(Stripe::class)->charge(2000);
Cache::put('k', 'v'); // a facade
```

## What Changes

- **No string keys**: a config file is a `#[config::section]` function in `src/config/*.rs`; your own settings are a `#[derive(Clone, Section)]` struct with `#[env("STRIPE_KEY", required)]` fields. "A misspelled setting is a compile error"
- **`env()` only in config**: environment variables are read once, at start-up. "When a required variable is missing, or a variable has a value that doesn't make sense ... your application refuses to start and lists every problem." When `APP_ENV` is not set, the app runs as `production`
- **Reading config**: the `Section<Stripe>` extractor in handlers, or `laravel::config().section::<Stripe>()` elsewhere
- **The container**: `.with_services(|app| ..)` in `src/app.rs` with `app.singleton(..)`, `app.instance(..)`, `app.bind(..)`, or `#[singleton]` on a type. Resolve with `Inject<T>` or `laravel::resolve::<T>().await?`. Register `Stripe`, not `Arc<Stripe>`
- **No facades**: module functions and extractors instead (`cache::put`, `mail::to`, `Auth<User>`)
- **The server is always running**: like Octane, not like PHP-FPM. "A singleton serves every request", so it must never hold per-request data; use `#[laravel::once]` for per-request memoization

## Incorrect

```rust
// ❌ PHP's env() at runtime: an unset or mistyped variable is silently replaced by a default, and nothing checks it at start-up
pub async fn store() -> laravel::Result<String> {
    let key = std::env::var("STRIPE_KEY").unwrap_or_default();
    let timeout: u64 = std::env::var("STRIPE_TIMEOUT").ok().and_then(|v| v.parse().ok()).unwrap_or(10);

    Ok(format!("{} {}", key.len(), timeout))
}
```

## Correct

```rust
use laravel::config::Section;
use laravel::time::ExactDuration;

// ✅ Read and checked once at start-up
#[derive(Clone, Section)]
pub struct Stripe {
    #[env("STRIPE_KEY", required)]
    pub key: String,

    #[env("STRIPE_TIMEOUT", seconds, default = 10)]
    pub timeout: ExactDuration,
}

pub async fn store(stripe: Section<Stripe>) -> laravel::Result<String> {
    Ok(format!("{} {:?}", stripe.key.len(), stripe.timeout))
}
```

## Why

- **Fails at deploy, not on a customer's request**: a missing `STRIPE_KEY` stops the app from starting, with every problem listed
- **One typed source**: the struct documents every setting, its variable and its default

Reference: `<docs>/configuration.md` · `<docs>/container.md` · `<docs>/context.md` · Internal: `app-cache-storage-http`, `deploy-release-binary`
