---
title: Throttle Login, Registration, Password Reset and Verification
impact: HIGH
impactDescription: Stops unlimited password guessing, mass sign-ups and floods of reset emails
tags: laravel-rust, audit, authentication, rate-limiting, brute-force, race-condition
---

## Throttle Login, Registration, Password Reset and Verification

**Impact: HIGH (Stops unlimited password guessing, mass sign-ups and floods of reset emails)**

## Why It Matters

- **No limit by default**: New apps leave login, registration and logout routes to you. `auth.attempt` counts nothing unless you call `.throttle(..)` on it (0.4.0 and later), and `auth.validate` plus `auth.login` never does. A login handler written from the basic example has no limit at all
- **Check-then-hit is not a ceiling**: Login handlers written from the 0.3 rate limiting guide call `rate_limit::check`, then `hit` after a failure. Each request checks before any failure is counted, so a burst of parallel requests all pass. The 0.4 guide keeps that pattern only for limits a valid request must not reset, such as coupon codes. `.throttle(..)` and `rate_limit::attempt` count each attempt before the password check
- **Other endpoints**: A registration route without a limit accepts any number of accounts from one client. `send_reset_link` skips a second email to the same address within 60 seconds, but the check is not atomic, and nothing stops one client from requesting links for many addresses. Tested on laravel-rust 0.4.0 with the database cache store: ten requests for one address sent at the same moment queued ten emails
- **The limit must also hold in production**:
  - Counters live in the default cache store. The docs say the memory store "is local to a single process and resets on restart"; use the database or Redis store in production
  - Behind a load balancer the app does not trust, `request().ip()` is the load balancer's address for everyone. A key of email and IP then becomes a key of email alone, so anyone can lock any user out by failing on purpose (see `config-trusted-proxies`)
- **How to find it**: Grep for `auth.attempt`, `auth.validate`, `#[laravel::auth::page(`, `send_reset_link` and the registration handler. Check each for `.throttle(`, `rate_limit::attempt` or `check` / `hit`, or `Throttle` middleware on its route or group. Check `CACHE_STORE` in production

## Incorrect

```rust
use laravel::auth::Auth;
use laravel::hash::Password;
use laravel::prelude::*;

use crate::models::User;

#[laravel::input]
#[validate(anyone)]
pub struct Login {
    #[transform(lowercase)]
    #[validate(required, email)]
    pub email: String,
    #[validate(required)]
    pub password: Password,
}

// ❌ No limit: every wrong password costs the attacker nothing
pub async fn login(auth: Auth<User>, form: Valid<Login>) -> laravel::Result<Redirect> {
    auth.attempt(&form.email, &form.password).await?;

    Ok(Redirect::to("/"))
}
```

Tested on laravel-rust 0.4.0: eight wrong passwords in a row each got the normal `302` back to the form. With the `check` / `hit` version and a limit of five per minute, ten wrong passwords sent at the same moment all got `302`.

## Correct

```rust
use laravel::auth::Auth;
use laravel::hash::Password;
use laravel::prelude::*;
use laravel::rate_limit::Limit;

use crate::models::User;

#[laravel::input]
#[validate(anyone)]
pub struct Login {
    #[transform(lowercase)]
    #[validate(required, email)]
    pub email: String,
    #[validate(required)]
    pub password: Password,
}

// ✅ Counted before the password check, per email and IP, and cleared on success
pub async fn login(auth: Auth<User>, form: Valid<Login>) -> laravel::Result<Redirect> {
    auth.attempt(&form.email, &form.password)
        .throttle(Limit::per_minute(5))
        .await?;

    Ok(Redirect::to("/"))
}
```

Tested on laravel-rust 0.4.0: of ten wrong passwords sent at the same moment as JSON, five got the usual credentials error and five got `422` with "Too many login attempts. Please try again in 12 seconds." on `email`; sent as a form, all ten got `302`. After four failures the right password signed in and cleared the count. With one IP throttled, the user still signed in from another IP.

The throttled attempt is a validation error, not a `429`. For a `429`, call `rate_limit::attempt(&key, limit).await??` before `auth.attempt` and `rate_limit::clear(&key)` after it, as the rate limiting guide's "Clearing attempts" section shows; tested the same way, five got `302` and five got `429`.

For registration and reset links, a route-level `Throttle::per_minute(..)` is usually enough, since every request should count. Give each route its own `.bucket("..")`: routes "configured with the same limit share a counter per client", so a burst of registrations would also use up that client's reset-link quota.

## Why

- **A real ceiling**: "Laravel counts each attempt before checking the password", so parallel requests cannot all slip past the check
- **Successful logins do not pile up**: the count is cleared when the user logs in
- **Per email and IP**: An attacker failing from their own IP cannot lock the real user out. It does not stop guessing one account from many IPs; add a second, per-email limit when that matters

Reference: `<docs>/authentication.md` (Throttling login attempts) · `<docs>/rate-limiting.md` (Clearing attempts) · `<docs>/passwords.md` · `<docs>/middleware.md` (Trusting proxies) · Internal: `config-trusted-proxies`
