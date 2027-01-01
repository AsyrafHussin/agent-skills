---
title: Ask Enrolled Users for Their Code on Every Sign-In, and Confirm the Password Before Security Settings
impact: HIGH
impactDescription: Stops a password or a reset link alone from signing in a user who enabled two-factor authentication, and stops a borrowed session from turning it off
tags: laravel-rust, audit, authentication, two-factor, password-confirmation, account-takeover
---

## Ask Enrolled Users for Their Code on Every Sign-In, and Confirm the Password Before Security Settings

**Impact: HIGH (Stops a password or a reset link alone from signing in a user who enabled two-factor authentication, and stops a borrowed session from turning it off)**

## Why It Matters

- **`login` skips the code**: since 0.6.0, `attempt` sends a user who enabled two-factor authentication to the challenge page, but "Calling `login` directly signs the user in immediately." A handler that calls `validate` and then `auth.login(&user)`, or logs the user in after a password reset, lets the password or the reset link alone sign in. The docs' version is `auth.login(&user).with_two_factor().await?`. A reset link is the case two-factor authentication is there for: whoever reads the user's email can open it
- **Token endpoints skip it too**: an API login that issues a personal access token after `validate` must check `code` itself, as the API authentication guide does with `two_factor.verify(&user, code)`. Otherwise the token is a way in without the code (`auth-throttle-login` shows both versions)
- **Security settings open to any holder of the session**: `TwoFactor::disable` asks for nothing itself. Without `RequirePassword` on the settings routes, someone using a session that is not theirs (a shared computer left signed in, a stolen cookie) can turn two-factor authentication off, which also signs the owner out of their other sessions, read the recovery codes, or enroll their own authenticator. The docs name what to protect: "viewing recovery codes, updating billing settings, or deleting their account". Changing the email and creating API tokens belong on that list too
- **The confirmation form must be limited**: `confirm_password` counts nothing, so the `POST /confirm-password` route needs its own `Throttle` (`auth-throttle-login`). Keep the form outside the `RequirePassword` group, as the docs do
- **Social login**: the docs' callback calls `auth.login(&user)`, so a provider sign-in never asks for the app's code. That is a product decision, not a bug: report it as **Hardening** unless the app promises a code on every sign-in, and say which providers can sign in
- **Not findings**: `login` right after registration (a new user has not enrolled), the challenge itself (five code attempts per minute per account, each code used once), and `acting_as` in tests. The `two_factor` field holds an `Encrypted<TwoFactorCredentials>`, which `#[model]` refuses to serialize, so it cannot reach a page through `props! { user }`
- **How to find it**: Grep `src/` for `auth.login(` and check each call that follows a password check, a reset or a link for `.with_two_factor()`. Grep for `PersonalAccessToken::create` and check the code handling around it. Grep `src/routes/` for the handlers that take `TwoFactor<` (enable, confirm, disable, recovery codes), change the email, create tokens or delete the account, and check each route for `RequirePassword`. `route:list --json` shows it as middleware

## Incorrect

```rust
use laravel::auth::{Auth, Passwords};
use laravel::hash::Password;
use laravel::prelude::*;

use crate::http::handlers::dashboard;
use crate::models::User;

#[laravel::input]
#[validate(anyone)]
pub struct ResetPassword {
    #[validate(required)]
    pub token: String,
    #[transform(lowercase)]
    #[validate(required, email)]
    pub email: String,
    #[validate(required, password, confirmed)]
    pub password: Password,
}

// ❌ login() signs in without the code: the reset link alone gets past two-factor authentication
pub async fn reset_password(
    passwords: Passwords<User>,
    auth: Auth<User>,
    Valid(form): Valid<ResetPassword>,
) -> laravel::Result<Redirect> {
    let user = passwords.reset(&form.email, &form.token, &form.password).await?;

    auth.login(&user).await?;

    Ok(redirect!(dashboard::show))
}
```

```rust
// src/routes/web.rs
use laravel::auth::Authenticate;
use laravel::prelude::*;

use crate::http::handlers::two_factor;

// ❌ Signed in is enough to turn two-factor authentication off or read the recovery codes
pub fn routes(route: &mut Router) {
    route.middleware(Authenticate).group(|route| {
        route.get("/settings/two-factor", two_factor::show);
        route.post("/settings/two-factor", two_factor::enable);
        route.post("/settings/two-factor/confirm", two_factor::confirm);
        route.post("/settings/two-factor/recovery-codes", two_factor::regenerate_recovery_codes);
        route.delete("/settings/two-factor", two_factor::disable);
    });
}
```

Tested on laravel-rust 0.7.0: a user with two-factor authentication enabled who reset their password through this handler was signed in without a code. With those routes, a signed-in session that never confirmed the password got the recovery codes from `GET /settings/two-factor` and turned two-factor authentication off with `DELETE /settings/two-factor`.

## Correct

```rust
use laravel::auth::{Auth, Passwords};
use laravel::hash::Password;
use laravel::prelude::*;

use crate::http::handlers::dashboard;
use crate::models::User;

#[laravel::input]
#[validate(anyone)]
pub struct ResetPassword {
    #[validate(required)]
    pub token: String,
    #[transform(lowercase)]
    #[validate(required, email)]
    pub email: String,
    #[validate(required, password, confirmed)]
    pub password: Password,
}

// ✅ An enrolled user goes to the challenge page and stays a guest until the code matches
pub async fn reset_password(
    passwords: Passwords<User>,
    auth: Auth<User>,
    Valid(form): Valid<ResetPassword>,
) -> laravel::Result<Redirect> {
    let user = passwords.reset(&form.email, &form.token, &form.password).await?;

    auth.login(&user).with_two_factor().await?;

    Ok(redirect!(dashboard::show))
}
```

```rust
// src/routes/web.rs
use laravel::auth::{Authenticate, RequirePassword};
use laravel::http::middleware::Throttle;
use laravel::prelude::*;

use crate::http::handlers::{password, two_factor};

// ✅ The confirmation form is outside the group and limited; the settings need a recent confirmation
pub fn routes(route: &mut Router) {
    route.middleware(Authenticate).group(|route| {
        route.get("/confirm-password", password::show);
        route
            .post("/confirm-password", password::confirm)
            .middleware(Throttle::per_minute(5).bucket("confirm-password"));

        route.middleware(RequirePassword::default()).group(|route| {
            route.get("/settings/two-factor", two_factor::show);
            route.post("/settings/two-factor", two_factor::enable);
            route.post("/settings/two-factor/confirm", two_factor::confirm);
            route.post("/settings/two-factor/recovery-codes", two_factor::regenerate_recovery_codes);
            route.delete("/settings/two-factor", two_factor::disable);
        });
    });
}
```

The handlers are the two-factor guide's. `password::show` is marked `#[laravel::auth::page(confirm_password)]` and `password::confirm` calls `auth.confirm_password(&form.password)`, as in the authentication guide's Password confirmation section.

Tested on laravel-rust 0.7.0: the same reset redirected to `/two-factor-challenge` and left the user a guest; the current code then signed them in. The unconfirmed session was redirected to `/confirm-password` from both settings routes and two-factor authentication stayed on; a JSON request got `423`. After `POST /confirm-password` with the right password, the settings page answered `200`. A sixth wrong password in a minute got `429`.

## Why

- **The code is asked for wherever the password is**: `attempt`, `with_two_factor()` and `two_factor.verify` all send the user through the same challenge, with its own limit and single-use codes
- **A session is not the owner**: `RequirePassword` asks for the password again before anything that weakens the account, for three hours by default (`RequirePassword::within(15.minutes())` for a shorter window)
- **Severity**: a reset or token route that skips the code defeats two-factor authentication for every enrolled user: High. Security settings without `RequirePassword` need a session first, so grade them by how the app's sessions could be borrowed (Medium for most apps)

Reference: `<docs>/two-factor-authentication.md` (Challenging users at login, Managing two-factor authentication) · `<docs>/authentication.md` (Password confirmation, Handling a failed login yourself) · `<docs>/passwords.md` (Logging the user in after a reset) · `<docs>/api-authentication.md` (Authenticating mobile apps) · `<docs>/social-login.md` · Internal: `auth-throttle-login`, `auth-personal-access-tokens`
