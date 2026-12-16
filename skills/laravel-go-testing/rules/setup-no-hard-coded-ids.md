---
title: Never Hard-Code IDs; Use the IDs of the Rows the Test Created
impact: HIGH
impactDescription: Prevents tests that pass on SQLite because a fresh test database starts at 1, and fail on PostgreSQL or MySQL
tags: laravel-go, testing, ids, sqlite, postgresql, factories
---

## Never Hard-Code IDs; Use the IDs of the Rows the Test Created

**Impact: HIGH (Prevents tests that pass on SQLite because a fresh test database starts at 1, and fail on PostgreSQL or MySQL)**

## Why It Matters

- **On SQLite every test starts at 1**: "On SQLite, each client gets a new database in memory instead", so unless migrations or seeders add rows, the first post of every test has ID 1, and `/posts/1` always finds it
- **So a hard-coded ID hides bugs**: a handler that ignores the route parameter and returns the first post passes a test that requests `/posts/1` and expects ID 1
- **On PostgreSQL and MySQL it breaks**: "Auto-increment IDs keep counting from one test to the next, because a rollback doesn't reset them. Assert the IDs that your application returns, not fixed ones like `1`." The skill a new app ships gives that reason; on SQLite the cause is the fresh database instead
- **Create two rows and ask for the second**: the test then fails if the handler ignores the ID
- **Tested on go.laravel.com v0.4.0** (SQLite): every test's first user had ID 1; with a handler that returned the oldest post whatever the URL said, the Incorrect test passed and the Correct test failed with a post ID of 1 instead of 2. On PostgreSQL 18 (`RefreshDatabase` on a copy of the `DATABASE_URL` database), a second test's first user had ID 2 after the first test's had 1; the Incorrect test passed only on a freshly built copy, where the post had ID 1, and on later runs failed, with a `404` with the working handler and with "got post 3, want 1" with that handler (the ID grows with each run); the Correct test passed with the working handler and failed with the broken one. MySQL rests on the docs

## Incorrect

```go
package feature_test

import (
	"testing"

	"app/database/factories"
	"app/models"
	"app/tests"
)

type postJSON struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}

func published(p *models.Post) { p.Published = true }

// ❌ In a fresh SQLite test database the only post has ID 1, so a handler that ignores {post} passes
func TestShowingAPost(t *testing.T) {
	client := tests.New(t)
	client.Create(factories.Post, published)

	got := client.GetJSON("/posts/1").AssertOK().JSON[postJSON]()
	if got.ID != 1 {
		t.Fatalf("got post %d, want 1", got.ID)
	}
}
```

## Correct

```go
package feature_test

import (
	"fmt"
	"testing"

	"app/database/factories"
	"app/models"
	"app/tests"
)

type postJSON struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}

func published(p *models.Post) { p.Published = true }

// ✅ Two posts, and the second one is requested by the ID the factory returned
func TestShowingAPost(t *testing.T) {
	client := tests.New(t)
	client.Create(factories.Post, published)
	second := client.Create(factories.Post, published)

	got := client.GetJSON(fmt.Sprintf("/posts/%d", second.ID)).AssertOK().JSON[postJSON]()
	if got.ID != second.ID || got.Title != second.Title {
		t.Fatalf("got post %d %q, want %d %q", got.ID, got.Title, second.ID, second.Title)
	}
}
```

## Why

- **The test does not depend on how the database numbers rows**, and fails when the handler ignores the ID

Reference: `<docs>/testing.md` (Refreshing the database) · `<docs>/factories.md` (Creating models with factories)
