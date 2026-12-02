---
title: Assert the Row by Its ID, With Values Only This Test Made
impact: HIGH
impactDescription: Prevents database assertions that pass because another row, or a seeded row, matches
tags: laravel-go, testing, database, assertdatabasehas, seeding
---

## Assert the Row by Its ID, With Values Only This Test Made

**Impact: HIGH (Prevents database assertions that pass because another row, or a seeded row, matches)**

## Why It Matters

- **`AssertDatabaseHas` matches any row**: "`AssertDatabaseHas(table, values)` | That a row has all the given column values". Without the ID, a handler that published the wrong post passes `AssertDatabaseHas("posts", {"published": true})`
- **Seeded rows match too**: with `SeedOnce`, "every test starts with the seeded rows, including tests that count or list rows". A test that invites `test@example.com` passes when the handler creates nothing, because the seeder made that user
- **Name the row, and check the rows that must not change**: include `id`, assert the untouched row too, and use values the test generated (`client.Faker().Unique().Email()`), or "assert against values your test set, or read them from the models the factory returned"
- **Tested on go.laravel.com v0.1.0**: with a handler that published the oldest draft instead of the one in the URL, the Incorrect test passed and the Correct test failed with "no row in posts has id=2 published=true"; with an invite handler that created nothing, a check on the seeded email passed

## Incorrect

```go
package feature_test

import (
	"fmt"
	"testing"

	"go.laravel.com/db"

	"app/database/factories"
	"app/tests"
)

// ❌ Any published post satisfies the assertion, including the wrong one
func TestPublishingAPost(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	client.Create(factories.Post.For("user", user))
	second := client.Create(factories.Post.For("user", user))

	client.Post(fmt.Sprintf("/posts/%d/publish", second.ID), nil).AssertNoContent()

	client.AssertDatabaseHas("posts", db.Values{"published": true})
}
```

## Correct

```go
package feature_test

import (
	"fmt"
	"testing"

	"go.laravel.com/db"

	"app/database/factories"
	"app/tests"
)

// ✅ The named post is published, and the other one is not
func TestPublishingAPost(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	first := client.Create(factories.Post.For("user", user))
	second := client.Create(factories.Post.For("user", user))

	client.Post(fmt.Sprintf("/posts/%d/publish", second.ID), nil).AssertNoContent()

	client.AssertDatabaseHas("posts", db.Values{"id": second.ID, "published": true})
	client.AssertDatabaseHas("posts", db.Values{"id": first.ID, "published": false})
}
```

## Why

- **The assertion points at the row the request was about**, and at the rows it must leave alone

Reference: `<docs>/testing.md` (Database assertions, Seeding the database) · `<docs>/factories.md` (Testing with factories)
