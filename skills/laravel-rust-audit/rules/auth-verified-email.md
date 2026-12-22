---
title: Make Email Verification Actually Gate What It Claims To
impact: HIGH
impactDescription: Stops unverified or reassigned email addresses from passing checks that assume they are verified
tags: laravel-rust, audit, authentication, email-verification, social-login, account-takeover
---

## Make Email Verification Actually Gate What It Claims To

**Impact: HIGH (Stops unverified or reassigned email addresses from passing checks that assume they are verified)**

## Why It Matters

- **The middleware needs the derive**: "If `User` doesn't derive `MustVerifyEmail`, `RequireVerifiedEmail` allows every logged-in user through." The route list shows the middleware, so the gate looks present. An app that marks a `verification_notice` page refuses to start without the derive, and `EmailVerification<User>` does not compile without it, so look for this in apps that use `RequireVerifiedEmail` but have no verification pages
- **Changing the email keeps the old verification**: The docs say to "clear `email_verified_at` in the same update and send a new verification link to the updated address". Otherwise a user changes to an address they do not own and it still counts as verified. A model update writes only the columns that differ from the loaded copy, so `email_verified_at: None` on a user loaded as unverified writes nothing for that column; see the race below the Correct example
- **Social login linking**: Link a provider account to an existing user only by the address `profile.verified_email()` returns; matching on an unverified address lets someone sign in to another person's account. Two more checks from the docs:
  - Before linking an account whose email was never verified, clear its password. "Without that step, an attacker could register with someone else's email and a chosen password, wait for the real owner to sign in with Google, and then sign in using that password"
  - `verified_email` "trusts the provider's `email_verified` claim". On a provider someone else administers, such as a customer's Okta organization, that administrator decides what counts as verified, so link by email only through providers whose administrators you trust
- **How to find it**: Grep for `RequireVerifiedEmail` and check that `User` derives `MustVerifyEmail`. Find every handler that writes `email` and check it also writes `email_verified_at` as `NULL` in the same statement and sends a link. In `social::` callbacks, check which email field is matched against existing users, that an unverified account's password is cleared before linking, and which providers are trusted to link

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

Tested on laravel-rust 0.5.0: with `/billing` behind `Authenticate` and `RequireVerifiedEmail` and no verification pages, a user with `email_verified_at = NULL` got `200`. With a page marked `#[laravel::auth::page(verification_notice)]` and no derive, the first request failed with "derive `MustVerifyEmail` for the user type".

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

With the derive, the same request was redirected (`302`) to the page marked `#[laravel::auth::page(verification_notice)]`. Without a notice page, or for a request that expects JSON, `RequireVerifiedEmail` answers `403` instead. The app must also mark a page `#[laravel::auth::page(verify_email)]` for the links to open; without it, the app refuses to start and names the missing page.

When the email changes (`send_link` mails the user, so `User` needs the `impl From<&User> for Address` that the verification guide shows):

```rust
use laravel::auth::EmailVerification;
use laravel::db;
use laravel::model::update;
use laravel::prelude::*;
use laravel::time::Timestamp;

use crate::models::User;

#[laravel::input]
#[validate(authenticated)]
pub struct UpdateEmail {
    #[transform(lowercase)]
    #[validate(required, email, unique(User::email, ignore = user))]
    pub email: String,
}

// ✅ The new address starts unverified and gets its own link.
// The locked, freshly loaded row lets one model update write both columns.
pub async fn update_email(
    Authenticated(user): Authenticated<User>,
    verification: EmailVerification<User>,
    Valid(form): Valid<UpdateEmail>,
) -> laravel::Result<Redirect> {
    let changed = db::transaction(async |_| {
        let mut row = User::query().lock_for_update().find_or_fail(user.id).await?;
        if row.email == form.email {
            return Ok(None); // nothing changed; a new link comes from the throttled resend route
        }
        update!(row { email: &form.email, email_verified_at: None::<Timestamp> }).await?;
        Ok(Some(row))
    })
    .await?;

    if let Some(user) = changed {
        verification.send_link(&user).await?;
    }

    Ok(Redirect::back())
}
```

`unique(User::email, ignore = user)` turns another account's address into an error on `email` instead of a `500` from the unique index on `users.email`, and skips the user's own row, so submitting the same address stays a no-op (two submissions of the same new address at the same moment can still reach the index). Each change queues an email, so throttle the route as the docs throttle the resend route, with its own bucket: `route.put("/email", update_email).middleware(Throttle::per_minute(6).bucket("email-change"))`. Throttles count per signed-in user.

The docs' `update!(user { email: &form.email, email_verified_at: None })` is not enough when a verification link for the old address is opened while the change runs. `update!` on a model writes only the columns that differ from the loaded copy: if the user was loaded unverified and the link verifies them before the update, `email_verified_at` is not written and the new address stays verified. Loading the row again with `lock_for_update` inside `db::transaction` closes that (open the transaction on the connection the `User` model uses: for a model with its own `connection`, call `db::connection("..")?.transaction(..)`, since only queries on the transaction's connection join it): the fresh copy holds the verification, so the one model update writes the email and `NULL` together, and the `updating` hook and `Updated<User>` listeners still run.

The other order is in the framework: `EmailVerification::verify` checks the link against the email of the user it loaded, then saves `email_verified_at` by ID alone, so a link opened just before the change commits can mark the new address verified. Where verification gates something valuable, mark the `verify_email` page with your own handler built the same way: check the link with `request.has_valid_signature()` (answer `403` when it is `false`) and its `{id}` against the logged-in user, then inside a transaction on the `User` model's connection (`db::transaction` for the default one) load `let mut row = User::query().lock_for_update().find_or_fail(user.id).await?`, compare `{hash}` with the hex SHA-1 of that row's email in Rust (`cargo add sha1 hex`), which is byte-exact whatever the column's collation, answer `403` when they differ, and otherwise, if the row is still unverified, set the timestamp with `update!(row { email_verified_at: laravel::now() })`. Both windows are narrow; report them by what verification protects in the app. SQLite has no `FOR UPDATE` ("SQLite does not support row-level locks"), but since 0.4.0 "Laravel takes the write lock as soon as the transaction begins on a writable SQLite connection", so the second transaction waits as it does on PostgreSQL.

Tested on laravel-rust 0.5.0 on PostgreSQL 18 and on SQLite, with the steps run one after another: a model update on a user loaded as unverified kept a verification that came in between, and a locked reload followed by one model update cleared it. A user loaded before the email changed and then marked verified by ID (the way `verify` saves) ended with the new address verified. Through the handlers: changing a verified address cleared the timestamp, dispatched `Updated<User>` with both columns and queued one link; submitting the same address kept the verification and queued no link; another user's address got an error on `email` and changed nothing (without the `unique` rule it was a `500`); the lock-based verify handler answered `403` to the old address's link and to a link for the address in another case, and verified the new address through a model update. With that throttle, a seventh change in a minute got `429`. With the two transactions run at once, on both databases: a verification that locked the row 150 ms into an email change waited about 450 ms, until the change committed, and then read the new address (an unlocked read returned the old address at once); in the other order, the email change waited for the verification to commit, saw it, and its one model update left the new address unverified.

## Why

- **The gate does what the route list suggests**: Pages behind `RequireVerifiedEmail` are really limited to verified users
- **Verification belongs to an address**: Clearing it in the same statement as the email keeps "verified" tied to the address the user proved they own; the lock-based verify handler closes the `verify` window above

Reference: `<docs>/verification.md` · `<docs>/social-login.md` · Internal: `auth-throttle-login`
