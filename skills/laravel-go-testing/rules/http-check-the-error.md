---
title: Check the Error and the Reports, Not Only the Status
impact: HIGH
impactDescription: Prevents tests that pass on a reported failure behind a success message, or on a 404 from the wrong route
tags: laravel-go, testing, errors, assertreported, asserterror, status
---

## Check the Error and the Reports, Not Only the Status

**Impact: HIGH (Prevents tests that pass on a reported failure behind a success message, or on a 404 from the wrong route)**

## Why It Matters

- **A handler can report a failure and carry on**: code that calls `r.Report(err)` and still redirects with the `Stock saved.` message passes a test that checks the redirect and the flash. "`AssertNothingReported` checks that it reported no errors at all", and the row shows whether the write happened
- **A status can come from somewhere else**: a `404` from a typo in the test's path comes from the fallback route, not from the handler hiding a draft. "A response rendered for an error keeps the error it came from, so you can check the error itself ... `AssertError` checks the response's error as `errors.Is` does". A record the handler did not find is a `*db.NotFoundError`, which matches `sql.ErrNoRows`
- **Visit routes by name**: `client.GetRoute("posts.show", &draft)` builds the path from the route and the model. It and `client.Route` (for the URL itself) fail the test "if the route name or parameters are invalid", so the path cannot drift from the route
- **Errors outside a request**: "When `laravel.Report` reports an error outside a request, such as from a job, no response holds that error. Call `AssertReported` on the client instead"
- **Tested on go.laravel.com v0.5.0**: with the stock handler writing to a misspelled table and reporting the error, the Incorrect test passed; the Correct test failed with "the request reported *db.QueryError ... want none" and the row check; with a show page that served drafts to anyone, the Correct test's `AssertError(sql.ErrNoRows)` failed

## Incorrect

```go
package feature_test

import (
	"fmt"
	"net/url"
	"testing"

	"go.laravel.com/model"

	"app/database/factories"
	"app/models"
	"app/tests"
)

// ❌ The redirect and the flash look right while the write failed and was only reported
func TestStaffCanUpdateTheStock(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	product := models.Product{Name: "Lamp", Stock: 1}
	if err := model.Create(client.Context(), &product); err != nil {
		t.Fatal(err)
	}

	client.ActingAs(&user).Post(fmt.Sprintf("/products/%d/stock", product.ID), url.Values{"stock": {"5"}}).
		AssertRedirect("/products").
		AssertSessionHas("status", "Stock saved.")
}
```

## Correct

```go
package feature_test

import (
	"database/sql"
	"fmt"
	"net/url"
	"testing"

	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/database/factories"
	"app/models"
	"app/tests"
)

// ✅ Nothing was reported, and the row changed
func TestStaffCanUpdateTheStock(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	product := models.Product{Name: "Lamp", Stock: 1}
	if err := model.Create(client.Context(), &product); err != nil {
		t.Fatal(err)
	}

	client.ActingAs(&user).Post(fmt.Sprintf("/products/%d/stock", product.ID), url.Values{"stock": {"5"}}).
		AssertRedirectToRoute("products.index").
		AssertNothingReported()
	client.AssertDatabaseHas("products", db.Values{"id": product.ID, "stock": 5})
}

// ✅ The 404 is the handler's "not found", reached through the route's own name
func TestDraftsAreHiddenFromOtherUsers(t *testing.T) {
	client := tests.New(t)
	author := client.Create(factories.User)
	other := client.Create(factories.User)
	draft := client.Create(factories.Post.For(author), func(p *models.Post) { p.Published = false })

	client.ActingAs(&other).GetRoute("posts.show", &draft).
		AssertNotFound().
		AssertError(sql.ErrNoRows).
		AssertDontSee(draft.Title)
	client.ActingAs(&author).GetRoute("posts.show", &draft).AssertOK().AssertSee(draft.Title)
}
```

## Why

- **The test fails for the reason it names**: the failure, not the message; the missing record, not a missing route

Reference: `<docs>/testing.md` (Testing errors, Named routes) · `<docs>/errors.md` (Testing errors) · Internal: `http-assert-valid-is-not-success`
