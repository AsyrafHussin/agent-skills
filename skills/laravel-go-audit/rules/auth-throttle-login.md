---
title: Limit Login Attempts Per Account, Before the Password Check
impact: HIGH
impactDescription: Prevents unlimited password guessing, including from many IP addresses or in parallel
tags: laravel-go, audit, authentication, login, rate-limiting, brute-force
---

## Limit Login Attempts Per Account, Before the Password Check

**Impact: HIGH (Prevents unlimited password guessing, including from many IP addresses or in parallel)**

## Why It Matters

- **Risk**: A new app has no login route, so nothing limits the one the app adds. The docs: "Throttle your login handler so an attacker can't try thousands of passwords a minute." An audit finds three weaker versions:
  - **No limit at all**
  - **Only a route throttle**: "For a guest, Laravel counts by IP address, as your trusted proxies report it", so an attacker who changes IP address gets a fresh count each time
  - **The docs' handler** (in "Throttling login attempts" and "Counting only some attempts"): `rate.Check` does not count, and `rate.Hit` runs only after the password check, so parallel requests all pass `Check` before any `Hit` is recorded. Its key also joins the email with `r.IP()`, so each new address starts a fresh count for the same account
- **Impact**: Password guessing against one account as fast as the server answers
- **How to find it**: `laravel route:list --middleware` and look for a `Throttle` on the login, password reset, verification and token routes. Then `grep -rnE 'auth\.Attempt|rate\.(Check|Hit|Attempt)' --include=*.go .` and read each key: a key built only from `r.IP()` counts per address, not per account
- **Tested on go.laravel.com v0.2.0** (memory cache store): against the Incorrect routes, 20 wrong passwords from one IP and 20 from 20 IPs all got `422` "These credentials do not match our records.", and the right password then logged in. A route throttle of 5 a minute let 10 attempts from 10 IPs through, and returned `429` only on the sixth from one IP. The docs' Check-then-Hit handler let more than 5 of 30 parallel wrong passwords reach the password check (asserted in each run), and after five failures from one IP a sixth IP still reached it. Against the Correct routes, five failures from five IPs locked the account: the right password from a sixth IP got `422` "Too many login attempts. Please try again in ... seconds." and no login; of 30 parallel wrong passwords, exactly 5 reached the password check; and one IP trying 21 accounts got `429` on the 21st

## Incorrect

```go
package sessions

import (
	"go.laravel.com/auth"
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

// ❌ Nothing limits how many passwords a client may try
func Routes(route *routing.Router) {
	route.Post("/login", Store)
}
```

## Correct

```go
package sessions

import (
	"errors"

	"go.laravel.com/auth"
	"go.laravel.com/middleware"
	"go.laravel.com/rate"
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

// ✅ Attempts count per account, whatever IP address they come from
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Login]()
	if err != nil {
		return web.Fail(err)
	}

	key := "login:" + form.Email
	if _, err := rate.Attempt(r, key, rate.PerMinute(5)); err != nil {
		if tooMany, ok := errors.AsType[*rate.TooManyAttemptsError](err); ok {
			return web.Fail(tooMany.On("email", "Too many login attempts. Please try again in :seconds seconds."))
		}

		return web.Fail(err)
	}

	if err := auth.Attempt(r, form.Email, form.Password, false); err != nil {
		return web.Fail(err)
	}

	if err := rate.Clear(r, key); err != nil {
		return web.Fail(err)
	}

	return auth.RedirectIntended("/")
}

// ✅ And every request counts per IP address, across all accounts
func Routes(route *routing.Router) {
	route.Post("/login", Store).Middleware(middleware.ThrottlePerMinute(20).WithBucket("login"))
}
```

## Why

- **One call counts and checks**: "`rate.Attempt` records an attempt and checks whether it's within the limit", and it runs before `auth.Attempt`, so parallel requests cannot all slip through
- **The key is the account**, so changing IP address does not reset it; `rate.Clear` resets it after a good login
- **The cost**: anyone who knows an address can slow that account's logins to the limit. Five a minute still lets the owner in after a short wait
- **The route throttle has its own bucket** and caps one address trying many accounts. Lowercasing the email and separate buckets are covered in laravel-go-best-practices, `auth-login-email-and-throttle`
- **Counts live in the cache store**, so production needs a store all servers share

Reference: `<docs>/rate-limiting.md` (How requests are counted, Limiting your own code, Counting only some attempts) · `<docs>/authentication.md` (Attempting a login, Throttling login attempts) · Internal: `config-trusted-proxies`, `laravel-go-best-practices`
