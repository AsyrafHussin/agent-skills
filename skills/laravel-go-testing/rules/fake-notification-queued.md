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
- **Tested on go.laravel.com v0.5.0**: with the shipping handler calling `notification.Send` instead of `Queue`, the Incorrect test passed and the Correct test failed with "no matching notifications.OrderShipped was sent to the *notifications.Customer"

## Incorrect

```go
package feature_test

import (
	"fmt"
	"testing"

	"go.laravel.com/notificationtest"

	"app/database/factories"
	"app/notifications"
	"app/tests"
)

// ❌ Passes whether the notification was queued or sent during the request
func TestShippingNotifiesTheCustomer(t *testing.T) {
	client := tests.New(t)
	staff := client.Create(factories.User.State(factories.Admin))
	customer := client.Create(factories.User)
	order := client.Create(factories.Order.For(customer))
	sent := notificationtest.New(client)

	client.ActingAs(&staff).PostJSON(fmt.Sprintf("/api/shipments?order_id=%d", order.ID), nil).AssertNoContent()

	sent.AssertSentTo[notifications.OrderShipped](&notifications.Customer{Name: customer.Name, Email: customer.Email})
}
```

## Correct

```go
package feature_test

import (
	"fmt"
	"testing"

	"go.laravel.com/notificationtest"

	"app/database/factories"
	"app/notifications"
	"app/tests"
)

// ✅ The notification was queued, for the order shipped (not the other one), to its customer
func TestShippingQueuesTheCustomerNotification(t *testing.T) {
	client := tests.New(t)
	staff := client.Create(factories.User.State(factories.Admin))
	client.Create(factories.Order)
	customer := client.Create(factories.User)
	order := client.Create(factories.Order.For(customer))
	sent := notificationtest.New(client)

	client.ActingAs(&customer).PostJSON(fmt.Sprintf("/api/shipments?order_id=%d", order.ID), nil).AssertForbidden()
	client.ActingAs(&staff).PostJSON(fmt.Sprintf("/api/shipments?order_id=%d", order.ID), nil).AssertNoContent()

	sent.AssertSentTo(&notifications.Customer{Name: customer.Name, Email: customer.Email}, func(s notificationtest.Sent[notifications.OrderShipped]) bool {
		return s.Queued && s.Notification.OrderID == order.ID && s.Mail != nil && s.Mail.Subject == fmt.Sprintf("Order #%d has shipped", order.ID)
	})
	sent.AssertSentTimes[notifications.OrderShipped](1)
}
```

`factories.Admin` is a state of the user factory that sets `is_admin`; only admins may ship an order.

## Why

- **The test pins down how the notification leaves, and that it leaves once**, which decides whether the request waits on the provider and whether a rollback discards it

Reference: `<docs>/notifications.md` (Sending notifications, Queueing notifications, Testing) · Internal: `fake-stacked-fakes`
