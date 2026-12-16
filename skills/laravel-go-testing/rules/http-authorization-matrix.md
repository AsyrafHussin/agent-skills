---
title: Test Every Actor, and Check the Row After Each Denial
impact: CRITICAL
impactDescription: Prevents authorization tests that pass on routes with no authorization, or with a write before the check
tags: laravel-go, testing, authorization, policies, guests, actingas
---

## Test Every Actor, and Check the Row After Each Denial

**Impact: CRITICAL (Prevents authorization tests that pass on routes with no authorization, or with a write before the check)**

## Why It Matters

- **An owner-only test proves nothing about authorization**: the owner may change the post on a route with no `auth.Authenticate` and no policy, so a test that only sends the owner's request passes there
- **The docs' method**: "To test a handler's authorization, send requests as different users with `ActingAs`, and check each response". Cover the guest too: on a web route, `auth.Authenticate` sends guests to the login page
- **A denial is about the data, not the status**: a handler that writes and then authorizes answers `403` after changing the row. Check the row after each denied request
- **Stop at the redirect**: the client follows redirects, so check the guest with `WithoutRedirects()` and `AssertRedirectToRoute("login")` (`http-redirects-are-followed`)
- **Tested on go.laravel.com v0.4.0**: on a route with no authentication and no policy, the Incorrect test passed and the Correct test failed on the guest's redirect check for the route `login` and with "want status 403 Forbidden"; on a handler that wrote before authorizing, a test that only checked the `403` passed, and the row check failed

## Incorrect

```go
package feature_test

import (
	"fmt"
	"net/url"
	"testing"

	"go.laravel.com/db"

	"app/database/factories"
	"app/tests"
)

// ❌ Only the owner is tested, so a route anyone can call passes
func TestAuthorsCanRenameTheirPosts(t *testing.T) {
	client := tests.New(t)
	author := client.Create(factories.User)
	post := client.Create(factories.Post.For(author))

	client.ActingAs(&author).Put(fmt.Sprintf("/posts/%d", post.ID), url.Values{"title": {"Renamed"}}).
		AssertRedirectToRoute("posts.show", &post)
	client.AssertDatabaseHas("posts", db.Values{"id": post.ID, "title": "Renamed"})
}
```

## Correct

```go
package feature_test

import (
	"fmt"
	"net/url"
	"testing"

	"go.laravel.com/db"

	"app/database/factories"
	"app/tests"
)

// ✅ Guest, another user and the author, with the row checked after every request
func TestOnlyTheAuthorCanRenameAPost(t *testing.T) {
	client := tests.New(t)
	author := client.Create(factories.User)
	other := client.Create(factories.User)
	post := client.Create(factories.Post.For(author))
	target := fmt.Sprintf("/posts/%d", post.ID)

	client.WithoutRedirects().Put(target, url.Values{"title": {"By a guest"}}).AssertRedirectToRoute("login")
	client.AssertDatabaseHas("posts", db.Values{"id": post.ID, "title": post.Title})

	client.ActingAs(&other).Put(target, url.Values{"title": {"By someone else"}}).AssertForbidden()
	client.AssertDatabaseHas("posts", db.Values{"id": post.ID, "title": post.Title})

	client.ActingAs(&author).Put(target, url.Values{"title": {"Renamed"}}).AssertRedirectToRoute("posts.show", &post)
	client.AssertDatabaseHas("posts", db.Values{"id": post.ID, "title": "Renamed"})
}
```

## Why

- **Each test can fail for the bug it names**: a missing guard, a missing policy, or a write before the check
- **The skill a new app ships lists these cases**; this rule adds the row check and the redirect

Reference: `<docs>/authorization.md` (Testing) · `<docs>/authentication.md` (Protecting routes, Redirecting guests) · Internal: `http-redirects-are-followed`, `db-factory-for-the-acting-user`
