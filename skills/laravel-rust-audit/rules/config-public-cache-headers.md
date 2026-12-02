---
title: Never Mark Web Routes Publicly Cacheable
impact: HIGH
impactDescription: Stops shared caches and CDNs from storing a response with one user's session cookie or page
tags: laravel-rust, audit, configuration, caching, cdn, sessions, middleware
---

## Never Mark Web Routes Publicly Cacheable

**Impact: HIGH (Stops shared caches and CDNs from storing a response with one user's session cookie or page)**

## Why It Matters

- **Risk**: The docs warn: "The `web` group sets cookies, such as the session cookie, on its responses, and shared caches shouldn't keep a response that sets cookies. Use `public` only on routes outside the `web` group, such as your API's." `CacheHeaders::new().public()` on a web route tells every proxy and CDN on the way that it may store the response
- **Impact**: Depending on the cache in front of the app, one visitor's session cookie or personalised page can be served to others. Whether that happens is decided outside the repo, so grade it as **Needs validation** unless you can see the CDN or proxy configuration
- **Personalised API responses too**: An API route has no session cookie, but a request guard (bearer token, API key) can still make its response specific to the caller. `public` on such a route lets a shared cache serve one account's data to another
- **How to find it**: Grep `src/routes/` and `src/app.rs` for `CacheHeaders` and `.public()`. In `route:list --json`, check whether those routes run `laravel::session::middleware::StartSession`, and whether their handlers read the user (`Authenticated<..>`, `Auth<..>`, a request guard)

## Incorrect

```rust
use laravel::http::middleware::CacheHeaders;
use laravel::prelude::*;

// ❌ src/routes/web.rs: a web route marked public
pub fn routes(route: &mut Router) {
    route
        .get("/pricing", pricing::show)
        .middleware(CacheHeaders::new().public().max_age(5.minutes()));
}
```

Tested on laravel-rust 0.1.4: a web route with this middleware answered with `Cache-Control: public, max-age=300` and two `Set-Cookie` headers.

## Correct

```rust
use laravel::http::middleware::CacheHeaders;
use laravel::prelude::*;

// ✅ src/routes/api.rs: no session cookie, and the same response for every caller
pub fn routes(route: &mut Router) {
    route
        .get("/pricing", pricing::show)
        .middleware(CacheHeaders::new().public().max_age(5.minutes()).etag());
}
```

For a web page that is the same for everyone, serve it from a route outside the `web` group, or use `.private()` instead of `.public()`, which lets only the browser keep it. `CacheHeaders` leaves a `Cache-Control` header that the handler already set, so check the header on the final response, not only the middleware; use `no-store` for pages the browser should not keep either.

## Why

- **Nothing personal in a shared cache**: Mark a response public only when it is the same for every caller
- **Error pages are safe**: `CacheHeaders` "changes only successful responses to `GET` and `HEAD` requests"

Reference: `<docs>/middleware.md` (Cache headers) · `<docs>/routing.md` · Internal: `config-csrf-exclusions`
