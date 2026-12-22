---
title: Replace Sanctum With a Request Guard Over Hashed Tokens
impact: HIGH
impactDescription: Avoids a search for Sanctum, and token APIs that store plaintext tokens or rely on sessions
tags: laravel-rust, laravel-php, porting, sanctum, api, tokens, request-guard
---

## Replace Sanctum With a Request Guard Over Hashed Tokens

**Impact: HIGH (Avoids a search for Sanctum, and token APIs that store plaintext tokens or rely on sessions)**

## In Laravel PHP

```php
// routes/api.php
Route::middleware('auth:sanctum')->get('/me', fn (Request $request) => $request->user());

$token = $user->createToken('cli')->plainTextToken;
```

## What Changes

- **No Sanctum**: there are no token tables, abilities or `createToken`. Implement `RequestGuard` on a `#[singleton]` and protect routes with `Authenticate::via::<ApiTokens>()`
- **Store a hash**: "Store a hash of each API token rather than the plaintext token so a database leak does not expose live credentials." The docs' guard hashes the bearer token with SHA-256 (`cargo add sha2 hex`) and looks up the hash
- **No session on API routes**: "Because there's no session there, `login`, `attempt`, `logout`, `logout_current_device`, and `update_password` return a server error on those routes"
- **Same extractors**: once the guard finds a user, `Authenticated<User>`, `Auth<User>` and `request.user()` work as on web routes. A `None` gives `401` for JSON requests
- **Token or session** (Sanctum's stateful mode, where `auth:sanctum` also accepts the app's own session cookie): chain `.or_session()`, as in `Authenticate::via::<ApiTokens>().or_session()`, which tries the token and then the session. It needs a route that has a session, such as a `web` route, where CSRF protection still applies to `POST`, `PUT`, `PATCH` and `DELETE`. `.optional()` lets guests through as well. An Inertia app needs none of this: it uses the normal session on `web` routes

## Incorrect

```rust
use laravel::auth::RequestGuard;
use laravel::container::singleton;
use laravel::prelude::*;

use crate::models::User;

#[singleton]
pub struct ApiTokens;

// ❌ Compares the bearer token with a plaintext column
impl RequestGuard for ApiTokens {
    type User = User;

    async fn user(&self, request: &mut Request) -> laravel::Result<Option<User>> {
        let Some(token) = request.bearer_token() else {
            return Ok(None);
        };

        User::first_where(User::api_token.eq(token)).await
    }
}
```

## Correct

```rust
use laravel::auth::RequestGuard;
use laravel::container::singleton;
use laravel::prelude::*;
use sha2::{Digest, Sha256};

use crate::models::User;

#[singleton]
pub struct ApiTokens;

// ✅ Only the SHA-256 hash is stored and compared
impl RequestGuard for ApiTokens {
    type User = User;

    async fn user(&self, request: &mut Request) -> laravel::Result<Option<User>> {
        let Some(token) = request.bearer_token() else {
            return Ok(None);
        };

        let hash = hex::encode(Sha256::digest(token));

        User::first_where(User::api_token.eq(hash)).await
    }
}
```

Routes: `route.middleware(Authenticate::via::<ApiTokens>()).group(|route| { route.get("/me", users::me); });` in `src/routes/api.rs`. Issue a token by generating a random string (`laravel::str::random(40)`), showing it once, and storing its hash.

This is a single-token design: one `api_token` column per user, so issuing a new token replaces the old one. Sanctum lets a user hold many tokens, each with a name and abilities, revoked one at a time. To keep that, store the hashes in a token model of your own (`user_id`, `name`, `token`, `abilities`), look the row up by hash in the guard, and return its user. Nothing checks the token's abilities for you: without your own check, a token limited to `read` can do everything its user can. The guard can pass them on, because `user` takes `&mut Request`: "you may share them with the handler by calling `request.extensions_mut().insert(scopes)` before returning `Ok(Some(user))`". Then check them in a route middleware (or the handler) and return `403` when the ability the route needs is missing. Tested on laravel-rust 0.5.0: a handler read the abilities the guard inserted with `request.extension::<T>()`; with `.or_session()`, a bearer token and a session login both reached the route, and a guest got `401` from a JSON request.

## Why

- **A leaked database is not a leaked login**: the hash cannot be sent as a bearer token
- **Explicit**: the guard is a few lines you can read, instead of a package's tables and middleware

Reference: `<docs>/authentication.md` (Stateless authentication, Fallback guards, Optional authentication) · `<docs>/strings.md` (Random strings and identifiers) · Internal: `auth-guards-and-login`
