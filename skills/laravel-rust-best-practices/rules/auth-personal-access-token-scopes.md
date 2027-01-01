---
title: Give Personal Access Tokens Scopes, and Check the Scope on Every Route That Writes
impact: HIGH
impactDescription: Prevents a read-only integration token from deleting data, and tokens that outlive a password change
tags: laravel-rust, rust, api, personal-access-tokens, scopes, requirescopes, authorization
---

## Give Personal Access Tokens Scopes, and Check the Scope on Every Route That Writes

**Impact: HIGH (Prevents a read-only integration token from deleting data, and tokens that outlive a password change)**

## Why It Matters

- **A token can do everything by default**: "By default, a personal access token is granted every scope. If you want to restrict what a token is allowed to do, chain `.scopes(...)` when creating it"
- **A scope protects only the routes that check it**: a token made with `posts:read` passes every route that has `Authenticate` and no scope check, so the read-only token a user gave a reporting tool can delete posts. Use `RequireScopes::all` or `RequireScopes::any` on the route: "If the token lacks a required scope, Laravel returns a `403` response whose `WWW-Authenticate` header tells the client which scopes the route needs"
- **Scopes do not replace the policy**: "Scopes limit what a token can do on behalf of its owner, so you should still use a policy to verify the user's own permissions." For a browser session, `user.token_can(...)` "always returns `true`", so one policy can check both (see `auth-authorize-records`)
- **A password change does not end a token**: "Tokens work until you revoke them, even if the user changes or resets their password." Give temporary integrations `.expires_in(...)`, and call `PersonalAccessToken::revoke_all(&user)` when an account may be compromised
- **Tested on laravel-rust 0.7.0**: a token created without `.scopes` passed `token_can("posts:delete")`; a token with only `posts:read` deleted a post (`204`) on the Incorrect route, and got `403` with `WWW-Authenticate: Bearer error="insufficient_scope", scope="posts:delete"` on the Correct one while the post stayed; another user's token with `posts:delete` got `403` from the policy; a token kept working after `update_password` and got `401` after `revoke_all`; a token made with `expires_in(1.hours())` got `401` after travelling two hours

## Incorrect

```rust
use laravel::auth::{Authenticate, PersonalAccessToken};
use laravel::http::NoContent;
use laravel::prelude::*;
use serde_json::{Value, json};

use crate::models::{Post, PostPolicy, User};

#[laravel::input]
#[validate(authenticated)]
pub struct CreateToken {
    #[validate(required, max_length(255))]
    name: String,
}

// ❌ No scopes: the token may do everything its owner may do
pub async fn store(Authenticated(user): Authenticated<User>, form: Valid<CreateToken>) -> laravel::Result<Json<Value>> {
    let token = PersonalAccessToken::create(&user, &form.name).await?;

    Ok(Json(json!({ "token": token.plain_text() })))
}

// ❌ Any token of the owner can delete, whatever scopes it was given
pub fn routes(route: &mut Router) {
    route.middleware(Authenticate).group(|route| {
        route.delete("/posts/{post}", destroy);
    });
}

pub async fn destroy(Authenticated(user): Authenticated<User>, post: Post) -> laravel::Result<NoContent> {
    user.authorize(PostPolicy::delete, &post).await?;
    post.delete().await?;

    Ok(NoContent)
}
```

## Correct

```rust
use laravel::auth::{Authenticate, PersonalAccessToken, RequireScopes};
use laravel::http::NoContent;
use laravel::prelude::*;
use serde_json::{Value, json};

use crate::models::{Post, PostPolicy, User};

#[laravel::input]
#[validate(authenticated)]
pub struct CreateToken {
    #[validate(required, max_length(255))]
    name: String,
    #[validate(min_items(1), distinct, each(one_of(["posts:read", "posts:delete"])))]
    scopes: Vec<String>,
}

// ✅ The user picks scopes from a fixed list
pub async fn store(Authenticated(user): Authenticated<User>, form: Valid<CreateToken>) -> laravel::Result<Json<Value>> {
    let token = PersonalAccessToken::create(&user, &form.name).scopes(&form.scopes).await?;

    Ok(Json(json!({ "token": token.plain_text() })))
}

// ✅ The route needs the scope, and the policy still checks the owner
pub fn routes(route: &mut Router) {
    route.middleware(Authenticate).group(|route| {
        route.delete("/posts/{post}", destroy).middleware(RequireScopes::all(["posts:delete"]));
    });
}

pub async fn destroy(Authenticated(user): Authenticated<User>, post: Post) -> laravel::Result<NoContent> {
    user.authorize(PostPolicy::delete, &post).await?;
    post.delete().await?;

    Ok(NoContent)
}
```

Register `store` in `src/routes/web.rs` behind `Authenticate` and `RequirePassword::default()`, so only a browser session that has just confirmed the password can create tokens (a stolen session cookie alone cannot mint a token that outlives a password reset), and `routes` in `src/routes/api.rs`.

## Why

- **A token does only what its name says**: a leaked reporting token cannot delete anything
- **Review rule**: for each route in `src/routes/api.rs` that writes, find the `RequireScopes` on the route or the `token_can` in its policy, and for each `PersonalAccessToken::create`, the `.scopes(..)`

Reference: `<docs>/api-authentication.md` (Token scopes, Token expiration, Checking scopes, Revoking tokens) · Internal: `auth-authorize-records`, `auth-two-factor-on-every-login`
