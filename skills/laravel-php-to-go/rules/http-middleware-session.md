---
title: Port Middleware as Values, and Read the Session With Value[T]
impact: HIGH
impactDescription: Stops session values that silently reset because a type assertion fails, and middleware registered by alias strings that do not exist
tags: laravel-go, laravel-php, porting, middleware, session, cookies, csrf
---

## Port Middleware as Values, and Read the Session With Value[T]

**Impact: HIGH (Stops session values that silently reset because a type assertion fails, and middleware registered by alias strings that do not exist)**

## In Laravel PHP

```php
// bootstrap/app.php
->withMiddleware(function (Middleware $middleware) {
    $middleware->alias(['subscribed' => EnsureUserIsSubscribed::class]);
    $middleware->validateCsrfTokens(except: ['stripe/*']);
})

// routes/web.php
Route::get('/billing', BillingController::class)->middleware('subscribed');

// A controller: an int stored in the session comes back as an int
public function show(): array
{
    $visits = session('visits', 0) + 1;
    session(['visits' => $visits]);

    return ['visits' => $visits];
}
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `handle($request, Closure $next)` | `Handle(r *web.Request, next web.Next) *web.Response`, or `web.MiddlewareFunc(fn)` |
| Code after `$next($request)` | code after `next(r)` |
| `terminate()` | `r.AfterResponse(func() {...})`, which runs once the response has been sent |
| `app()->terminating(fn)` | `laravel.OnFinish(ctx, fn)`, which also runs in commands and jobs, but for a request runs before the response is sent |
| `$middleware->append(...)` | `m.Global.Append(...)` in `bootstrap/app.go` |
| `$middleware->web(append: ...)`, `->api(...)` | `m.Web.Append(...)`, `m.API.Append(...)` |
| `$middleware->alias([...])`, `->middleware('subscribed')` | no aliases: `route.Middleware(billing.Subscribed{})` |
| Middleware parameters `role:admin` | fields on the middleware struct |
| `->withoutMiddleware(...)` | `.Without(...)` |
| `validateCsrfTokens(except: [...])` | `m.Replace(middleware.ValidateCSRFToken{Except: ...})` |
| `@csrf` | `{{csrfField}}` |
| `TokenMismatchException`, the `419` "Page Expired" response | a `403` with an `X-CSRF-Error: token-mismatch` header; match `middleware.ErrCSRFTokenMismatch` with `errors.Is` |
| `session('k')`, `session('k', $default)`, `session(['k' => $v])` | `r.Session().Value[T]("k")`, `r.Session().ValueOr("k", def)`, `r.Session().Put("k", v)` |
| `->pull()`, `->forget()`, `->flush()`, `->has()` | `Pull[T]`, `Forget`, `Flush`, `Has` |
| `->flash()`, `->reflash()`, `->keep()`, `->now()` | `Flash`, `Reflash`, `Keep`, `Now` |
| `->regenerate()`, `->invalidate()` | `Regenerate()`, `Invalidate()` |
| `cookie('theme', 'dark', $minutes)` | `cookie.New("theme", "dark", 30*24*time.Hour)` |

- **Middleware are values**: there are no alias strings to register. You pass the middleware value itself, and settings become struct fields, so a typo is a compile error rather than a missing alias
- **The session holds JSON**: PHP sessions keep PHP types. Here "The session stores its data as JSON." `Value[T]` converts to the type you name. `ValueOr` returns its default when the value is missing, as `session('visits', 0)` does, and takes its type from that default. `Get` returns what JSON decoded: "A number you stored as an `int` comes back from `Get` as a `float64`, and a struct comes back as a `map[string]any`". A type assertion such as `.(int)` then fails, and with the `, ok` form ignored it reads as zero every time
- **Flash data needs a session**: `With`, `WithError`, `WithErrors` and `WithInput` on a redirect write to the session. By default only the `web` group runs `StartSession`; the `api` group is empty. On a route without a session, `With` logs a warning and drops the value instead of failing
- **A CSRF failure is a `403`, not a `419`**: "If the token is missing or doesn't match, the middleware rejects the request with a `403` response carrying an `X-CSRF-Error: token-mismatch` header." Frontend code that checked for status `419` checks that header instead. An Inertia app that sent `419`s back to the form matches `middleware.ErrCSRFTokenMismatch` with `errors.Is` in `Errors.Render`, so other `403` responses, such as authorization denials, still render as usual
- **Cleanup after the response**: "Register the cleanup with `r.AfterResponse`, and Laravel runs it once the response has been flushed". `laravel.OnFinish` callbacks run in registration order, "even if the handler returns an error", and "For HTTP requests, finish callbacks run before the response is sent"
- **Tested on go.laravel.com v0.5.0**: three requests from one browser to the Incorrect handler returned visits `[1 1 1]`; the Correct handler returned `[1 2 3]`. A cross-site `POST` without a token to a `web` route answered `403` with `X-CSRF-Error: token-mismatch` and the error `middleware.ErrCSRFTokenMismatch`, as a form (the test also matched the error), and as JSON (status and header checked); the same `POST` with the test client's default `Sec-Fetch-Site: same-origin` answered `204`. With an `Errors.Render` that matched the error with `errors.Is`, the cross-site `POST` with `X-Inertia` answered `303`, and without it still `403`. In one handler that registered both, the `laravel.OnFinish` callback ran after the handler returned and before the `r.AfterResponse` one

## Incorrect

```go
package visits

import "go.laravel.com/web"

// Show answers GET /visits.
// PHP: $visits = session('visits', 0) + 1; session(['visits' => $visits]);
func Show(r *web.Request) *web.Response {
	visits, _ := r.Session().Get("visits").(int)
	visits++
	r.Session().Put("visits", visits)

	return web.JSON(map[string]int{"visits": visits})
}
```

## Correct

```go
package visits

import "go.laravel.com/web"

// Show answers GET /visits.
func Show(r *web.Request) *web.Response {
	visits := r.Session().ValueOr("visits", 0) + 1
	r.Session().Put("visits", visits)

	return web.JSON(map[string]int{"visits": visits})
}
```

Reference: `<docs>/context.md` (Finish callbacks, Running work after the response) · `<docs>/middleware.md` (Defining middleware, Registering middleware, Assigning middleware to routes, Middleware with settings, Excluding middleware) · `<docs>/session.md` (Retrieving data, Storing data, Flash data) · `<docs>/csrf.md` (How Laravel protects your application, Excluding URIs from protection) · `<docs>/inertia.md` (Expired pages) · `<docs>/cookies.md` (Sending cookies) · `<docs>/responses.md` (Redirecting with flashed session data) · Internal: `http-input`, `auth-login-and-guards`
