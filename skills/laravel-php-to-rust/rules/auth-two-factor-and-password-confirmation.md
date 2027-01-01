---
title: Port Fortify's Two-Factor Login and password.confirm to the Built-In Flows
impact: HIGH
impactDescription: Stops custom logins that skip the second factor, users whose Fortify two-factor setup silently stops applying, and security settings open to any holder of a session
tags: laravel-rust, laravel-php, porting, fortify, two-factor, 2fa, password-confirmation
---

## Port Fortify's Two-Factor Login and password.confirm to the Built-In Flows

**Impact: HIGH (Stops custom logins that skip the second factor, users whose Fortify two-factor setup silently stops applying, and security settings open to any holder of a session)**

## In Laravel PHP

```php
// app/Providers/FortifyServiceProvider.php: Fortify still asks for the code after this
Fortify::authenticateUsing(function (Request $request) {
    $user = User::where('email', $request->email)->first();

    if ($user && ! $user->banned && Hash::check($request->password, $user->password)) {
        return $user;
    }
});

// app/Models/User.php: two_factor_secret, two_factor_recovery_codes, two_factor_confirmed_at
class User extends Authenticatable
{
    use TwoFactorAuthenticatable;
}

// routes/web.php
Route::delete('/settings/two-factor', [TwoFactorController::class, 'destroy'])
    ->middleware(['auth', 'password.confirm']);
```

## What Changes

| Laravel PHP (Fortify) | Laravel for Rust |
|---|---|
| `TwoFactorAuthenticatable` and its three columns | one nullable `two_factor` text column and a `#[serde(skip)] pub two_factor: Option<Encrypted<TwoFactorCredentials>>` field |
| Fortify's login pipeline sending enrolled users to the challenge | `auth.attempt(..)` does it: a form goes to the page marked `#[laravel::auth::page(two_factor_challenge)]`, JSON gets `{"two_factor": true}` |
| `TwoFactorAuthenticatedSessionController` | a handler that calls `two_factor.challenge(&form.code)` with `TwoFactor<User>` |
| `Fortify::authenticateUsing(...)` | `auth.validate(..)`, your own checks, then `auth.login(&user).with_two_factor()` |
| Enable, confirm, recovery codes, disable | `two_factor.enable()`, `pending()`, `confirm(&code)`, `regenerate_recovery_codes()`, `disable()` |
| The `password.confirm` middleware (`password_timeout`, three hours) | `RequirePassword::default()` (three hours), or `RequirePassword::within(15.minutes())` |
| `ConfirmablePasswordController` | a page marked `#[laravel::auth::page(confirm_password)]` and a handler that calls `auth.confirm_password(&password)` |
| `Auth::logoutOtherDevices($password)` | `auth.logout_other_devices(&password)` |

- **Built in since 0.6.0**: the two-factor guide covers the column, the challenge page and the settings routes. The login handler from `auth-guards-and-login` stays the same, because `attempt` asks for the code itself
- **A custom login skips the code unless you ask for it**: Fortify applied its two-factor step after `authenticateUsing`. Here "Calling `login` directly signs the user in immediately." Use `auth.login(&user).with_two_factor().await?` in a login of your own and after a password reset. A mobile login that issues a token has no session, so it calls `two_factor.verify(&user, code)` before `PersonalAccessToken::create`, as the API guide shows (`auth-api-tokens`)
- **Fortify's secrets do not carry over**: Laravel for Rust reads only its own `two_factor` column, and the docs have no import from Fortify's columns. A user who confirmed two-factor authentication in the PHP app has `has_two_factor()` false after the port and signs in with the password alone. Before the switch, list them (`two_factor_confirmed_at` is not null), tell them, and ask them to set it up again; decide what to do for accounts that must not be reachable with a password alone until they have
- **The user type needs a challenge page**: once `User` has the `two_factor` field, an app without a page marked `two_factor_challenge` refuses requests and names the missing page. Codes have their own limit: "Laravel limits each account to five code attempts per minute, even if the user starts a new login"
- **`RequirePassword` is `password.confirm`**: a user who has not confirmed recently is redirected to the `confirm_password` page, and JSON requests get `423`. Keep the confirmation routes outside the protected group. `confirm_password` does not count wrong passwords, so give its `POST` route a limit, as the docs do with `Throttle::per_minute(5)`. In tests, `.acting_as(&user).password_confirmed()` skips the form
- **Protect the two-factor settings**: put the settings routes behind `RequirePassword`; `two_factor.disable()` asks for nothing itself

## Incorrect

```rust
use laravel::auth::Auth;
use laravel::hash::Password;
use laravel::prelude::*;
use laravel::validation::invalid;

use crate::http::handlers::dashboard;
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

// ❌ Ports Fortify::authenticateUsing, then signs the user in at once: no code is asked for
pub async fn login(auth: Auth<User>, form: Valid<Login>) -> laravel::Result<Redirect> {
    let Some(user) = auth.validate(&form.email, &form.password).await? else {
        invalid!(email => "These credentials do not match our records.");
    };
    if user.banned {
        invalid!(email => "These credentials do not match our records.");
    }
    auth.login(&user).await?;

    Ok(Redirect::intended(dashboard::show, ()))
}
```

Tested on laravel-rust 0.7.0: for a user with two-factor authentication, this login redirected to `/dashboard` and the session was signed in with the password alone.

## Correct

```rust
use laravel::auth::Auth;
use laravel::hash::Password;
use laravel::prelude::*;
use laravel::validation::invalid;

use crate::http::handlers::dashboard;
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

// ✅ Same checks; an enrolled user is sent to the challenge page and stays a guest
pub async fn login(auth: Auth<User>, form: Valid<Login>) -> laravel::Result<Redirect> {
    let Some(user) = auth.validate(&form.email, &form.password).await? else {
        invalid!(email => "These credentials do not match our records.");
    };
    if user.banned {
        invalid!(email => "These credentials do not match our records.");
    }
    auth.login(&user).with_two_factor().await?;

    Ok(Redirect::intended(dashboard::show, ()))
}
```

And the settings routes, with the confirmation form outside the protected group:

```rust
use laravel::auth::{Authenticate, RequirePassword};
use laravel::http::middleware::Throttle;
use laravel::prelude::*;

use crate::http::handlers::{password, two_factor};

// ✅ password.confirm becomes RequirePassword; the confirm form has its own limit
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
            route.delete("/settings/two-factor", two_factor::disable);
        });
    });
}
```

Tested on laravel-rust 0.7.0: with this login, a form post redirected to `/two-factor-challenge` and the session stayed a guest, a JSON post got `{"two_factor": true}`, a wrong code got `422` and the current code signed the user in; a user without two-factor authentication was signed in at once, and a banned user got `422` and stayed a guest. With the `two_factor` field and no `two_factor_challenge` page, the first request failed and named the missing page. Behind `RequirePassword`, a JSON `DELETE /settings/two-factor` got `423` and left two-factor authentication on, and after `password_confirmed()` it turned it off. With the throttle, the sixth wrong password to `/confirm-password` in a minute got `429`. Converting Fortify's columns was not tested: the docs describe no way to do it.

## Why

- **The second factor stays on every way in**: password login, a custom login, a reset and a mobile token
- **A stolen session cannot turn it off** without the password

Reference: `<docs>/two-factor-authentication.md` (Challenging users at login, Managing two-factor authentication, Testing) · `<docs>/authentication.md` (Password confirmation, Handling a failed login yourself, Logging out other devices) · `<docs>/passwords.md` (Logging the user in after a reset) · `<docs>/api-authentication.md` (Authenticating mobile apps) · Internal: `auth-guards-and-login`, `auth-api-tokens`, `auth-passwords-verification`, `laravel-rust-audit` (rule auth-two-factor-and-password-confirmation)
