---
title: Scope Inertia Prop Assertions So Every Field Is Checked
impact: HIGH
impactDescription: Prevents page tests that pass while the page sends a whole model, author's email and flags included
tags: laravel-go, testing, inertia, props, scope, data-exposure
---

## Scope Inertia Prop Assertions So Every Field Is Checked

**Impact: HIGH (Prevents page tests that pass while the page sends a whole model, author's email and flags included)**

## Why It Matters

- **`AssertProp` and `AssertPropMissing` check one path each**: the docs' own example is `AssertProp("user.name", "Taylor").AssertPropMissing("user.password")`, which passes while the page also sends the email and an admin flag
- **`AssertInertiaMatches` leaves the top level open**: "At the top level, you may leave props unchecked, including `errors` and the props that every page shares", and `Has("post")` marks the whole `post` object as checked without looking inside it
- **A scope is exhaustive**: "A scoped function fails if any prop inside the scoped object goes unasserted, catching unexpected props that slip onto a page, such as a user's email address on a public list"
- **The component check is real**: `AssertInertia` "also verifies that a matching page file exists in `resources/js/pages`" (when that folder exists)
- **Tested on go.laravel.com v0.4.0**: with the page sending the post loaded with its author, the Incorrect test passed; the Correct test failed with "has keys that no assertion checks" listing `post.user`, `post.user_id`, `post.votes` and more

## Incorrect

```go
package feature_test

import (
	"fmt"
	"testing"

	"go.laravel.com/webtest"

	"app/database/factories"
	"app/models"
	"app/tests"
)

// ❌ One path and one missing path are checked; the author's email and is_admin pass unnoticed
func TestThePostPageHidesTheAuthorsDetails(t *testing.T) {
	client := tests.New(t)
	author := client.Create(factories.User)
	post := client.Create(factories.Post.For(author), func(p *models.Post) { p.Published = true })

	client.Get(fmt.Sprintf("/pages/posts/%d", post.ID)).AssertOK().
		AssertInertia("Posts/Show").
		AssertProp("post.title", post.Title).
		AssertPropMissing("post.user.password").
		AssertInertiaMatches(func(props *webtest.JSON) { props.Has("post") })
}
```

## Correct

```go
package feature_test

import (
	"fmt"
	"testing"

	"go.laravel.com/webtest"

	"app/database/factories"
	"app/models"
	"app/tests"
)

// ✅ Every field of post, and of its author, is named
func TestThePostPageSendsOnlyWhatItShows(t *testing.T) {
	client := tests.New(t)
	author := client.Create(factories.User)
	post := client.Create(factories.Post.For(author), func(p *models.Post) { p.Published = true })

	client.Get(fmt.Sprintf("/pages/posts/%d", post.ID)).AssertOK().
		AssertInertia("Posts/Show").
		AssertInertiaMatches(func(props *webtest.JSON) {
			props.Scope("post", func(p *webtest.JSON) {
				p.Equals("id", post.ID).Equals("title", post.Title).
					Scope("author", func(a *webtest.JSON) { a.Equals("name", author.Name) })
			})
		})
}
```

## Why

- **A field added to `post` later fails the test**, until someone decides it may be public
- **Top-level props stay open** (the props every page shares live there), so keep a page's data inside named objects and scope each one; a private prop added at the top level is not caught

Reference: `<docs>/inertia.md` (Testing pages, Scoping assertions) · `<docs>/testing.md` (Testing Inertia pages) · Internal: `http-json-exhaustive`
