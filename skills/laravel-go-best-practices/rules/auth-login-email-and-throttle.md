---
title: Lowercase the Login Email, Keep the Built-In Login Throttle, and Give Route Throttles Their Own Bucket
impact: HIGH
impactDescription: Prevents logins that fail on capital letters, a hand-made login limit that lets anyone lock a user out, and login limits shared with every other route
tags: laravel-go, authentication, login, throttle, rate-limiting, email
---

## Lowercase the Login Email, Keep the Built-In Login Throttle, and Give Route Throttles Their Own Bucket

**Impact: HIGH (Prevents logins that fail on capital letters, a hand-made login limit that lets anyone lock a user out, and login limits shared with every other route)**

## Why It Matters

- **Email comparison follows the database**: "On PostgreSQL and SQLite, text comparisons are case-sensitive, so `Taylor@example.com` and `taylor@example.com` don't match during sign-up or login. Adding `transform:"lowercase"` normalizes the email address before `model.Unique` and `auth.Attempt` run". Without it, a user who signed up in lower case cannot log in with a capital letter, and sign-up accepts the same address twice in different case
- **Logins are throttled for you since 0.6.0**: "To slow down password guessing, `auth.Attempt` and `auth.Validate` allow five attempts per minute for each login from the same client network. Laravel counts attempts by IPv4 address or IPv6 `/64` network. To change the limit on your login form, call `auth.AttemptThrottled`". "Laravel counts each attempt before checking the password and clears the count when the password matches. Once the user reaches the limit, Laravel sends them back to the form with a message on the login field telling them how many seconds to wait. JSON clients receive the same message with a `429` status"
- **Remove the limit you wrote yourself**: the upgrade guide says "If you count attempts yourself with `rate.Attempt`, remove that code". A hand-made key often leaves out the network: a key on the email alone lets anyone, from anywhere, send five wrong passwords and lock the real user out of their account for a minute. There is no option that turns the built-in limit off, so on review check that `AttemptThrottled`, where used, keeps a small limit
- **Same limit, same count**: route throttles are counted per client, not per route. "Routes with the same limit share each client's count ... To give a route a count of its own, chain `WithBucket` with a bucket name". A login throttle of 5 a minute without a bucket shares its count with every other route throttled at 5 a minute (password reset, resend verification), so one route's use locks the others. A route throttle with its own bucket still helps on the login route: the built-in limit counts per login, so it does not stop one client from trying many addresses. A route throttle counts a logged-in user by user ID and a guest by network: "For logged-in users, Laravel counts requests by user ID across devices and IP addresses". "Each IPv4 address gets its own limit. IPv6 addresses on the same `/64` network share a limit"
- **Several servers need a shared cache**: "If you run several servers, use a shared cache so they all enforce the same limit" (`ops-shared-cache-store`)
- **Tested on go.laravel.com v0.7.0** (PostgreSQL 18): a user stored as `taylor@example.com` got `422` logging in as `Taylor@Example.com` without the transform, and was logged in (`302`) with it; with a plain `auth.Attempt`, the sixth wrong password in a minute was sent back to the form with "Too many login attempts. Please try again in 12 seconds." on `email`, and a JSON login then got `429` with the same message; the limit is a token bucket ("a client may use its whole allowance in a burst, and then gets attempts back steadily over time"), so the right password was still refused 11 seconds later and logged in 13 seconds later; a successful login cleared the count; two IPv6 addresses in one `/64` shared one count, while another `/64` had a count of its own; after five wrong passwords from one address, the real user logged in from another address through `auth.Attempt`, and was refused through the hand-made limit keyed on the email; after five requests to `/forgot-password`, the first login attempt got `429` when both routes used `ThrottlePerMinute(5)`, and reached the login check (`422` for unknown credentials) when each had its own bucket

## Incorrect

```go
package sessions

import (
	"strings"

	"go.laravel.com/auth"
	"go.laravel.com/middleware"
	"go.laravel.com/rate"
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

// ❌ A second limit keyed on the email alone: five wrong passwords from anywhere lock the
// real user out, on top of the limit auth.Attempt already applies
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Login]()
	if err != nil {
		return web.Fail(err)
	}
	key := "login:" + strings.ToLower(form.Email)
	if _, err := rate.Attempt(r, key, rate.PerMinute(5)); err != nil {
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

// ✅ auth.Attempt allows five attempts a minute for each login and client network (an IPv4
// address or an IPv6 /64), counted before the password check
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

// ✅ Each route throttle counts on its own; the login route's limit also caps one client (a
// guest is counted by IPv4 address or IPv6 /64 network) trying many email addresses
func Routes(route *routing.Router, resetLink web.Handler) {
	route.Post("/login", Store).Middleware(middleware.ThrottlePerMinute(20).WithBucket("login"))
	route.Post("/forgot-password", resetLink).Middleware(middleware.ThrottlePerMinute(5).WithBucket("forgot-password"))
}
```

## Why

- **Users log in however they type their address**, and sign-up cannot create two accounts for one address
- **Password guessing is slowed per login and network**, so an attacker elsewhere cannot lock the real user out
- **The login route's own limit protects only the login**, and does not lock users out of other routes
- **`auth.AttemptThrottled` only changes the number**: use it for a stricter limit, such as `rate.PerMinute(3)`, not to loosen the limit for a client that complains
- **Use the same transform on the sign-up and password-reset forms**, so every form stores and compares the same text
- **Lowercase the existing rows first**: an account stored as `Taylor@example.com` can no longer log in once the form lowercases the input, so lowercase the stored emails first (and resolve any duplicates it reveals) before turning the transform on. Lowercase them in Go with `strings.ToLower`, the same function the transform uses: SQLite's `lower()` changes only ASCII letters

Reference: `<docs>/authentication.md` (Attempting a login, Throttling login attempts) · `<docs>/rate-limiting.md` (Throttling routes, Clearing attempts) · `<docs>/validation.md` (Transforming input fields) · `<docs>/upgrade.md` (v0.6.0) · Internal: `ops-shared-cache-store`, `auth-two-factor-on-every-login`
