---
title: ActingAs Skips the Session; Test Login and Logout for Real
impact: CRITICAL
impactDescription: Prevents login, logout and session tests that pass while nobody is logged in or out
tags: laravel-go, testing, actingas, authentication, session, logout
---

## ActingAs Skips the Session; Test Login and Logout for Real

**Impact: CRITICAL (Prevents login, logout and session tests that pass while nobody is logged in or out)**

## Why It Matters

- **`ActingAs` is not a login**: it puts the user straight into the request's context, "bypassing passwords, sessions, and route request guards". The skill a new app ships calls it the tool "for session auth"; it is the opposite
- **The session assertions do not see it**: "The authentication assertions read the session, and `ActingAs` logs its user in without it. A request sent with `ActingAs` counts as a guest in these assertions unless the handler logs a user in". So `ActingAs(&user).Post("/logout").AssertGuest()` passes for a logout handler that does nothing
- **Use `ActingAs` to reach a page, not to test authentication**: when the test is about who is logged in, log in through the login route, then check what the next request sees
- **Tested on go.laravel.com v0.4.0**: with a logout handler that only redirects, the Incorrect test passed; the Correct test failed with "want no user logged in to the session, but the user with ID 1 is" and a failed redirect check for the route `login`; with a logout that redirected to `https://attacker.example/`, the Incorrect test passed and the Correct test failed with "want status 200 OK"

## Incorrect

```go
package feature_test

import (
	"testing"

	"app/database/factories"
	"app/tests"
)

// ❌ ActingAs never wrote the user to the session, so AssertGuest passes whether or not logout works
func TestUsersCanLogOut(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.ActingAs(&user).Post("/logout", nil).AssertRedirect("/").AssertGuest()
}
```

## Correct

```go
package feature_test

import (
	"net/url"
	"testing"

	"app/database/factories"
	"app/tests"
)

// ✅ A real login that the next request still sees, a real logout, and a guest after it
func TestUsersCanLogOut(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.Post("/login", url.Values{"email": {user.Email}, "password": {"password"}}).
		AssertRedirectToRoute("dashboard").
		AssertAuthenticatedAs(&user)
	client.WithoutRedirects().Get("/dashboard").AssertOK()

	client.Post("/logout", nil).AssertRedirect("/").AssertOK().AssertGuest()
	client.WithoutRedirects().Get("/dashboard").AssertRedirectToRoute("login")
}
```

The user factory's password is `password`, as in a new app.

## Why

- **The session is exercised end to end**: the login cookie, the guard, and its removal
- **Keep `ActingAs` for tests of other features**, where how the user logged in does not matter
- **`AssertOK` after `AssertRedirect("/")` keeps the landing page on the app**: the client follows redirects only to the same host, so a logout that sends the user to another site stops at the `302` and fails

Reference: `<docs>/testing.md` (Acting as a user, Cookies and sessions) · `<docs>/authentication.md` (Testing) · Internal: `http-api-tokens`
