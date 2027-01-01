---
title: Ask for the Two-Factor Code on Every Path That Signs a User In
impact: CRITICAL
impactDescription: Prevents password resets and token logins that sign in users who turned on two-factor authentication with the password alone
tags: laravel-rust, rust, authentication, two-factor, password-reset, personal-access-tokens, login
---

## Ask for the Two-Factor Code on Every Path That Signs a User In

**Impact: CRITICAL (Prevents password resets and token logins that sign in users who turned on two-factor authentication with the password alone)**

## Why It Matters

- **Only `attempt` asks for the code by itself**: "When a user has enabled two-factor authentication, `attempt` redirects them to your challenge page. The user remains a guest until they enter a valid code." Every other path is yours to check
- **`login` skips the second factor**: "Calling `login` directly signs the user in immediately. If you sign a user in manually, such as in a password reset handler, use `auth.login(&user).with_two_factor().await?` to ask for a code when the user has enabled two-factor authentication." A password reset that ends in `auth.login(&user)` lets anyone who can read the user's email sign in without the phone. Before 0.6.0 there was no two-factor support and the docs' reset example called `login`, so older apps copied it
- **`validate` checks the password only**: "Because `validate` only checks the email address and password, include an optional `code` field when your application supports two-factor authentication". A mobile login that calls `PersonalAccessToken::create` after `validate` hands out a token that works until it is revoked ("Tokens work until you revoke them, even if the user changes or resets their password")
- **Tested on laravel-rust 0.7.0**: for a user with two-factor authentication, the Incorrect reset signed the user in (the next request to `/dashboard` got `200`) and the Incorrect token login returned a token that read `/api/user`; the Correct reset redirected to `/two-factor-challenge` with the user still a guest, the Correct token login answered `{"two_factor": true}` without a code and `422` for a wrong code, and returned a token for the current code; a user without two-factor authentication was signed in by both

## Incorrect

```rust
use laravel::auth::{Auth, Passwords, PersonalAccessToken};
use laravel::hash::Password;
use laravel::prelude::*;
use laravel::validation::invalid;
use serde_json::{Value, json};

use crate::models::User;

#[laravel::input]
#[validate(anyone)]
pub struct ResetPassword {
    #[validate(required)]
    token: String,
    #[transform(lowercase)]
    #[validate(required, email)]
    email: String,
    #[validate(required, password, confirmed)]
    password: Password,
}

// ❌ login signs the user in without asking for the two-factor code
pub async fn reset_password(
    passwords: Passwords<User>,
    auth: Auth<User>,
    Valid(form): Valid<ResetPassword>,
) -> laravel::Result<Redirect> {
    let user = passwords.reset(&form.email, &form.token, &form.password).await?;
    auth.login(&user).await?;

    Ok(Redirect::to("/dashboard"))
}

#[laravel::input]
#[validate(anyone)]
pub struct TokenLogin {
    #[transform(lowercase)]
    #[validate(required, email)]
    email: String,
    #[validate(required)]
    password: Password,
    #[validate(required, max_length(255))]
    device_name: String,
}

// ❌ The password alone buys a token that works until it is revoked
pub async fn issue_token(auth: Auth<User>, Valid(form): Valid<TokenLogin>) -> laravel::Result<Json<Value>> {
    let Some(user) = auth.validate(&form.email, &form.password).await? else {
        invalid!(email => "These credentials do not match our records.");
    };
    let token = PersonalAccessToken::create(&user, &form.device_name).await?;

    Ok(Json(json!({ "token": token.plain_text() })))
}
```

## Correct

```rust
use laravel::auth::{Auth, Passwords, PersonalAccessToken, TwoFactor};
use laravel::hash::Password;
use laravel::prelude::*;
use laravel::validation::invalid;
use serde_json::{Value, json};

use crate::models::User;

#[laravel::input]
#[validate(anyone)]
pub struct ResetPassword {
    #[validate(required)]
    token: String,
    #[transform(lowercase)]
    #[validate(required, email)]
    email: String,
    #[validate(required, password, confirmed)]
    password: Password,
}

// ✅ A user with two-factor authentication is sent to the challenge page and stays a guest
pub async fn reset_password(
    passwords: Passwords<User>,
    auth: Auth<User>,
    Valid(form): Valid<ResetPassword>,
) -> laravel::Result<Redirect> {
    let user = passwords.reset(&form.email, &form.token, &form.password).await?;
    auth.login(&user).with_two_factor().await?;

    Ok(Redirect::to("/dashboard"))
}

#[laravel::input]
#[validate(anyone)]
pub struct TokenLogin {
    #[transform(lowercase)]
    #[validate(required, email)]
    email: String,
    #[validate(required)]
    password: Password,
    #[validate(required, max_length(255))]
    device_name: String,
    code: Option<Password>,
}

// ✅ The code is checked (and used up) before a token is created
pub async fn issue_token(
    auth: Auth<User>,
    two_factor: TwoFactor<User>,
    Valid(form): Valid<TokenLogin>,
) -> laravel::Result<Json<Value>> {
    let Some(user) = auth.validate(&form.email, &form.password).await? else {
        invalid!(email => "These credentials do not match our records.");
    };
    if user.has_two_factor() {
        let Some(code) = &form.code else {
            return Ok(Json(json!({ "two_factor": true })));
        };
        two_factor.verify(&user, code).await?;
    }
    let token = PersonalAccessToken::create(&user, &form.device_name).await?;

    Ok(Json(json!({ "token": token.plain_text() })))
}
```

`User` has the `two_factor` field and the app marks its challenge page with `#[laravel::auth::page(two_factor_challenge)]`, as the shipped auth skill and the two-factor docs show. `issue_token` sits in `src/routes/api.rs`; give its tokens scopes as `auth-personal-access-token-scopes` shows.

## Why

- **The second factor protects every way in**: the login form, a reset link, and a token for a phone
- **Keep a plain `login` for the moment right after sign-up**, when the account has no second factor yet
- **Review rule**: search for `.login(&`, `.validate(&` and `PersonalAccessToken::create`; each path from a password (or a reset link) to a session or a token goes through `with_two_factor()` or `two_factor.verify`

Reference: `<docs>/two-factor-authentication.md` (Challenging users at login) · `<docs>/passwords.md` (Logging the user in after a reset) · `<docs>/api-authentication.md` (Authenticating mobile apps, Token expiration) · Internal: `auth-personal-access-token-scopes`
