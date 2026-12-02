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

// ✅ Only the load balancers' own subnet may set X-Forwarded-*
pub fn configure() -> ApplicationBuilder {
    Application::configure().with_middleware(|middleware, _| {
        middleware.trust_proxies(["10.0.1.0/28"]);
    })
}
```

## Why

- **Real client IPs**: Rate limits, login throttles and logs count the client, not the proxy
- **No IP spoofing**: With a list, Laravel reads `X-Forwarded-For` from the right and skips trusted addresses, so the client IP is the one the load balancer saw. That holds only if the load balancer appends the real peer, and if the list covers the load balancers alone: any other host inside it, such as another service on a broad range like the docs' `10.0.0.0/8`, can send its own headers
- **Host and scheme still come from the header**: `X-Forwarded-Host` and `X-Forwarded-Proto` are read from their first value, so check the load balancer overwrites them rather than passing on the client's. That is outside the repo: **Needs validation**, as is whether the origin can be reached without going through the load balancer
- **Pair with**: `auth-throttle-login`, whose key includes `request().ip()`

Reference: `<docs>/middleware.md` (Trusting proxies) · `<docs>/requests.md` · Internal: `auth-throttle-login`
