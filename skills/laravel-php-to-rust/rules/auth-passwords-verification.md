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

- **Resets**: the `Passwords<User>` extractor: `passwords.send_reset_link(&email)` and `passwords.reset(&email, &token, &password)`. "Reset emails are queued", so a queue worker must run, and tokens live in the default cache store, which must not be `memory` on more than one server. `reset` "doesn't log the user in"
- **Recipients**: mail to a user needs `impl From<&User> for Address` in `src/models/user.rs`
- **Hashing is automatic on write**: `create!` and `update!` hash the plain text you pass to a `PasswordHash` field (`Password`, `&str`, `String`). PHP's `Hash::make` returns a string, so a port that passes `hash::make(..)` on as a string hashes it twice. Passing the `PasswordHash` itself is not rehashed, but it is redundant. Declare form fields as `laravel::hash::Password`. `hash::make` and `hash::check` are async
- **Verification needs the derive**: `#[derive(Authenticatable, MustVerifyEmail)]`. "If `User` doesn't derive `MustVerifyEmail`, `RequireVerifiedEmail` allows every logged-in user through." With the derive, the app also needs handlers marked `#[laravel::auth::page(verification_notice)]` and `(verify_email)`, or it refuses to start
- **Changing the email**: clear `email_verified_at` in the same update and send a new link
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
    #[validate(required, confirmed)]
    pub password: Password,
}

// ❌ PHP's Hash::make ported literally, as a string: create! hashes the hash
pub async fn register(Valid(form): Valid<Register>) -> laravel::Result<Redirect> {
    let hashed = hash::make(&form.password).await?;

    create!(User { name: &form.name, email: &form.email, password: hashed.as_str() }).await?;

    Ok(Redirect::to("/login"))
}
```

Tested on laravel-rust 0.1.4: logging in with the registered password failed after this handler, and succeeded after the version below. Passing `hashed` (the `PasswordHash`) instead of `hashed.as_str()` also logged in: the hash is kept as it is.

## Correct

```rust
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
    #[validate(required, confirmed)]
    pub password: Password,
}

// ✅ Pass the password; create! hashes it once
pub async fn register(Valid(form): Valid<Register>) -> laravel::Result<Redirect> {
    create!(User { name: &form.name, email: &form.email, password: &form.password }).await?;

    Ok(Redirect::to("/login"))
}
```

## Why

- **One hash**: a twice-hashed password never matches at login; let `create!` do the hashing
- **Verification that verifies**: the derive is what makes `RequireVerifiedEmail` check `email_verified_at`

Reference: `<docs>/passwords.md` · `<docs>/hashing.md` · `<docs>/verification.md` · `<docs>/mail.md` (Recipients) · Internal: `auth-guards-and-login`, `async-jobs-and-queues`
