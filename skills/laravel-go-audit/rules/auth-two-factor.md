---
title: Every Sign-In Path Must Ask for the Second Factor, and Its Settings Need a Fresh Password
impact: HIGH
impactDescription: Stops a stolen password from signing in past two-factor authentication, and a stolen session from turning it off
tags: laravel-go, audit, authentication, two-factor, totp, recovery-codes, password-confirmation, api-tokens
---

## Every Sign-In Path Must Ask for the Second Factor, and Its Settings Need a Fresh Password

**Impact: HIGH (Stops a stolen password from signing in past two-factor authentication, and a stolen session from turning it off)**

## Why It Matters

- **Risk**: Since v0.6.0 Laravel has two-factor authentication. `auth.Attempt` handles it: it "starts a pending challenge and returns `auth.ErrTwoFactorRequired` while keeping the user a guest until they enter a valid code". Every other way in skips it unless the app asks:
  - **`auth.Login` after the app's own check**: "Calling `auth.Login` directly signs the user in immediately." A login built on `auth.Validate`, a password reset that logs the user in, a magic link or a social login that ends in `auth.Login` lets a stolen password (or a stolen inbox) in without a code. The docs' answer: "use `auth.LoginWithTwoFactor(r, user, false)` to ask for a code when the user has enabled two-factor authentication"
  - **API token login**: `auth.Validate` "returns the matching user without starting a session or two-factor challenge" (its doc comment in `auth/guard.go`). A `POST /api/tokens` that creates a token from the password alone gives a token with every scope, which keeps working after the owner changes the password (`auth-api-tokens`). The docs check `auth.HasTwoFactor(user)` and `auth.VerifyTwoFactor(r, user, form.Code)` first
  - **Settings routes without `auth.RequirePassword`**: the docs "may protect them with password confirmation". Without it, someone holding a stolen session calls `auth.DisableTwoFactor`, reads the recovery codes, or enables their own authenticator so the owner cannot sign in
  - **Codes the app checks itself** (its own TOTP library or recovery code table) have no limit. Laravel's own: "Laravel limits each account to five code attempts per minute, even if the user starts a new login."
- **Data**: the `TwoFactor` field holds the secret and the unused recovery codes, so it needs `json:"-"`, and recovery codes belong only on the settings page, not in shared Inertia props (`data-serialize-models`, `data-inertia-props`). The docs also ask for Inertia history encryption on that page
- **Impact**: Two-factor authentication that a password alone gets past, or that a stolen session turns off
- **How to find it**:
  - `grep -rn 'TwoFactorAuthenticatable\|TwoFactorCredentials' models/`: if the user type has it, two-factor authentication is on, and every check below applies
  - `grep -rnE 'auth\.(Login|LoginWithTwoFactor|Validate|CreateToken|HasTwoFactor|VerifyTwoFactor)\(' --include='*.go' .`: every `auth.Login` outside registration needs a reason, and every `auth.Validate` followed by `auth.CreateToken` or `auth.Login` needs the two-factor check between them
  - `laravel route:list --json`: the routes whose handlers call `auth.EnableTwoFactor`, `auth.ConfirmTwoFactor`, `auth.RegenerateRecoveryCodes`, `auth.DisableTwoFactor` or show the recovery codes should list `go.laravel.com/auth.RequirePassword`
- **Tested on go.laravel.com v0.7.0** (SQLite, `m.Tokens = true`): for a user with two-factor authentication, the Incorrect `POST /api/tokens` returned a token for the email and password alone, and that token signed in to an `auth.Authenticate` API route (`200`); a signed-in user's `DELETE /settings/two-factor` got `204` and the user no longer had two-factor authentication. A handler that calls `auth.Validate` and then `auth.Login` signed the user in with no code; with `auth.LoginWithTwoFactor` the user stayed a guest and was sent to the challenge route. With the Correct code, the password alone returned `{"two_factor":true}` and no token row, a wrong code got `422`, the current code got a token, and after five wrong codes the current code got `429`; a user without two-factor authentication got a token from the password. `DELETE /settings/two-factor` got `423` until the password was confirmed, then `204`

## Incorrect

```go
package twofactor

import (
	laravel "go.laravel.com"
	"go.laravel.com/auth"
	"go.laravel.com/config"
	"go.laravel.com/routing"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

func Middleware(m *laravel.Middleware, cfg *config.Config) {
	m.Tokens = true
}

type Login struct {
	Email      string `json:"email" transform:"lowercase"`
	Password   string `json:"password"`
	DeviceName string `json:"device_name"`
}

func (f *Login) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Email, rule.Required, rule.Email),
		rule.Field(&f.Password, rule.Required),
		rule.Field(&f.DeviceName, rule.Required, rule.Max(255)),
	)
}

// ❌ The password alone gets a token, even when the user has two-factor authentication
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Login]()
	if err != nil {
		return web.Fail(err)
	}
	user, err := auth.Validate[models.User](r, form.Email, form.Password)
	if err != nil {
		return web.Fail(err)
	}
	if user == nil {
		return web.Invalid("email", "These credentials do not match our records.")
	}
	token, err := auth.CreateToken(r, user, form.DeviceName)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"token": token.PlainText()})
}

func Disable(r *web.Request) *web.Response {
	if err := auth.DisableTwoFactor(r); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

// ❌ Anyone holding the session can turn two-factor authentication off
func Routes(route *routing.Router) {
	route.Middleware(auth.Authenticate{}).Delete("/settings/two-factor", Disable)
}

func API(route *routing.Router) {
	route.Post("/tokens", Store)
}
```

## Correct

```go
package twofactor

import (
	laravel "go.laravel.com"
	"go.laravel.com/auth"
	"go.laravel.com/config"
	"go.laravel.com/routing"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

func Middleware(m *laravel.Middleware, cfg *config.Config) {
	m.Tokens = true
}

type Login struct {
	Email      string `json:"email" transform:"lowercase"`
	Password   string `json:"password"`
	DeviceName string `json:"device_name"`
	Code       string `json:"code"`
}

func (f *Login) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Email, rule.Required, rule.Email),
		rule.Field(&f.Password, rule.Required),
		rule.Field(&f.DeviceName, rule.Required, rule.Max(255)),
	)
}

// ✅ A user with two-factor authentication gets a token only with a valid code
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Login]()
	if err != nil {
		return web.Fail(err)
	}
	user, err := auth.Validate[models.User](r, form.Email, form.Password)
	if err != nil {
		return web.Fail(err)
	}
	if user == nil {
		return web.Invalid("email", "These credentials do not match our records.")
	}
	if auth.HasTwoFactor(user) {
		if form.Code == "" {
			return web.JSON(map[string]bool{"two_factor": true})
		}
		if _, err := auth.VerifyTwoFactor(r, user, form.Code); err != nil {
			return web.Fail(err)
		}
	}
	token, err := auth.CreateToken(r, user, form.DeviceName)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"token": token.PlainText()})
}

func Disable(r *web.Request) *web.Response {
	if err := auth.DisableTwoFactor(r); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

// ✅ Turning two-factor authentication off needs the password from the last three hours
func Routes(route *routing.Router) {
	route.Middleware(auth.RequirePassword{}).Delete("/settings/two-factor", Disable)
}

func API(route *routing.Router) {
	route.Post("/tokens", Store)
}
```

## Why

- **The code is checked wherever the password is**: `auth.VerifyTwoFactor` accepts authenticator and recovery codes, marks each one used, and applies the same five-a-minute limit as the challenge page
- **`RequirePassword` guards the settings**: it sends guests away, and a signed-in user must have confirmed the password recently, so a session cookie alone cannot change the second factor. The confirmation form needs its own throttle (`auth-throttle-login`)
- **The cost**: one more request for the mobile app, which asks for the code when it gets `{"two_factor":true}`

Reference: `<docs>/two-factor-authentication.md` (Challenging users at login, Managing two-factor authentication, Displaying the QR code) · `<docs>/api-authentication.md` (Authenticating mobile apps) · `<docs>/authentication.md` (Handling a failed login yourself, Password confirmation) · Internal: `auth-throttle-login`, `auth-api-tokens`, `data-serialize-models`, `data-inertia-props` · laravel-go-best-practices `auth-two-factor-on-every-login` (writing it right)
