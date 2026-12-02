---
title: Install Each Fake Once, Before the First Request
impact: CRITICAL
impactDescription: Prevents "nothing was pushed" tests that pass because the fake was installed after the work already ran
tags: laravel-go, testing, fakes, queuetest, mailtest, setup-order
---

## Install Each Fake Once, Before the First Request

**Impact: CRITICAL (Prevents "nothing was pushed" tests that pass because the fake was installed after the work already ran)**

## Why It Matters

- **A fake sees only what happens after it is installed**: "Build the client first, then pass it to each fake's `New`, which installs the fake in that client's application and returns it. Once the request has run, check what it sent with the fake's own assertions"
- **Installed late, it records nothing**: the request ran with no fake, so on the test's `sync` queue the job really ran, and the fake installed afterwards passes `AssertNotPushed` and `AssertNothingPushed`
- **One fake of each kind per application**: "An application holds one fake of each kind, so a second call to the same package's `New` for one client fails the test. Keep the fake that the first call returned". A helper that installs a fake, called by a test that installs it again, stops the test
- **Create rows before the fake when the assertions count dispatches**: "Create the rows your test needs before you install the fake ... so the fake records only what the request dispatched" (for model events, which factories dispatch too)
- **Tested on go.laravel.com v0.1.0**: with the declined-order branch dispatching `jobs.NotifyWarehouse`, the Incorrect test passed (the job ran on the sync queue before the fake existed); the Correct test failed with "expected no jobs.NotifyWarehouse to be dispatched, but 1 were"; a second `queuetest.New` for the same client failed the test with "the application under test has this kind of fake already"

## Incorrect

```go
package feature_test

import (
	"fmt"
	"testing"

	"go.laravel.com/queuetest"

	"app/database/factories"
	"app/jobs"
	"app/tests"
)

// ❌ The fake is installed after the request, so it has nothing to report
func TestADeclinedOrderDoesNotNotifyTheWarehouse(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.PostJSON(fmt.Sprintf("/api/orders?user_id=%d&total=5000&email=ada@example.com", user.ID), nil).AssertPaymentRequired()

	queued := queuetest.New(client)
	queued.AssertNotPushed[jobs.NotifyWarehouse]()
}
```

## Correct

```go
package feature_test

import (
	"fmt"
	"testing"

	"go.laravel.com/queuetest"

	"app/database/factories"
	"app/jobs"
	"app/tests"
)

// ✅ Rows first, then the fake, then the request
func TestADeclinedOrderDoesNotNotifyTheWarehouse(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	queued := queuetest.New(client)

	client.PostJSON(fmt.Sprintf("/api/orders?user_id=%d&total=5000&email=ada@example.com", user.ID), nil).AssertPaymentRequired()

	queued.AssertNotPushed[jobs.NotifyWarehouse]()
}
```

## Why

- **An empty fake means the request did nothing**, not that it did its work before the fake arrived
- **Helpers return the fakes they install**, so a test never installs a second one

Reference: `<docs>/testing.md` (Fakes) · `<docs>/events.md` (Testing events) · Internal: `fake-queue-vs-sync`
