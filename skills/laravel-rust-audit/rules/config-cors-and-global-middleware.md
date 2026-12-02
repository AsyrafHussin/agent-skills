---
title: Keep CORS Narrow When It Allows Credentials, and Keep the Global Safety Middleware
impact: HIGH
impactDescription: Stops other sites from reading signed-in responses, and keeps host checks, security headers and cookie encryption in place
tags: laravel-rust, audit, configuration, cors, cookies, middleware, host-header
---

## Keep CORS Narrow When It Allows Credentials, and Keep the Global Safety Middleware

**Impact: HIGH (Stops other sites from reading signed-in responses, and keeps host checks, security headers and cookie encryption in place)**

## Why It Matters

- **CORS with credentials**: `src/config/cors.rs` decides which origins may call `paths` from the browser. New apps allow any origin with `credentials: false`. Turning `credentials` on while `origins` stays `Allowed::Any` lets any site read responses made with the user's cookies
- **Default safety middleware removed or weakened in `src/app.rs`**:
  - `TrustHosts`: "Laravel builds absolute URLs, such as password reset links, from the request's host, so a forged `Host` header could point those links at another site." In production Laravel answers only the `APP_URL` host and its subdomains; removing the check, or a broad `trust_hosts([..])` list, undoes that
  - `SecurityHeaders`: sets `X-Frame-Options: SAMEORIGIN` and `X-Content-Type-Options: nosniff`. The docs say to remove it only "if your reverse proxy or CDN already manages security headers"
  - `EncryptCookies::except([..])` (a `web`-group middleware, replaced with `middleware.replace(..)`): "Visitors can read and modify an unencrypted cookie, so always treat its value as untrusted input"
- **How to find it**: Read `src/config/cors.rs`. Grep `src/app.rs` for `remove::<`, `replace(`, `trust_hosts`, `EncryptCookies::except` and `SecurityHeaders`. For each excluded cookie, find where its value is read and what it decides

## Incorrect

```rust
// src/config/cors.rs
use laravel::config;
use laravel::config::cors::{Allowed, Cors};
use laravel::time::ToSpan;

// ❌ Any origin, with the user's cookies
#[config::section]
fn cors() -> Cors {
    Cors {
        paths: vec!["api/*".to_owned()],
        methods: Allowed::Any,
        origins: Allowed::Any,
        origin_patterns: Vec::new(),
        headers: Allowed::Any,
        exposed_headers: Vec::new(),
        max_age: Some(0.seconds().into()),
        credentials: true,
    }
}
```

Tested on laravel-rust 0.1.4: a request to `/api/version` with `Origin: https://evil.example` got `Access-Control-Allow-Origin: https://evil.example` and `Access-Control-Allow-Credentials: true`.

## Correct

```rust
// src/config/cors.rs
use laravel::config;
use laravel::config::cors::{Allowed, Cors};
use laravel::time::ToSpan;

// ✅ Only the app's own frontend may read responses made with the user's cookies
#[config::section]
fn cors() -> Cors {
    Cors {
        paths: vec!["api/*".to_owned()],
        methods: Allowed::Any,
        origins: Allowed::only(["https://app.example.com"]),
        origin_patterns: Vec::new(),
        headers: Allowed::Any,
        exposed_headers: Vec::new(),
        max_age: Some(0.seconds().into()),
        credentials: true,
    }
}
```

The same request from `https://evil.example` got no `Access-Control-Allow-Origin` header; one from `https://app.example.com` got its own origin back.

## Why

- **Credentials need a short list**: Only origins you control should be able to read responses made with your users' cookies. If the API is token-based, leave `credentials` off
- **CORS limits reading, not sending**: A browser can still send a simple cross-site request with cookies that the cookie's `SameSite` setting allows; CORS only hides the response. Writes still need authentication and CSRF protection (`config-csrf-exclusions`)
- **Global middleware is the default for a reason**: Each removal should have a stated replacement (the proxy sets headers, the proxy checks hosts) that you can verify; otherwise it is a finding, or **Needs validation** when the replacement lives outside the repo
- **Unencrypted cookies are input**: Treat them like a query parameter: never as proof of identity, role or price

Reference: `<docs>/routing.md` (CORS) · `<docs>/middleware.md` (Trusting hosts, Security headers) · `<docs>/cookies.md` (Excluding cookies from encryption) · Internal: `config-trusted-proxies`, `config-csrf-exclusions`
