---
title: The Client Follows Redirects; Check the Page You Land On, or Stop at the Redirect
impact: HIGH
impactDescription: Prevents tests that pass when the redirect target is a 500, or when a guest lands on the login page
tags: laravel-go, testing, redirects, withoutredirects, assertredirect
---

## The Client Follows Redirects; Check the Page You Land On, or Stop at the Redirect

**Impact: HIGH (Prevents tests that pass when the redirect target is a 500, or when a guest lands on the login page)**

## Why It Matters

- **Redirects are followed** (to the same host, up to ten; a `307` or `308` only for `GET` and `HEAD`): "The client follows each redirect as a browser does ... `AssertRedirect` checks where the request you sent redirected, and the assertions after it check the page the visitor lands on"
- **`AssertRedirect` alone ignores the landing page**: after creating a post, the index it redirects to can answer `500` and the test still passes. The session assertions do not help either: they "read the session as the request you sent left it, before the client followed its redirect"
- **`AssertOK` on a protected page passes for a guest**: the guest is redirected to the login page, which answers `200`. The docs' `laptop.Get("/dashboard").AssertOK()` would pass after a logout too
- **Decide which response the test is about**: check the landing page's status and content, or use `WithoutRedirects()` to check the redirect itself
- **Name the target**: `AssertRedirect("/login")` with a path matches that path "on any host", so prefer `AssertRedirectToRoute("login")`, which checks the app's own URL
- **Tested on go.laravel.com v0.4.0**: with the posts index broken (a `500`), the Incorrect test passed and the Correct test failed with "want status 200 OK"; a guest's `Get("/dashboard").AssertOK()` passed on the login page

## Incorrect

```go
package feature_test

import (
	"net/url"
	"testing"

	"app/database/factories"
	"app/tests"
)

// ❌ Only the first response is checked; the page the user lands on can be a 500
func TestUsersCanCreateAPost(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.ActingAs(&user).Post("/posts", url.Values{"title": {"Hello"}}).
		AssertRedirect("/posts").
		AssertSessionHas("status", "Post created!")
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

// ✅ The redirect, then the page it lands on
func TestUsersCanCreateAPost(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.ActingAs(&user).Post("/posts", url.Values{"title": {"Hello"}}).
		AssertRedirectToRoute("posts.index").
		AssertOK().
		AssertSee("Post created!").
		AssertSee("Hello")
}

// ✅ For a guest, stop at the redirect instead of checking the login page's 200
func TestGuestsAreSentToTheLoginPage(t *testing.T) {
	client := tests.New(t)

	client.WithoutRedirects().Get("/dashboard").AssertRedirectToRoute("login")
}
```

## Why

- **Every status in the test belongs to the response the test means**

Reference: `<docs>/testing.md` (Following redirects, Redirect assertions, Status assertions) · Internal: `http-assert-valid-is-not-success`
