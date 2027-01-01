---
title: Check Token Scopes on the Route, and Keep Token Creation Behind a Session
impact: HIGH
impactDescription: Stops a read-only API token from writing, or from minting a token that can do everything
tags: laravel-rust, audit, authentication, api, personal-access-tokens, scopes
---

## Check Token Scopes on the Route, and Keep Token Creation Behind a Session

**Impact: HIGH (Stops a read-only API token from writing, or from minting a token that can do everything)**

## Why It Matters

- **Scopes do nothing until checked** (personal access tokens, 0.6.0 and later): a token limited to `orders:read` passes `Authenticate` like any other. Only `RequireScopes` on the route, or `token_can` in the handler or policy, stops it. A write route without either lets a read-only integration write
- **`token_can` alone is not authorization**: "For requests authenticated by a browser session, `user.token_can(...)` always returns `true`", and so does a call outside a request, such as in a queued job. A policy such as `user.token_can("admin")` with no role check lets every signed-in browser user through. The docs pair it with the user's own permission: `user.id == order.user_id && user.token_can("orders:update")`
- **New tokens get every scope**: "By default, a personal access token is granted every scope." A `POST /api/tokens` route behind `Authenticate` on the `api` routes lets a read-only token create a full one for the same user. The docs put token creation on `web` routes, "so creating a token requires a browser session". A route that takes the scopes from the request needs an allow-list (`each(one_of([..]))`), or a user can grant a token scopes the app never meant to hand out
- **Tokens outlive a password change**: "Tokens work until you revoke them, even if the user changes or resets their password", and `logout_other_devices` leaves them valid too. Where a reset is how users recover a stolen account, the recovery needs `PersonalAccessToken::revoke_all(&user)` or a page listing the tokens to revoke. Whether the app promises that is outside the code: **Needs validation** unless its docs or UI say so
- **Revoking by ID**: `PersonalAccessToken::find(&user, id)` returns `None` for another user's token. A revoke route that deletes from `personal_access_tokens` by ID alone lets any user revoke anyone's tokens (`access-authorize-records`)
- **Not findings**: tokens are stored hashed, and the records `PersonalAccessToken::of(&user)` returns hold no credential, so sending them to a page is safe. Routes that only a browser session reaches need no scope check
- **How to find it**: Grep `src/app.rs` for `auth.tokens()`. In `route:list --json`, list the `api` routes with `laravel::auth::middleware::Authenticate` and check each write route for `RequireScopes`. Grep `src/` for `token_can` and read what else each check requires, and for `PersonalAccessToken::create`, `.scopes(`, `revoke` and `personal_access_tokens`

## Incorrect

```rust
// src/routes/api.rs
use laravel::auth::Authenticate;
use laravel::prelude::*;

use crate::http::handlers::{api_tokens, orders};

// ❌ Any valid token reaches every route: a read-only token can create orders,
// and can mint a new token, which gets every scope
pub fn routes(route: &mut Router) {
    route.middleware(Authenticate).group(|route| {
        route.get("/orders", orders::index);
        route.post("/orders", orders::store);
        route.post("/tokens", api_tokens::store);
    });
}
```

Tested on laravel-rust 0.7.0: a bearer token created with `.scopes(["orders:read"])` got `201` from `POST /api/orders`, and `POST /api/tokens` with it returned a new token that then created an order too.

## Correct

```rust
// src/routes/api.rs
use laravel::auth::{Authenticate, RequireScopes};
use laravel::prelude::*;

use crate::http::handlers::orders;

// ✅ Each route names the scope it needs; tokens are created from the web settings page
pub fn routes(route: &mut Router) {
    route.middleware(Authenticate).group(|route| {
        route
            .get("/orders", orders::index)
            .middleware(RequireScopes::all(["orders:read"]));
        route
            .post("/orders", orders::store)
            .middleware(RequireScopes::all(["orders:create"]));
    });
}
```

Create tokens in a handler on a `web` route behind `RequirePassword::default()`, as the API authentication guide's "Issuing tokens" section does, with the requested scopes checked against a list. A token-creation route without `RequirePassword` is a finding: a stolen session can mint a token that outlives a password reset. Tested on laravel-rust 0.7.0: the read-only token got `200` from `GET /api/orders` and `403` from `POST /api/orders`, with `WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:create"`; a token with every scope, and a signed-in user without a token (as a browser session is), got `201`. After `Passwords::reset`, the old token still got `200`, and after `PersonalAccessToken::revoke_all` it got `401`.

## Why

- **The route says what a token may do**: `RequireScopes` stops the request before the handler, and policies keep checking the user's own permissions
- **A token cannot raise its own rights**: only a browser session creates tokens, with scopes from an allow-list
- **Recovery really recovers**: revoking the tokens is part of taking an account back

Reference: `<docs>/api-authentication.md` (Issuing tokens, Token scopes, Token expiration, Checking scopes, Revoking tokens) · `<docs>/authentication.md` (Logging out other devices) · Internal: `access-authorize-records`, `auth-two-factor-and-password-confirmation`
