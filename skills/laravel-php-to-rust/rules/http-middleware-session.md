---
title: Write Middleware as Functions, and Keep Sessions on Web Routes
impact: MEDIUM
impactDescription: Avoids middleware that cannot see the user or the form, and session calls that fail on API routes
tags: laravel-rust, laravel-php, porting, middleware, session, cookies
---

## Write Middleware as Functions, and Keep Sessions on Web Routes

**Impact: MEDIUM (Avoids middleware that cannot see the user or the form, and session calls that fail on API routes)**

## In Laravel PHP

```php
class EnsureTokenIsValid
{
    public function handle(Request $request, Closure $next): Response
    {
        if ($request->header('X-Api-Token') !== config('services.api.token')) {
            abort(403);
        }

        return $next($request);
    }
}

// bootstrap/app.php
$middleware->alias(['token' => EnsureTokenIsValid::class]);
```

## What Changes

- **A function, not a class**: `#[middleware] pub async fn ..(request: Request, next: Next) -> laravel::Result<Response>`, from `laravel::http`. Extractors such as `Auth<User>`, `Inject<T>` or `Section<T>` go **before** `request`; route parameters such as a required role (`.middleware(ensure_role(Role::Admin))`) go **after** `next`
- **No aliases**: refer to middleware by name or type: `.middleware(ensure_token_is_valid)`. Groups are `MiddlewareGroup::new().with(a).with(b)`
- **Global middleware is different**: "`without_middleware` can't exclude a global middleware", and global middleware "can't see the session or the logged-in user". Add middleware that needs them to the `web` group or the route
- **Form input is not loaded yet**: middleware "won't see the fields of a form or JSON body at first"; call `load_input` first
- **Sessions only on web routes**: "Taking `Session` on a route that doesn't run `StartSession`, such as an `api` route, fails the request with a server error". The default `SESSION_DRIVER` is `cookie`, limited to 4 KB
- **Cookies outside the web group are not encrypted**

## Incorrect

```rust
use laravel::http::{Next, Request, Response, middleware};

// ❌ Reads the signed-in user from a global middleware: it is never there
#[middleware]
pub async fn only_admins(request: Request, next: Next) -> laravel::Result<Response> {
    if !request.authenticated().await? {
        laravel::abort!(403);
    }

    Ok(next.run(request).await)
}
```

Registered with `middleware.append(only_admins)` in `src/app.rs`, this runs before the session starts, so every request looks like a guest. Tested on laravel-rust 0.1.4 with a real session login: a global middleware saw no user, and the same middleware in the `web` group saw the user. A test using `acting_as` hides this, because `acting_as` puts the user on the request directly, without the session.

## Correct

```rust
use laravel::http::{Next, Request, Response, middleware};

// ✅ The same function, attached to a web route or group, runs after StartSession
#[middleware]
pub async fn only_signed_in(request: Request, next: Next) -> laravel::Result<Response> {
    if !request.authenticated().await? {
        laravel::abort!(403);
    }

    Ok(next.run(request).await)
}
```

Attach it with `route.middleware(only_signed_in).group(..)` in `src/routes/web.rs`, or `middleware.web(|web| web.append(only_signed_in))` in `src/app.rs`.

## Why

- **The order is the PHP order**: In PHP, `auth` runs inside the `web` group too; global middleware never had the session there either, but PHP apps often register everything as route middleware by alias
- **No string lookups**: Middleware are referenced by Rust name, so a typo is a compile error

Reference: `<docs>/middleware.md` · `<docs>/session.md` · `<docs>/cookies.md` · `<docs>/requests.md` (Input in middleware) · Internal: `auth-guards-and-login`
