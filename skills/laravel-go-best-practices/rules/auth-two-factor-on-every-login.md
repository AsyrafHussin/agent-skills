---
title: Ask for the Two-Factor Code on Every Path That Signs a User In
impact: CRITICAL
impactDescription: Prevents password resets and token logins that sign in users who turned on two-factor authentication with the password alone
tags: laravel-go, authentication, two-factor, password-reset, personal-access-tokens, login
---

## Ask for the Two-Factor Code on Every Path That Signs a User In

**Impact: CRITICAL (Prevents password resets and token logins that sign in users who turned on two-factor authentication with the password alone)**

## Why It Matters

- **Only `auth.Attempt` asks for the code by itself**: "When a user has enabled two-factor authentication, `auth.Attempt` starts a pending challenge and returns `auth.ErrTwoFactorRequired` while keeping the user a guest until they enter a valid code". Every other path is yours to check
- **`auth.Login` skips the second factor**: "Calling `auth.Login` directly signs the user in immediately. If you sign a user in manually, such as in a password reset handler, use `auth.LoginWithTwoFactor(r, user, false)` to ask for a code when the user has enabled two-factor authentication". A password reset that ends in `auth.Login` lets anyone who can read the user's email sign in without the phone. Before 0.6.0, the docs' own reset example called `auth.Login`, so older apps copied it
- **`auth.Validate` checks the password only**: "Because `auth.Validate` only checks the email address and password, include an optional `Code` field when your application supports two-factor authentication". A mobile login that calls `auth.CreateToken` after `Validate` hands out a token that works until it is revoked ("Tokens work until you revoke them, even if the user changes or resets their password")
- **A pending challenge is not a failed login**: "If your handler inspects non-nil errors to log or count failed sign-ins, check `errors.Is(err, auth.ErrTwoFactorRequired)` so a pending challenge isn't treated as a failed login"
- **Tested on go.laravel.com v0.7.0**: for a user with confirmed two-factor authentication, the Incorrect reset signed the user in (the next request to `/dashboard` got `200`) and the Incorrect token login returned a token that read `/api/user`; the Correct reset redirected to `/two-factor-challenge` with the user still a guest, the Correct token login answered `{"two_factor": true}` without a code and `422` for a wrong code, and returned a token for the current code; a user without two-factor authentication was signed in by both

## Incorrect

```go
package accounts

import (
	"go.laravel.com/auth"
	"go.laravel.com/hash"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type NewPassword struct {
	Token    string `json:"token"`
	Email    string `json:"email" transform:"lowercase"`
	Password string `json:"password"`
}

func (f *NewPassword) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Token, rule.Required),
		rule.Field(&f.Email, rule.Required, rule.Email),
		rule.Field(&f.Password, rule.Required, rule.Min(8), hash.Password, rule.Confirmed),
	)
}

// ❌ auth.Login signs the user in without asking for the two-factor code
func ResetPassword(r *web.Request) *web.Response {
	form, err := r.Validate[NewPassword]()
	if err != nil {
		return web.Fail(err)
	}
	user, err := auth.ResetPassword[models.User](r, form.Email, form.Token, form.Password)
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Login(r, user, false); err != nil {
		return web.Fail(err)
	}

	return web.RedirectRoute("dashboard")
}

type TokenLogin struct {
	Email      string `json:"email" transform:"lowercase"`
	Password   string `json:"password"`
	DeviceName string `json:"device_name"`
}

func (f *TokenLogin) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Email, rule.Required, rule.Email),
		rule.Field(&f.Password, rule.Required),
		rule.Field(&f.DeviceName, rule.Required, rule.Max(255)),
	)
}

// ❌ The password alone buys a token that works until it is revoked
func IssueToken(r *web.Request) *web.Response {
	form, err := r.Validate[TokenLogin]()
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
```

## Correct

```go
package accounts

import (
	"go.laravel.com/auth"
	"go.laravel.com/hash"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type NewPassword struct {
	Token    string `json:"token"`
	Email    string `json:"email" transform:"lowercase"`
	Password string `json:"password"`
}

func (f *NewPassword) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Token, rule.Required),
		rule.Field(&f.Email, rule.Required, rule.Email),
		rule.Field(&f.Password, rule.Required, rule.Min(8), hash.Password, rule.Confirmed),
	)
}

// ✅ A user with two-factor authentication is sent to the challenge page and stays a guest
func ResetPassword(r *web.Request) *web.Response {
	form, err := r.Validate[NewPassword]()
	if err != nil {
		return web.Fail(err)
	}
	user, err := auth.ResetPassword[models.User](r, form.Email, form.Token, form.Password)
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.LoginWithTwoFactor(r, user, false); err != nil {
		return web.Fail(err)
	}

	return web.RedirectRoute("dashboard")
}

type TokenLogin struct {
	Email      string `json:"email" transform:"lowercase"`
	Password   string `json:"password"`
	DeviceName string `json:"device_name"`
	Code       string `json:"code"`
}

func (f *TokenLogin) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Email, rule.Required, rule.Email),
		rule.Field(&f.Password, rule.Required),
		rule.Field(&f.DeviceName, rule.Required, rule.Max(255)),
	)
}

// ✅ The code is checked (and used up) before a token is created
func IssueToken(r *web.Request) *web.Response {
	form, err := r.Validate[TokenLogin]()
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
```

`models.User` implements `auth.TwoFactorAuthenticatable` as the two-factor docs show, and the app names its challenge route `two-factor.challenge`. `IssueToken` sits in `routes/api.go` with `m.Tokens = true`; give its tokens scopes as `auth-personal-access-token-scopes` shows.

## Why

- **The second factor protects every way in**: the login form, a reset link, and a token for a phone
- **Keep `auth.Login` for the moment right after sign-up**, when the account has no second factor yet
- **Review rule**: search for `auth.Login(`, `auth.Validate[` and `auth.CreateToken(`; each path from a password (or a reset link) to a session or a token goes through `LoginWithTwoFactor` or `VerifyTwoFactor`

Reference: `<docs>/two-factor-authentication.md` (Challenging users at login) · `<docs>/passwords.md` (Logging the user in after a reset) · `<docs>/api-authentication.md` (Authenticating mobile apps, Token expiration) · `<docs>/authentication.md` (Handling a failed login yourself) · Internal: `auth-login-email-and-throttle`, `auth-personal-access-token-scopes`
