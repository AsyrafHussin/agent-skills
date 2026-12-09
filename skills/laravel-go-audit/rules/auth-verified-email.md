---
title: Put RequireVerifiedEmail on Routes That Trust the Email Address
impact: HIGH
impactDescription: Prevents accounts that never proved they own their address from reaching billing, invites and other address-based features
tags: laravel-go, audit, authentication, email-verification, middleware
---

## Put RequireVerifiedEmail on Routes That Trust the Email Address

**Impact: HIGH (Prevents accounts that never proved they own their address from reaching billing, invites and other address-based features)**

## Why It Matters

- **Risk**: `auth.Authenticate` lets in every logged-in account. Only one middleware checks the address: "The `auth.RequireVerifiedEmail` middleware lets only those users through. Put it after `Authenticate`, since it needs a logged-in user". The docs' sign-up handler logs the new user in before they open the link, so any route without it is open to an account created with someone else's address
- **Since v0.3.0 the user type decides**: the user type implements `auth.MustVerifyEmail`, and "Whatever your fields are, `HasVerifiedEmail` now decides." Read that method in `models/user.go`: if it returns `true` for an address nobody verified, `RequireVerifiedEmail` lets that account through. A type without the method is no hole: "`auth.RequireVerifiedEmail` is the exception: it checks for `auth.MustVerifyEmail` when a logged-in user reaches it, and panics if the type lacks it."
- **Impact**: Billing, team invites, exports sent by email, and access granted by email domain (anyone at `@company.com`) go to an account that has not shown it owns the address
- **How to find it**: `grep -n 'HasVerifiedEmail' -A3 models/*.go` for the check itself. Then `laravel route:list --middleware`, and list the routes that have `auth.Authenticate` but not `auth.RequireVerifiedEmail`, and decide which of them act on or trust the address. Also read every handler that changes the email: "Whenever a user changes their email address, clear `email_verified_at` in the same update, and send a new verification link to the new address" (docs only, not tested here)
- **Tested on go.laravel.com v0.3.0**: against the Incorrect routes, a user with `email_verified_at` null got `200` from `/billing`. Against the Correct routes, the same user got `403` "Your email address is not verified." for a JSON request and `302` to `/email/verify` (the `verification.notice` route) in a browser, and a verified user got `200`. A user type with only `auth.Authenticatable` behind `RequireVerifiedEmail` got `500`, the panic saying the type "doesn't implement auth.MustVerifyEmail"

## Incorrect

```go
package billing

import (
	"go.laravel.com/auth"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

func Show(r *web.Request) *web.Response {
	user := r.User[models.User]()

	return web.JSON(map[string]string{"invoices_for": user.Email})
}

// ❌ Any signed-in account reaches billing, verified or not
func Routes(route *routing.Router) {
	route.Middleware(auth.Authenticate{}).Group(func(route *routing.Router) {
		route.Get("/billing", Show)
	})
}
```

## Correct

```go
package billing

import (
	"go.laravel.com/auth"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

func Show(r *web.Request) *web.Response {
	user := r.User[models.User]()

	return web.JSON(map[string]string{"invoices_for": user.Email})
}

// ✅ Only accounts that proved they own the address reach billing.
// Needs models.User to implement auth.MustVerifyEmail (HasVerifiedEmail and EmailForVerification, see below)
func Routes(route *routing.Router) {
	route.Middleware(auth.Authenticate{}, auth.RequireVerifiedEmail{}).Group(func(route *routing.Router) {
		route.Get("/billing", Show)
	})
}
```

Prerequisite: `models.User` implements `auth.MustVerifyEmail`, with value receivers, as `<docs>/verification.md` shows: `HasVerifiedEmail` returns `u.EmailVerifiedAt != nil` and `EmailForVerification` returns `u.Email`. Without them, `RequireVerifiedEmail` answers `500`.

## Why

- **The middleware checks the logged-in user on every request**, so the route stays closed until the user opens the link. Without a `verification.notice` route, browsers get the `403` too
- **Order matters**: it needs the user that `Authenticate` loaded, so it goes after it
- **Not every route needs it**: the profile page, logout and the verification routes themselves must stay open to unverified users

Reference: `<docs>/verification.md` (Requiring a verified email, Changing a user's email, Sending verification links) · Internal: `access-authorize-records`
