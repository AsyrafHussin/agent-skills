---
title: Keep Every Password Check Behind a Throttle, and Check the Limits
impact: HIGH
impactDescription: Prevents unlimited password guessing through a check that skips the built-in login limit
tags: laravel-go, audit, authentication, login, rate-limiting, brute-force, password-confirmation
---

## Keep Every Password Check Behind a Throttle, and Check the Limits

**Impact: HIGH (Prevents unlimited password guessing through a check that skips the built-in login limit)**

## Why It Matters

- **Risk**: Since v0.6.0 the login functions throttle themselves: "To slow down password guessing, `auth.Attempt` and `auth.Validate` allow five attempts per minute for each login from the same client network." "Laravel counts each attempt before checking the password and clears the count when the password matches", so parallel requests cannot slip through, and "JSON clients receive the same message with a `429` status." A login handler built on them is not a finding. The holes are the password checks that do not go through them:
  - **A handler that checks the password itself**: it loads the user and calls `hash.Check` (or `bcrypt.CompareHashAndPassword`) and then `auth.Login`. Ported code and API login routes often do this. Nothing counts the guesses
  - **`auth.ConfirmPassword`, `auth.LogoutOtherDevices` and `auth.CheckPassword`** check the signed-in user's password without a limit of their own (read from `auth/guard.go`). Someone who holds a stolen session can guess the password there, and then reach every route behind `auth.RequirePassword`. The docs put a route throttle on the confirmation form: `Middleware(middleware.ThrottlePerMinute(5))`. For a signed-in user, "Laravel counts requests by user ID across devices and IP addresses"
  - **A loose or split limit**: `auth.AttemptThrottled` takes any `rate.Limit`, and "Different limits count attempts separately" (from its doc comment in `auth/guard.go`). A web login with `rate.PerMinute(3)` and an API login with `auth.Validate` (five) give an attacker eight guesses a minute for one account from one network
  - **An app on 0.5.x or earlier**, where `auth.Attempt` does not count at all and only `auth.AttemptThrottled` did (`audit-recon`)
- **What the built-in limit does not cover**: the count is per login and client network ("Laravel counts attempts by IPv4 address or IPv6 `/64` network"), so an attacker with many addresses gets five guesses a minute from each. A per-account limit that ignores the address stops that, but lets anyone who knows the email lock the owner out. Report it as Hardening for accounts that need it (admins, payment access), not as a finding
- **Second factors**: two-factor codes have their own limit: "Laravel limits each account to five code attempts per minute, even if the user starts a new login." A code checked by the app's own TOTP code instead of `auth.CompleteTwoFactorChallenge` or `auth.VerifyTwoFactor` needs its own limit (`auth-two-factor`)
- **Old hand-written limits**: the v0.6.0 upgrade notes say "If you count attempts yourself with `rate.Attempt`, remove that code." An app that kept a `rate.Attempt` login key from the 0.3 to 0.5 docs now counts twice. That is clean-up for the owner, not a hole
- **Impact**: Password guessing as fast as the server answers, through the one path that skips the limit
- **How to find it**:
  - `grep -rnE 'hash\.Check\(|CheckLogin\(|bcrypt\.Compare|auth\.(CheckPassword|ConfirmPassword|LogoutOtherDevices|AttemptThrottled|Validate)\(' --include='*.go' .` lists every password check. Each one must be `auth.Attempt`, `auth.AttemptThrottled` with a small limit, `auth.Validate`, or sit on a route with a throttle
  - `laravel route:list --json` and read the `middleware` of the routes whose handlers call `auth.ConfirmPassword` or `auth.LogoutOtherDevices`: look for `go.laravel.com/middleware.Throttle`
  - `go list -m go.laravel.com`: on 0.5.x and earlier, use the checks for the older versions in `audit-recon`
  - Counts live in the cache: "If you run several servers, use a shared cache so they all enforce the same limit." `CACHE_STORE=memory` on several servers gives each server its own count
- **Tested on go.laravel.com v0.7.0** (memory cache store): with the Incorrect routes, 20 wrong passwords for one account from one IP all got `422` with "These credentials do not match our records.", and the right password then logged in; 20 wrong passwords on `POST /confirm-password` by a signed-in user all got `422` with "The provided password is incorrect.", and the right one then confirmed. With the Correct routes, five wrong passwords got `422`; the sixth, and then the right password, got the wait message on `email` and no login (a JSON request got `429`); of 30 parallel wrong passwords from one IP, exactly 5 reached the password check (`422`) and 25 got `429`; a second IPv4 address still reached the check, while a second address in the same IPv6 `/64` got the wait message; a good login cleared the count. On `POST /confirm-password` the sixth wrong password got `429` and the right one then got `429` too. A route using `auth.AttemptThrottled` with `rate.PerMinute(3)` and a route using `auth.Validate`, for one account from one IP, let 3 and then 5 wrong passwords reach the check, 8 in all

## Incorrect

```go
package sessions

import (
	"go.laravel.com/auth"
	"go.laravel.com/hash"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type Login struct {
	Email    string `json:"email" transform:"lowercase"`
	Password string `json:"password"`
}

func (f *Login) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Email, rule.Required, rule.Email),
		rule.Field(&f.Password, rule.Required),
	)
}

// ❌ The handler checks the password itself, so the built-in login limit never runs
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Login]()
	if err != nil {
		return web.Fail(err)
	}
	user, err := model.Query[models.User]().WhereEq("email", form.Email).First(r)
	if err != nil || !hash.Check(form.Password, user.Password) {
		return web.Invalid("email", "These credentials do not match our records.")
	}
	if err := auth.Login(r, &user, false); err != nil {
		return web.Fail(err)
	}

	return auth.RedirectIntended("/")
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

	return auth.RedirectIntended("/")
}

// ❌ auth.ConfirmPassword has no limit of its own, and this route adds none
func Routes(route *routing.Router) {
	route.Middleware(auth.RedirectIfAuthenticated{}).Post("/login", Store)
	route.Middleware(auth.Authenticate{}).Post("/confirm-password", Confirm)
}
```

## Correct

```go
package sessions

import (
	"go.laravel.com/auth"
	"go.laravel.com/middleware"
	"go.laravel.com/routing"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"
)

type Login struct {
	Email    string `json:"email" transform:"lowercase"`
	Password string `json:"password"`
}

func (f *Login) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Email, rule.Required, rule.Email),
		rule.Field(&f.Password, rule.Required),
	)
}

// ✅ auth.Attempt counts each attempt before it checks the password
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Login]()
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Attempt(r, form.Email, form.Password, false); err != nil {
		return web.Fail(err)
	}

	return auth.RedirectIntended("/")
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

	return auth.RedirectIntended("/")
}

// ✅ The confirmation form counts per signed-in user, in a bucket of its own
func Routes(route *routing.Router) {
	route.Middleware(auth.RedirectIfAuthenticated{}).Post("/login", Store)
	route.Middleware(auth.Authenticate{}).Post("/confirm-password", Confirm).
		Middleware(middleware.ThrottlePerMinute(5).WithBucket("confirm-password"))
}
```

## Why

- **One function counts and checks**: `auth.Attempt` records the attempt before it compares the password, and the hand-written check in the Incorrect `Store` also skips two-factor authentication (`auth-two-factor`) and the equal timing for unknown emails that `auth.Attempt` gives
- **A route throttle covers checks that have none**: for a signed-in user it counts by user ID, so a stolen session cannot guess the password from many addresses. `WithBucket` keeps this count apart from other routes throttled at five a minute
- **The cost**: none for a real user, who types the password once

Reference: `<docs>/authentication.md` (Throttling login attempts, Password confirmation, Logging out other devices) · `<docs>/rate-limiting.md` (Cache configuration, Throttling routes, How requests are counted) · `<docs>/two-factor-authentication.md` (Challenging users at login) · `<docs>/upgrade.md` (v0.6.0) · Internal: `auth-two-factor`, `config-trusted-proxies`, `audit-recon` · laravel-go-best-practices `auth-login-email-and-throttle` (writing it right)
