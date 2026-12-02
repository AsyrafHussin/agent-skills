---
title: Port the Auth Facade to Auth, Authenticated and Marked Pages
impact: HIGH
impactDescription: Avoids login code that expects a boolean, guards that cannot exist, and guest redirects that go nowhere
tags: laravel-rust, laravel-php, porting, authentication, login, guards, sessions
---

## Port the Auth Facade to Auth, Authenticated and Marked Pages

**Impact: HIGH (Avoids login code that expects a boolean, guards that cannot exist, and guest redirects that go nowhere)**

## In Laravel PHP

```php
public function store(LoginRequest $request)
{
    if (! Auth::attempt($request->only('email', 'password'), $request->boolean('remember'))) {
        return back()->withErrors(['email' => 'These credentials do not match our records.']);
    }

    $request->session()->regenerate();

    return redirect()->intended(route('dashboard'));
}

// config/auth.php: guards 'web' and 'admin', providers 'users' and 'admins'
```

## What Changes

- **No facade**: take `Auth<User>` as a handler argument. `Authenticated<User>` for routes that require a user, and `Auth<User>` (then `auth.user().await?`) when guests are allowed. `Option<Authenticated<User>>` is not a handler argument in 0.1.4: it fails to compile with "this function can't handle requests"
- **A failed `attempt` is an error, not `false`**: "When the email or password is wrong, `attempt` returns a validation error. The browser goes back to the form with 'These credentials do not match our records.' on the `email` field, and a JSON client gets a `422`." On success it "regenerates the session ID", so no manual `regenerate()`
- **One session guard**: "An application registers a single session guard for one user type." An admin guard becomes a role on `User`, checked in policies (`auth-policies`). Token APIs use a request guard (`auth-api-tokens`)
- **Pages are marked, not named**: guest redirects and links in reset and verification emails find their routes through `#[laravel::auth::page(login)]`, `(home)`, `(reset_password)`, `(verification_notice)`, `(verify_email)`
- **Logout is one call**: PHP's `Auth::logout(); $request->session()->invalidate(); $request->session()->regenerateToken();` is `auth.logout().await?`, which "clears the session, regenerates the session ID and CSRF token, and invalidates the user's 'remember me' cookies across all devices"
- **Middleware**: `auth` is `Authenticate`, `guest` is `RedirectIfAuthenticated`, `verified` is `RequireVerifiedEmail`, all from `laravel::auth`
- **No Breeze or Fortify**: you write the login, registration and logout handlers. Laravel's official `laravel-rust-flux-react` starter has working ones to copy from
- **Not counted by default**: neither `attempt` nor `validate` limits failed attempts; add a rate limit (see `laravel-rust-audit`, rule `auth-throttle-login`)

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

// ❌ PHP's `if (! Auth::attempt(..))` ported literally: the error branch never runs as intended
pub async fn login(auth: Auth<User>, form: Valid<Login>) -> laravel::Result<Redirect> {
    if auth.attempt(&form.email, &form.password).await.is_err() {
        return Ok(Redirect::back());
    }

    Ok(Redirect::to("/dashboard"))
}
```

`is_err()` throws away the validation error, so the user lands back on the form with no message about the wrong password. Tested on laravel-rust 0.1.4: a wrong password redirected back with no errors; the version below redirected back with an error on `email`, and a JSON request got `422`.

## Correct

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
    #[serde(default)]
    pub remember: bool,
}

#[laravel::auth::page(login)]
pub async fn show_login() -> &'static str {
    "login form"
}

pub async fn dashboard() -> &'static str {
    "dashboard"
}

// ✅ `?` returns attempt's validation error: the form gets the message, JSON gets 422.
// remember() and Redirect::intended keep PHP's "remember me" and intended URL
pub async fn login(auth: Auth<User>, form: Valid<Login>) -> laravel::Result<Redirect> {
    auth.attempt(&form.email, &form.password).remember(form.remember).await?;

    Ok(Redirect::intended(dashboard, ()))
}
```

## Why

- **The framework already does the PHP branch**: the error message, the redirect back and the session regeneration all happen inside `attempt`
- **`Password` keeps the plain text out of logs**, and rejects passwords too long to hash

Reference: `<docs>/authentication.md` · `<docs>/hashing.md` (Password fields) · Internal: `auth-policies`, `auth-api-tokens`, `http-middleware-session`
