---
title: Port Logins to One Session Guard, and Pass the User Where There Is No Request
impact: HIGH
impactDescription: Stops commands, jobs and scheduled tasks that panic on auth()->user(), and logins ported to an API that has no session
tags: laravel-go, laravel-php, porting, authentication, login, guards, session
---

## Port Logins to One Session Guard, and Pass the User Where There Is No Request

**Impact: HIGH (Stops commands, jobs and scheduled tasks that panic on auth()->user(), and logins ported to an API that has no session)**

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
| A custom user provider | a type embedding `auth.ModelUsers[models.User]` |
| `Auth::attempt($credentials, $remember)` (returns a bool) | `auth.Attempt(r, email, password, remember)` (returns a validation error) |
| `$request->session()->regenerate()` after login | done by `Attempt` |
| `Auth::login($user, $remember)` | `auth.Login(r, &user, remember)` |
| `Auth::logout()`, `invalidate()`, `regenerateToken()` | `auth.Logout(r)` |
| `Auth::user()`, `$request->user()` | `r.User[models.User]()` in a handler, `models.CurrentUser(ctx)` below it |
| `Auth::check()`, `Auth::id()` | `auth.Check(ctx)`, `auth.ID(ctx)` (a string) |
| `auth` and `guest` middleware | `auth.Authenticate{}`, `auth.RedirectIfAuthenticated{}` |
| `redirect()->intended(route('dashboard'))` | `auth.RedirectIntendedRoute("dashboard")` |
| `RateLimiter::hit`, `::clear`, `ensureIsNotRateLimited()` | `rate.Hit`, `rate.Clear`, `rate.Check` with `rate.PerMinute(5)` |
| `Auth::setUser($user)` in a job | `auth.WithUser(ctx, &user)` |

- **One guard**: "An application has one `auth.Session` middleware, for one user type." An `admin` guard on its own table has no equivalent; "For roles such as administrators, store the role on your `User` model and check it in an ability." API tokens use a request guard, as `auth-api-tokens` shows
- **The user type implements `auth.Authenticatable`**: the docs describe the user as a model that implements `auth.Authenticatable`, whose methods return the user's ID, the password's hash and the remember token. The starter's `models.User` has them; a user type written by hand during the port needs them too. "Keep the value receivers. A pointer receiver doesn't satisfy the interface." Without them the build fails where the type is passed to `auth.Session`, `auth.Via` or `ActingAs`
- **No user is a panic, not null**: in PHP, `auth()->user()` is `null` in an Artisan command or a queued job. In Go, "A queued job, a command, and a scheduled task have no logged-in user, so `auth.User` panics there." `models.CurrentUser` wraps `auth.User`, so a nil check after it never runs. `r.User` panics the same way on a route with no session and no `auth.Via`. Pass the user as an argument, or attach one with `auth.WithUser`
- **`Attempt` returns an error**: "When the email or password is wrong, `Attempt` returns a validation error." Pass it to `web.Fail`; there is no `ValidationException` to throw
- **Logins need a session**: on a stateless route, one with a request guard and no session, "Because there's no session there, `Attempt`, `Login`, `Logout`, and `UpdatePassword` return an error on those routes". When `auth.Session` for the same user type runs before `auth.Via` on a route, `auth.Via` hands its user to the session's guard, and these calls work. On a route with no authentication at all, such as one in the default `api` group, which is empty, the source comments say they panic, as `auth.User` does
- **Throttle the login**: `auth.Attempt` does not count attempts. Port Breeze's limit with the `rate` package, as the login handler below does: count only failed attempts, and clear the count on success. Lowercase the email in the throttle key only, as Breeze did, so case variants share one count, and pass the email as typed to `auth.Attempt`, so an account stored with capitals still finds its row. Breeze also transliterated the key; this handler does not
- **Tested on go.laravel.com v0.3.0**: both versions published from a handler for the post's author; the Correct handler answered `403` to another user and left the post unpublished. From a command, the Incorrect version failed with an error containing "panic: auth: ctx has no authentication for models.User" and "a queued job, a command, and a scheduled task have no logged-in user, so pass one with auth.WithUser(ctx, &user)"; the Correct version succeeded and set `published` to true. `r.User` on an `api` route with no guard answered `500` with an error containing "panic: web: GET /api/feed has no authentication for models.User". The login handler logged in a user through `auth.Attempt`, including one stored as `Mixed.Case@Example.com` who typed that exact spelling; after 5 wrong passwords sent as JSON, 3 of them with the email in capitals, a sixth attempt with the right password answered `422` with "Too many login attempts. Please try again in" on `email` and left the client a guest. A user type with `ID`, `Password` and `RememberToken` fields but no methods, and one with the three methods on pointer receivers, each failed `go vet` where it was passed to `auth.Session` (`User does not satisfy auth.Authenticatable`, with `missing method AuthIdentifier` and `method AuthIdentifier has pointer receiver`)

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

A login handler, throttled as Breeze's `LoginRequest` was:

```go
package login

import (
	"errors"
	"strings"

	"go.laravel.com/auth"
	"go.laravel.com/rate"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type Login struct {
	Email    string `json:"email"`
	Password string `json:"password"`
}

func (f *Login) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Email, rule.Required, rule.Email),
		rule.Field(&f.Password, rule.Required),
	)
}

// Store answers POST /login. It allows 5 failed attempts a minute for each
// email address and IP address, as Breeze's LoginRequest did.
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Login]()
	if err != nil {
		return web.Fail(err)
	}

	limit := rate.PerMinute(5)
	key := "login:" + strings.ToLower(form.Email) + "|" + r.IP()

	if _, err := rate.Check(r, key, limit); err != nil {
		if tooMany, ok := errors.AsType[*rate.TooManyAttemptsError](err); ok {
			return web.Fail(tooMany.On("email", "Too many login attempts. Please try again in :seconds seconds."))
		}

		return web.Fail(err)
	}

	if err := auth.Attempt(r, form.Email, form.Password, false); err != nil {
		if _, failed := errors.AsType[*web.InputError](err); failed {
			if hitErr := rate.Hit(r, key, limit); hitErr != nil {
				return web.Fail(hitErr)
			}
		}

		return web.Fail(err)
	}

	if err := rate.Clear(r, key); err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]int64{"id": r.User[models.User]().ID})
}
```

Reference: `<docs>/authentication.md` (Your user type, The session middleware, Attempting a login, Logging in a user you already have, Retrieving the logged-in user, Protecting routes, Logging out, Stateless authentication) · `<docs>/responses.md` (Redirecting to the intended page) · `<docs>/rate-limiting.md` (Counting only some attempts) · Internal: `auth-api-tokens`, `auth-policies`, `async-jobs-and-queues`, `app-console-logging-time`
