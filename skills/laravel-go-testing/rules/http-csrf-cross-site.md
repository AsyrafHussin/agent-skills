---
title: Send a Cross-Site Request to Test CSRF Protection
impact: HIGH
impactDescription: Prevents a route left out of CSRF protection from passing every test
tags: laravel-go, testing, csrf, sec-fetch-site, security
---

## Send a Cross-Site Request to Test CSRF Protection

**Impact: HIGH (Prevents a route left out of CSRF protection from passing every test)**

## Why It Matters

- **The test client is always same-origin**: "The client sends `Sec-Fetch-Site: same-origin` with each request, as a browser does for your own pages, so its requests pass CSRF protection without a token"
- **So CSRF is never exercised**: a route added to `ValidateCSRFToken`'s `Except` list (an over-broad `account/*`, for example) behaves the same in every ordinary test
- **How protection decides**: "If the browser's `Sec-Fetch-Site` header says the request comes from your application's own origin, the middleware lets the request through"; otherwise "the request must carry the CSRF token stored in the user's session. If the token is missing or doesn't match, the middleware rejects the request with a `403` response carrying an `X-CSRF-Error: token-mismatch` header"
- **One test per route that must stay protected**: send it with `WithHeader("Sec-Fetch-Site", "cross-site")` and check the refusal and the unchanged row. A test of one URL says nothing about other routes under a broad `Except` prefix
- **A `403` alone does not prove CSRF refused the request**: a policy denial is a `403` too. Check the error with `AssertError(middleware.ErrCSRFTokenMismatch)` (or the `X-CSRF-Error` header). That holds for the default token check; `OriginOnly` refuses with a plain `403` and the message `Origin mismatch.`, without that error or header. An app may also render its own response (an Inertia app can send the user back with a message), so assert what your app returns, and always the unchanged row
- **Apps on 0.2.x and earlier answer `419`**: v0.3.0 replaced the `419` with the `403`, so a test written for 0.2.x that expects `419` fails after the upgrade (the docs' `upgrade.md` and the `upgrading-laravel-go` skill cover the move)
- **Tested on go.laravel.com v0.3.0**: with `account/*` excluded from CSRF checks, the Incorrect test passed and the Correct test failed with "want status 403 Forbidden" and the row check; with the route protected, the refusal was a `403` with `middleware.ErrCSRFTokenMismatch` and `X-CSRF-Error: token-mismatch`; with `OriginOnly`, a `403` with `Origin mismatch.` and no `X-CSRF-Error` header; a policy denial was a `403` without the header

## Incorrect

```go
package feature_test

import (
	"net/url"
	"testing"

	"go.laravel.com/db"

	"app/database/factories"
	"app/tests"
)

// ❌ Same-origin by default: this passes whether or not the route is CSRF-protected
func TestUsersCanChangeTheirEmail(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.ActingAs(&user).Post("/account/email", url.Values{"email": {"new@example.com"}}).AssertRedirect("/dashboard")
	client.AssertDatabaseHas("users", db.Values{"id": user.ID, "email": "new@example.com"})
}
```

## Correct

```go
package feature_test

import (
	"net/url"
	"testing"

	"go.laravel.com/db"
	"go.laravel.com/middleware"

	"app/database/factories"
	"app/tests"
)

// ✅ A cross-site request without a token is refused by CSRF protection, and the email is unchanged
func TestAnotherSiteCannotChangeTheEmail(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.WithHeader("Sec-Fetch-Site", "cross-site").ActingAs(&user).
		Post("/account/email", url.Values{"email": {"attacker@example.com"}}).
		AssertForbidden().
		AssertError(middleware.ErrCSRFTokenMismatch)
	client.AssertDatabaseHas("users", db.Values{"id": user.ID, "email": user.Email})
}
```

## Why

- **The protection is tested, not assumed**: a later change that drops this route's protection fails the test
- **Keep the same-origin default for every other test**: it matches how your own pages call the app

Reference: `<docs>/testing.md` (Making requests, Customizing request headers, Testing errors) · `<docs>/csrf.md` (How Laravel protects your application, Excluding URIs from protection) · `<docs>/upgrade.md` (v0.3.0)
