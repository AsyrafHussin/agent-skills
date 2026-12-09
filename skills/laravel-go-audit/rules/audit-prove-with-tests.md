---
title: Prove Findings With a laraveltest Test That Fails Before the Fix
impact: CRITICAL
impactDescription: Turns a suspected hole into a repeatable test that also guards the fix
tags: laravel-go, audit, testing, proof, laraveltest, remediation
---

## Prove Findings With a laraveltest Test That Fails Before the Fix

**Impact: CRITICAL (Turns a suspected hole into a repeatable test that also guards the fix)**

## Why It Matters

- **Risk**: A finding argued from source can be wrong: a form's `Authorize` through `r.Validate`, middleware on the group, or a query limited to the user may already stop it. And a test that only shows the owner succeeding passes on a handler with no check at all
- **Impact**: False findings waste the owner's time; unproven real ones get dismissed; a weak test lets the hole come back
- **The docs' method**: "To test a handler's authorization, send requests as different users with `ActingAs`, and check each response"
- **How to find it**: for each candidate, write the request the attacker would send, as the test's other user
- **Tested on go.laravel.com v0.3.0**: against the handler that drops the `auth.Authorize` error, the Incorrect test's steps passed (guest `401`, owner `204`), while the Correct test's first step failed: the other user got `204` and the order became `cancelled`. Against the fixed handler the Correct test passed: `403`, the order still `pending`, and the user's own order `204` and `cancelled`. A request with `Sec-Fetch-Site: cross-site` and no token got `403` with `CSRF token mismatch.` and the header `X-CSRF-Error: token-mismatch`, and the order stayed `pending`

## Rules

1. **Prove on the test database only.** `tests.New` passes `laraveltest.RefreshDatabase`, so each test has its own database. Use factories and fakes (`mailtest.New`, `queuetest.New`, `httpclienttest.New`); never production, staging data or paid APIs (`test-fakes-and-determinism`).
2. **Assert the secure behaviour.** Write the test for what should happen (`AssertForbidden()`, `AssertNotFound()`), so it fails today and passes after the fix. If it fails for another reason, such as a `500` or a `422`, find that reason first.
3. **Check the data, not only the status.** A handler that writes and then authorizes answers `403` with the row already changed. Read the row with `AssertDatabaseHas` after each denied request.
4. **Add a control on the same user.** The same user succeeding on their own record shows the `403` is the ownership check, not a broken route or another gate.
5. **Fix at the decision point**: the policy call, the query, the route's middleware. Not the React page.
6. **Keep the test** as the regression test.

Details for v0.3.0:

- The JSON helpers (`GetJSON`, `DeleteJSON`) show a guest's status directly: `401` with `{"message":"Unauthenticated."}` on an `auth.Authenticate` route
- "The client sends `Sec-Fetch-Site: same-origin` with each request, as a browser does for your own pages, so its requests pass CSRF protection without a token". To prove a CSRF finding, send the request as another site would, with `WithHeader("Sec-Fetch-Site", "cross-site")`. Since v0.3.0 a refused token is a `403` with `X-CSRF-Error: token-mismatch` (it was `419` on 0.2.x). A policy denial is also a `403`, so check the header and the row, not the status alone
- Run one proof with `go test ./tests/feature -run TestName -count=1`

## Incorrect

```go
package feature_test

import (
	"strconv"
	"testing"

	"go.laravel.com/model"

	"app/database/factories"
	"app/models"
	"app/tests"
)

// ❌ Passes whether or not the handler checks who owns the order
func TestAuditCancellingAnOrderWeak(t *testing.T) {
	client := tests.New(t)
	owner := client.Create(factories.User)
	order := models.Order{UserID: owner.ID, Email: owner.Email, Total: 4200}
	if err := model.Create(client.Context(), &order); err != nil {
		t.Fatal(err)
	}
	path := "/orders/" + strconv.FormatInt(order.ID, 10)

	client.DeleteJSON(path, nil).AssertUnauthorized()
	client.ActingAs(&owner).DeleteJSON(path, nil).AssertNoContent()
}
```

## Correct

```go
package feature_test

import (
	"strconv"
	"testing"

	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/database/factories"
	"app/models"
	"app/tests"
)

// ✅ Fails while any signed-in user can cancel any order, passes once the handler checks
func TestAuditAnotherUserCannotCancelAnOrder(t *testing.T) {
	client := tests.New(t)
	owner := client.Create(factories.User)
	other := client.Create(factories.User)
	order := models.Order{UserID: owner.ID, Email: owner.Email, Total: 4200}
	own := models.Order{UserID: other.ID, Email: other.Email, Total: 100}
	for _, o := range []*models.Order{&order, &own} {
		if err := model.Create(client.Context(), o); err != nil {
			t.Fatal(err)
		}
	}

	client.ActingAs(&other).DeleteJSON("/orders/"+strconv.FormatInt(order.ID, 10), nil).AssertForbidden()
	client.AssertDatabaseHas("orders", db.Values{"id": order.ID, "status": "pending"})

	// The same user may cancel their own order, so the 403 above is the ownership check
	client.ActingAs(&other).DeleteJSON("/orders/"+strconv.FormatInt(own.ID, 10), nil).AssertNoContent()
	client.AssertDatabaseHas("orders", db.Values{"id": own.ID, "status": "cancelled"})
}
```

## Why

- **Repeatable**: anyone can run the test and see the result
- **Permanent**: the same test guards the fix
- **Cannot pass by accident**: the row check catches a denied request that still wrote, and the control catches a route that refuses everyone

Reference: `<docs>/testing.md` (Making requests, Acting as a user, Database assertions) · `<docs>/authorization.md` (Testing) · Internal: `audit-verdicts`, `access-authorize-records`, `test-fakes-and-determinism`
