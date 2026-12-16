---
title: One Client per Test; Pass It to Helpers
impact: HIGH
impactDescription: Prevents assertions run on a second application that cannot see the request's rows, and pass whatever the request did
tags: laravel-go, testing, client, isolation, helpers, database
---

## One Client per Test; Pass It to Helpers

**Impact: HIGH (Prevents assertions run on a second application that cannot see the request's rows, and pass whatever the request did)**

## Why It Matters

- **Each `tests.New` is a new application**: "Each call to `tests.New` builds a new application that has its own services, clock, sessions, and configuration", with its own database on SQLite and its own transaction on PostgreSQL and MySQL
- **It cannot see the first client's rows**: "Rows that a test writes aren't visible to other connections" (on SQLite the second client even has a database of its own). A helper that calls `tests.New` again, then checks `AssertDatabaseMissing`, passes whenever no committed row matches, so a delete endpoint that deletes nothing goes green
- **Fakes and the clock are per client too**: a fake installed on one client records nothing from another
- **Pass the client (or `client.Context()`) into helpers**; never build a second client inside one
- **Tested on go.laravel.com v0.4.0**: with a delete handler that answered `204` and deleted nothing, the Incorrect test passed (the second client's table was empty) while the first client still had the row; the Correct test failed with "the row of models.Post ... exists, want it missing". On PostgreSQL 18 both clients used the same test database, the second client's transaction saw no posts and no users while the first client still had the row, and the Incorrect and Correct tests gave the same results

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

// ❌ The assertion runs on a second application whose database never had the post
func TestDeletingAPost(t *testing.T) {
	client := tests.New(t)
	owner := client.Create(factories.User)
	post := client.Create(factories.Post.For(owner))

	client.ActingAs(&owner).Post(fmt.Sprintf("/posts/%d/delete", post.ID), nil).AssertNoContent()

	checker := tests.New(t)
	checker.AssertDatabaseMissing("posts", db.Values{"id": post.ID})
}
```

## Correct

```go
package feature_test

import (
	"fmt"
	"testing"

	"app/database/factories"
	"app/tests"
)

// ✅ The same client sends the request and checks the row
func TestDeletingAPost(t *testing.T) {
	client := tests.New(t)
	owner := client.Create(factories.User)
	post := client.Create(factories.Post.For(owner))

	client.ActingAs(&owner).Post(fmt.Sprintf("/posts/%d/delete", post.ID), nil).AssertNoContent()

	client.AssertModelMissing(&post)
}
```

## Why

- **Every assertion looks at the application the request changed**

Reference: `<docs>/testing.md` (Writing tests, Refreshing the database, Database assertions) · Internal: `setup-parallel-tests`
