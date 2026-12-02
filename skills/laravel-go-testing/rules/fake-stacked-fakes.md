---
title: Do Not Stack Fakes That Swallow Each Other's Work
impact: CRITICAL
impactDescription: Prevents assertions on one fake passing because another fake stopped the work from reaching it
tags: laravel-go, testing, eventtest, queuetest, notificationtest, mailtest
---

## Do Not Stack Fakes That Swallow Each Other's Work

**Impact: CRITICAL (Prevents assertions on one fake passing because another fake stopped the work from reaching it)**

## Why It Matters

- **The event fake stops the listeners of the events it fakes, queued ones included** (`eventtest.Only` and `eventtest.Except` leave the other events' listeners running): "Because the event fake keeps listeners from running at all, nothing reaches the queue when both fakes are installed. Use the queue fake on its own when you test queued listeners". With both installed, `AssertNotPushed` on the queued listener job of a faked event always passes, and `AssertPushed` always fails, unless the same job type is pushed some other way (dispatched directly, or by an event that is not faked)
- **The notification fake stops the email**: with `notificationtest` installed, a mail notification is recorded on it and never reaches `mailtest`, so `emails.AssertNothingSent()` passes while the customer was notified by email. Assert notification mail on the notification fake
- **Broadcasts are the same**: "An event fake records the event without broadcasting it, so use `broadcasttest.New` on its own when testing broadcasts"
- **One layer per assertion**: fake the layer the test asserts on, and let the layers above it run
- **Tested on go.laravel.com v0.1.0**: with the declined-order branch firing `OrderPlaced` (whose queued listener pushes `listeners.SendReceipt`), the Incorrect test with both fakes passed; the Correct test with only the queue fake failed with "expected no listeners.SendReceipt to be dispatched, but 1 were"; with both notification and mail fakes installed, `AssertNothingSent` on the mail fake passed while a notification email was recorded

## Incorrect

```go
package feature_test

import (
	"fmt"
	"testing"

	"go.laravel.com/eventtest"
	"go.laravel.com/queuetest"

	"app/database/factories"
	"app/listeners"
	"app/tests"
)

// ❌ The event fake keeps the queued listener from running, so its job never reaches the queue fake
func TestADeclinedOrderQueuesNoReceipt(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	eventtest.New(client)
	queued := queuetest.New(client)

	client.PostJSON(fmt.Sprintf("/api/orders?user_id=%d&total=5000&email=ada@example.com", user.ID), nil).AssertPaymentRequired()

	queued.AssertNotPushed[listeners.SendReceipt]()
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
	"app/listeners"
	"app/tests"
)

// ✅ Only the queue is faked, so the event runs its listeners and a pushed receipt job would show
func TestADeclinedOrderQueuesNoReceipt(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	queued := queuetest.New(client)

	client.PostJSON(fmt.Sprintf("/api/orders?user_id=%d&total=5000&email=ada@example.com", user.ID), nil).AssertPaymentRequired()

	queued.AssertNotPushed[listeners.SendReceipt]()
}
```

## Why

- **Each assertion can fail**: the work it checks for is free to reach the fake it reads
- **To check that the event itself fired**, use the event fake in a separate test, without the queue fake

Reference: `<docs>/events.md` (Testing events, Testing queued listeners) · `<docs>/notifications.md` (Testing) · `<docs>/broadcasting.md` (Testing) · Internal: `fake-mail-sent-vs-queued`
