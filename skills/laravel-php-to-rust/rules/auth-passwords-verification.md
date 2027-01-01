---
title: Port Password Resets, Hashing and Email Verification
impact: HIGH
impactDescription: Avoids reset emails that never send, double-hashed passwords, and a verified middleware that lets everyone in
tags: laravel-rust, laravel-php, porting, passwords, hashing, email-verification
---

## Port Password Resets, Hashing and Email Verification

**Impact: HIGH (Avoids reset emails that never send, double-hashed passwords, and a verified middleware that lets everyone in)**

## In Laravel PHP

```php
$status = Password::sendResetLink($request->only('email'));

User::create(['email' => $email, 'password' => Hash::make($request->password)]);

class User extends Authenticatable implements MustVerifyEmail {}
Route::middleware(['auth', 'verified'])->group(/* ... */);
```

## What Changes

- **Resets**: the `Passwords<User>` extractor: `passwords.send_reset_link(&email)` and `passwords.reset(&email, &token, &password)`. "Reset emails are queued", so a queue worker must run, and tokens live in the default cache store, which must not be `memory` on more than one server. `reset` "doesn't log the user in". To sign the user in after a reset, as Breeze and Fortify apps often do with `Auth::login($user)`, call `auth.login(&user).with_two_factor().await?` so a user with two-factor authentication still enters a code (`auth-two-factor-and-password-confirmation`)
- **Recipients**: mail to a user needs `impl From<&User> for Address` in `src/models/user.rs`
- **Hashing is automatic on write**: `create!` and `update!` hash the plain text you pass to a `PasswordHash` field (`Password`, `&str`, `String`). PHP's `Hash::make` returns a string, so a port that passes `hash::make(..)` on as a string hashes it twice. Passing the `PasswordHash` itself is not rehashed, but it is redundant. Declare form fields as `laravel::hash::Password`. `hash::make` and `hash::check` are async
- **Verification needs the derive**: `#[derive(Authenticatable, MustVerifyEmail)]`. "If `User` doesn't derive `MustVerifyEmail`, `RequireVerifiedEmail` allows every logged-in user through." With the derive, the app also needs handlers marked `#[laravel::auth::page(verification_notice)]` and `(verify_email)`, or it refuses to start. PHP sends the first link from a listener on the `Registered` event; here no listener does: call `verification.send_link(&user)` (the `EmailVerification<User>` extractor) in the sign-up handler. Dispatching `laravel::auth::events::Registered` (0.4.0) runs only your own listeners
- **Changing the email**: clear `email_verified_at` in the same update and send a new link. As in PHP, `verify` checks the link against the user it loaded, then writes `email_verified_at` by ID alone (read in the 0.7.0 source), so an email change that commits between those two steps leaves the new address marked verified, and clearing it after `verify` returns is too late. Where that matters, lock the user's row in both handlers. Open each transaction on the connection the `User` model uses (for a model with its own `connection`, `db::connection("..")?.transaction(..)`: only queries on the transaction's connection join it). To change the email, inside that transaction (`db::transaction` when `User` uses the default connection) load the user again with `User::query().lock_for_update().find_or_fail(user.id)` and `update!` that copy: it holds any verification made since the request loaded the user, so one update writes the new email and `NULL` together. To verify, mark the `verify_email` handler yourself instead of calling `verify`: check the link with `laravel::abort_unless(request.has_valid_signature(), 403)?` and its `{id}` against the logged-in user, then in the same kind of transaction load `let mut row = User::query().lock_for_update().find_or_fail(user.id).await?` and compare `{hash}` with the hex SHA-1 of `row.email` in Rust (`cargo add sha1 hex`), which is byte-exact whatever the column's collation. Answer `403` when they differ; otherwise, if the row is unverified, `update!(row { email_verified_at: laravel::now() })`. Model updates keep the `updating` hook and `Updated<User>` event that `verify` runs; `verify` also dispatches `EmailVerified<User>` (0.4.0), so dispatch it yourself after the update if a listener needs it. SQLite has no row locks; the docs suggest retrying contested transactions with `db::transaction_with_attempts`. Tested on laravel-rust 0.7.0 with PostgreSQL 18 (in the `laravel-rust-audit` lab), one step after another: updating the request's copy of a user verified after it was loaded kept the verification, and the locked reload followed by one update cleared it; after an email change, the old address's link got `403` and the user stayed unverified, as did another user's link; the current link verified the user and dispatched `Updated<User>`. With both transactions run at once (from a test app without `refresh_database`, because a test's own transaction holds its single connection), each locked reload waited until the other transaction committed (about 450 ms, for a 600 ms hold that started 150 ms earlier) and then saw its write: a verification read the new address, and an email change saw the verification and its one update left the new address unverified
- **`$user instanceof MustVerifyEmail`** has no runtime check: the derive decides it at compile time, so a prop like `mustVerifyEmail` becomes a constant

## Incorrect

```rust
use laravel::hash::{self, Password};
use laravel::model::create;
use laravel::prelude::*;

use crate::models::User;

#[laravel::input]
#[validate(anyone)]
pub struct Register {
    #[validate(required, max_length(255))]
    pub name: String,
    #[transform(lowercase)]
    #[validate(required, email, unique(User::email))]
    pub email: String,
    #[validate(required, password, confirmed)]
    pub password: Password,
}

// ❌ PHP's Hash::make ported literally, as a string: create! hashes the hash
pub async fn register(Valid(form): Valid<Register>) -> laravel::Result<Redirect> {
    let hashed = hash::make(&form.password).await?;

    create!(User { name: &form.name, email: &form.email, password: hashed.as_str() }).await?;

    Ok(Redirect::to("/login"))
}
```

Tested on laravel-rust 0.7.0: logging in with the registered password failed after this handler, and succeeded after the version below. Passing `hashed` (the `PasswordHash`) instead of `hashed.as_str()` kept the hash as it is: the stored hash matched the plain password, and login signed in as that user.

## Correct

```rust
use laravel::auth::EmailVerification;
use laravel::hash::Password;
use laravel::model::create;
use laravel::prelude::*;

use crate::models::User;

#[laravel::input]
#[validate(anyone)]
pub struct Register {
    #[validate(required, max_length(255))]
    pub name: String,
    #[transform(lowercase)]
    #[validate(required, email, unique(User::email))]
    pub email: String,
    #[validate(required, password, confirmed)]
    pub password: Password,
}

// ✅ Pass the password; create! hashes it once. Then send the first verification link
pub async fn register(verification: EmailVerification<User>, Valid(form): Valid<Register>) -> laravel::Result<Redirect> {
    let user = create!(User { name: &form.name, email: &form.email, password: &form.password }).await?;

    verification.send_link(&user).await?;

    Ok(Redirect::to("/login"))
}
```

## Why

- **One hash**: a twice-hashed password never matches at login; let `create!` do the hashing
- **Verification that verifies**: the derive is what makes `RequireVerifiedEmail` check `email_verified_at`

Reference: `<docs>/passwords.md` (Logging the user in after a reset) · `<docs>/hashing.md` · `<docs>/verification.md` · `<docs>/authentication.md` (Events) · `<docs>/mail.md` (Recipients) · Internal: `auth-guards-and-login`, `auth-two-factor-and-password-confirmation`, `async-jobs-and-queues`
