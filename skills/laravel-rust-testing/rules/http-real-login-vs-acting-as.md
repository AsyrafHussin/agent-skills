---
title: Test Login, Logout and Session Middleware With a Real Login, Not acting_as
impact: CRITICAL
impactDescription: Prevents logout, session and guard tests that pass while the feature is broken
tags: laravel-rust, testing, authentication, acting-as, session, login, logout
---

## Test Login, Logout and Session Middleware With a Real Login, Not acting_as

**Impact: CRITICAL (Prevents logout, session and guard tests that pass while the feature is broken)**

## Why It Matters

- **What `acting_as` does**: it sets the user on one request. "The user isn't stored in the session, and `Authenticate::via` doesn't run its guard. Redirects that the request follows are sent as the same user, even after a handler logs the user out." It is a method on the request: `app.get(..).acting_as(&user)`, not `app.acting_as(&user)` (which does not compile)
- **What that hides**: a logout that never logs out still passes `assert_guest()`, because the session never held the user. A token guard never runs, so a broken token check still passes. Global middleware that reads the user (`request.user()`, `Auth<User>`) sees it under `acting_as`, although in production global middleware runs before the session starts and sees no user
- **No login events**: "Authenticating a user with a request guard or `acting_as` in a test doesn't dispatch login events." A listener for `LoggedIn<User>` (new in 0.4.0) runs only on a real login
- **Failed logins are throttled** (since 0.6.0): `attempt` and `validate` "allow five attempts per minute for each login from the same client network", and tests share one address, so a test that posts a sixth wrong password for one email gets `429` (JSON) or a wait message on the login field, even with the right password. Travel a minute (`app.travel(1.minutes())`) or use another email between the batches
- **Use it for**: ordinary pages and actions where who the user is matters, not how they signed in
- **Real login**: post the login form, then carry its cookies: `app.post("/logout").with_cookies_from(&login)`. For token-guarded APIs, send the token: `.token("..")`
- **CSRF in tests**: the test client sends `Sec-Fetch-Site: same-origin`, so CSRF protection passes without a token. If a form's token handling matters, test that path explicitly by sending `.header("sec-fetch-site", "cross-site")`: a missing token then gets `403` with an `X-CSRF-Error: token-mismatch` header (since 0.3.0; `419` on 0.2.x), so assert `assert_forbidden()` and that header, and check that nothing changed
- **Guests**: they are redirected to the page marked `#[auth::page(login)]`; "A request expecting JSON, or an application without a login page, receives a `401` instead"
- **Old cookies after logout**: a browser keeps the cookie logout sent, but an attacker may hold a copy of the one login sent. Request a protected page with both. This proves revocation only on a server-side session driver: tests use `SESSION_DRIVER=memory`, and with the `cookie` driver "a copy of an old session cookie remains valid until it expires", so run the test with the driver production uses
- **Tested on laravel-rust 0.7.0**: with `acting_as`, `assert_guest()` passed after a logout handler that did nothing; with a real login and `with_cookies_from`, the same assertion failed with `expected no user to be logged in`; after a real logout on the `memory` driver, the original login cookie was redirected to `/login`; a signed-in `POST` with `Sec-Fetch-Site: cross-site` and no token got `403` with `X-CSRF-Error: token-mismatch`, and wrote nothing; a `LoggedIn<User>` listener did not run for an `acting_as` request and ran for a real login; after five wrong passwords, the sixth attempt and then the right password got `429`, and after `app.travel(1.minutes())` the right password logged in

## Incorrect

```rust
use app::models::User;
use laravel::testing::prelude::*;

// ❌ Passes even if logout does nothing: acting_as never put the user in the session
#[laravel::test]
async fn users_can_log_out(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    app.post("/logout").acting_as(&user).await.assert_redirect().assert_guest();

    Ok(())
}
```

## Correct

```rust
use app::models::User;
use laravel::model::create;
use laravel::testing::prelude::*;

// ✅ A real login whose cookie opens a protected page; after logout, neither the new cookie nor the original one opens it
#[laravel::test]
async fn users_can_log_out(app: Application) -> laravel::Result<()> {
    let user = create!(User::factory() { password: "password" }).await?;

    let login = app.post("/login").form([("email", user.email.as_str()), ("password", "password")]).await;
    login.assert_authenticated_as(&user);
    app.get("/dashboard").with_cookies_from(&login).await.assert_ok();

    let logout = app.post("/logout").with_cookies_from(&login).await;
    logout.assert_redirect_to("/").assert_guest();

    app.get("/dashboard").with_cookies_from(&logout).await.assert_redirect_to("/login");
    app.get("/dashboard").with_cookies_from(&login).await.assert_redirect_to("/login");

    Ok(())
}
```

## Why

- **The test exercises the session**, which is what login and logout change
- **Guards and middleware run** as they do for real users
- **Logout is proven to revoke the session**, not only to replace the browser's cookie

Reference: `<docs>/authentication.md` (Testing) · `<docs>/testing.md` (Acting as a user) · Internal: `http-authorization-matrix`
