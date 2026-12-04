---
title: Lowercase the Login Email and Give the Login Throttle Its Own Bucket
impact: HIGH
impactDescription: Prevents logins that fail on capital letters, and login limits shared with every other route
tags: laravel-go, authentication, login, throttle, rate-limiting, email
---

## Lowercase the Login Email and Give the Login Throttle Its Own Bucket

**Impact: HIGH (Prevents logins that fail on capital letters, and login limits shared with every other route)**

## Why It Matters

- **Email comparison follows the database**: "On PostgreSQL and SQLite, text comparisons are case-sensitive, so `Taylor@example.com` and `taylor@example.com` don't match during sign-up or login. Adding `transform:"lowercase"` normalizes the email address before `model.Unique` and `auth.Attempt` run". Without it, a user who signed up in lower case cannot log in with a capital letter, and sign-up accepts the same address twice in different case
- **Throttle the login route**: "Throttle your login handler so an attacker can't try thousands of passwords a minute"
- **Same limit, same count**: "Routes with the same limit share each client's count ... To give a route a count of its own, chain `WithBucket` with a bucket name". A login throttle of 5 a minute without a bucket shares its count with every other route throttled at 5 a minute (password reset, resend verification), so one route's use locks the others
- **To count only failed logins**, the docs' handler calls `rate.Check` first, `rate.Hit` on a failure and `rate.Clear` on success ("call `rate.Hit` only when an attempt fails, and call `rate.Clear` to reset the count on success")
- **Tested on go.laravel.com v0.2.0** (SQLite): a user stored as `taylor@example.com` got `422` logging in as `Taylor@Example.com` without the transform, and was logged in with it; after five requests to `/forgot-password`, the first login attempt got `429` when both routes used `ThrottlePerMinute(5)`, and reached the login check (`422` for unknown credentials) when each had its own bucket. On PostgreSQL 18 the email case behaved the same: `422` without the transform and logged in (`302`) with it, and a query for `Taylor@Example.com` found no row stored as `taylor@example.com`

## Incorrect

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

// ❌ Taylor@Example.com does not match taylor@example.com on PostgreSQL and SQLite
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

// ❌ Both throttles count against one shared limit of 5 a minute
func Routes(route *routing.Router, resetLink web.Handler) {
	route.Post("/login", Store).Middleware(middleware.ThrottlePerMinute(5))
	route.Post("/forgot-password", resetLink).Middleware(middleware.ThrottlePerMinute(5))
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

// ✅ The address is lowercased before validation and auth.Attempt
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

// ✅ Each throttle counts on its own
func Routes(route *routing.Router, resetLink web.Handler) {
	route.Post("/login", Store).Middleware(middleware.ThrottlePerMinute(5).WithBucket("login"))
	route.Post("/forgot-password", resetLink).Middleware(middleware.ThrottlePerMinute(5).WithBucket("forgot-password"))
}
```

## Why

- **Users log in however they type their address**, and sign-up cannot create two accounts for one address
- **The login limit protects only the login**, and does not lock users out of other routes
- **Use the same transform on the sign-up and password-reset forms**, so every form stores and compares the same text
- **Lowercase the existing rows first**: an account stored as `Taylor@example.com` can no longer log in once the form lowercases the input, so lowercase the stored emails first (and resolve any duplicates it reveals) before turning the transform on. Lowercase them in Go with `strings.ToLower`, the same function the transform uses: SQLite's `lower()` changes only ASCII letters

Reference: `<docs>/authentication.md` (Attempting a login, Throttling login attempts, Logging in a user you already have) · `<docs>/rate-limiting.md` (Throttling routes, Counting only some attempts) · `<docs>/validation.md` (Transforming input fields)
