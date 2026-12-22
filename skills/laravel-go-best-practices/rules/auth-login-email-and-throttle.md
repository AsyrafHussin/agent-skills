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
- **Throttle the login itself**: "To limit how often someone can try a password, use `auth.AttemptThrottled` in place of `auth.Attempt`". "Laravel counts each attempt before checking the password and clears the count when the user signs in", and the docs' example "allows five attempts per minute for each email address from the same client network. Laravel counts attempts by IPv4 address or IPv6 `/64` network". At the limit, "the next attempt returns a validation error on the login field telling them how many seconds to wait". The 0.4.0 changelog notes why counting first matters: the docs' example now "counts attempts before checking passwords so concurrent requests can't bypass the limit"
- **Same limit, same count**: route throttles are counted per client, not per route. "Routes with the same limit share each client's count ... To give a route a count of its own, chain `WithBucket` with a bucket name". A login throttle of 5 a minute without a bucket shares its count with every other route throttled at 5 a minute (password reset, resend verification), so one route's use locks the others. A route throttle with its own bucket still helps on the login route: `AttemptThrottled` counts per email address, so it does not stop one client from trying many addresses. A route throttle counts a logged-in user by user ID and a guest by network: "For logged-in users, Laravel counts requests by user ID across devices and IP addresses". "Each IPv4 address gets its own limit. IPv6 addresses on the same `/64` network share a limit"
- **Tested on go.laravel.com v0.5.0** (PostgreSQL 18): a user stored as `taylor@example.com` got `422` logging in as `Taylor@Example.com` without the transform, and was logged in (`302`) with it; after five requests to `/forgot-password`, the first login attempt got `429` when both routes used `ThrottlePerMinute(5)`, and reached the login check (`422` for unknown credentials) when both kept `ThrottlePerMinute(5)` but each had its own bucket; with `AttemptThrottled`, the sixth wrong password in a minute got `422` with "Too many login attempts. Please try again in 12 seconds."; the limit is a token bucket ("a client may use its whole allowance in a burst, and then gets attempts back steadily over time"), so the right password was still refused 11 seconds later and logged in 13 seconds later; a successful login cleared the count; and two IPv6 addresses in one `/64` shared one count, for `AttemptThrottled` (the sixth wrong password, sent from the second address, got the wait message) and for a route throttle, while another `/64` and a second IPv4 address each had a count of their own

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
	"go.laravel.com/rate"
	"go.laravel.com/routing"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"
)

// ✅ The address is lowercased before validation and the login attempt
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

// ✅ Five attempts a minute for each email address and client network (an IPv4 address or an
// IPv6 /64), counted before the password check
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Login]()
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.AttemptThrottled(r, form.Email, form.Password, false, rate.PerMinute(5)); err != nil {
		return web.Fail(err)
	}

	return auth.RedirectIntended("/")
}

// ✅ Each route throttle counts on its own; the login route's limit also caps one client (a
// guest is counted by IPv4 address or IPv6 /64 network) trying many email addresses
func Routes(route *routing.Router, resetLink web.Handler) {
	route.Post("/login", Store).Middleware(middleware.ThrottlePerMinute(20).WithBucket("login"))
	route.Post("/forgot-password", resetLink).Middleware(middleware.ThrottlePerMinute(5).WithBucket("forgot-password"))
}
```

## Why

- **Users log in however they type their address**, and sign-up cannot create two accounts for one address
- **The login limit protects only the login**, and does not lock users out of other routes
- **Use `auth.Attempt` with `rate.Attempt` and `rate.Clear` only for your own key or message**: the docs show that version, which also counts before the password check and builds its key with `r.IPNetwork()`
- **Use the same transform on the sign-up and password-reset forms**, so every form stores and compares the same text
- **Lowercase the existing rows first**: an account stored as `Taylor@example.com` can no longer log in once the form lowercases the input, so lowercase the stored emails first (and resolve any duplicates it reveals) before turning the transform on. Lowercase them in Go with `strings.ToLower`, the same function the transform uses: SQLite's `lower()` changes only ASCII letters

Reference: `<docs>/authentication.md` (Attempting a login, Throttling login attempts, Logging in a user you already have) · `<docs>/rate-limiting.md` (Throttling routes, Clearing attempts) · `<docs>/validation.md` (Transforming input fields)
