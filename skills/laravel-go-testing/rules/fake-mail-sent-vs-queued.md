---
title: Sent and Queued Mail Are Different Lists; Use the Assertions That Check Both
impact: HIGH
impactDescription: Prevents "no email" tests that pass while the code queues the email
tags: laravel-go, testing, mailtest, mail, queue
---

## Sent and Queued Mail Are Different Lists; Use the Assertions That Check Both

**Impact: HIGH (Prevents "no email" tests that pass while the code queues the email)**

## Why It Matters

- **The mail fake keeps two lists**: "`Send` counts as sent, and `Queue` counts as queued". `Emails()` and `QueuedEmails()` return "Every email that was sent, or queued, in order"
- **Some assertions read only one of them**: `AssertSentTimes[M](0)`, `Sent[M]()` and `Emails()` look only at sent mail, so a test that a declined order gets no receipt passes while the handler queues one
- **The negative assertions check both**: "`AssertNotSent[T]()` | No mailable of type `T` was sent or queued", and `AssertNothingSent()` fails on any sent or queued email
- **Positive assertions name the path**: `AssertSent` for mail sent in the request, `AssertQueued` for mail the queue delivers; with the mail fake installed, queued mail is recorded there and never reaches the queue fake
- **Tested on go.laravel.com v0.1.0**: with the declined-order branch queuing a receipt, the Incorrect test passed; the Correct test failed with "expected no mails.OrderReceipt to be sent, but 1 were queued"

## Incorrect

```go
package feature_test

import (
	"fmt"
	"testing"

	"go.laravel.com/mailtest"

	"app/database/factories"
	"app/mails"
	"app/tests"
)

// ❌ AssertSentTimes and Emails ignore queued mail, so a queued receipt passes
func TestADeclinedOrderGetsNoReceipt(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	emails := mailtest.New(client)

	client.PostJSON(fmt.Sprintf("/api/orders?user_id=%d&total=5000&email=ada@example.com", user.ID), nil).AssertPaymentRequired()

	emails.AssertSentTimes[mails.OrderReceipt](0)
	if n := len(emails.Emails()); n != 0 {
		t.Fatalf("%d emails sent", n)
	}
}
```

## Correct

```go
package feature_test

import (
	"fmt"
	"testing"

	"go.laravel.com/mailtest"

	"app/database/factories"
	"app/mails"
	"app/tests"
)

// ✅ Both assertions fail on a sent or a queued email
func TestADeclinedOrderGetsNoReceipt(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	emails := mailtest.New(client)

	client.PostJSON(fmt.Sprintf("/api/orders?user_id=%d&total=5000&email=ada@example.com", user.ID), nil).AssertPaymentRequired()

	emails.AssertNotSent[mails.OrderReceipt]()
	emails.AssertNothingSent()
}
```

## Why

- **"No email" means none, by either path**
- **Read the assertion table before choosing one**: some count only `Send`

Reference: `<docs>/mail.md` (Testing) · Internal: `fake-stacked-fakes`
