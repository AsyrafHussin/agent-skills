---
title: AssertValid Means "No Validation Errors", Not "It Worked"
impact: HIGH
impactDescription: Prevents form tests that pass while every valid submission fails with a 500
tags: laravel-go, testing, validation, assertvalid, forms
---

## AssertValid Means "No Validation Errors", Not "It Worked"

**Impact: HIGH (Prevents form tests that pass while every valid submission fails with a 500)**

## Why It Matters

- **`AssertValid` looks only for validation errors**: "`AssertValid(fields...)` | That none of the fields has an error, or with no fields, that validation passed". A `500` has no validation errors, so it passes
- **The docs' own example uses it as the only check** (`laptop.Put("/settings/password", ..).AssertValid()`); add the checks below
- **`AssertInvalid` fails when validation did not fail**, so it suits the negative test; send that request with `WithoutRedirects()`, so the errors are read from the response to the request you sent
- **Check the outcome**: the redirect, the flash message, the page it lands on, and the row
- **Tested on go.laravel.com v0.4.0**: with a handler that wrote to a column that does not exist (a `500` for every valid submission), the Incorrect test passed; the Correct test failed on the redirect to the route `profile` and with "no row in users has ... name=Taylor"

## Incorrect

```go
package feature_test

import (
	"net/url"
	"testing"

	"app/database/factories"
	"app/tests"
)

// ❌ A 500 has no validation errors, so this passes when saving is broken
func TestUsersCanUpdateTheirName(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.ActingAs(&user).Post("/profile", url.Values{"name": {"Taylor"}}).AssertValid()
}
```

## Correct

```go
package feature_test

import (
	"net/url"
	"testing"

	"go.laravel.com/db"

	"app/database/factories"
	"app/tests"
)

// ✅ The redirect, the message, the page it lands on, and the stored name
func TestUsersCanUpdateTheirName(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.ActingAs(&user).Post("/profile", url.Values{"name": {"Taylor"}}).
		AssertRedirectToRoute("profile").
		AssertValid().
		AssertSessionHas("status", "Profile saved.").
		AssertOK()
	client.AssertDatabaseHas("users", db.Values{"id": user.ID, "name": "Taylor"})
}
```

## Why

- **The test fails when saving fails**, not only when validation rejects the input

Reference: `<docs>/testing.md` (Validation assertions, Redirect assertions, Database assertions) · `<docs>/validation.md` (Testing) · Internal: `http-redirects-are-followed`
