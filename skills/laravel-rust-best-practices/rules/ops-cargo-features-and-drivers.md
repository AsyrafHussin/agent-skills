---
title: Match laravel-rust Cargo Features to the Drivers You Configure
impact: MEDIUM
impactDescription: Prevents an app that boots in production and then fails on its first cache call, dispatch or email
tags: laravel-rust, rust, cargo, features, drivers, redis, sqs, configuration
---

## Match laravel-rust Cargo Features to the Drivers You Configure

**Impact: MEDIUM (Prevents an app that boots in production and then fails on its first cache call, dispatch or email)**

## Why It Matters

- **Optional drivers are Cargo features** on `laravel-rust`: the database drivers (`database-postgres`, `database-mysql`, `database-sqlite`), `redis`, `sqs`, `s3`, `ses`, `opentelemetry` and others. A new app enables `database-postgres`
- **Code that uses a missing feature does not compile**: "Without the feature, the `laravel::redis` module is not compiled"
- **Configuration that names a missing driver does compile**: with `CACHE_STORE=redis` in production and no `redis` feature, the app starts and the cache fails when it is first used. The `redis` queue driver and the SES mail transport also need their features (the crate source returns errors such as ``the `redis` queue driver needs the `redis` feature``)
- **Tests hide it**: the test configuration forces `CACHE_STORE=memory`, `QUEUE_CONNECTION=sync` and `MAIL_MAILER=log`, so a feature mismatch only shows up with production settings
- **Tested on laravel-rust 0.3.0**: an app built with `CACHE_STORE=redis` and no `redis` feature started, and its first `cache::put` returned this error (the whole message, as observed): ``failed to create cache store `redis`: the redis cache store needs the `redis` feature``
- **Check**: compare `Cargo.toml` features with the production `CACHE_STORE`, `QUEUE_CONNECTION`, `MAIL_MAILER`, `FILESYSTEM_DISK` and `DB_CONNECTION`, and smoke-test a release build with the production environment

## Incorrect

```toml
# Cargo.toml
# ❌ Production uses CACHE_STORE=redis and QUEUE_CONNECTION=redis, but the redis feature is off:
# the app boots, then the first cache call or dispatch fails
[dependencies]
laravel-rust = { version = "0.3", features = ["database-postgres"] }
```

## Correct

```toml
# Cargo.toml
# ✅ Every driver the production environment names is compiled in
[dependencies]
laravel-rust = { version = "0.3", features = ["database-postgres", "redis"] }
```

## Why

- **Failures at build time**, not on a customer's first checkout
- **Small binaries**: unused drivers stay out

Reference: `<docs>/database.md` (Drivers) · `<docs>/cache.md` · `<docs>/queues.md` (Drivers) · `<docs>/redis.md` · `<docs>/testing.md` (Configuring your tests) · Internal: `ops-deploy-checklist`
