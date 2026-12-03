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
- **Impact**: Billing, team invites, exports sent by email, and access granted by email domain (anyone at `@company.com`) go to an account that has not shown it owns the address
- **How to find it**: `laravel route:list --middleware`, then list the routes that have `auth.Authenticate` but not `auth.RequireVerifiedEmail`, and decide which of them act on or trust the address. Also read every handler that changes the email: "Whenever a user changes their email address, clear `email_verified_at` in the same update, and send a new verification link to the new address" (docs only, not tested here)
- **Tested on go.laravel.com v0.1.0**: against the Incorrect routes, a user with `email_verified_at` null got `200` from `/billing`. Against the Correct routes, the same user got `403` "Your email address is not verified." for a JSON request and `302` to `/email/verify` (the `verification.notice` route) in a browser, and a verified user got `200`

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

// ✅ Only accounts that proved they own the address reach billing
func Routes(route *routing.Router) {
	route.Middleware(auth.Authenticate{}, auth.RequireVerifiedEmail{}).Group(func(route *routing.Router) {
		route.Get("/billing", Show)
	})
}
```

## Why

- **The middleware checks the logged-in user on every request**, so the route stays closed until the user opens the link. Without a `verification.notice` route, browsers get the `403` too
- **Order matters**: it needs the user that `Authenticate` loaded, so it goes after it
- **Not every route needs it**: the profile page, logout and the verification routes themselves must stay open to unverified users

Reference: `<docs>/verification.md` (Requiring a verified email, Changing a user's email, Sending verification links) · Internal: `access-authorize-records`
