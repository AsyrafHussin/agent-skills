---
title: Keep CSRF Exclusions to Signed Webhooks, and Keep GET Read-Only
impact: HIGH
impactDescription: Stops other sites from making a signed-in user's browser change data
tags: laravel-rust, audit, configuration, csrf, webhooks, routing
---

## Keep CSRF Exclusions to Signed Webhooks, and Keep GET Read-Only

**Impact: HIGH (Stops other sites from making a signed-in user's browser change data)**

## Why It Matters

- **Risk**: The `web` group's `PreventRequestForgery` checks every request except `GET`, `HEAD` and `OPTIONS`: it lets through requests whose `Sec-Fetch-Site` header says same origin, and asks the rest for the session's CSRF token. An exclusion such as `except(["account/*"])` or `without_middleware::<PreventRequestForgery>()` on a session route lets any site post to it with the user's cookies. `allow_same_site()` also lets every sibling subdomain post without a token, which matters when any subdomain hosts content others control. A `GET` route that changes data is never checked at all
- **Only cookie-authenticated routes matter**: Routes that read no session, such as the default `src/routes/api.rs` group and token-only APIs, need no CSRF check. Judge by the route's middleware, not its file: an API route that adds `EncryptCookies` and `StartSession` for `Authenticate::via::<..>().or_session()` signs browsers in with the session cookie, and the `api` group has no `PreventRequestForgery`, so its writes need CSRF protection too. Since 0.6.0 a single-page app uses `middleware.stateful_api()` instead: "Requests with the session or remember cookie run the `web` group's cookie, session, and CSRF middleware first. Requests with an `Authorization` header or `Sec-Fetch-Site: cross-site` stay stateless." (from its source). That setup is not a finding; a hand-built session on `api` routes without `PreventRequestForgery` still is. Tested on laravel-rust 0.7.0 with `stateful_api`: a signed-in session cookie on an `api` `POST` with `Sec-Fetch-Site: same-site` and no token got `403` (`token-mismatch`), with `same-origin` it got `201`, and with `cross-site` the session was ignored (`401`)
- **SameSite still matters**: The session cookie defaults to `SESSION_SAME_SITE=lax`, so modern browsers do not send it on a cross-site `POST`. A missing check is still a real gap (older browsers, `SESSION_SAME_SITE=none`, sibling subdomains count as same-site), but grade the reachable attack: Confirmed when the app's cookie settings let the browser send the session cookie on the forged request, otherwise **Needs validation** naming that fact
- **Impact**: Another site changes the user's email, deletes their data or triggers payments while they are signed in
- **Webhooks are the legitimate case**: A provider such as Stripe cannot send the CSRF token. The docs suggest a route outside the `web` group (`src/routes/api.rs`, or a file registered with `routing.routes(..)`, which gets "no session, no CSRF check") and verifying the provider's signature
- **How to find it**: Grep `src/app.rs` and `src/routes/` for `PreventRequestForgery`, `except(`, `allow_same_site` and `without_middleware`. In `route:list --json`, list `web` routes whose middleware lacks `laravel::session::forgery::PreventRequestForgery`, and `GET` routes whose handlers write (`create!`, `update!`, `.delete()`, `dispatch`)

## Incorrect

```rust
use laravel::Application;
use laravel::foundation::ApplicationBuilder;
use laravel::http::middleware::PreventRequestForgery;

// ❌ Every session route under /account/ accepts cross-site posts
pub fn configure() -> ApplicationBuilder {
    Application::configure().with_middleware(|middleware, _| {
        middleware.replace(PreventRequestForgery::new().except(["account/*", "stripe/*"]));
    })
}
```

Tested on laravel-rust 0.7.0: a signed-in `POST` with `Sec-Fetch-Site: cross-site` and no token got `200` on a route with `without_middleware::<PreventRequestForgery>()`, and `403` with an `X-CSRF-Error: token-mismatch` header on an otherwise identical route with the middleware (0.2.x answered `419`). The test signs the user in with `acting_as`, which does not use the session cookie, so it proves what the middleware checks, not what a browser sends; whether a browser would send the cookie is the `SameSite` question above.

## Correct

```rust
use laravel::Application;
use laravel::foundation::ApplicationBuilder;
use laravel::http::middleware::PreventRequestForgery;

// ✅ Only the webhook URI, which verifies the provider's signature itself
pub fn configure() -> ApplicationBuilder {
    Application::configure().with_middleware(|middleware, _| {
        middleware.replace(PreventRequestForgery::new().except(["stripe/webhook"]));
    })
}
```

Better still, move the webhook out of the `web` group into its own route file registered with `.routes(routes::webhooks::routes)`, behind a signature-checking middleware as in the routing guide's `verify_stripe_signature` example, and drop the exclusion.

## Why

- **Narrow**: One URI that authenticates itself by signature, instead of a wildcard over session routes
- **Not a finding**: An exclusion on a route that only returns `404`, such as a fallback route. Apps created before 0.3 exclude their fallback with `without_middleware::<PreventRequestForgery>()`; since 0.3.0 a fallback "handles `GET` and `HEAD` requests", which the middleware never checks, so new apps drop that exclusion
- **Prove it**: Test requests send `Sec-Fetch-Site: same-origin`, so a plain test passes even with no protection. Send `.header("sec-fetch-site", "cross-site")`: a route protected by the default middleware answers `403` with an `X-CSRF-Error: token-mismatch` header (`419` on 0.2.x), so assert the header too, or a policy's `403` passes for a CSRF rejection. With `origin_only()` the `403` has no such header: send the same request with `same-origin` as well, and check that it succeeds
- **Inertia and Axios already send the token** through the `XSRF-TOKEN` cookie, so excluding routes to make the frontend work is a sign of another bug

Reference: `<docs>/csrf.md` · `<docs>/routing.md` · `<docs>/api-authentication.md` (Authenticating single-page apps) · Internal: `access-authorize-records`
