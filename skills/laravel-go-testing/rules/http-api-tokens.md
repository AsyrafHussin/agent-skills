---
title: Test API Routes with a Real Token, and Scopes with WithScopes
impact: CRITICAL
impactDescription: Prevents API tests that pass when the route has no guard, when tokens are not turned on, or when a read-only token can delete data
tags: laravel-go, testing, api, personal-access-tokens, scopes, actingas
---

## Test API Routes with a Real Token, and Scopes with WithScopes

**Impact: CRITICAL (Prevents API tests that pass when the route has no guard, when tokens are not turned on, or when a read-only token can delete data)**

## Why It Matters

- **`ActingAs` skips the request guard**: "`ActingAs` works on routes that a request guard protects too, without running the guard". An app that never set `m.Tokens = true` passes every `ActingAs` test while every real token gets `401`
- **It also hides a missing guard**: on a route without `auth.Authenticate`, `ActingAs` supplies the user anyway, while a real request without a user fails reading it and answers `500`
- **`ActingAs` grants every scope**: "Without `WithScopes`, the user is granted every scope", so a write route that forgot `auth.RequireScopes` passes. Test each scope a route needs with `ActingAs(..).WithScopes(..)`: "The test doesn't need to create a token"
- **Send one real token the way clients do**: create it with `auth.CreateToken`, call the route with `WithToken(token.PlainText())`, and check a wrong token and no token too
- **No session on API routes**: a bearer token "doesn't log the user in to your `web` routes", and the session assertions (`AssertGuest`, `AssertAuthenticated`) fail on API responses ("the request had no session")
- **Tested on go.laravel.com v0.7.0**: with `m.Tokens` left off, the Incorrect test passed and the Correct token test failed at `auth.CreateToken` ("enable personal access tokens by setting m.Tokens = true"); with no `auth.Authenticate` on `/api/me`, the `ActingAs` test also passed while a request without a token returned `500`; with the `auth.RequireScopes` middleware left off the delete route, the Incorrect test passed and the `WithScopes` test failed with "want status 403 Forbidden"

## Incorrect

```go
package feature_test

import (
	"fmt"
	"testing"

	"app/database/factories"
	"app/tests"
)

// ❌ The guard never runs, so a broken or missing guard passes
func TestTheAPIReturnsTheCurrentUser(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.ActingAs(&user).GetJSON("/api/me").AssertOK().AssertJSONPath("id", user.ID)
}

// ❌ ActingAs grants every scope, so a delete route without a scope check passes
func TestUsersCanDeleteTheirOrders(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	order := client.Create(factories.Order.For(user))

	client.ActingAs(&user).DeleteJSON(fmt.Sprintf("/api/orders/%d", order.ID)).AssertNoContent()
}
```

## Correct

```go
package feature_test

import (
	"fmt"
	"testing"

	"go.laravel.com/auth"

	"app/database/factories"
	"app/tests"
)

// ✅ The token guard runs with a real token; a wrong token and no token are rejected
func TestTheAPIReturnsTheTokensUser(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	token, err := auth.CreateToken(client.Context(), &user, "test")
	if err != nil {
		t.Fatal(err)
	}

	client.WithToken(token.PlainText()).GetJSON("/api/me").AssertOK().AssertJSONPath("id", user.ID)
	client.WithToken("wrong-token").GetJSON("/api/me").AssertUnauthorized()
	client.GetJSON("/api/me").AssertUnauthorized()
}

// ✅ A read-only token cannot delete; the order is still there
func TestAReadOnlyTokenCannotDeleteOrders(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	order := client.Create(factories.Order.For(user))

	client.ActingAs(&user).WithScopes("orders:read").
		DeleteJSON(fmt.Sprintf("/api/orders/%d", order.ID)).AssertForbidden()
	client.AssertModelExists(&order)
	client.ActingAs(&user).WithScopes("orders:delete").
		DeleteJSON(fmt.Sprintf("/api/orders/%d", order.ID)).AssertNoContent()
}
```

The app sets `m.Tokens = true` and creates the `personal_access_tokens` table with `auth.CreateTokensTable`; the delete route has `auth.RequireScopes("orders:delete")`.

## Why

- **The test runs the code real clients run**: the token lookup, its owner, and the scope check
- **Guests, bad tokens and missing scopes are part of the contract**, and only these requests exercise them

Reference: `<docs>/api-authentication.md` (Issuing tokens, Protecting routes, Checking scopes, Testing) · `<docs>/authentication.md` (Testing) · `<docs>/testing.md` (Customizing request headers) · Internal: `http-real-login-vs-acting-as`
