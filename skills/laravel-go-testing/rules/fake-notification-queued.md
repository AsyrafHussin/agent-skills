---
title: Check Whether a Notification Was Queued, Not Only That It Was Sent
impact: HIGH
impactDescription: Prevents tests that pass when a notification is sent during the request instead of queued
tags: laravel-go, testing, notificationtest, notifications, queue
---

## Check Whether a Notification Was Queued, Not Only That It Was Sent

**Impact: HIGH (Prevents tests that pass when a notification is sent during the request instead of queued)**

## Why It Matters

- **Queue is the usual choice**: "Most handlers should queue notifications so HTTP responses don't wait on external providers", and "`Send` doesn't wait for the commit, so queue the notifications you send inside a transaction"
- **`AssertSentTo` records both**: it matches a notification that was sent and one that was queued, so a handler that switches from `Queue` to `Send` passes. The fake's "`Queued` field tells you whether it was queued rather than sent"
- **The recipient must match exactly**: the mail route is the full address, name included, so build the notifiable the way the app does
- **Assert notification mail on the notification fake**: with it installed, the email never reaches the mail fake (`fake-stacked-fakes`)
- **Tested on go.laravel.com v0.1.0**: with the shipping handler calling `notification.Send` instead of `Queue`, the Incorrect test passed and the Correct test failed with "no matching notifications.OrderShipped was sent to the *notifications.Customer"

## Incorrect

```go
package feature_test

import (
	"testing"

	"go.laravel.com/notificationtest"

	"app/notifications"
	"app/tests"
)

// ❌ Passes whether the notification was queued or sent during the request
func TestShippingNotifiesTheCustomer(t *testing.T) {
	client := tests.New(t)
	sent := notificationtest.New(client)

	client.PostJSON("/api/shipments?order_id=42", nil).AssertNoContent()

	sent.AssertSentTo[notifications.OrderShipped](&notifications.Customer{Name: "Ada", Email: "ada@example.com"})
}
```

## Correct

```go
package feature_test

import (
	"testing"

	"go.laravel.com/notificationtest"

	"app/notifications"
	"app/tests"
)

// ✅ The notification was queued, for the right order, with the right email
func TestShippingQueuesTheCustomerNotification(t *testing.T) {
	client := tests.New(t)
	sent := notificationtest.New(client)

	client.PostJSON("/api/shipments?order_id=42", nil).AssertNoContent()

	sent.AssertSentTo(&notifications.Customer{Name: "Ada", Email: "ada@example.com"}, func(s notificationtest.Sent[notifications.OrderShipped]) bool {
		return s.Queued && s.Notification.OrderID == 42 && s.Mail != nil && s.Mail.Subject == "Order #42 has shipped"
	})
	sent.AssertSentTimes[notifications.OrderShipped](1)
}
```

## Why

- **The test pins down how the notification leaves, and that it leaves once**, which decides whether the request waits on the provider and whether a rollback discards it

Reference: `<docs>/notifications.md` (Sending notifications, Queueing notifications, Testing) · Internal: `fake-stacked-fakes`
