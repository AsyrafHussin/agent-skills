---
title: Port Logins to One Session Guard, and Pass the User Where There Is No Request
impact: HIGH
impactDescription: Stops commands, jobs and scheduled tasks that panic on auth()->user(), logins ported to an API that has no session, and login throttles counted twice or per path
tags: laravel-go, laravel-php, porting, authentication, login, guards, session
---

## Port Logins to One Session Guard, and Pass the User Where There Is No Request

**Impact: HIGH (Stops commands, jobs and scheduled tasks that panic on auth()->user(), logins ported to an API that has no session, and login throttles counted twice or per path)**

## In Laravel PHP

```php
// Called from a controller and from an Artisan command
class PublishPost
{
    public function handle(Post $post): void
    {
        Log::info('Post published.', ['by' => auth()->user()?->id]); // null in the command

        $post->update(['published' => true]);
    }
}

// LoginController; Breeze's LoginRequest allows 5 failed attempts per email and IP
public function store(LoginRequest $request): RedirectResponse
{
    $request->ensureIsNotRateLimited();

    if (! Auth::attempt($request->only('email', 'password'), $request->boolean('remember'))) {
        RateLimiter::hit($request->throttleKey());

        throw ValidationException::withMessages(['email' => __('auth.failed')]);
    }

    RateLimiter::clear($request->throttleKey());
    $request->session()->regenerate();

    return redirect()->intended(route('dashboard'));
}
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| Guards and providers in `config/auth.php` | `auth.Session[models.User]{}` in the `web` group; one user type per app |
| `User extends Authenticatable` | `models.User` with `AuthIdentifier`, `AuthPassword` and `AuthRememberToken` methods (`auth.Authenticatable`) |
| A custom user provider | a type embedding `auth.ModelUsers[models.User]`; one written from scratch also needs `FindByEmail`, which password resets call |
| `Auth::attempt($credentials, $remember)` (returns a bool) | `auth.Attempt(r, email, password, remember)` (returns an error) |
| Breeze's `ensureIsNotRateLimited()`, `RateLimiter::hit` and `::clear` around `Auth::attempt` | nothing: `auth.Attempt` and `auth.Validate` throttle the login themselves; `auth.AttemptThrottled(..., rate.PerMinute(n))` only to change the limit |
| `$request->session()->regenerate()` after login | done by `Attempt` |
| `Auth::login($user, $remember)` | `auth.Login(r, &user, remember)`, or `auth.LoginWithTwoFactor` when the user may have two-factor authentication (`auth-two-factor-and-confirmation`) |
| `Auth::logout()`, `invalidate()`, `regenerateToken()` | `auth.Logout(r)`, or `auth.LogoutCurrentDevice(r)` to keep the user's remember cookies on other devices |
| the remember cookie's lifetime (`'remember'` minutes on the guard in `config/auth.php`) | `auth.Session[models.User]{RememberFor: 30 * 24 * time.Hour}` |
| `Auth::user()`, `$request->user()` | `r.User[models.User]()` in a handler, `models.CurrentUser(ctx)` below it |
| `Auth::check()`, `Auth::id()` | `auth.Check(ctx)`, `auth.ID(ctx)` (a string) |
| `auth` and `guest` middleware | `auth.Authenticate{}`, `auth.RedirectIfAuthenticated{}` |
| `auth:sanctum` on a route that both token clients and the SPA call | `auth.Authenticate{}` in `routes/api.go`, with `m.Tokens` and `m.StatefulAPI` (`auth-api-tokens`) |
| `redirect()->intended(route('dashboard'))` | `auth.RedirectIntendedRoute("dashboard")` |
| `Illuminate\Auth\Events\Login`, `Failed`, `Lockout`, `Logout`, `PasswordReset` | `auth.LoggedIn[models.User]`, `auth.LoginFailed[models.User]`, `auth.LoginThrottled`, `auth.LoggedOut[models.User]`, `auth.PasswordReset[models.User]`, listed in `listeners.All` |
| `Auth::setUser($user)` in a job | `auth.WithUser(ctx, &user)` |

- **One guard**: "An application has one `auth.Session` middleware, for one user type." An `admin` guard on its own table has no equivalent; "For roles such as administrators, store the role on your `User` model and check it in an ability." API tokens are built in (`auth-api-tokens`), and a request guard of your own covers other credentials
- **The user type implements `auth.Authenticatable`**: the docs describe the user as a model that implements `auth.Authenticatable`, whose methods return the user's ID, the password's hash and the remember token. The starter's `models.User` has them; a user type written by hand during the port needs them too. "Keep the value receivers. A pointer receiver doesn't satisfy the interface." Without them the build fails where the type is passed to `auth.Session`, `auth.Via` or `ActingAs`
- **No user is a panic, not null**: in PHP, `auth()->user()` is `null` in an Artisan command or a queued job. In Go, "A queued job, a command, and a scheduled task have no logged-in user, so `auth.User` panics there." `models.CurrentUser` wraps `auth.User`, so a nil check after it never runs. `r.User` panics the same way on a route with no session and no guard. Pass the user as an argument, or attach one with `auth.WithUser`
- **`Attempt` returns an error**: "When the email or password is wrong, `Attempt` returns a validation error." Pass it to `web.Fail`; there is no `ValidationException` to throw. For a user with two-factor authentication it returns `auth.ErrTwoFactorRequired` and keeps them a guest (`auth-two-factor-and-confirmation`)
- **Logins need a session**: "When a custom guard authenticates a stateless request, `Login`, `Attempt`, `Logout`, `LogoutCurrentDevice`, and `UpdatePassword` return an error." The same holds on a `web` route: when a request guard finds the user, these calls fail with an error such as `auth: Logout needs a session, but this request uses a request guard or auth.WithUser instead of auth.Session` even though `auth.Session` ran, and `.OrSession()` uses the session only when no request guard found a user
- **The login is throttled for you**: since v0.6.0, "`auth.Attempt` and `auth.Validate` allow five attempts per minute for each login from the same client network". Drop Breeze's `RateLimiter` calls: the upgrade guide says "If you count attempts yourself with `rate.Attempt`, remove that code." It differs from Breeze in four ways. "Laravel counts each attempt before checking the password and clears the count when the password matches", where Breeze counted only failures, so concurrent requests cannot slip past the limit. The limit is a token bucket, not Breeze's 60-second window that starts at the first failure: "a client may use its whole allowance in a burst, and then gets attempts back steadily over time", so one more attempt comes back every 12 seconds. Breeze keyed the count on the email and the full IP address, while "Laravel counts attempts by IPv4 address or IPv6 `/64` network". And Breeze's lockout was a `422` validation error, where "JSON clients receive the same message with a `429` status", so an API client that looked for `422` needs to handle `429`. Like Breeze's key, "The limit ignores case, accents, and surrounding whitespace in the email address or username"
- **`AttemptThrottled` changes the limit, and each limit has its own count**: "To change the limit on your login form, call `auth.AttemptThrottled`". A source comment adds "Different limits count attempts separately", so a web login with `rate.PerMinute(3)` and a mobile token login through `auth.Validate` (five) give a guesser eight attempts a minute for one account. Use one limit for every path that checks a password
- **Auth events are typed and listed**: Breeze's `Login`, `Failed` and `Lockout` listeners become listeners for `auth.LoggedIn[models.User]`, `auth.LoginFailed[models.User]` and `auth.LoginThrottled` in `listeners.All`. "Laravel reports listener errors without interrupting authentication". `Registered` is the exception: "Your application decides when a user has registered", so your sign-up handler dispatches it
- **Tested on go.laravel.com v0.7.0**: both versions published from a handler for the post's author; the Correct handler answered `403` to another user and left the post unpublished. From a command, the Incorrect version failed with an error containing "panic: auth: ctx has no authentication for models.User" and "a queued job, a command, and a scheduled task have no logged-in user, so pass one with auth.WithUser(ctx, &user)"; the Correct version succeeded and set `published` to true. `r.User` on an `api` route with no guard answered `500` with an error containing "panic: web: GET /api/feed has no authentication for models.User". The login handler logged in a user stored as `Mixed.Case@Example.com` who typed that exact spelling. After 5 wrong passwords sent as JSON, 3 of them with the email in capitals, a sixth attempt with the right password answered `429` with "Too many login attempts. Please try again in 12 seconds." on `email` and left the client a guest; 11 seconds later the right password was still refused, and 13 seconds after the sixth attempt it logged in. A form post over the limit was redirected back with an error on `email`. After 5 wrong passwords from `2001:db8:1:2::10`, the right password from `2001:db8:1:2:ffff::99` (the same `/64`) got `429` and stayed a guest, and from `2001:db8:1:3::10` logged in; after 5 from `203.0.113.10`, that address was refused and `203.0.113.11` logged in. Listeners recorded `LoggedIn` for a good login, `LoginFailed` for each of 5 wrong passwords, and `LoginThrottled` for each refused attempt. With one route calling `auth.AttemptThrottled` with `rate.PerMinute(3)` and another calling `auth.Validate`, 20 wrong passwords for one account, alternating between them, reached the password check 8 times. On a `web` route behind `auth.Via(...).OrSession()`, `auth.Logout` returned that error for a token request and succeeded for a session. A checked `remember` box set a remember cookie. The `RememberFor`, `LogoutCurrentDevice`, `.Or`, `.Optional`, `LoggedOut` and `PasswordReset` rows rest on the docs. A user type with `ID`, `Password` and `RememberToken` fields but no methods, and one with the three methods on pointer receivers, each failed `go vet` where it was passed to `auth.Session` (`User does not satisfy auth.Authenticatable`, with `missing method AuthIdentifier` and `method AuthIdentifier has pointer receiver`)

## Incorrect

`Publish` reads the logged-in user from the context, as the PHP class read `auth()->user()`:

```go
package publishing

import (
	"context"
	"log/slog"

	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

// Publish is called from a handler and from a console command.
// PHP: Log::info('Post published.', ['by' => auth()->user()?->id]);
func Publish(ctx context.Context, post *models.Post) error {
	var by int64
	if user := models.CurrentUser(ctx); user != nil { // panics in a command
		by = user.ID
	}
	slog.InfoContext(ctx, "Post published.", "post", post.ID, "by", by)

	return model.Update(ctx, post, db.Values{"published": true})
}
```

## Correct

`Publish` takes the user it acts for; a command passes `nil`:

```go
package publishing

import (
	"context"
	"log/slog"

	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

// Publish takes the user it acts for, or nil when no one is logged in, such
// as from a console command.
func Publish(ctx context.Context, by *models.User, post *models.Post) error {
	var byID int64
	if by != nil {
		byID = by.ID
	}
	slog.InfoContext(ctx, "Post published.", "post", post.ID, "by", byID)

	return model.Update(ctx, post, db.Values{"published": true})
}
```

The handler checks that the user may change the post, then passes `models.CurrentUser(r)`:

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
	"app/policies"
	publishing "app/publishing/good"
)

// Publish answers POST /posts/{post}/publish.
func Publish(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Authorize(r, policies.UpdatePost(&post)); err != nil {
		return web.Fail(err)
	}

	if err := publishing.Publish(r, models.CurrentUser(r), &post); err != nil {
		return web.Fail(err)
	}

	return web.JSON(post)
}
```

A login handler. Breeze's `RateLimiter` calls have no counterpart, because `auth.Attempt` counts the attempts:

```go
package login

import (
	"go.laravel.com/auth"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type Login struct {
	Email    string `json:"email"`
	Password string `json:"password"`
	Remember bool   `json:"remember"`
}

func (f *Login) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Email, rule.Required, rule.Email),
		rule.Field(&f.Password, rule.Required),
	)
}

// Store answers POST /login. auth.Attempt allows 5 attempts a minute for each
// email address and IPv4 address or IPv6 /64 network, then one more every 12
// seconds, and answers a JSON client that is over the limit with a 429.
// Breeze's LoginRequest counted only failures, in a 60-second window from the
// first one, for each email address and IP address.
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Login]()
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Attempt(r, form.Email, form.Password, form.Remember); err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]int64{"id": r.User[models.User]().ID})
}
```

Reference: `<docs>/authentication.md` (Your user type, The session middleware, Attempting a login, Throttling login attempts, Logging in a user you already have, Retrieving the logged-in user, Protecting routes, Logging out, Logging out the current device, Stateless authentication, Fallback guards, Events, Event payloads and listener behavior) · `<docs>/responses.md` (Redirecting to the intended page) · `<docs>/rate-limiting.md` (How requests are counted) · `<docs>/upgrade.md` (Behavioral changes and optional cleanups) · Internal: `auth-api-tokens`, `auth-two-factor-and-confirmation`, `auth-policies`, `async-jobs-and-queues`, `app-console-logging-time`
