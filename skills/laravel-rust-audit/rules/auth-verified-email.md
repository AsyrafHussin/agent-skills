---
title: Make Email Verification Actually Gate What It Claims To
impact: HIGH
impactDescription: Stops unverified or reassigned email addresses from passing checks that assume they are verified
tags: laravel-rust, audit, authentication, email-verification, social-login, account-takeover
---

## Make Email Verification Actually Gate What It Claims To

**Impact: HIGH (Stops unverified or reassigned email addresses from passing checks that assume they are verified)**

## Why It Matters

- **The middleware needs the derive**: "If `User` doesn't derive `MustVerifyEmail`, `RequireVerifiedEmail` allows every logged-in user through." The route list shows the middleware, so the gate looks present
- **Changing the email keeps the old verification**: The docs say to "clear `email_verified_at` in the same update and send a new verification link to the updated address". Otherwise a user changes to an address they do not own and it still counts as verified
- **Social login linking**: Link a provider account to an existing user only by the address `profile.verified_email()` returns; matching on an unverified address lets someone sign in to another person's account. Two more checks from the docs:
  - Before linking an account whose email was never verified, clear its password. "Without that step, an attacker could register with someone else's email and a chosen password, wait for the real owner to sign in with Google, and then sign in using that password"
  - `verified_email` "trusts the provider's `email_verified` claim". On a provider someone else administers, such as a customer's Okta organization, that administrator decides what counts as verified, so link by email only through providers whose administrators you trust
- **How to find it**: Grep for `RequireVerifiedEmail` and check that `User` derives `MustVerifyEmail`. Find every handler that writes `email` and check it also sets `email_verified_at: None` and sends a link. In `social::` callbacks, check which email field is matched against existing users, that an unverified account's password is cleared before linking, and which providers are trusted to link

## Incorrect

```rust
use laravel::auth::{Authenticatable, RememberToken};
use laravel::hash::PasswordHash;
use laravel::model::model;
use laravel::time::Timestamp;

// ❌ No MustVerifyEmail: RequireVerifiedEmail lets unverified users through
#[model]
#[derive(Authenticatable)]
pub struct User {
    pub id: i64,
    pub name: String,
    pub email: String,
    pub email_verified_at: Option<Timestamp>,
    #[serde(skip)]
    pub password: PasswordHash,
    #[serde(skip)]
    pub remember_token: Option<RememberToken>,
    pub created_at: Timestamp,
    pub updated_at: Timestamp,
}
```

Tested on laravel-rust 0.1.4: with `/billing` behind `Authenticate` and `RequireVerifiedEmail`, a user with `email_verified_at = NULL` got `200`.

## Correct

```rust
use laravel::auth::{Authenticatable, MustVerifyEmail, RememberToken};
use laravel::hash::PasswordHash;
use laravel::model::model;
use laravel::time::Timestamp;

// ✅ The derive makes RequireVerifiedEmail check email_verified_at
#[model]
#[derive(Authenticatable, MustVerifyEmail)]
pub struct User {
    pub id: i64,
    pub name: String,
    pub email: String,
    pub email_verified_at: Option<Timestamp>,
    #[serde(skip)]
    pub password: PasswordHash,
    #[serde(skip)]
    pub remember_token: Option<RememberToken>,
    pub created_at: Timestamp,
    pub updated_at: Timestamp,
}
```

With the derive, the same request was redirected (`302`). The app also needs the two pages marked `#[laravel::auth::page(verification_notice)]` and `#[laravel::auth::page(verify_email)]`; without them, it refuses to start and names the missing page.

When the email changes (`send_link` mails the user, so `User` needs the `impl From<&User> for Address` that the verification guide shows):

```rust
use laravel::auth::EmailVerification;
use laravel::model::update;
use laravel::prelude::*;

use crate::models::User;

#[laravel::input]
#[validate(authenticated)]
pub struct UpdateEmail {
    #[transform(lowercase)]
    #[validate(required, email)]
    pub email: String,
}

// ✅ The new address starts unverified and gets its own link
pub async fn update_email(
    Authenticated(mut user): Authenticated<User>,
    verification: EmailVerification<User>,
    Valid(form): Valid<UpdateEmail>,
) -> laravel::Result<Redirect> {
    update!(user { email: &form.email, email_verified_at: None }).await?;

    verification.send_link(&user).await?;

    Ok(Redirect::back())
}
```

## Why

- **The gate does what the route list suggests**: Pages behind `RequireVerifiedEmail` are really limited to verified users
- **Verification belongs to an address**: Clearing it on change keeps "verified" tied to the address the user proved they own

Reference: `<docs>/verification.md` · `<docs>/social-login.md` · Internal: `auth-throttle-login`
