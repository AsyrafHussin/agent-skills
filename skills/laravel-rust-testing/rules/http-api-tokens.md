---
title: Test API Routes with a Real Token, and Scopes with with_scopes
impact: CRITICAL
impactDescription: Prevents API tests that pass when the route has no guard, when tokens are not turned on, or when a read-only token can delete data
tags: laravel-rust, rust, testing, api, personal-access-tokens, scopes, acting-as
---

## Test API Routes with a Real Token, and Scopes with with_scopes

**Impact: CRITICAL (Prevents API tests that pass when the route has no guard, when tokens are not turned on, or when a read-only token can delete data)**

## Why It Matters

- **`acting_as` skips the request guard**: "`acting_as` works on routes that a request guard protects too, without running the guard." An app that never called `auth.tokens()` passes every `acting_as` test while every real token gets `401`
- **`acting_as` grants every scope**: "Without `with_scopes`, the user is granted every scope", so a write route that forgot `RequireScopes` passes. Test each scope a route needs with `.acting_as(&user).with_scopes([..])`: "The test doesn't need to create a token"
- **Send one real token the way clients do**: create it with `PersonalAccessToken::create`, call the route with `.token(token.plain_text())`, and check a wrong token and no token too. A rejected token gets `401` with `WWW-Authenticate: Bearer error="invalid_token"`
- **No session on API routes**: a bearer token "doesn't log the user in to your `web` routes"
- **Tested on laravel-rust 0.7.0**: with `auth.tokens()` removed, the `acting_as` test still passed and the Correct token test failed at `PersonalAccessToken::create` (``personal access tokens are off: turn them on with `auth.tokens()` in `with_auth` ``); with `RequireScopes` left off the delete route, the Incorrect test passed and a read-only `with_scopes` request deleted the order (`204` instead of `403`)

## Incorrect

```rust
use app::models::{Order, User};
use laravel::testing::prelude::*;

// ❌ The guard never runs, so a broken or missing guard passes
#[laravel::test]
async fn the_api_returns_the_current_user(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    app.get("/api/me").acting_as(&user).await.assert_ok().assert_json_path("id", user.id);

    Ok(())
}

// ❌ acting_as grants every scope, so a delete route without a scope check passes
#[laravel::test]
async fn users_can_delete_their_orders(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;
    let order = Order::factory().for_(Order::user, &user).create().await?;

    app.delete(format!("/api/orders/{}", order.id)).acting_as(&user).await.assert_no_content();

    Ok(())
}
```

## Correct

```rust
use app::models::{Order, User};
use laravel::auth::PersonalAccessToken;
use laravel::testing::prelude::*;

// ✅ The token guard runs with a real token; a wrong token and no token are rejected
#[laravel::test]
async fn the_api_returns_the_tokens_user(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;
    let token = PersonalAccessToken::create(&user, "test").await?;

    app.get("/api/me").token(token.plain_text()).await.assert_ok().assert_json_path("id", user.id);
    app.get("/api/me")
        .token("wrong-token")
        .await
        .assert_unauthorized()
        .assert_header("www-authenticate", r#"Bearer error="invalid_token""#);
    app.get("/api/me").header("accept", "application/json").await.assert_unauthorized();

    Ok(())
}

// ✅ A read-only token cannot delete; the order is still there
#[laravel::test]
async fn a_read_only_token_cannot_delete_orders(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;
    let order = Order::factory().for_(Order::user, &user).create().await?;
    let url = format!("/api/orders/{}", order.id);

    app.delete(&url).acting_as(&user).with_scopes(["orders:read"]).await.assert_forbidden();
    app.assert_model_exists(&order).await;

    app.delete(&url).acting_as(&user).with_scopes(["orders:delete"]).await.assert_no_content();
    app.assert_model_missing(&order).await;

    Ok(())
}
```

The app calls `auth.tokens()` in `with_auth`, creates the tokens table with `laravel::auth::tokens_table!()`, and the delete route has `RequireScopes::all(["orders:delete"])`.

## Why

- **The test runs the code real clients run**: the token lookup, its owner, and the scope check
- **Guests, bad tokens and missing scopes are part of the contract**, and only these requests exercise them

Reference: `<docs>/api-authentication.md` (Issuing tokens, Protecting routes, Checking scopes, Testing) · `<docs>/authentication.md` (Testing) · Internal: `http-real-login-vs-acting-as`, `http-authorization-matrix`
