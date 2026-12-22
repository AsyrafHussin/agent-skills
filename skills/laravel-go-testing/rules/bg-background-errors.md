---
title: Assert Background Work's Errors on the Client
impact: HIGH
impactDescription: Prevents tests that pass while the request's background work fails, and flaky checks on the response
tags: laravel-go, testing, background, r-background, assertreported
---

## Assert Background Work's Errors on the Client

**Impact: HIGH (Prevents tests that pass while the request's background work fails, and flaky checks on the response)**

## Why It Matters

- **Tests wait for background work**: "When a handler starts background work, the request returns once the work has finished, so the test may check what the work did"
- **Its failure does not change the response**: "When the work returns an error or panics, Laravel reports it", but the response was already decided, so a status check passes while the webhook failed
- **Check reports on the client, not the response**: the response collects reports made while it was being built; a report from background work can land after that and be missed, so `res.AssertNothingReported()` catches it only some of the time. The client "checks every error the application reported during the test"
- **Tested on go.laravel.com v0.5.0**: with background work that always failed, the Incorrect test passed; the Correct test's `client.AssertNothingReported()` failed in all 100 runs, while the same check on the response caught it in 22 of 1,200 runs (twelve batches of 100, from 0 to 4 each), so it missed the failure in 1,178 runs. The rate depends on how long the work runs: work that failed before its first query was caught in 820 of 1,200 runs (from 62 to 74 each). The counts vary with machine load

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

// ❌ The background webhook failed, but the status and the row look right
func TestShippingAnOrder(t *testing.T) {
	client := tests.New(t)
	staff := client.Create(factories.User.State(factories.Admin))
	order := client.Create(factories.Order)

	client.ActingAs(&staff).Post(fmt.Sprintf("/orders/%d/shipped", order.ID), nil).AssertNoContent()
	client.AssertDatabaseHas("orders", db.Values{"id": order.ID, "status": "shipped"})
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

// ✅ The background work's effect is checked, and any error it reported fails the test
func TestShippingAnOrder(t *testing.T) {
	client := tests.New(t)
	staff := client.Create(factories.User.State(factories.Admin))
	order := client.Create(factories.Order)

	client.ActingAs(&staff).Post(fmt.Sprintf("/orders/%d/shipped", order.ID), nil).AssertNoContent()
	client.AssertDatabaseHas("orders", db.Values{"id": order.ID, "status": "shipped", "email": "notified@example.com"})
	client.AssertNothingReported()
}
```

`factories.Admin` is a state of the user factory that sets `is_admin`; only admins may mark an order shipped.

## Why

- **The test covers the work the response does not wait for in production**: its effect, and its errors
- **Expect a failure with `client.AssertReported(target)`**, for a test of the failure path

Reference: `<docs>/testing.md` (Introduction, Testing errors) · `<docs>/context.md` (Background work)
