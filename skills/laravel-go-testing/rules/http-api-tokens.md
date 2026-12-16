---
title: Test API Routes with a Real Token, Not ActingAs
impact: CRITICAL
impactDescription: Prevents API tests that pass when the route has no guard, or a guard no real token can pass
tags: laravel-go, testing, api, tokens, request-guards, actingas
---

## Test API Routes with a Real Token, Not ActingAs

**Impact: CRITICAL (Prevents API tests that pass when the route has no guard, or a guard no real token can pass)**

## Why It Matters

- **`ActingAs` skips the request guard**: "`ActingAs` works on routes that a request guard protects too, without running the guard". A guard that never matches a real token (it compares the plain token with the stored hash, say) passes every `ActingAs` test while every real client gets `401`
- **It also hides a missing guard**: on a route with no `auth.Via`, `ActingAs` supplies the user anyway, while a real request panics reading the user (`has no authentication for models.User`) and answers `500`
- **Send the token the way clients do**: store it as the app stores it, then call the route with `WithToken`, and check a wrong token and no token too
- **No session on API routes**: "Because there's no session there, `Attempt`, `Login`, `Logout`, `LogoutCurrentDevice`, and `UpdatePassword` return an error on those routes", and the session assertions (`AssertGuest`, `AssertAuthenticated`) fail there ("the request had no session")
- **Tested on go.laravel.com v0.4.0**: with a guard that compared the plain token to the stored hash, the Incorrect test passed and the Correct test failed with "want status 200 OK"; with no guard on the route, the `ActingAs` test also passed while a guest request returned `500`

## Incorrect

```go
package feature_test

import (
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
```

## Correct

```go
package feature_test

import (
	"crypto/sha256"
	"encoding/hex"
	"testing"

	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/database/factories"
	"app/tests"
)

// ✅ The guard runs with the token a client sends; a wrong token and no token are rejected
func TestTheAPIReturnsTheTokensUser(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	sum := sha256.Sum256([]byte("plain-token-123"))
	if err := model.Update(client.Context(), &user, db.Values{"api_token": hex.EncodeToString(sum[:])}); err != nil {
		t.Fatal(err)
	}

	client.WithToken("plain-token-123").GetJSON("/api/me").AssertOK().AssertJSONPath("id", user.ID)
	client.WithToken("wrong-token").GetJSON("/api/me").AssertUnauthorized()
	client.GetJSON("/api/me").AssertUnauthorized()
}
```

The app stores the SHA-256 hash of each token in `users.api_token` and looks the user up by it, as the authentication docs' token guard does.

## Why

- **The test runs the code real clients run**: the guard, the hashing and the lookup
- **Guests and bad tokens are part of the contract**, and only real requests exercise them

Reference: `<docs>/authentication.md` (Stateless authentication, Testing) · `<docs>/testing.md` (Customizing request headers, Acting as a user) · Internal: `http-real-login-vs-acting-as`
