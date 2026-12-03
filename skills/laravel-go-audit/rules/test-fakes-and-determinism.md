---
title: In a Proof That Something Did Not Happen, Send Valid Input and Show It Can Happen
impact: MEDIUM
impactDescription: Prevents proof tests that pass on vulnerable code because the request failed for another reason
tags: laravel-go, audit, testing, fakes, mailtest, travel, determinism
---

## In a Proof That Something Did Not Happen, Send Valid Input and Show It Can Happen

**Impact: MEDIUM (Prevents proof tests that pass on vulnerable code because the request failed for another reason)**

## Why It Matters

- **Risk**: Many findings are about a side effect: a receipt mailed to an address the attacker chose, a job queued for someone else's record. The proof asserts that nothing was sent. That assertion passes whenever the request stops early: a missing field (`422`), a missing CSRF header, a redirect. A test that sends an empty form "proves" the fix on code that has none
- **Fakes, not real services**: "Build the client first, then pass it to each fake's `New`, which installs the fake in that client's application and returns it". A fake installed after the request records nothing (`laravel-go-testing`)
- **Determinism**: build the data with factories and read IDs from the rows, never hard-coded numbers. For expiry, move the app's clock with `client.Travel`; "Each test's application has its own clock, so tests running in parallel don't move each other's time". Never `time.Sleep`
- **How to find it**: in each proof test, look for a negative assertion (`AssertNothingSent`, `AssertNotPushed`, `AssertDatabaseMissing`) with no status assertion before it and no positive control after it
- **Tested on go.laravel.com v0.1.0**: against the handler with no authorization, the Incorrect test passed: the empty form returned `422` with `The email field is required.` and nothing was sent, while a valid form from the same user returned `204` and sent the receipt to `attacker@example.net`. Against the fixed handler the Correct test passed: `403`, nothing sent, then the owner's request `204` and exactly one receipt (`AssertSentTimes`) to the address. In `access-signed-urls`, `client.Travel(8 * 24 * time.Hour)` turned a seven-day link into `403` with `This link has expired.`

## Incorrect

```go
package feature_test

import (
	"strconv"
	"testing"

	"go.laravel.com/mailtest"
	"go.laravel.com/model"

	"app/database/factories"
	"app/models"
	"app/tests"
)

// ❌ The empty form fails validation, so nothing is sent whether or not the handler authorizes
func TestAuditReceiptGoesOnlyToTheOwnerWeak(t *testing.T) {
	client := tests.New(t)
	emails := mailtest.New(client)
	owner := client.Create(factories.User)
	other := client.Create(factories.User)
	order := models.Order{UserID: owner.ID, Email: owner.Email, Total: 4200}
	if err := model.Create(client.Context(), &order); err != nil {
		t.Fatal(err)
	}

	client.ActingAs(&other).PostJSON("/orders/"+strconv.FormatInt(order.ID, 10)+"/receipt-mails", map[string]string{})

	emails.AssertNothingSent()
}
```

## Correct

```go
package feature_test

import (
	"strconv"
	"testing"

	"go.laravel.com/mail"
	"go.laravel.com/mailtest"
	"go.laravel.com/model"

	"app/database/factories"
	"app/mails"
	"app/models"
	"app/tests"
)

// ✅ A valid request, its status, nothing sent, and a control that shows the mail can be sent
func TestAuditReceiptGoesOnlyToTheOwner(t *testing.T) {
	client := tests.New(t)
	emails := mailtest.New(client)
	owner := client.Create(factories.User)
	other := client.Create(factories.User)
	order := models.Order{UserID: owner.ID, Email: owner.Email, Total: 4200}
	if err := model.Create(client.Context(), &order); err != nil {
		t.Fatal(err)
	}
	path := "/orders/" + strconv.FormatInt(order.ID, 10) + "/receipt-mails"
	form := map[string]string{"email": "attacker@example.net"}

	client.ActingAs(&other).PostJSON(path, form).AssertForbidden()
	emails.AssertNothingSent()

	client.ActingAs(&owner).PostJSON(path, form).AssertNoContent()
	emails.AssertSent(func(m mails.OrderReceipt, email *mail.Email) bool {
		return m.Order.ID == order.ID && email.HasTo("attacker@example.net")
	})
	emails.AssertSentTimes[mails.OrderReceipt](1)
}
```

The handler under test authorizes with a `ViewOrder` policy, then validates `email`, then calls `mail.To(mail.Addr(form.Email)).Send(r, mails.OrderReceipt{Order: order})`.

## Why

- **Valid input makes the status mean something**: the only thing that can refuse the request is the control under test
- **The control shows the fake is listening**: the owner's request is recorded, so the empty list for the attacker is real
- **Same result on every run**: factories, the app's clock and fakes keep the proof from depending on data, time or the network

Reference: `<docs>/testing.md` (Fakes, Time travel) · `<docs>/mail.md` (Testing) · Internal: `audit-prove-with-tests`, `access-signed-urls`
