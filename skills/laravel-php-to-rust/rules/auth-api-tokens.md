---
title: Replace Sanctum With the Built-In Personal Access Tokens
impact: HIGH
impactDescription: Avoids token APIs whose abilities are never checked, hand-rolled token guards, and Sanctum tokens that stop working without warning
tags: laravel-rust, laravel-php, porting, sanctum, api, tokens, scopes
---

## Replace Sanctum With the Built-In Personal Access Tokens

**Impact: HIGH (Avoids token APIs whose abilities are never checked, hand-rolled token guards, and Sanctum tokens that stop working without warning)**

## In Laravel PHP

```php
// routes/api.php
Route::middleware('auth:sanctum')->group(function () {
    Route::get('/orders', [OrderController::class, 'index'])->middleware('abilities:orders:read');
    Route::post('/orders', [OrderController::class, 'store'])->middleware('ability:orders:create,orders:admin');
});

$token = $user->createToken('cli', ['orders:read'], now()->addDays(30))->plainTextToken;
$request->user()->currentAccessToken()->delete();
```

## What Changes

Since 0.6.0 Laravel for Rust has personal access tokens built in. Enable them with `auth.tokens()` in the `with_auth` closure and create their table with a migration that holds one line, `laravel::auth::tokens_table!();`.

| Laravel PHP (Sanctum) | Laravel for Rust |
|---|---|
| `HasApiTokens`, `auth:sanctum` | `auth.tokens()` in `src/app.rs`, then the same `Authenticate` middleware on `api` routes |
| `$user->createToken($name, $abilities, $expiresAt)` | `PersonalAccessToken::create(&user, name).scopes([..]).expires_in(30.days()).await?`, then `token.plain_text()` |
| Abilities, `['*']` by default | Scopes: "By default, a personal access token is granted every scope." |
| `abilities:..` middleware (all) / `ability:..` (any) | `RequireScopes::all([..])` / `RequireScopes::any([..])` on the route |
| `$user->tokenCan('orders:create')` | `user.token_can("orders:create")`, or `auth.token_can(..)` |
| `$request->user()->currentAccessToken()->delete()` | `auth.token().await?.or_abort(401)?.revoke().await?` |
| `$user->tokens()->delete()`, `$user->tokens` | `PersonalAccessToken::revoke_all(&user)`, `PersonalAccessToken::of(&user)` |
| `sanctum:prune-expired` | `laravel auth:prune-tokens` |
| Sanctum's stateful SPA mode, `$middleware->statefulApi()` | `middleware.stateful_api()` |
| `Sanctum::actingAs($user, ['orders:read'])` | `.acting_as(&user).with_scopes(["orders:read"])` |

- **Scopes are checked only where you check them**: porting `auth:sanctum` to `Authenticate` and dropping the `abilities` middleware, because Sanctum is gone, lets a read-only token do everything its user can. Put `RequireScopes` on every route a scope protects. `token_can` alone is not enough in a policy: "For requests authenticated by a browser session, `user.token_can(...)` always returns `true`", as Sanctum's `tokenCan` does for a session, so keep the ownership check beside it
- **Existing Sanctum tokens stop working**: the token format and the table differ (Sanctum's `tokenable_type`/`tokenable_id` and `abilities` against `user_id` and `scopes`), so plan for clients to create new tokens after the switch
- **Create tokens from a browser session**: the docs register the create route "in `src/routes/web.rs` so creating a token requires a browser session". Put `RequirePassword::default()` on that route too (the `password.confirm` port in `auth-two-factor-and-password-confirmation`), so a stolen session cookie cannot mint a token that outlives a password reset. A mobile app that signs in with email and password uses `auth.validate` and `TwoFactor::verify` before `PersonalAccessToken::create` (`auth-two-factor-and-password-confirmation`); `validate` is limited to five tries a minute by default
- **Password changes leave tokens alone**: "Tokens work until you revoke them, even if the user changes or resets their password", as with Sanctum. If the PHP app deleted tokens on a password reset, port that as `PersonalAccessToken::revoke_all(&user)`
- **A request guard is still possible**: a port made before 0.6.0 may have its own `RequestGuard` over a hashed `api_token` column. The built-in tokens replace it; keep a guard only for a token format of your own

## Incorrect

```rust
use laravel::auth::Authenticate;
use laravel::prelude::*;

use crate::http::handlers::orders;

// ❌ auth:sanctum became Authenticate, and the abilities middleware was dropped
pub fn routes(route: &mut Router) {
    route.middleware(Authenticate).group(|route| {
        route.get("/orders", orders::index);
        route.post("/orders", orders::store);
    });
}
```

Tested on laravel-rust 0.7.0: a token created with `.scopes(["orders:read"])` created an order (`201`). A Sanctum-format token (`1|` followed by 40 letters) got `401`.

## Correct

```rust
use laravel::auth::{Authenticate, RequireScopes};
use laravel::prelude::*;

use crate::http::handlers::orders;

// ✅ Each route names the scopes a token needs, as Sanctum's abilities middleware did
pub fn routes(route: &mut Router) {
    route.middleware(Authenticate).group(|route| {
        route
            .get("/orders", orders::index)
            .middleware(RequireScopes::all(["orders:read"]));
        route
            .post("/orders", orders::store)
            .middleware(RequireScopes::any(["orders:create", "orders:admin"]));
    });
}
```

Tested on laravel-rust 0.7.0: the `orders:read` token listed orders (`200`) and got `403` with `WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:create orders:admin"` on `POST`; a token created without `.scopes(..)` created an order (`201`); a test user with `.with_scopes(["orders:read"])` got `403` on `POST`. After a password reset the token still worked, and after `auth.token()` was revoked it got `401`.

## Why

- **The framework stores and checks the token**: a SHA-256 hash in one table, with expiry, revocation and `last_used_at`
- **Scopes stay visible in the route file**, where a review finds a missing one

Reference: `<docs>/api-authentication.md` (Getting started, Issuing tokens, Token scopes, Token expiration, Checking scopes, Revoking tokens, Pruning expired tokens, Logging out, Authenticating single-page apps, Testing) · `<docs>/upgrade.md` (v0.6.0) · Internal: `auth-guards-and-login`, `auth-two-factor-and-password-confirmation`, `laravel-rust-audit` (rule auth-personal-access-tokens)
