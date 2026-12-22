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

- **No facade**: take `Auth<User>` as a handler argument. `Authenticated<User>` for routes that require a user; `Option<Authenticated<User>>` ("`None` for guests", new in 0.4.0) or `Auth<User>` (then `auth.user().await?`) when guests are allowed
- **A failed `attempt` is an error, not `false`**: "When the email or password is wrong, `attempt` returns a validation error. The browser goes back to the form with "These credentials do not match our records." on the `email` field, and a JSON client gets a `422`." On success it "regenerates the session ID", so no manual `regenerate()`
- **One session guard**: "An application registers a single session guard for one user type." An admin guard becomes a role on `User`, checked in policies (`auth-policies`). Token APIs use a request guard (`auth-api-tokens`)
- **Pages are marked, not named**: guest redirects and links in reset and verification emails find their routes through `#[laravel::auth::page(login)]`, `(home)`, `(reset_password)`, `(verification_notice)`, `(verify_email)`
- **Logout is one call**: PHP's `Auth::logout(); $request->session()->invalidate(); $request->session()->regenerateToken();` is `auth.logout().await?`, which "clears the session, regenerates the session ID and CSRF token, and invalidates the user's "remember me" cookies across all devices". PHP's `Auth::logoutCurrentDevice()` is `auth.logout_current_device()`, which keeps the other devices' cookies
- **Remember me**: `attempt(..).remember(bool)` as in PHP. PHP's `setRememberDuration` is `.remember_for(30.days())` on the session guard in `src/app.rs`: `auth.session::<model::Users<User>>().remember_for(30.days())`
- **Auth events**: PHP's `Illuminate\Auth\Events` have counterparts in `laravel::auth::events`: `Login` is `LoggedIn<User>`, `Failed` is `LoginFailed<User>`, `Lockout` is `LoginThrottled`, `Logout` is `LoggedOut<User>`, and `Registered`, `PasswordReset` and `Verified` (`EmailVerified<User>`) exist too. Listen with `#[listener]` as for any event. A request guard does not fire them, and neither does "setting a user with `acting_as` in a test"
- **Middleware**: `auth` is `Authenticate`, `guest` is `RedirectIfAuthenticated`, `verified` is `RequireVerifiedEmail`, all from `laravel::auth`
- **No Breeze or Fortify**: you write the login, registration and logout handlers. Laravel's official `laravel-rust-flux-react` starter has working ones to copy from
- **Throttling is one call, and not on by default**: Breeze's `LoginRequest` throttling (five tries, then a `Lockout` event and a validation error) does not come with the port, and a bare `attempt` or `validate` counts nothing. Chain `.throttle(Limit::per_minute(5))` on `attempt`, as below: it counts each try by email and client network and clears the count on success. "Laravel counts attempts by IPv4 address or IPv6 `/64` network" (0.5.0), where PHP's `throttleKey()` used the full IP, so a client cannot reset the count by moving to another address in its IPv6 `/64`. "If the user reaches the limit, the next attempt returns a validation error on the login field telling them how many seconds to wait", as PHP's `ensureIsNotRateLimited` did, rather than a `429`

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

`is_err()` throws away the validation error, so the user lands back on the form with no message about the wrong password. Tested on laravel-rust 0.5.0: a wrong password redirected back with no errors; the version below redirected back with an error on `email`, and a JSON request got `422`.

## Correct

```rust
use laravel::auth::Auth;
use laravel::hash::Password;
use laravel::prelude::*;
use laravel::rate_limit::Limit;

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
    #[serde(default)]
    pub remember: bool,
}

#[laravel::auth::page(login)]
pub async fn show_login() -> &'static str {
    "login form"
}

// ✅ `?` returns attempt's validation error: the form gets the message, JSON gets 422.
// throttle() allows 5 tries at once per email and network, then one more every 12 seconds,
// and clears the count on success.
// remember() and Redirect::intended keep PHP's "remember me" and intended URL
pub async fn login(auth: Auth<User>, form: Valid<Login>) -> laravel::Result<Redirect> {
    auth.attempt(&form.email, &form.password)
        .remember(form.remember)
        .throttle(Limit::per_minute(5))
        .await?;

    Ok(Redirect::intended(dashboard::show, ()))
}
```

The fallback is a handler that has a route (here `dashboard::show` for `/dashboard`). A handler with no route makes the redirect fail with a `500` whenever the session holds no intended URL, which is the usual case for a login started from the login page. The count lives in the default cache store, so set a shared store (`database` or `redis`) when more than one process serves logins. `throttle` clears the count after it has logged the user in, so if that cache write fails, `attempt` returns an error while the session already holds the user (read in the 0.5.0 source, not reproduced); where an error response must never come with a signed-in session, keep your own limiter as in the rate limiting guide's Clearing attempts section, but log a failed `rate_limit::clear` instead of returning it with `?` as that example does. Tested on laravel-rust 0.5.0: with an unrouted fallback handler, login returned `500`; with the routed one, it redirected to `/dashboard`. A sixth try sent right after five wrong passwords, before a try came back, redirected back with an error on `email` that gave the seconds to wait (a JSON request got `422`), even when that sixth try used the right password; 13 seconds later one more try was checked, and the next was blocked again; after a successful login, five more wrong passwords were allowed again. After five wrong passwords from addresses in one IPv6 `/64`, a try from another address in that `/64` was blocked, while one from another `/64` and one from an IPv4 address were checked.

## Why

- **The framework already does the PHP branch**: the error message, the redirect back, the session regeneration and, with `throttle`, the lockout all happen inside `attempt`
- **`Password` keeps the plain text out of logs**, and rejects passwords too long to hash

Reference: `<docs>/authentication.md` (Throttling login attempts, Events) · `<docs>/rate-limiting.md` (Clearing attempts) · `<docs>/hashing.md` (Password fields) · Internal: `auth-policies`, `auth-api-tokens`, `http-middleware-session`
