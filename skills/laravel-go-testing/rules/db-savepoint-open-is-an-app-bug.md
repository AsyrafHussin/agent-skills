---
title: db.ErrSavepointOpen in a Test Is an App Bug, Not a Test Problem
impact: HIGH
impactDescription: Prevents "fixing" the test around a handler that runs queries outside its transaction in production
tags: laravel-go, testing, transactions, savepoint, refreshdatabase, context
---

## db.ErrSavepointOpen in a Test Is an App Bug, Not a Test Problem

**Impact: HIGH (Prevents "fixing" the test around a handler that runs queries outside its transaction in production)**

## Why It Matters

- **Tests run inside a transaction**: with `RefreshDatabase`, "your application's own transactions run as savepoints inside it"
- **A query with the outer context fails there**: "Inside a nested `db.Transaction`, run queries with the `ctx` that the inner function receives, because a query with the outer function's `ctx` fails with the same error" (`db.ErrSavepointOpen`). In the test, a handler that queries with `r` inside `db.Transaction(r, ..)` answers `500`
- **In production it misbehaves instead**: the same query runs on another connection, outside the transaction, so a read misses the row the transaction just wrote, and a write escapes the rollback (on SQLite, a write waits for the transaction's lock and fails)
- **Fix the handler, not the test**: pass the callback's `ctx`; never turn off `RefreshDatabase` or wrap the test to make the error go away
- **Tested on go.laravel.com v0.5.0**: in a test, the handler that counted orders with `r` inside its transaction answered `500` with `db.ErrSavepointOpen`; in a production-like run without the test transaction, it answered `200` with a count of 0, missing the order it had just created; with `ctx` it counted 1. On PostgreSQL 18 the same: the test answered `500` with `db.ErrSavepointOpen`, and without the test transaction the handler answered `200` with `{"orders":0}` with `r` and `{"orders":1}` with `ctx`; a write with `r` stayed after the rollback (the `laravel-go-best-practices` rule on transactions). MySQL rests on the docs

## Incorrect

```go
package feature_test

import (
	"testing"

	"app/database/factories"
	"app/tests"
)

// ❌ Treats the savepoint error as noise: the test only checks that the request did not succeed
func TestCountingOrdersIsFlakyInTests(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.ActingAs(&user).Post("/orders/count", nil).AssertServerError()
}
```

## Correct

```go
package feature_test

import (
	"testing"

	"app/database/factories"
	"app/tests"
)

// ✅ The handler must count the order it created in the same transaction
func TestCountingIncludesTheNewOrder(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.ActingAs(&user).Post("/orders/count", nil).AssertOK().AssertJSONPath("orders", 1)
}
```

## Why

- **A savepoint error in a test points at a query outside the transaction's `ctx`**: a call with `r`, or a goroutine of your own that queries without `db.Concurrent(ctx)` (the error message names both). Make sure every call inside `db.Transaction` uses the callback's `ctx` (the `laravel-go-best-practices` rule on transactions)

Reference: `<docs>/testing.md` (Refreshing the database) · `<docs>/database.md` (Transactions, Testing)
