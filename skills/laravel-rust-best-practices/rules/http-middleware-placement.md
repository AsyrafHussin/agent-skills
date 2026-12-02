---
title: Put Middleware That Needs the User or Session in the Web Group or on Routes
impact: MEDIUM
impactDescription: Avoids middleware that fails every request, or never sees the user, because it runs before the session starts
tags: laravel-rust, rust, middleware, session, web-group, global
---

## Put Middleware That Needs the User or Session in the Web Group or on Routes

**Impact: MEDIUM (Avoids middleware that fails every request, or never sees the user, because it runs before the session starts)**

## Why It Matters

- **Order**: global middleware, then the `web` or `api` group, then route-group middleware, then route middleware
- **Global runs too early**: "Global middleware run before Laravel matches a route ... They also run before the `web` group starts the session, so they can't see the session or the logged-in user. A middleware that needs either one belongs on your routes, or in the `web` group, where it runs after `StartSession`"
- **What goes wrong**: a global middleware that takes `Auth<User>` fails every request with a server error ("can't authenticate the user: this route has no request guard and no session"). One that calls `request.authenticated()` sees a guest every time
- **Global cannot be skipped**: "`without_middleware` can't exclude a global middleware"
- **Body input**: middleware "won't see the fields of a form or JSON body at first"; call `request.load_input().await?` before `parse`
- **Tests can hide it**: `acting_as` puts the user on the request directly, so even a global middleware sees it in a test. Test with a real login when the middleware depends on the session

## Incorrect

```rust
use laravel::foundation::ApplicationBuilder;
use laravel::http::{Next, Request, Response, middleware};

#[middleware]
pub async fn only_signed_in(request: Request, next: Next) -> laravel::Result<Response> {
    if !request.authenticated().await? {
        laravel::abort!(403);
    }

    Ok(next.run(request).await)
}

// ❌ Appended as global middleware: it runs before the session starts, so every visitor is a guest
pub fn register(builder: ApplicationBuilder) -> ApplicationBuilder {
    builder.with_middleware(|middleware, _| {
        middleware.append(only_signed_in);
    })
}
```

## Correct

```rust
use laravel::foundation::ApplicationBuilder;
use laravel::http::{Next, Request, Response, middleware};

#[middleware]
pub async fn only_signed_in(request: Request, next: Next) -> laravel::Result<Response> {
    if !request.authenticated().await? {
        laravel::abort!(403);
    }

    Ok(next.run(request).await)
}

// ✅ In the web group, after StartSession; or on the routes that need it
pub fn register(builder: ApplicationBuilder) -> ApplicationBuilder {
    builder.with_middleware(|middleware, _| {
        middleware.web(|web| {
            web.append(only_signed_in);
        });
    })
}
```

On a group of routes: `route.middleware(only_signed_in).group(|route| { .. });`. For signing in, the framework's `laravel::auth::Authenticate` middleware already redirects guests.

## Why

- **Middleware sees what it checks**: the session and the user exist when it runs
- **Exclusions work**: route and group middleware can be skipped with `without_middleware`; global middleware cannot

Reference: `<docs>/middleware.md` (Global middleware, Middleware groups, Order) · `<docs>/requests.md` (Input in middleware) · `<docs>/session.md` · Internal: `auth-authorize-records`
