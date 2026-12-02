---
title: Trust Only the Load Balancer You Actually Have
impact: HIGH
impactDescription: Keeps request.ip() and HTTPS detection honest, so rate limits and logs see the real client
tags: laravel-rust, audit, configuration, proxies, x-forwarded-for, rate-limiting
---

## Trust Only the Load Balancer You Actually Have

**Impact: HIGH (Keeps request.ip() and HTTPS detection honest, so rate limits and logs see the real client)**

## Why It Matters

- **Too little trust**: Behind a load balancer with no `trust_proxies`, `request.ip()` is the load balancer's address. Every rate limit keyed by IP becomes one shared counter: an attacker's failures lock everyone out, and per-client limits stop meaning anything
- **Too much trust**: With `trust_proxies(["*"])`, "the client's IP address is then the first one in `X-Forwarded-For`". The docs warn to trust `"*"` only when the load balancer replaces any `X-Forwarded-For` the client sent. Otherwise "the first address is whatever the client claims", and an attacker gets a fresh rate-limit counter on every request
- **Laravel Cloud**: "Unless you list proxies yourself, Laravel trusts every proxy there", so no configuration is needed there
- **How to find it**: Grep `src/app.rs` for `trust_proxies`. Whether the load balancer replaces `X-Forwarded-For` is outside the repo: **Needs validation** unless you can see the infrastructure config

## Incorrect

```rust
use laravel::Application;
use laravel::foundation::ApplicationBuilder;

// ❌ Trusts any X-Forwarded-For, behind a proxy that passes the client's header through
pub fn configure() -> ApplicationBuilder {
    Application::configure().with_middleware(|middleware, _| {
        middleware.trust_proxies(["*"]);
    })
}
```

## Correct

```rust
use laravel::Application;
use laravel::foundation::ApplicationBuilder;

// ✅ Only the load balancer's network may set X-Forwarded-*
pub fn configure() -> ApplicationBuilder {
    Application::configure().with_middleware(|middleware, _| {
        middleware.trust_proxies(["10.0.0.0/8"]);
    })
}
```

## Why

- **Real client IPs**: Rate limits, login throttles and logs count the client, not the proxy
- **No spoofing**: A client cannot pick its own IP when only the load balancer's network is trusted
- **Pair with**: `auth-throttle-login`, whose key includes `request().ip()`

Reference: `<docs>/middleware.md` (Trusting proxies) · `<docs>/requests.md` · Internal: `auth-throttle-login`
