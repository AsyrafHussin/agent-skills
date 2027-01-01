---
title: Keep Password Checks Behind the Built-In Limit, and Limit Registration, Reset and Verification
impact: HIGH
impactDescription: Stops unlimited password guessing, mass sign-ups and floods of reset emails
tags: laravel-rust, audit, authentication, rate-limiting, brute-force, race-condition
---

## Keep Password Checks Behind the Built-In Limit, and Limit Registration, Reset and Verification

**Impact: HIGH (Stops unlimited password guessing, mass sign-ups and floods of reset emails)**

## Why It Matters

- **Logins are limited by default (0.6.0 and later)**: "`attempt` and `validate` allow five attempts per minute for each login" from the same client network. Laravel counts each attempt before it checks the password and clears the count when the password matches, so a burst of parallel requests cannot pass the limit. A login handler without `.throttle(..)` is not a finding on 0.6.0 and later. On 0.5.x and earlier nothing was counted unless the handler called `.throttle(..)`, so read the version in `Cargo.lock` first
- **A password checked another way counts nothing**: a login or token endpoint that loads the user and calls `hash::check` itself skips the limit, and also the two-factor check (`auth-two-factor-and-password-confirmation`). The hashing guide says to use `attempt` instead: "It checks the password for you, and takes as long to fail whether or not the account exists". A hand-written check returns sooner for an email with no account, so it also tells an attacker which emails have one
- **Limits that are too loose**: `.throttle(Limit::per_minute(1000))` is a limit in name only. Each limit also has its own counter ("Different limits count attempts separately", in the source of `throttle`), so a web form with `.throttle(Limit::per_minute(3))` and an API route that calls `validate` give the same email and network eight guesses a minute, not three
- **Old code to remove, not report**: apps written for 0.5 or earlier may still count attempts with `rate_limit::attempt` or `check` and `hit`. The upgrade guide says: "If you count attempts yourself with `rate_limit::attempt`, remove that code." On 0.6.0 and later the built-in limit still applies, so this is cleanup, not a finding
- **Other endpoints**: nothing limits registration, password reset links, verification emails or the password confirmation form for you:
  - A registration route without a limit accepts any number of accounts from one client
  - `send_reset_link` skips a second email to the same address within 60 seconds, but the check is not atomic, and nothing stops one client from requesting links for many addresses. Tested on laravel-rust 0.7.0 with the database cache store: ten requests for one address sent at the same moment queued ten emails
  - `auth.confirm_password` counts nothing, which is why the docs put `Throttle::per_minute(5)` on the `POST /confirm-password` route. Without it, anyone holding a signed-in session can guess the password without limit. Tested on laravel-rust 0.7.0: twelve wrong passwords in a row all got the validation error, and none got `429`
  - Two-factor codes are limited for you: "Laravel limits each account to five code attempts per minute, even if the user starts a new login"
- **The limit must also hold in production**:
  - Counters live in the default cache store. The docs say the memory store "is local to a single process and resets on restart"; use the database or Redis store in production
  - Behind a load balancer the app does not trust, the client's address is the load balancer's for everyone. A key of email and client network then becomes a key of email alone, so anyone can lock any user out by failing on purpose (see `config-trusted-proxies`)
- **IPv6**: the built-in limit and guest `Throttle` limits count an IPv6 `/64` network together and IPv4 per address. A key you build yourself from `request().ip()` gives every IPv6 address its own count, so a client holding a `/64` rotates through addresses and never reaches the limit. The 0.5.0 upgrade guide says: "If you build your own rate limit keys from `request.ip()`, use `request.ip_network()` to get the same behavior."
- **How to find it**: Grep for `hash::check`, `check_password`, `find_for_login` and `PersonalAccessToken::create`, and read every handler that checks a password or issues a token. Grep `.throttle(` for the limits set, and the keys passed to `rate_limit::` and `.by(..)` for `ip()`. Check the registration, reset link, verification resend and `/confirm-password` routes for `Throttle` middleware. Check `CACHE_STORE` in production

## Incorrect

```rust
use laravel::auth::PersonalAccessToken;
use laravel::hash::{self, Password};
use laravel::prelude::*;
use laravel::validation::invalid;
use serde_json::{Value, json};

use crate::models::User;

#[laravel::input]
#[validate(anyone)]
pub struct TokenLogin {
    #[transform(lowercase)]
    #[validate(required, email)]
    pub email: String,
    #[validate(required)]
    pub password: Password,
    #[validate(required, max_length(255))]
    pub device_name: String,
}

// ❌ Checks the hash itself: no login limit and no two-factor code
pub async fn store(form: Valid<TokenLogin>) -> laravel::Result<Json<Value>> {
    let Some(user) = User::first_where(User::email.eq(&form.email)).await? else {
        invalid!(email => "These credentials do not match our records.");
    };

    if !hash::check(&form.password, &user.password).await {
        invalid!(email => "These credentials do not match our records.");
    }

    let token = PersonalAccessToken::create(&user, &form.device_name).await?;

    Ok(Json(json!({ "token": token.plain_text() })))
}
```

Tested on laravel-rust 0.7.0: twelve wrong passwords in a row each got `422`, and the right password then got a token. A user with two-factor authentication enabled got a token without a code.

## Correct

```rust
use laravel::auth::{Auth, PersonalAccessToken, TwoFactor};
use laravel::hash::Password;
use laravel::prelude::*;
use laravel::validation::invalid;
use serde_json::{Value, json};

use crate::models::User;

#[laravel::input]
#[validate(anyone)]
pub struct TokenLogin {
    #[transform(lowercase)]
    #[validate(required, email)]
    pub email: String,
    #[validate(required)]
    pub password: Password,
    #[validate(required, max_length(255))]
    pub device_name: String,
    pub code: Option<Password>,
}

// ✅ validate counts each try per email and client network; enrolled users also need a code
pub async fn store(
    auth: Auth<User>,
    two_factor: TwoFactor<User>,
    form: Valid<TokenLogin>,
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

This is the API authentication guide's mobile login, on a `POST /api/tokens` route outside `Authenticate`. Tested on laravel-rust 0.7.0: five wrong passwords got `422`, and the sixth try got `429` even with the right password. Of ten wrong passwords sent at the same moment, five got `422` and five got `429`. From another IPv4 address, the right password still got a token. After five failures from one IPv6 address, the right password from another address in the same `/64` got `429`, and from an address in another `/64` it got a token. An enrolled user without `code` got `{"two_factor": true}`, a wrong code `422`, and the current code a token.

The same limit applies to `auth.attempt` on the web login form: a throttled browser goes back to the form with "Too many login attempts. Please try again in 12 seconds." on `email` (the seconds vary), and a JSON client gets `429`. Tested on laravel-rust 0.7.0: the sixth try from a form redirected back with that error, and the sixth as JSON got `429`. With `.throttle(Limit::per_minute(3))` on the web form, three failures there still left five tries for the same email and network through `validate`.

For registration and reset links, a route-level `Throttle::per_minute(..)` is usually enough, since every request should count. For guests it counts by client address, and "IPv6 addresses on the same `/64` network share a limit". Give each route its own `.bucket("..")`: routes "configured with the same limit share a counter per client", so a burst of registrations would also use up that client's reset-link quota.

## Why

- **A real ceiling**: the built-in limit counts each attempt before the password check, so parallel requests cannot all slip past it, and the count clears when the password matches
- **No shortcut around it**: every password check goes through `attempt` or `validate`, so the limit, the even timing and the two-factor challenge cover every login and token route
- **Per email and client network**: "Laravel counts attempts by IPv4 address or IPv6 `/64` network", so an attacker failing from their own network cannot lock the real user out, and rotating addresses inside one IPv6 `/64` does not reset the count. It does not stop guessing one account from many networks; add a second, per-email limit when that matters

Reference: `<docs>/authentication.md` (Throttling login attempts, Password confirmation) · `<docs>/api-authentication.md` (Authenticating mobile apps) · `<docs>/hashing.md` (Verifying that a password matches a hash) · `<docs>/rate-limiting.md` (Cache configuration, How requests are counted) · `<docs>/passwords.md` · `<docs>/middleware.md` (Trusting proxies) · `<docs>/upgrade.md` (v0.6.0, v0.5.0) · Internal: `auth-two-factor-and-password-confirmation`, `config-trusted-proxies`
