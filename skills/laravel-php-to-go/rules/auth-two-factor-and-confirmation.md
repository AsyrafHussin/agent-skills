---
title: Port Fortify's Two-Factor Login and password.confirm to the Built-In Flows
impact: HIGH
impactDescription: Stops custom logins that skip the second factor, users whose Fortify two-factor setup silently stops applying, and confirm-password routes open to unlimited guessing
tags: laravel-go, laravel-php, porting, fortify, two-factor, 2fa, password-confirmation
---

## Port Fortify's Two-Factor Login and password.confirm to the Built-In Flows

**Impact: HIGH (Stops custom logins that skip the second factor, users whose Fortify two-factor setup silently stops applying, and confirm-password routes open to unlimited guessing)**

## In Laravel PHP

```php
// app/Providers/FortifyServiceProvider.php: Fortify still asks for the code after this
Fortify::authenticateUsing(function (Request $request) {
    $user = User::where('email', $request->email)->first();

    if ($user && $user->suspended_at === null && Hash::check($request->password, $user->password)) {
        return $user;
    }
});

// app/Models/User.php: Fortify stores two_factor_secret, two_factor_recovery_codes
// and two_factor_confirmed_at on the users table
class User extends Authenticatable
{
    use TwoFactorAuthenticatable;
}

// routes/web.php
Route::get('/settings/security', [SecurityController::class, 'show'])
    ->middleware(['auth', 'password.confirm']);
```

## What Changes

| Laravel PHP (Fortify) | Laravel for Go |
|---|---|
| `TwoFactorAuthenticatable`, the `two_factor_secret`, `two_factor_recovery_codes` and `two_factor_confirmed_at` columns | one nullable `two_factor` text column, a `TwoFactor *crypt.Encrypted[auth.TwoFactorCredentials]` field tagged `json:"-"`, and `TwoFactorAccount` and `TwoFactorCredentials` methods (value receivers) |
| Fortify's login pipeline sending enrolled users to `two-factor.login` | `auth.Attempt` returns `auth.ErrTwoFactorRequired`; `web.Fail` redirects to the route named `two-factor.challenge`, or answers JSON with `{"two_factor": true}` |
| `TwoFactorAuthenticatedSessionController` | a `GET` route named `two-factor.challenge` that checks `auth.ChallengedUser`, and a `POST` that calls `auth.CompleteTwoFactorChallenge` |
| `Fortify::authenticateUsing(...)` | `auth.Validate`, your own checks, then `auth.LoginWithTwoFactor` |
| `POST /user/two-factor-authentication`, `/user/confirmed-two-factor-authentication` | `auth.EnableTwoFactor`, `auth.ConfirmTwoFactor` |
| `/user/two-factor-qr-code`, `/user/two-factor-secret-key` | `auth.PendingTwoFactorSetup`, then `QRCodeSVG()` and `Secret()` |
| `POST /user/two-factor-recovery-codes`, `DELETE /user/two-factor-authentication` | `auth.RegenerateRecoveryCodes`, `auth.DisableTwoFactor` |
| The `password.confirm` middleware (`password_timeout`, three hours by default) | `auth.RequirePassword{}` (three hours), or `auth.RequirePassword{Within: 15 * time.Minute}` |
| `ConfirmablePasswordController`, `password.confirm` route name | a handler that calls `auth.ConfirmPassword`, on a route with the same name |
| `Auth::logoutOtherDevices($password)` | `auth.LogoutOtherDevices(r, password)` |

- **Built in since v0.6.0**: "Laravel generates the QR code users scan to pair their authenticator app and verifies both time-based and recovery codes. Your application provides a settings page where users manage their authenticator and a challenge page where they enter a code to finish logging in." Your login handler stays the same: "When a user has enabled two-factor authentication, `auth.Attempt` starts a pending challenge and returns `auth.ErrTwoFactorRequired` while keeping the user a guest until they enter a valid code"
- **A custom login skips the code unless you ask for it**: Fortify applied its two-factor step after `authenticateUsing`. In Go, "Calling `auth.Login` directly signs the user in immediately", so `auth.Validate` followed by `auth.Login` lets an enrolled user in with the password alone. Call `auth.LoginWithTwoFactor` instead, in a login of your own and after a password reset ("pass the user that `ResetPassword` returns to `auth.LoginWithTwoFactor`"). A mobile login that issues a token has no session, so it calls `auth.VerifyTwoFactor(r, user, form.Code)` before `auth.CreateToken`, as the API guide shows
- **Fortify's secrets do not carry over**: Go reads only its own `two_factor` column, in its own format, and the docs have no import from Fortify's columns. A user who confirmed two-factor authentication in the PHP app has `auth.HasTwoFactor` false in Go and signs in with the password alone. Before the switch, list them (`two_factor_confirmed_at` is not null), tell them, and ask them to set it up again; decide what to do for accounts that must not be reachable with a password alone until they have
- **The user type needs a challenge page**: once `models.User` implements `auth.TwoFactorAuthenticatable`, an app without a route named `two-factor.challenge` does not start. Codes have their own limit: "Laravel limits each account to five code attempts per minute, even if the user starts a new login", and "Each code may only be used once"
- **A pending challenge is not a failure**: "If your handler inspects non-nil errors to log or count failed sign-ins, check `errors.Is(err, auth.ErrTwoFactorRequired)` so a pending challenge isn't treated as a failed login"
- **`RequirePassword` is `password.confirm`**: "If a signed-in user hasn't confirmed their password in the last three hours, Laravel redirects them to the route named `password.confirm`. Requests expecting JSON receive a `423` response instead." Keep the confirmation form outside the protected group. `auth.ConfirmPassword` does not count wrong passwords, so throttle its `POST` route, as the docs do with `middleware.ThrottlePerMinute(5)`. In tests, `client.ActingAs(&user).PasswordConfirmed()` skips the form
- **Protect the two-factor settings**: the docs suggest `auth.RequirePassword` on the settings routes, because a stolen session could otherwise turn off two-factor authentication or read the recovery codes
- **Tested on go.laravel.com v0.7.0**: for a user with two-factor authentication, the Incorrect login redirected to `/dashboard` and the session was signed in with the password alone. With the Correct login, a form post redirected to `/two-factor-challenge` and the session stayed a guest, a JSON post got exactly `{"two_factor": true}`, a wrong code got `422` with "The provided two-factor authentication code was invalid." and a right code signed the user in; a user without two-factor authentication was signed in at once, and a suspended user got `422` with "These credentials do not match our records." and stayed a guest. With `models.User` implementing `auth.TwoFactorAuthenticatable` and no route named `two-factor.challenge`, the app did not start, with an error saying Laravel "needs a route named" `two-factor.challenge` "to show the two-factor challenge form". Behind `RequirePassword`, a guest got `401`, a JSON `DELETE /settings/two-factor` got `423` and left two-factor authentication on, and after `PasswordConfirmed()` it turned it off. Without the throttle, 20 wrong passwords to `auth.ConfirmPassword` each got `422` and the right one then confirmed; with `middleware.ThrottlePerMinute(5)`, the sixth attempt got `429` even with the right password. The Fortify rows (no import of Fortify's columns, the QR code and recovery code calls) rest on the docs

## Incorrect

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
	Email    string `json:"email" transform:"lowercase"`
	Password string `json:"password"`
	Remember bool   `json:"remember"`
}

func (f *Login) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Email, rule.Required, rule.Email),
		rule.Field(&f.Password, rule.Required),
	)
}

// Store ports Fortify::authenticateUsing, which refused suspended users.
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Login]()
	if err != nil {
		return web.Fail(err)
	}

	user, err := auth.Validate[models.User](r, form.Email, form.Password)
	if err != nil {
		return web.Fail(err)
	}
	if user == nil || user.SuspendedAt != nil {
		return web.Invalid("email", "These credentials do not match our records.")
	}

	// ❌ Signs the user in at once: Fortify asked for the code here, Go does not
	if err := auth.Login(r, user, form.Remember); err != nil {
		return web.Fail(err)
	}

	return auth.RedirectIntended("/dashboard")
}
```

## Correct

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
	Email    string `json:"email" transform:"lowercase"`
	Password string `json:"password"`
	Remember bool   `json:"remember"`
}

func (f *Login) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Email, rule.Required, rule.Email),
		rule.Field(&f.Password, rule.Required),
	)
}

// Store ports Fortify::authenticateUsing, which refused suspended users.
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Login]()
	if err != nil {
		return web.Fail(err)
	}

	user, err := auth.Validate[models.User](r, form.Email, form.Password)
	if err != nil {
		return web.Fail(err)
	}
	if user == nil || user.SuspendedAt != nil {
		return web.Invalid("email", "These credentials do not match our records.")
	}

	// ✅ Signs in a user without two-factor authentication; asks everyone else for a code
	if err := auth.LoginWithTwoFactor(r, user, form.Remember); err != nil {
		return web.Fail(err)
	}

	return auth.RedirectIntended("/dashboard")
}
```

The routes, in `routes/web.go`:

```go
package security

import (
	"go.laravel.com/auth"
	"go.laravel.com/inertia"
	"go.laravel.com/middleware"
	"go.laravel.com/routing"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

func Routes(route *routing.Router) {
	// Fortify's two-factor.login page, under the name Laravel for Go redirects to
	route.Middleware(auth.RedirectIfAuthenticated{}).Group(func(route *routing.Router) {
		route.Get("/two-factor-challenge", ShowChallenge).Name("two-factor.challenge")
		route.Post("/two-factor-challenge", Challenge)
	})

	// password.confirm: outside the protected group, and throttled, since
	// auth.ConfirmPassword does not count wrong passwords
	route.Middleware(auth.Authenticate{}).Group(func(route *routing.Router) {
		route.Get("/confirm-password", ShowConfirm).Name("password.confirm")
		route.Post("/confirm-password", Confirm).Middleware(middleware.ThrottlePerMinute(5))
	})

	// Fortify's /user/two-factor-* routes, behind RequirePassword as password.confirm was
	route.Middleware(auth.RequirePassword{}).Group(func(route *routing.Router) {
		route.Post("/settings/two-factor", Enable)
		route.Post("/settings/two-factor/confirm", ConfirmSetup)
		route.Delete("/settings/two-factor", Disable)
	})
}

type Code struct {
	Code string `json:"code"`
}

func (f *Code) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Code, rule.Required))
}

func ShowChallenge(r *web.Request) *web.Response {
	user, err := auth.ChallengedUser[models.User](r)
	if err != nil {
		return web.Fail(err)
	}
	if user == nil {
		return web.RedirectRoute("login")
	}

	return inertia.Render("Auth/TwoFactorChallenge", inertia.Props{})
}

func Challenge(r *web.Request) *web.Response {
	form, err := r.Validate[Code]()
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.CompleteTwoFactorChallenge(r, form.Code); err != nil {
		return web.Fail(err)
	}

	return auth.RedirectIntended("/dashboard")
}

func ShowConfirm(r *web.Request) *web.Response {
	return inertia.Render("Auth/ConfirmPassword", inertia.Props{})
}

type ConfirmPassword struct {
	Password string `json:"password"`
}

func (ConfirmPassword) Authorize(r *web.Request) error {
	return auth.Authenticated(r)
}

func (f *ConfirmPassword) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Password, rule.Required))
}

func Confirm(r *web.Request) *web.Response {
	form, err := r.Validate[ConfirmPassword]()
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.ConfirmPassword(r, form.Password); err != nil {
		return web.Fail(err)
	}

	return auth.RedirectIntended("/dashboard")
}

func Enable(r *web.Request) *web.Response {
	if err := auth.EnableTwoFactor(r); err != nil {
		return web.Fail(err)
	}

	return web.Back()
}

func ConfirmSetup(r *web.Request) *web.Response {
	form, err := r.Validate[Code]()
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.ConfirmTwoFactor(r, form.Code); err != nil {
		return web.Fail(err)
	}

	return web.Back()
}

func Disable(r *web.Request) *web.Response {
	if err := auth.DisableTwoFactor(r); err != nil {
		return web.Fail(err)
	}

	return web.Back()
}
```

Reference: `<docs>/two-factor-authentication.md` (Introduction, Setting up, Challenging users at login, Managing two-factor authentication, Testing) · `<docs>/authentication.md` (Naming pages, Handling a failed login yourself, Password confirmation, Logging out other devices) · `<docs>/passwords.md` (Logging the user in after a reset) · `<docs>/api-authentication.md` (Authenticating mobile apps) · Internal: `auth-login-and-guards`, `auth-api-tokens`, `auth-passwords-verification`, `data-models`
