# Laravel for Go Testing - Complete Guide

**Version:** 1.5.0
**Laravel for Go:** 0.7.x (tested 0.7.0)
**Go:** 1.27+
**Organization:** AsyrafHussin
**Date:** January 2027

## Overview

Testing apps built with Laravel for Go (the `go.laravel.com` module) with `go test` and `laraveltest`. Contains 28 rules across 6 categories. Each rule shows a test that passes while the app is broken, fails for the wrong reason or is flaky, and the test to write. Every example compiles against `go.laravel.com` v0.7.0, and each was run against a working and a deliberately broken test app (two rules are proved by repeated runs instead).

Laravel for Go is in beta: check APIs against the docs bundled with the installed version (`go list -m -f '{{.Dir}}/docs' go.laravel.com` prints their path). To move an app to a new version, use the `upgrading-laravel-go` skill a new app ships, with the docs' `upgrade.md`. Since v0.4.0, factories take the parent first and the relationship name last or not at all (`factories.Post.For(user)`), and the client visits named routes with `client.GetRoute`. Since v0.5.0, a mailable's `Build` and a notification's `Messages` take a `ctx`, so a test that calls one directly passes `client.Context()`. Since v0.3.0 a CSRF refusal is a `403` with `middleware.ErrCSRFTokenMismatch` instead of a `419` (`http-csrf-cross-site`). This guide complements the testing skill a new app ships in `.agents/skills/` (one of nine skills there), and corrects two points in it: `ActingAs` bypasses the session and request guards, and `schedule:run` can and should be tested on the test's clock. For app code use `laravel-go-best-practices`.

## Categories

This guide is organized into 6 categories:

1. **Fakes** (CRITICAL) — The sync queue, install order, stacked fakes, mail, stray requests and processes, notifications, disks
2. **HTTP** (CRITICAL) — Logins and tokens versus ActingAs, authorization, CSRF, AssertValid, redirects, JSON and Inertia assertions, errors
3. **Setup** (HIGH) — IDs, one client per test, parallel tests
4. **Database** (HIGH) — The right row, factory owners, savepoint errors
5. **Background Work** (HIGH) — Attempts, retries, Failed, Retryable, background errors, the schedule and ticks
6. **Time** (MEDIUM) — The application clock

## Reviewing Laravel for Go Tests

1. **Run the suite twice**: `go test ./...` and `go test -race ./...`; a test that only fails under `-race` or `-count=2` is sharing state (`setup-parallel-tests`)
2. **Search for these patterns.** A match is a place to read, not a finding

| Search for | What to confirm | Rule |
|---|---|---|
| Request tests that dispatch jobs, with no `queuetest.New` | The job's data and `Delay` are asserted on a queue fake | `fake-queue-vs-sync` |
| `queuetest.New`, `mailtest.New` and others after the first `client.Get`/`Post`; helpers that install fakes | Each fake is installed once, before the request | `fake-install-before-the-request` |
| `eventtest.New` with `queuetest.New`; `notificationtest.New` with `mailtest.New` | The assertion's fake is the one the work reaches | `fake-stacked-fakes` |
| `AssertSentTimes[..](0)`, `len(emails.Emails())` in "no email" tests | `AssertNotSent` or `AssertNothingSent` | `fake-mail-sent-vs-queued` |
| `httpclienttest.New`, `processtest.New` | `PreventStrayRequests`/`PreventStrayProcesses`, and `AssertSent`/`AssertRan`; specific patterns first | `fake-http-and-processes-strict` |
| `AssertSentTo` for notifications that must be queued | A match function that checks `Queued` | `fake-notification-queued` |
| `client.Disk(` with no `laraveltest.FakeDisk` | The disk is faked | `fake-disk` |
| `ActingAs` in tests of login, logout, sessions, or middleware that reads the user | A real login through the routes | `http-real-login-vs-acting-as` |
| `ActingAs` on `/api/` routes without `WithScopes`; hand-made token columns | `WithToken` with a token from `auth.CreateToken`, plus wrong and missing tokens; `ActingAs(..).WithScopes(..)` for each scope a route needs | `http-api-tokens` |
| Authorization tests with one actor; `AssertForbidden()` with no row check | Guest, other user, owner; the row checked after each | `http-authorization-matrix` |
| Routes in `ValidateCSRFToken`'s `Except`; forms that change accounts or money; `AssertStatus(419)` | A cross-site test expecting `403` with `AssertError(middleware.ErrCSRFTokenMismatch)` | `http-csrf-cross-site` |
| `AssertValid()` as the last assertion | The redirect, the landing page and the row | `http-assert-valid-is-not-success` |
| `AssertRedirect(..)` with nothing after it; `Get(protected).AssertOK()` | The landing page's status and content, or `WithoutRedirects` | `http-redirects-are-followed` |
| `AssertJSON`, `AssertJSONFragment`, `AssertJSONMissing(map..)`, `.Etc()` in tests about private fields | `AssertJSONMatches` without `Etc`, `AssertJSONMissingPath`, `AssertExactJSON` | `http-json-exhaustive` |
| `AssertProp` / `AssertPropMissing` for private fields; `Has("..")` | A `Scope` over the object | `http-inertia-scope` |
| Status-only error tests; handlers that call `r.Report` and carry on; hand-written paths | `AssertNothingReported`, `AssertError`, `client.GetRoute` | `http-check-the-error` |
| `"/posts/1"`, `"id": 1`, `== 1` | IDs of the rows the test created | `setup-no-hard-coded-ids` |
| `tests.New` inside helpers, or twice in a test | One client, passed to helpers | `setup-one-client-per-test` |
| Package-level counters or slices read by tests; `t.Parallel()` | State kept on the application | `setup-parallel-tests` |
| `AssertDatabaseHas` without `id`; seeded values in assertions | The row's `id`, and values the test generated | `db-assert-the-row-you-changed` |
| `client.Create(factories.Post)` in tests that act as an owner | `.For(owner)` | `db-factory-for-the-acting-user` |
| Tests that expect a `500`, or skip, around `db.ErrSavepointOpen` | The query is fixed to use the callback's `ctx` (or `db.Concurrent` in a goroutine) | `db-savepoint-open-is-an-app-bug` |
| `client.Attempt(..).AssertSucceeded()` with nothing after it | The job's effect is asserted | `bg-attempt-assert-the-effect` |
| Jobs with `Tries` or a `Failed` method tested only with `Attempt(job)` | `queuetest.Number(n)` for the last attempt `Tries` allows (a `RetryFor` window needs the worker); `Failed` checked (called directly, or through the worker when it reads the attempt) | `bg-attempt-retries-and-failed` |
| `AssertFailed`/`AssertFailedWith` on jobs whose retry repeats a side effect | `result.Retryable` checked | `bg-attempt-retryable` |
| Handlers with `r.Background`, tested by status only | `client.AssertNothingReported()` | `bg-background-errors` |
| Scheduled functions called directly; `client.Tick(` | A `schedule:run` test with time travel; the tick's `When` | `bg-schedule-and-ticks` |
| `time.Now()` in tests of stored times | `client.TravelTo` and `client.Now()` | `time-read-the-app-clock` |

3. **Report each finding** with the file and line, how the test can pass while the app is broken (or fail for the wrong reason), the rule, and the test from the rule's Correct example.

### References

- [Laravel for Go](https://laravel.com/go)
- [Laravel for Go testing documentation](https://laravel.com/go/docs/testing)
- [laravel/go skeleton](https://github.com/laravel/go)
- [laravel/go-framework](https://github.com/laravel/go-framework)


---

## Fake the Queue to Test Dispatching; Know What the Sync Queue Hides

**Impact: CRITICAL (Prevents tests that pass when a delay is missing, and tests that fail on a job error a worker would have retried)**

## Why It Matters

- **Tests run jobs inline**: "In tests, Laravel routes all jobs to the `sync` connection by default, even when a job, chain, batch, or queued notification names another connection. Unless you fake the queue, dispatched jobs execute immediately"
- **The sync queue ignores what matters in production**:
  - Delays: "The `sync` connection ignores delays and runs the job immediately". A test that checks the job's effect passes when the code forgot `queue.Delay`, and the reminder meant for tomorrow goes out at once in production
  - Retries: `sync` "Runs each job as soon as you dispatch it, in the current process, and returns its error from the dispatch". A job with `Tries: 3` that fails its first try turns the request into a `500` in the test, although a worker would retry it
- **Fake the queue to test the dispatch**: `queuetest.New` records the job with its `Delay` and `Queue`, so the test checks what was queued and when; test the job's own work separately with `client.Attempt` (`bg-attempt-assert-the-effect`)
- **`Connection` cannot check `OnConnection` in an app test**: the docs say "`Connection` reflects the connection requested at dispatch", but under `APP_ENV=testing` the queue routes every job to the test's connection before the fake records it, so a job sent with `OnConnection("redis")` is recorded with `Connection == "sync"` (or the connection set with `laraveltest.Queue`)
- **Tested on go.laravel.com v0.7.0**: with the delay removed from the handler, the Incorrect test still passed; the Correct test failed with "expected a jobs.SendReminder that matches, but none of the 1 dispatched matches"; a job dispatched with `OnConnection("redis")` was recorded with `Connection` `"sync"`

## Incorrect

```go
package feature_test

import (
	"testing"

	"app/database/factories"
	"app/jobs"
	"app/tests"
)

// ❌ The sync queue runs the reminder at once, so this passes whether or not the handler delays it
func TestBookingSendsAReminder(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	before := jobs.RemindersSent.Load()

	client.ActingAs(&user).PostJSON("/api/reminders", nil).AssertAccepted()

	if got := jobs.RemindersSent.Load() - before; got != 1 {
		t.Fatalf("reminder ran %d times, want 1", got)
	}
}
```

## Correct

```go
package feature_test

import (
	"testing"
	"time"

	"go.laravel.com/queuetest"

	"app/database/factories"
	"app/jobs"
	"app/tests"
)

// ✅ The fake records the job and its delay instead of running it
func TestBookingQueuesAReminderForAnHourLater(t *testing.T) {
	client := tests.New(t)
	queued := queuetest.New(client)
	user := client.Create(factories.User)

	client.ActingAs(&user).PostJSON("/api/reminders", nil).AssertAccepted()

	queued.AssertPushedTimes[jobs.SendReminder](1)
	queued.AssertPushed(func(job queuetest.Job[jobs.SendReminder]) bool {
		return job.Job.UserID == user.ID && job.Delay == time.Hour
	})
}
```

## Why

- **The test checks the contract between the request and the worker**: which job, with what data, and when
- **Job failures are tested where they belong**: with `client.Attempt` and `queuetest.Number(n)`, not by a request that fails because the sync queue ran the job inline

Reference: `<docs>/queues.md` (Connections and queues, Testing, Faking the queue, Testing a job) · `<docs>/testing.md` (Fakes) · Internal: `bg-attempt-assert-the-effect`, `fake-install-before-the-request`

---

## Install Each Fake Once, Before the First Request

**Impact: CRITICAL (Prevents "nothing was pushed" tests that pass because the fake was installed after the work already ran)**

## Why It Matters

- **A fake sees only what happens after it is installed**: "Build the client first, then pass it to each fake's `New`, which installs the fake in that client's application and returns it. Once the request has run, check what it sent with the fake's own assertions"
- **Installed late, it records nothing**: the request ran with no fake, so on the test's `sync` queue the job really ran, and the fake installed afterwards passes `AssertNotPushed` and `AssertNothingPushed`
- **One fake of each kind per application**: "An application holds one fake of each kind, so a second call to the same package's `New` for one client fails the test. Keep the fake that the first call returned". A helper that installs a fake, called by a test that installs it again, stops the test
- **Create rows before the fake when the assertions count dispatches**: "Create the rows your test needs before you install the fake ... so the fake records only what the request dispatched" (for model events, which factories dispatch too)
- **Tested on go.laravel.com v0.7.0**: with the declined-order branch dispatching `jobs.NotifyWarehouse`, the Incorrect test passed (the job ran on the sync queue before the fake existed); the Correct test failed with "expected no jobs.NotifyWarehouse to be dispatched, but 1 were"; a second `queuetest.New` for the same client failed the test with "the application under test has this kind of fake already"

## Incorrect

```go
package feature_test

import (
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

	client.ActingAs(&user).PostJSON("/api/orders?total=5000", nil).AssertPaymentRequired()

	queued := queuetest.New(client)
	queued.AssertNotPushed[jobs.NotifyWarehouse]()
}
```

## Correct

```go
package feature_test

import (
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

	client.ActingAs(&user).PostJSON("/api/orders?total=5000", nil).AssertPaymentRequired()

	queued.AssertNotPushed[jobs.NotifyWarehouse]()
}
```

## Why

- **An empty fake means the request did nothing**, not that it did its work before the fake arrived
- **Helpers return the fakes they install**, so a test never installs a second one

Reference: `<docs>/testing.md` (Fakes) · `<docs>/events.md` (Testing events) · Internal: `fake-queue-vs-sync`

---

## Do Not Stack Fakes That Swallow Each Other's Work

**Impact: CRITICAL (Prevents assertions on one fake passing because another fake stopped the work from reaching it)**

## Why It Matters

- **The event fake stops the listeners of the events it fakes, queued ones included** (`eventtest.Only` and `eventtest.Except` leave the other events' listeners running): "Because the event fake keeps listeners from running at all, nothing reaches the queue when both fakes are installed. Use the queue fake on its own when you test queued listeners". With both installed, `AssertNotPushed` on the queued listener job of a faked event always passes, and `AssertPushed` always fails, unless the same job type is pushed some other way (dispatched directly, or by an event that is not faked)
- **The notification fake stops the email**: with `notificationtest` installed, a mail notification is recorded on it and never reaches `mailtest`, so `emails.AssertNothingSent()` passes while the customer was notified by email. Assert notification mail on the notification fake
- **Broadcasts are the same**: "An event fake records the event without broadcasting it, so use `broadcasttest.New` on its own when testing broadcasts"
- **One layer per assertion**: fake the layer the test asserts on, and let the layers above it run
- **Tested on go.laravel.com v0.7.0**: with the declined-order branch firing `OrderPlaced` (whose queued listener pushes `listeners.SendReceipt`), the Incorrect test with both fakes passed; the Correct test with only the queue fake failed with "expected no listeners.SendReceipt to be dispatched, but 1 were"; with both notification and mail fakes installed, `AssertNothingSent` on the mail fake passed while a notification email was recorded

## Incorrect

```go
package feature_test

import (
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

	client.ActingAs(&user).PostJSON("/api/orders?total=5000", nil).AssertPaymentRequired()

	queued.AssertNotPushed[listeners.SendReceipt]()
}
```

## Correct

```go
package feature_test

import (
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

	client.ActingAs(&user).PostJSON("/api/orders?total=5000", nil).AssertPaymentRequired()

	queued.AssertNotPushed[listeners.SendReceipt]()
}
```

## Why

- **Each assertion can fail**: the work it checks for is free to reach the fake it reads
- **To check that the event itself fired**, use the event fake in a separate test, without the queue fake

Reference: `<docs>/events.md` (Testing events, Testing queued listeners) · `<docs>/notifications.md` (Testing) · `<docs>/broadcasting.md` (Testing) · Internal: `fake-mail-sent-vs-queued`

---

## Sent and Queued Mail Are Different Lists; Use the Assertions That Check Both

**Impact: HIGH (Prevents "no email" tests that pass while the code queues the email)**

## Why It Matters

- **The mail fake keeps two lists**: "`Send` counts as sent, and `Queue` counts as queued". `Emails()` and `QueuedEmails()` return "Every email that was sent, or queued, in order"
- **Some assertions read only one of them**: `AssertSentTimes[M](0)`, `Sent[M]()` and `Emails()` look only at sent mail, so a test that a declined order gets no receipt passes while the handler queues one
- **The negative assertions check both**: "`AssertNotSent[T]()` | No mailable of type `T` was sent or queued", and `AssertNothingSent()` fails on any sent or queued email
- **Positive assertions name the path**: `AssertSent` for mail sent in the request, `AssertQueued` for mail the queue delivers; with the mail fake installed, queued mail is recorded there and never reaches the queue fake
- **Tested on go.laravel.com v0.7.0**: with the declined-order branch queuing a receipt, the Incorrect test passed; the Correct test failed with "expected no mails.OrderReceipt to be sent, but 1 were queued"

## Incorrect

```go
package feature_test

import (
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

	client.ActingAs(&user).PostJSON("/api/orders?total=5000", nil).AssertPaymentRequired()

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

	client.ActingAs(&user).PostJSON("/api/orders?total=5000", nil).AssertPaymentRequired()

	emails.AssertNotSent[mails.OrderReceipt]()
	emails.AssertNothingSent()
}
```

## Why

- **"No email" means none, by either path**
- **Read the assertion table before choosing one**: some count only `Send`

Reference: `<docs>/mail.md` (Testing) · Internal: `fake-stacked-fakes`

---

## Prevent Stray HTTP Requests and Processes, and Assert What Was Sent

**Impact: HIGH (Prevents tests that pass while the code calls the wrong URL or runs a mistyped command)**

## Why It Matters

- **An unmatched request succeeds**: "A request that no pattern matches gets an empty `200`. To make sure your test fakes every request it expects, call `PreventStrayRequests`". Code that posts to the wrong URL gets a `200` and carries on as if the call worked
- **Processes are the same**: "A process that no pattern matches gets an empty, successful result. To make sure your test fakes every process it expects, call `PreventStrayProcesses`"
- **The first matching pattern answers**: "Each request gets the answer of the first pattern that matches it", so a catch-all registered first swallows the specific stub after it
- **Assert the call itself**: a stub that answers is not proof the code called it; check the method, URL and body with `AssertSent`, and a command with `AssertRan`
- **A refused call is an error the code must not swallow**: a stray request or process gets `ErrNotFaked` and is not recorded, so the test catches it only through the code's own error handling (the response or the result the test checks)
- **Tested on go.laravel.com v0.7.0**: with the handler posting to `/v1/charge` instead of `/v1/charges`, the Incorrect test passed (the stray request got an empty `200`); the Correct test failed with "no fake matches POST https://api.pay.example/v1/charge, and stray requests are prevented"; a deploy handler running `git pul` passed a test with no `PreventStrayProcesses`, and failed one with it

## Incorrect

```go
package feature_test

import (
	"testing"

	"go.laravel.com/httpclienttest"

	"app/database/factories"
	"app/tests"
)

// ❌ A request to any other URL also gets a 200, so a wrong endpoint passes
func TestChargingACard(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	httpclienttest.New(client).
		Respond("api.pay.example/v1/charges", httpclienttest.JSON(map[string]string{"id": "ch_1"}))

	client.ActingAs(&user).PostJSON("/api/charges?amount=500", nil).AssertOK().AssertJSON(map[string]string{"status": "paid"})
}
```

## Correct

```go
package feature_test

import (
	"testing"

	"go.laravel.com/httpclienttest"

	"app/database/factories"
	"app/tests"
)

// ✅ Unexpected requests are refused with an error the code sees, and the expected one is checked
func TestChargingACard(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	pay := httpclienttest.New(client).
		Respond("api.pay.example/v1/charges", httpclienttest.JSON(map[string]string{"id": "ch_1"})).
		PreventStrayRequests()

	client.ActingAs(&user).PostJSON("/api/charges?amount=500", nil).AssertOK().AssertJSON(map[string]string{"status": "paid"})

	pay.AssertSent(func(req *httpclienttest.Request) bool {
		return req.Method == "POST" && req.URL == "https://api.pay.example/v1/charges" && req.Data()["amount"] == float64(500)
	})
}
```

```go
package feature_test

import (
	"testing"

	"go.laravel.com/processtest"

	"app/database/factories"
	"app/tests"
)

// ✅ The exact command is faked and asserted; any other command is refused with an error
func TestDeployingPullsTheLatestCode(t *testing.T) {
	client := tests.New(t)
	admin := client.Create(factories.User.State(factories.Admin))
	processes := processtest.New(client).
		Respond("git pull --ff-only", processtest.Result{Output: "Already up to date.\n"}).
		PreventStrayProcesses()

	client.ActingAs(&admin).PostJSON("/api/deploys", nil).AssertOK()

	processes.AssertRan("git pull --ff-only")
}
```

`factories.Admin` is a state of the user factory that sets `is_admin`; only admins may deploy.

## Why

- **The fake answers only what the test expects**, so a wrong URL or command becomes an error, which the test sees when the code returns or reports it (pair with `client.AssertNothingReported()` for code that reports and carries on)
- **Register specific patterns before general ones**, or leave out the catch-all

Reference: `<docs>/http-client.md` (Faking responses, Inspecting requests, Stray requests) · `<docs>/processes.md` (Faking results, Preventing stray processes, Available assertions)

---

## Check Whether a Notification Was Queued, Not Only That It Was Sent

**Impact: HIGH (Prevents tests that pass when a notification is sent during the request instead of queued)**

## Why It Matters

- **Queue is the usual choice**: "Most handlers should queue notifications so HTTP responses don't wait on external providers", and "`Send` doesn't wait for the commit, so queue the notifications you send inside a transaction"
- **`AssertSentTo` records both**: it matches a notification that was sent and one that was queued, so a handler that switches from `Queue` to `Send` passes. The fake's "`Queued` field tells you whether it was queued rather than sent"
- **The recipient must match exactly**: the mail route is the full address, name included, so build the notifiable the way the app does
- **Assert notification mail on the notification fake**: with it installed, the email never reaches the mail fake (`fake-stacked-fakes`)
- **Tested on go.laravel.com v0.7.0**: with the shipping handler calling `notification.Send` instead of `Queue`, the Incorrect test passed and the Correct test failed with "no matching notifications.OrderShipped was sent to the *notifications.Customer"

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

---

## Fake Every Disk a Test Writes To

**Impact: HIGH (Prevents tests that write into the app's real storage and pass on files an earlier run left behind)**

## Why It Matters

- **Without a fake, tests use the real disk**: `client.Disk("public")` is the app's own `storage/app/public` unless the disk is faked. A test writes there, nothing cleans it up, and git ignores it
- **Leftover files make later runs pass**: once a passing run has written `avatars/ada.txt`, `AssertExists` keeps passing after the handler stops writing the file
- **The fake is empty and private to the test**: "Pass `laraveltest.FakeDisk` the disks to fake when you build a test's client, and Laravel replaces each one, including `s3`, with an isolated, empty temporary directory for the duration of the test". "Each test's fake is a directory of its own, so tests that run at the same time never share files"
- **Check the contents**, not only that a file exists
- **Tested on go.laravel.com v0.7.0**: on a clean checkout the Incorrect test failed against a handler that writes nothing; after one passing run against the working handler it passed against the broken one, because the file was still in `storage/app/public`; the Correct test failed against the broken handler every time

## Incorrect

```go
package feature_test

import (
	"testing"

	"app/tests"
)

// ❌ Writes to the real public disk, and passes on a file an earlier run left there
func TestUploadingAnAvatar(t *testing.T) {
	client := tests.New(t)

	client.PostJSON("/api/avatars?name=ada", nil).AssertCreated()

	client.Disk("public").AssertExists("avatars/ada.txt")
}
```

## Correct

```go
package feature_test

import (
	"testing"

	"go.laravel.com/laraveltest"

	"app/tests"
)

// ✅ A fresh, empty disk for this test; the contents are checked
func TestUploadingAnAvatar(t *testing.T) {
	client := tests.New(t, laraveltest.FakeDisk("public"))

	client.PostJSON("/api/avatars?name=ada", nil).AssertCreated()

	client.Disk("public").AssertContents("avatars/ada.txt", "avatar of ada")
}
```

## Why

- **Every run starts from nothing**, so a pass means this run wrote the file
- **Fake the default disk with `laraveltest.FakeDisk()`** when the code writes through `storage.Put`

Reference: `<docs>/filesystem.md` (Testing) · `<docs>/testing.md` (Configuring your tests)

---

## ActingAs Skips the Session; Test Login and Logout for Real

**Impact: CRITICAL (Prevents login, logout and session tests that pass while nobody is logged in or out)**

## Why It Matters

- **`ActingAs` is not a login**: it puts the user straight into the request's context, "bypassing passwords, sessions, and route request guards". The skill a new app ships calls it the tool "for session auth"; it is the opposite
- **The session assertions do not see it**: "The authentication assertions read the session, and `ActingAs` logs its user in without it. A request sent with `ActingAs` counts as a guest in these assertions unless the handler logs a user in". So `ActingAs(&user).Post("/logout").AssertGuest()` passes for a logout handler that does nothing
- **Use `ActingAs` to reach a page, not to test authentication**: when the test is about who is logged in, log in through the login route, then check what the next request sees
- **Tested on go.laravel.com v0.7.0**: with a logout handler that only redirects, the Incorrect test passed; the Correct test failed with "want no user logged in to the session, but the user with ID 1 is" and a failed redirect check for the route `login`; with a logout that redirected to `https://attacker.example/`, the Incorrect test passed and the Correct test failed with "want status 200 OK"

## Incorrect

```go
package feature_test

import (
	"testing"

	"app/database/factories"
	"app/tests"
)

// ❌ ActingAs never wrote the user to the session, so AssertGuest passes whether or not logout works
func TestUsersCanLogOut(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.ActingAs(&user).Post("/logout", nil).AssertRedirect("/").AssertGuest()
}
```

## Correct

```go
package feature_test

import (
	"net/url"
	"testing"

	"app/database/factories"
	"app/tests"
)

// ✅ A real login that the next request still sees, a real logout, and a guest after it
func TestUsersCanLogOut(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.Post("/login", url.Values{"email": {user.Email}, "password": {"password"}}).
		AssertRedirectToRoute("dashboard").
		AssertAuthenticatedAs(&user)
	client.WithoutRedirects().Get("/dashboard").AssertOK()

	client.Post("/logout", nil).AssertRedirect("/").AssertOK().AssertGuest()
	client.WithoutRedirects().Get("/dashboard").AssertRedirectToRoute("login")
}
```

The user factory's password is `password`, as in a new app.

## Why

- **The session is exercised end to end**: the login cookie, the guard, and its removal
- **Keep `ActingAs` for tests of other features**, where how the user logged in does not matter
- **`AssertOK` after `AssertRedirect("/")` keeps the landing page on the app**: the client follows redirects only to the same host, so a logout that sends the user to another site stops at the `302` and fails

Reference: `<docs>/testing.md` (Acting as a user, Cookies and sessions) · `<docs>/authentication.md` (Testing) · Internal: `http-api-tokens`

---

## Test API Routes with a Real Token, and Scopes with WithScopes

**Impact: CRITICAL (Prevents API tests that pass when the route has no guard, when tokens are not turned on, or when a read-only token can delete data)**

## Why It Matters

- **`ActingAs` skips the request guard**: "`ActingAs` works on routes that a request guard protects too, without running the guard". An app that never set `m.Tokens = true` passes every `ActingAs` test while every real token gets `401`
- **It also hides a missing guard**: on a route without `auth.Authenticate`, `ActingAs` supplies the user anyway, while a real request without a user fails reading it and answers `500`
- **`ActingAs` grants every scope**: "Without `WithScopes`, the user is granted every scope", so a write route that forgot `auth.RequireScopes` passes. Test each scope a route needs with `ActingAs(..).WithScopes(..)`: "The test doesn't need to create a token"
- **Send one real token the way clients do**: create it with `auth.CreateToken`, call the route with `WithToken(token.PlainText())`, and check a wrong token and no token too
- **No session on API routes**: a bearer token "doesn't log the user in to your `web` routes", and the session assertions (`AssertGuest`, `AssertAuthenticated`) fail on API responses ("the request had no session")
- **Tested on go.laravel.com v0.7.0**: with `m.Tokens` left off, the Incorrect test passed and the Correct token test failed at `auth.CreateToken` ("enable personal access tokens by setting m.Tokens = true"); with no `auth.Authenticate` on `/api/me`, the `ActingAs` test also passed while a request without a token returned `500`; with the `auth.RequireScopes` middleware left off the delete route, the Incorrect test passed and the `WithScopes` test failed with "want status 403 Forbidden"

## Incorrect

```go
package feature_test

import (
	"fmt"
	"testing"

	"app/database/factories"
	"app/tests"
)

// ❌ The guard never runs, so a broken or missing guard passes
func TestTheAPIReturnsTheCurrentUser(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.ActingAs(&user).GetJSON("/api/me").AssertOK().AssertJSONPath("id", user.ID)
}

// ❌ ActingAs grants every scope, so a delete route without a scope check passes
func TestUsersCanDeleteTheirOrders(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	order := client.Create(factories.Order.For(user))

	client.ActingAs(&user).DeleteJSON(fmt.Sprintf("/api/orders/%d", order.ID)).AssertNoContent()
}
```

## Correct

```go
package feature_test

import (
	"fmt"
	"testing"

	"go.laravel.com/auth"

	"app/database/factories"
	"app/tests"
)

// ✅ The token guard runs with a real token; a wrong token and no token are rejected
func TestTheAPIReturnsTheTokensUser(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	token, err := auth.CreateToken(client.Context(), &user, "test")
	if err != nil {
		t.Fatal(err)
	}

	client.WithToken(token.PlainText()).GetJSON("/api/me").AssertOK().AssertJSONPath("id", user.ID)
	client.WithToken("wrong-token").GetJSON("/api/me").AssertUnauthorized()
	client.GetJSON("/api/me").AssertUnauthorized()
}

// ✅ A read-only token cannot delete; the order is still there
func TestAReadOnlyTokenCannotDeleteOrders(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	order := client.Create(factories.Order.For(user))

	client.ActingAs(&user).WithScopes("orders:read").
		DeleteJSON(fmt.Sprintf("/api/orders/%d", order.ID)).AssertForbidden()
	client.AssertModelExists(&order)
	client.ActingAs(&user).WithScopes("orders:delete").
		DeleteJSON(fmt.Sprintf("/api/orders/%d", order.ID)).AssertNoContent()
}
```

The app sets `m.Tokens = true` and creates the `personal_access_tokens` table with `auth.CreateTokensTable`; the delete route has `auth.RequireScopes("orders:delete")`.

## Why

- **The test runs the code real clients run**: the token lookup, its owner, and the scope check
- **Guests, bad tokens and missing scopes are part of the contract**, and only these requests exercise them

Reference: `<docs>/api-authentication.md` (Issuing tokens, Protecting routes, Checking scopes, Testing) · `<docs>/authentication.md` (Testing) · `<docs>/testing.md` (Customizing request headers) · Internal: `http-real-login-vs-acting-as`

---

## Test Every Actor, and Check the Row After Each Denial

**Impact: CRITICAL (Prevents authorization tests that pass on routes with no authorization, or with a write before the check)**

## Why It Matters

- **An owner-only test proves nothing about authorization**: the owner may change the post on a route with no `auth.Authenticate` and no policy, so a test that only sends the owner's request passes there
- **The docs' method**: "To test a handler's authorization, send requests as different users with `ActingAs`, and check each response". Cover the guest too: on a web route, `auth.Authenticate` sends guests to the login page
- **A denial is about the data, not the status**: a handler that writes and then authorizes answers `403` after changing the row. Check the row after each denied request
- **Stop at the redirect**: the client follows redirects, so check the guest with `WithoutRedirects()` and `AssertRedirectToRoute("login")` (`http-redirects-are-followed`)
- **Tested on go.laravel.com v0.7.0**: on a route with no authentication and no policy, the Incorrect test passed and the Correct test failed on the guest's redirect check for the route `login` and with "want status 403 Forbidden"; on a handler that wrote before authorizing, a test that only checked the `403` passed, and the row check failed

## Incorrect

```go
package feature_test

import (
	"fmt"
	"net/url"
	"testing"

	"go.laravel.com/db"

	"app/database/factories"
	"app/tests"
)

// ❌ Only the owner is tested, so a route anyone can call passes
func TestAuthorsCanRenameTheirPosts(t *testing.T) {
	client := tests.New(t)
	author := client.Create(factories.User)
	post := client.Create(factories.Post.For(author))

	client.ActingAs(&author).Put(fmt.Sprintf("/posts/%d", post.ID), url.Values{"title": {"Renamed"}}).
		AssertRedirectToRoute("posts.show", &post)
	client.AssertDatabaseHas("posts", db.Values{"id": post.ID, "title": "Renamed"})
}
```

## Correct

```go
package feature_test

import (
	"fmt"
	"net/url"
	"testing"

	"go.laravel.com/db"

	"app/database/factories"
	"app/tests"
)

// ✅ Guest, another user and the author, with the row checked after every request
func TestOnlyTheAuthorCanRenameAPost(t *testing.T) {
	client := tests.New(t)
	author := client.Create(factories.User)
	other := client.Create(factories.User)
	post := client.Create(factories.Post.For(author))
	target := fmt.Sprintf("/posts/%d", post.ID)

	client.WithoutRedirects().Put(target, url.Values{"title": {"By a guest"}}).AssertRedirectToRoute("login")
	client.AssertDatabaseHas("posts", db.Values{"id": post.ID, "title": post.Title})

	client.ActingAs(&other).Put(target, url.Values{"title": {"By someone else"}}).AssertForbidden()
	client.AssertDatabaseHas("posts", db.Values{"id": post.ID, "title": post.Title})

	client.ActingAs(&author).Put(target, url.Values{"title": {"Renamed"}}).AssertRedirectToRoute("posts.show", &post)
	client.AssertDatabaseHas("posts", db.Values{"id": post.ID, "title": "Renamed"})
}
```

## Why

- **Each test can fail for the bug it names**: a missing guard, a missing policy, or a write before the check
- **The skill a new app ships lists these cases**; this rule adds the row check and the redirect

Reference: `<docs>/authorization.md` (Testing) · `<docs>/authentication.md` (Protecting routes, Redirecting guests) · Internal: `http-redirects-are-followed`, `db-factory-for-the-acting-user`

---

## Send a Cross-Site Request to Test CSRF Protection

**Impact: HIGH (Prevents a route left out of CSRF protection from passing every test)**

## Why It Matters

- **The test client is always same-origin**: "The client sends `Sec-Fetch-Site: same-origin` with each request, as a browser does for your own pages, so its requests pass CSRF protection without a token"
- **So CSRF is never exercised**: a route added to `ValidateCSRFToken`'s `Except` list (an over-broad `account/*`, for example) behaves the same in every ordinary test
- **How protection decides**: "If the browser's `Sec-Fetch-Site` header says the request comes from your application's own origin, the middleware lets the request through"; otherwise "the request must carry the CSRF token stored in the user's session. If the token is missing or doesn't match, the middleware rejects the request with a `403` response carrying an `X-CSRF-Error: token-mismatch` header"
- **One test per route that must stay protected**: send it with `WithHeader("Sec-Fetch-Site", "cross-site")` and check the refusal and the unchanged row. A test of one URL says nothing about other routes under a broad `Except` prefix
- **A `403` alone does not prove CSRF refused the request**: a policy denial is a `403` too. Check the error with `AssertError(middleware.ErrCSRFTokenMismatch)` (or the `X-CSRF-Error` header). That holds for the default token check; `OriginOnly` refuses with a plain `403` and the message `Origin mismatch.`, without that error or header. An app may also render its own response (an Inertia app can send the user back with a message), so assert what your app returns, and always the unchanged row
- **Tests written for 0.2.x expect `419`**: since v0.3.0 the refusal is a `403`, so such a test fails after the upgrade (the v0.3.0 section of the docs' `upgrade.md`, and the `upgrading-laravel-go` skill, cover the move)
- **Tested on go.laravel.com v0.7.0**: with `account/*` excluded from CSRF checks, the Incorrect test passed and the Correct test failed with "want status 403 Forbidden" and the row check; with the route protected, the refusal was a `403` with `middleware.ErrCSRFTokenMismatch` and `X-CSRF-Error: token-mismatch`; with `OriginOnly`, a `403` with `Origin mismatch.` and no `X-CSRF-Error` header; a policy denial was a `403` without the header

## Incorrect

```go
package feature_test

import (
	"net/url"
	"testing"

	"go.laravel.com/db"

	"app/database/factories"
	"app/tests"
)

// ❌ Same-origin by default: this passes whether or not the route is CSRF-protected
func TestUsersCanChangeTheirEmail(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.ActingAs(&user).Post("/account/email", url.Values{"email": {"new@example.com"}}).AssertRedirect("/dashboard")
	client.AssertDatabaseHas("users", db.Values{"id": user.ID, "email": "new@example.com"})
}
```

## Correct

```go
package feature_test

import (
	"net/url"
	"testing"

	"go.laravel.com/db"
	"go.laravel.com/middleware"

	"app/database/factories"
	"app/tests"
)

// ✅ A cross-site request without a token is refused by CSRF protection, and the email is unchanged
func TestAnotherSiteCannotChangeTheEmail(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.WithHeader("Sec-Fetch-Site", "cross-site").ActingAs(&user).
		Post("/account/email", url.Values{"email": {"attacker@example.com"}}).
		AssertForbidden().
		AssertError(middleware.ErrCSRFTokenMismatch)
	client.AssertDatabaseHas("users", db.Values{"id": user.ID, "email": user.Email})
}
```

## Why

- **The protection is tested, not assumed**: a later change that drops this route's protection fails the test
- **Keep the same-origin default for every other test**: it matches how your own pages call the app

Reference: `<docs>/testing.md` (Making requests, Customizing request headers, Testing errors) · `<docs>/csrf.md` (How Laravel protects your application, Excluding URIs from protection) · `<docs>/upgrade.md` (v0.3.0)

---

## AssertValid Means "No Validation Errors", Not "It Worked"

**Impact: HIGH (Prevents form tests that pass while every valid submission fails with a 500)**

## Why It Matters

- **`AssertValid` looks only for validation errors**: "`AssertValid(fields...)` | That none of the fields has an error, or with no fields, that validation passed". A `500` has no validation errors, so it passes
- **The docs' own example uses it as the only check** (`laptop.Put("/settings/password", ..).AssertValid()`); add the checks below
- **`AssertInvalid` fails when validation did not fail**, so it suits the negative test; send that request with `WithoutRedirects()`, so the errors are read from the response to the request you sent
- **Check the outcome**: the redirect, the flash message, the page it lands on, and the row
- **Tested on go.laravel.com v0.7.0**: with a handler that wrote to a column that does not exist (a `500` for every valid submission), the Incorrect test passed; the Correct test failed on the redirect to the route `profile` and with "no row in users has ... name=Taylor"

## Incorrect

```go
package feature_test

import (
	"net/url"
	"testing"

	"app/database/factories"
	"app/tests"
)

// ❌ A 500 has no validation errors, so this passes when saving is broken
func TestUsersCanUpdateTheirName(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.ActingAs(&user).Post("/profile", url.Values{"name": {"Taylor"}}).AssertValid()
}
```

## Correct

```go
package feature_test

import (
	"net/url"
	"testing"

	"go.laravel.com/db"

	"app/database/factories"
	"app/tests"
)

// ✅ The redirect, the message, the page it lands on, and the stored name
func TestUsersCanUpdateTheirName(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.ActingAs(&user).Post("/profile", url.Values{"name": {"Taylor"}}).
		AssertRedirectToRoute("profile").
		AssertValid().
		AssertSessionHas("status", "Profile saved.").
		AssertOK()
	client.AssertDatabaseHas("users", db.Values{"id": user.ID, "name": "Taylor"})
}
```

## Why

- **The test fails when saving fails**, not only when validation rejects the input

Reference: `<docs>/testing.md` (Validation assertions, Redirect assertions, Database assertions) · `<docs>/validation.md` (Testing) · Internal: `http-redirects-are-followed`

---

## The Client Follows Redirects; Check the Page You Land On, or Stop at the Redirect

**Impact: HIGH (Prevents tests that pass when the redirect target is a 500, or when a guest lands on the login page)**

## Why It Matters

- **Redirects are followed** (to the same host, up to ten; a `307` or `308` only for `GET` and `HEAD`): "The client follows each redirect as a browser does ... `AssertRedirect` checks where the request you sent redirected, and the assertions after it check the page the visitor lands on"
- **`AssertRedirect` alone ignores the landing page**: after creating a post, the index it redirects to can answer `500` and the test still passes. The session assertions do not help either: they "read the session as the request you sent left it, before the client followed its redirect"
- **`AssertOK` on a protected page passes for a guest**: the guest is redirected to the login page, which answers `200`. The docs' `laptop.Get("/dashboard").AssertOK()` would pass after a logout too
- **Decide which response the test is about**: check the landing page's status and content, or use `WithoutRedirects()` to check the redirect itself
- **Name the target**: `AssertRedirect("/login")` with a path matches that path "on any host", so prefer `AssertRedirectToRoute("login")`, which checks the app's own URL
- **Tested on go.laravel.com v0.7.0**: with the posts index broken (a `500`), the Incorrect test passed and the Correct test failed with "want status 200 OK"; a guest's `Get("/dashboard").AssertOK()` passed on the login page

## Incorrect

```go
package feature_test

import (
	"net/url"
	"testing"

	"app/database/factories"
	"app/tests"
)

// ❌ Only the first response is checked; the page the user lands on can be a 500
func TestUsersCanCreateAPost(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.ActingAs(&user).Post("/posts", url.Values{"title": {"Hello"}}).
		AssertRedirect("/posts").
		AssertSessionHas("status", "Post created!")
}
```

## Correct

```go
package feature_test

import (
	"net/url"
	"testing"

	"app/database/factories"
	"app/tests"
)

// ✅ The redirect, then the page it lands on
func TestUsersCanCreateAPost(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.ActingAs(&user).Post("/posts", url.Values{"title": {"Hello"}}).
		AssertRedirectToRoute("posts.index").
		AssertOK().
		AssertSee("Post created!").
		AssertSee("Hello")
}

// ✅ For a guest, stop at the redirect instead of checking the login page's 200
func TestGuestsAreSentToTheLoginPage(t *testing.T) {
	client := tests.New(t)

	client.WithoutRedirects().Get("/dashboard").AssertRedirectToRoute("login")
}
```

## Why

- **Every status in the test belongs to the response the test means**

Reference: `<docs>/testing.md` (Following redirects, Redirect assertions, Status assertions) · Internal: `http-assert-valid-is-not-success`

---

## Use Exhaustive JSON Assertions for Fields That Must Not Leak

**Impact: HIGH (Prevents JSON tests that pass while the response sends a password hash or another private field)**

## Why It Matters

- **Most JSON assertions ignore extra keys**: "`AssertJSON` checks that the body contains a value ... Laravel ignores the keys of an object that you don't mention". `AssertJSONFragment`, and `AssertJSONMatches` ending in `Etc()`, accept extra keys too
- **`AssertJSONMissing` checks a fragment, not a key**: it "checks that it appears nowhere", where "it" is the object you pass, key and value together. `AssertJSONMissing(map[string]any{"password": "password"})` passes while the bcrypt hash is in the body, because the hash is not the string `"password"`
- **The exhaustive tools**: "To check that a path has no value, use `AssertJSONMissingPath`". "`AssertJSONMatches` ... fails if any key in the body is left unchecked, unless you allow the rest with `Etc`". "To match the whole body, with no other keys or items, use `AssertExactJSON`"
- **Tested on go.laravel.com v0.7.0**: with the user endpoint also sending `password` (the hash), the Incorrect test passed; the Correct test failed with "has keys that no assertion checks: [\"password\"]"

## Incorrect

```go
package feature_test

import (
	"fmt"
	"testing"

	"go.laravel.com/webtest"

	"app/database/factories"
	"app/tests"
)

// ❌ Every one of these passes while the response also sends the password hash
func TestTheUserEndpointHidesThePassword(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.GetJSON(fmt.Sprintf("/api/users/%d", user.ID)).AssertOK().
		AssertJSON(map[string]any{"id": user.ID, "name": user.Name}).
		AssertJSONMissing(map[string]any{"password": "password"}).
		AssertJSONMatches(func(j *webtest.JSON) { j.Equals("id", user.ID).Equals("name", user.Name).Etc() })
}
```

## Correct

```go
package feature_test

import (
	"fmt"
	"testing"

	"go.laravel.com/webtest"

	"app/database/factories"
	"app/tests"
)

// ✅ Every key is named, so any extra field fails the test
func TestTheUserEndpointSendsOnlyPublicFields(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)

	client.GetJSON(fmt.Sprintf("/api/users/%d", user.ID)).AssertOK().
		AssertJSONMissingPath("password").
		AssertJSONMatches(func(j *webtest.JSON) { j.Equals("id", user.ID).Equals("name", user.Name) })
}
```

## Why

- **A new field fails the test until someone decides it may be public**
- **Use `Etc` only where extra fields are harmless**, and never in a test about what must not be sent

Reference: `<docs>/testing.md` (Testing JSON APIs, Fluent JSON assertions) · Internal: `http-inertia-scope`

---

## Scope Inertia Prop Assertions So Every Field Is Checked

**Impact: HIGH (Prevents page tests that pass while the page sends a whole model, author's email and flags included)**

## Why It Matters

- **`AssertProp` and `AssertPropMissing` check one path each**: the docs' own example is `AssertProp("user.name", "Taylor").AssertPropMissing("user.password")`, which passes while the page also sends the email and an admin flag
- **`AssertInertiaMatches` leaves the top level open**: "At the top level, you may leave props unchecked, including `errors` and the props that every page shares", and `Has("post")` marks the whole `post` object as checked without looking inside it
- **A scope is exhaustive**: "A scoped function fails if any prop inside the scoped object goes unasserted, catching unexpected props that slip onto a page, such as a user's email address on a public list"
- **The component check is real**: `AssertInertia` "also verifies that a matching page file exists in `resources/js/pages`" (when that folder exists)
- **Tested on go.laravel.com v0.7.0**: with the page sending the post loaded with its author, the Incorrect test passed; the Correct test failed with "has keys that no assertion checks" listing `post.user`, `post.user_id`, `post.votes` and more

## Incorrect

```go
package feature_test

import (
	"fmt"
	"testing"

	"go.laravel.com/webtest"

	"app/database/factories"
	"app/models"
	"app/tests"
)

// ❌ One path and one missing path are checked; the author's email and is_admin pass unnoticed
func TestThePostPageHidesTheAuthorsDetails(t *testing.T) {
	client := tests.New(t)
	author := client.Create(factories.User)
	post := client.Create(factories.Post.For(author), func(p *models.Post) { p.Published = true })

	client.Get(fmt.Sprintf("/pages/posts/%d", post.ID)).AssertOK().
		AssertInertia("Posts/Show").
		AssertProp("post.title", post.Title).
		AssertPropMissing("post.user.password").
		AssertInertiaMatches(func(props *webtest.JSON) { props.Has("post") })
}
```

## Correct

```go
package feature_test

import (
	"fmt"
	"testing"

	"go.laravel.com/webtest"

	"app/database/factories"
	"app/models"
	"app/tests"
)

// ✅ Every field of post, and of its author, is named
func TestThePostPageSendsOnlyWhatItShows(t *testing.T) {
	client := tests.New(t)
	author := client.Create(factories.User)
	post := client.Create(factories.Post.For(author), func(p *models.Post) { p.Published = true })

	client.Get(fmt.Sprintf("/pages/posts/%d", post.ID)).AssertOK().
		AssertInertia("Posts/Show").
		AssertInertiaMatches(func(props *webtest.JSON) {
			props.Scope("post", func(p *webtest.JSON) {
				p.Equals("id", post.ID).Equals("title", post.Title).
					Scope("author", func(a *webtest.JSON) { a.Equals("name", author.Name) })
			})
		})
}
```

## Why

- **A field added to `post` later fails the test**, until someone decides it may be public
- **Top-level props stay open** (the props every page shares live there), so keep a page's data inside named objects and scope each one; a private prop added at the top level is not caught

Reference: `<docs>/inertia.md` (Testing pages, Scoping assertions) · `<docs>/testing.md` (Testing Inertia pages) · Internal: `http-json-exhaustive`

---

## Check the Error and the Reports, Not Only the Status

**Impact: HIGH (Prevents tests that pass on a reported failure behind a success message, or on a 404 from the wrong route)**

## Why It Matters

- **A handler can report a failure and carry on**: code that calls `r.Report(err)` and still redirects with the `Stock saved.` message passes a test that checks the redirect and the flash. "`AssertNothingReported` checks that it reported no errors at all", and the row shows whether the write happened
- **A status can come from somewhere else**: a `404` from a typo in the test's path comes from the fallback route, not from the handler hiding a draft. "A response rendered for an error keeps the error it came from, so you can check the error itself ... `AssertError` checks the response's error as `errors.Is` does". A record the handler did not find is a `*db.NotFoundError`, which matches `sql.ErrNoRows`
- **Visit routes by name**: `client.GetRoute("posts.show", &draft)` builds the path from the route and the model. It and `client.Route` (for the URL itself) fail the test "if the route name or parameters are invalid", so the path cannot drift from the route
- **Errors outside a request**: "When `laravel.Report` reports an error outside a request, such as from a job, no response holds that error. Call `AssertReported` on the client instead"
- **Tested on go.laravel.com v0.7.0**: with the stock handler writing to a misspelled table and reporting the error, the Incorrect test passed; the Correct test failed with "the request reported *db.QueryError ... want none" and the row check; with a show page that served drafts to anyone, the Correct test's `AssertError(sql.ErrNoRows)` failed

## Incorrect

```go
package feature_test

import (
	"fmt"
	"net/url"
	"testing"

	"go.laravel.com/model"

	"app/database/factories"
	"app/models"
	"app/tests"
)

// ❌ The redirect and the flash look right while the write failed and was only reported
func TestStaffCanUpdateTheStock(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	product := models.Product{Name: "Lamp", Stock: 1}
	if err := model.Create(client.Context(), &product); err != nil {
		t.Fatal(err)
	}

	client.ActingAs(&user).Post(fmt.Sprintf("/products/%d/stock", product.ID), url.Values{"stock": {"5"}}).
		AssertRedirect("/products").
		AssertSessionHas("status", "Stock saved.")
}
```

## Correct

```go
package feature_test

import (
	"database/sql"
	"fmt"
	"net/url"
	"testing"

	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/database/factories"
	"app/models"
	"app/tests"
)

// ✅ Nothing was reported, and the row changed
func TestStaffCanUpdateTheStock(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	product := models.Product{Name: "Lamp", Stock: 1}
	if err := model.Create(client.Context(), &product); err != nil {
		t.Fatal(err)
	}

	client.ActingAs(&user).Post(fmt.Sprintf("/products/%d/stock", product.ID), url.Values{"stock": {"5"}}).
		AssertRedirectToRoute("products.index").
		AssertNothingReported()
	client.AssertDatabaseHas("products", db.Values{"id": product.ID, "stock": 5})
}

// ✅ The 404 is the handler's "not found", reached through the route's own name
func TestDraftsAreHiddenFromOtherUsers(t *testing.T) {
	client := tests.New(t)
	author := client.Create(factories.User)
	other := client.Create(factories.User)
	draft := client.Create(factories.Post.For(author), func(p *models.Post) { p.Published = false })

	client.ActingAs(&other).GetRoute("posts.show", &draft).
		AssertNotFound().
		AssertError(sql.ErrNoRows).
		AssertDontSee(draft.Title)
	client.ActingAs(&author).GetRoute("posts.show", &draft).AssertOK().AssertSee(draft.Title)
}
```

## Why

- **The test fails for the reason it names**: the failure, not the message; the missing record, not a missing route

Reference: `<docs>/testing.md` (Testing errors, Named routes) · `<docs>/errors.md` (Testing errors) · Internal: `http-assert-valid-is-not-success`

---

## Never Hard-Code IDs; Use the IDs of the Rows the Test Created

**Impact: HIGH (Prevents tests that pass on SQLite because a fresh test database starts at 1, and fail on PostgreSQL or MySQL)**

## Why It Matters

- **On SQLite every test starts at 1**: "On SQLite, each client gets a new database in memory instead", so unless migrations or seeders add rows, the first post of every test has ID 1, and `/posts/1` always finds it
- **So a hard-coded ID hides bugs**: a handler that ignores the route parameter and returns the first post passes a test that requests `/posts/1` and expects ID 1
- **On PostgreSQL and MySQL it breaks**: "Auto-increment IDs keep counting from one test to the next, because a rollback doesn't reset them. Assert the IDs that your application returns, not fixed ones like `1`." The skill a new app ships gives that reason; on SQLite the cause is the fresh database instead
- **Create two rows and ask for the second**: the test then fails if the handler ignores the ID
- **Tested on go.laravel.com v0.7.0** (SQLite): every test's first user had ID 1; with a handler that returned the oldest post whatever the URL said, the Incorrect test passed and the Correct test failed with a post ID of 1 instead of 2. On PostgreSQL 18 (`RefreshDatabase` on a copy of the `DATABASE_URL` database), IDs kept counting across tests and runs; the Incorrect test passed only on a freshly built copy, where the post had ID 1, and on later runs failed, with a `404` with the working handler and with "got post 3, want 1" with that handler (the ID grows with each run); the Correct test passed with the working handler and failed with the broken one. MySQL rests on the docs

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

---

## One Client per Test; Pass It to Helpers

**Impact: HIGH (Prevents assertions run on a second application that cannot see the request's rows, and pass whatever the request did)**

## Why It Matters

- **Each `tests.New` is a new application**: "Each call to `tests.New` builds a new application that has its own services, clock, sessions, and configuration", with its own database on SQLite and its own transaction on PostgreSQL and MySQL
- **It cannot see the first client's rows**: "Rows that a test writes aren't visible to other connections" (on SQLite the second client even has a database of its own). A helper that calls `tests.New` again, then checks `AssertDatabaseMissing`, passes whenever no committed row matches, so a delete endpoint that deletes nothing goes green
- **Fakes and the clock are per client too**: a fake installed on one client records nothing from another
- **Pass the client (or `client.Context()`) into helpers**; never build a second client inside one
- **Tested on go.laravel.com v0.7.0**: with a delete handler that answered `204` and deleted nothing, the Incorrect test passed (the second client's table was empty) while the first client still had the row; the Correct test failed with "the row of models.Post ... exists, want it missing". On PostgreSQL 18 the Incorrect and Correct tests gave the same results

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

// ❌ The assertion runs on a second application whose database never had the post
func TestDeletingAPost(t *testing.T) {
	client := tests.New(t)
	owner := client.Create(factories.User)
	post := client.Create(factories.Post.For(owner))

	client.ActingAs(&owner).Post(fmt.Sprintf("/posts/%d/delete", post.ID), nil).AssertNoContent()

	checker := tests.New(t)
	checker.AssertDatabaseMissing("posts", db.Values{"id": post.ID})
}
```

## Correct

```go
package feature_test

import (
	"fmt"
	"testing"

	"app/database/factories"
	"app/tests"
)

// ✅ The same client sends the request and checks the row
func TestDeletingAPost(t *testing.T) {
	client := tests.New(t)
	owner := client.Create(factories.User)
	post := client.Create(factories.Post.For(owner))

	client.ActingAs(&owner).Post(fmt.Sprintf("/posts/%d/delete", post.ID), nil).AssertNoContent()

	client.AssertModelMissing(&post)
}
```

## Why

- **Every assertion looks at the application the request changed**

Reference: `<docs>/testing.md` (Writing tests, Refreshing the database, Database assertions) · Internal: `setup-parallel-tests`

---

## Keep Test State per Application, Not in Package Variables

**Impact: MEDIUM (Prevents tests that pass alone and fail once they run in parallel)**

## Why It Matters

- **Applications are isolated, packages are not**: each `tests.New` "builds a new application that has its own services, clock, sessions, and configuration", and "Each test's application has its own clock, so tests running in parallel don't move each other's time". A package-level variable is shared by every test in the binary
- **So before-and-after counts break under `t.Parallel()`**: another test's job moves the same counter between the two reads, and the assertion fails at random
- **Keep counters and recorded calls on the application**: on the app's services (built per application by `services.New`), in the database, or on a fake, and read them through the test's own client
- **Tested on go.laravel.com v0.7.0**: 20 parallel subtests that asserted a package-level counter moved by exactly 1 failed in 3 to 8 of 10 runs in each of 24 batches (the other runs passed), and passed in 10 of 10 runs one at a time (`-parallel=1`); the same check on a counter kept on the app's services passed in parallel in every run (50 runs, and 50 with `-race`)

## Incorrect

```go
package feature_test

import (
	"fmt"
	"testing"

	"app/jobs"
	"app/tests"
)

// ❌ jobs.Counted is shared by every parallel test, so another test's run lands between the reads
func TestTheJobCountsEachRun(t *testing.T) {
	for i := range 20 {
		t.Run(fmt.Sprint(i), func(t *testing.T) {
			t.Parallel()
			client := tests.New(t)
			before := jobs.Counted.Load()

			client.Attempt(jobs.CountedJob{}).AssertSucceeded()

			if got := jobs.Counted.Load() - before; got != 1 {
				t.Fatalf("counter moved by %d, want 1", got)
			}
		})
	}
}
```

## Correct

```go
package feature_test

import (
	"fmt"
	"testing"

	"app/jobs"
	"app/services"
	"app/tests"
)

// ✅ The count lives on this test's application, so parallel tests cannot touch it
func TestTheJobCountsEachRun(t *testing.T) {
	for i := range 20 {
		t.Run(fmt.Sprint(i), func(t *testing.T) {
			t.Parallel()
			client := tests.New(t)

			client.Attempt(jobs.CountedServiceJob{}).AssertSucceeded()

			if got := services.From(client.Context()).Runs.Load(); got != 1 {
				t.Fatalf("counter is %d, want 1", got)
			}
		})
	}
}
```

`jobs.CountedServiceJob` adds to `services.From(ctx).Runs`, an `*atomic.Int64` that `services.New` creates for each application.

## Why

- **Tests stay correct when someone adds `t.Parallel()`**

Reference: `<docs>/testing.md` (Writing tests, Time travel) · `<docs>/services.md` (Shared state and concurrency) · Internal: `setup-one-client-per-test`

---

## Assert the Row by Its ID, With Values Only This Test Made

**Impact: HIGH (Prevents database assertions that pass because another row, or a seeded row, matches)**

## Why It Matters

- **`AssertDatabaseHas` matches any row**: "`AssertDatabaseHas(table, values)` | That a row has all the given column values". Without the ID, a handler that published the wrong post passes `AssertDatabaseHas("posts", {"published": true})`
- **Seeded rows match too**: with `SeedOnce`, "every test starts with the seeded rows, including tests that count or list rows". A test that invites `test@example.com` passes when the handler creates nothing, because the seeder made that user
- **Name the row, and check the rows that must not change**: include `id`, assert the untouched row too, and use values the test generated (`client.Faker().Unique().Email()`), or "assert against values your test set, or read them from the models the factory returned"
- **Tested on go.laravel.com v0.7.0**: with a handler that published the oldest draft instead of the one in the URL, the Incorrect test passed and the Correct test failed with "no row in posts has id=2 published=true"; with an invite handler that created nothing, a check on the seeded email passed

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

// ❌ Any published post satisfies the assertion, including the wrong one
func TestPublishingAPost(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	client.Create(factories.Post.For(user))
	second := client.Create(factories.Post.For(user))

	client.ActingAs(&user).Post(fmt.Sprintf("/posts/%d/publish", second.ID), nil).AssertNoContent()

	client.AssertDatabaseHas("posts", db.Values{"published": true})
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

// ✅ The named post is published, and the other one is not
func TestPublishingAPost(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	first := client.Create(factories.Post.For(user))
	second := client.Create(factories.Post.For(user))

	client.ActingAs(&user).Post(fmt.Sprintf("/posts/%d/publish", second.ID), nil).AssertNoContent()

	client.AssertDatabaseHas("posts", db.Values{"id": second.ID, "published": true})
	client.AssertDatabaseHas("posts", db.Values{"id": first.ID, "published": false})
}
```

## Why

- **The assertion points at the row the request was about**, and at the rows it must leave alone

Reference: `<docs>/testing.md` (Database assertions, Seeding the database) · `<docs>/factories.md` (Testing with factories)

---

## Give Factories the Owner the Test Acts As

**Impact: HIGH (Prevents owner tests that pass only while the policy check is missing, and fail once it is added)**

## Why It Matters

- **A factory makes its own parent**: "Ending the factory with `For(User)` gives each post a user of its own". "Before the factory inserts each post, it creates a user with the `User` factory". So `client.Create(factories.Post)` belongs to a stranger, not to the user the test acts as
- **The owner test then tests the wrong thing**: a test that the owner can delete their post passes only while the policy is missing (anyone can delete); once the check is added, the test fails with `403` and looks like an app bug
- **Pass the owner**: "Whenever a caller supplies a user itself, through a later `For` ... Laravel skips the `User` factory completely". Add a stranger and check both
- **Name the relationship when a model has two to the same parent**: "If a post belongs to a user as both an author and an editor, choose the relationship by name, as in `factories.Post.For(user, "author")`"
- **Tested on go.laravel.com v0.7.0**: `client.Create(factories.Post)` created a second user and gave the post that user's ID; with no policy check, the Incorrect test passed; with the check, the same test failed with "want status 204 No Content"; the Correct test failed against the missing check with "want status 403 Forbidden"

## Incorrect

```go
package feature_test

import (
	"fmt"
	"testing"

	"app/database/factories"
	"app/tests"
)

// ❌ The post belongs to a user the factory made, so this passes only without a policy
func TestOwnersCanDeleteTheirPost(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	post := client.Create(factories.Post)

	client.ActingAs(&user).Post(fmt.Sprintf("/posts/%d/destroy", post.ID), nil).AssertNoContent()
	client.AssertModelMissing(&post)
}
```

## Correct

```go
package feature_test

import (
	"fmt"
	"testing"

	"app/database/factories"
	"app/tests"
)

// ✅ The post belongs to the owner; a stranger is refused, the owner is not
func TestOnlyTheOwnerCanDeleteAPost(t *testing.T) {
	client := tests.New(t)
	owner := client.Create(factories.User)
	stranger := client.Create(factories.User)
	post := client.Create(factories.Post.For(owner))
	target := fmt.Sprintf("/posts/%d/destroy", post.ID)

	client.ActingAs(&stranger).Post(target, nil).AssertForbidden()
	client.AssertModelExists(&post)

	client.ActingAs(&owner).Post(target, nil).AssertNoContent()
	client.AssertModelMissing(&post)
}
```

## Why

- **The test's data says who owns what**, so the policy is what the test checks

Reference: `<docs>/factories.md` (Parents in a factory, Creating models with factories, Belongs to) · Internal: `http-authorization-matrix`

---

## db.ErrSavepointOpen in a Test Is an App Bug, Not a Test Problem

**Impact: HIGH (Prevents "fixing" the test around a handler that runs queries outside its transaction in production)**

## Why It Matters

- **Tests run inside a transaction**: with `RefreshDatabase`, "your application's own transactions run as savepoints inside it"
- **A query with the outer context fails there**: "Inside a nested `db.Transaction`, run queries with the `ctx` that the inner function receives, because a query with the outer function's `ctx` fails with the same error" (`db.ErrSavepointOpen`). In the test, a handler that queries with `r` inside `db.Transaction(r, ..)` answers `500`
- **In production it misbehaves instead**: the same query runs on another connection, outside the transaction, so a read misses the row the transaction just wrote, and a write escapes the rollback (on SQLite, a write waits for the transaction's lock and fails)
- **Fix the handler, not the test**: pass the callback's `ctx`; never turn off `RefreshDatabase` or wrap the test to make the error go away
- **Tested on go.laravel.com v0.7.0**: in a test, the handler that counted orders with `r` inside its transaction answered `500` with `db.ErrSavepointOpen`; in a production-like run without the test transaction, it answered `200` with a count of 0, missing the order it had just created; with `ctx` it counted 1. On PostgreSQL 18 the same: the test answered `500` with `db.ErrSavepointOpen`, and without the test transaction the handler answered `200` with `{"orders":0}` with `r` and `{"orders":1}` with `ctx`. MySQL rests on the docs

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

---

## After client.Attempt, Assert What the Job Did, Not Only Its Outcome

**Impact: HIGH (Prevents job tests that pass while the job returned early and did nothing)**

## Why It Matters

- **`client.Attempt` runs one attempt**: "To test a job's `Handle` method directly, execute a single attempt with `client.Attempt` and assert on the outcome"
- **The outcome is only how the attempt ended**: `AssertSucceeded` means the attempt (the job's middleware, which may skip `Handle`, and then `Handle`) returned `nil`. A job that finds nothing to do (a wrong status filter, a missing row it treats as "already done") and returns early passes it
- **Check the side effects too**: the row the job should change, the mail or notification it should send (on a fake), the HTTP call it should make
- **Tested on go.laravel.com v0.7.0**: with a shipping job that only looked for `paid` orders while orders start `pending`, the Incorrect test passed and the order stayed `pending`; the Correct test failed with "no row in orders has id=1 status=shipped"

## Incorrect

```go
package feature_test

import (
	"testing"

	"app/database/factories"
	"app/jobs"
	"app/tests"
)

// ❌ Passes when the job returns nil without shipping anything
func TestTheShippingJobShipsTheOrder(t *testing.T) {
	client := tests.New(t)
	order := client.Create(factories.Order)

	client.Attempt(jobs.ShipOrder{OrderID: order.ID}).AssertSucceeded()
}
```

## Correct

```go
package feature_test

import (
	"testing"

	"go.laravel.com/db"

	"app/database/factories"
	"app/jobs"
	"app/tests"
)

// ✅ The attempt succeeded and the order is shipped
func TestTheShippingJobShipsTheOrder(t *testing.T) {
	client := tests.New(t)
	order := client.Create(factories.Order)

	client.Attempt(jobs.ShipOrder{OrderID: order.ID}).AssertSucceeded()

	client.AssertDatabaseHas("orders", db.Values{"id": order.ID, "status": "shipped"})
}
```

## Why

- **The test fails when the job does nothing**, which is the failure no outcome assertion sees

Reference: `<docs>/queues.md` (Testing a job) · Internal: `bg-attempt-retries-and-failed`

---

## client.Attempt Runs Attempt 1 Only and Never Calls Failed

**Impact: HIGH (Prevents job tests that miss a broken last attempt or a broken Failed hook)**

## Why It Matters

- **One attempt, number 1, no hook**: "Pass `queuetest.Number(3)` to simulate a specific retry count for `Number()` ... Test attempts run once without retrying or calling `Failed`"
- **So the last attempt is untested by default**: a job that releases itself until its final attempt and then gives up passes a test of attempt 1, even when the final-attempt branch is off by one and never runs
- **`Number(n)` does not check `Tries`**: `Attempt` runs whatever attempt number you give, so assert the job's `Tries` too (and that it sets no `RetryFor`, which replaces `Tries`), or the "last attempt" in the test may be one the worker never reaches
- **And `Failed` is untested**: "Once a job fails permanently, the worker records it in the failed jobs table, calls its `Failed` method". `AssertFailed` does not call it, so a broken cleanup in `Failed` passes. Call it yourself after the attempt when the hook needs only the job's fields and the context; a hook that reads `queue.AttemptOf(ctx)` needs the real worker (`laraveltest.Queue("database")` and `queue:work --stop-when-empty`)
- **Tested on go.laravel.com v0.7.0**: with a `Tries: 3` job that kept releasing on attempt 3, a test of attempt 1 passed; the Correct test failed with "expected the job to have failed, but it released"; with a `Failed` hook that updated the wrong row, `AssertFailedWith` passed, and calling the hook and checking the order failed; the real worker did call `Failed`

## Incorrect

```go
package feature_test

import (
	"testing"

	"app/database/factories"
	"app/jobs"
	"app/tests"
)

// ❌ Only attempt 1 runs: the last attempt's branch, and Failed, are never exercised
func TestChargingRetriesWhileThePaymentProviderIsDown(t *testing.T) {
	client := tests.New(t)
	order := client.Create(factories.Order)

	client.Attempt(jobs.ChargeOrder{OrderID: order.ID}).AssertReleased()
	client.Attempt(jobs.RefundOrder{OrderID: order.ID}).AssertFailedWith(jobs.ErrDeclined)
}
```

## Correct

```go
package feature_test

import (
	"testing"
	"time"

	"go.laravel.com/db"
	"go.laravel.com/queuetest"

	"app/database/factories"
	"app/jobs"
	"app/payments"
	"app/tests"
)

// ✅ The first and the last attempt, and the Failed hook's effect
func TestChargingGivesUpOnTheLastAttempt(t *testing.T) {
	client := tests.New(t)
	order := client.Create(factories.Order)
	job := jobs.ChargeOrder{OrderID: order.ID}

	if opts := job.JobOptions(); opts.Tries != 3 || opts.RetryFor != 0 {
		t.Fatalf("Tries = %d, RetryFor = %v; want 3 and none: the test below checks attempt 3 as the last one", opts.Tries, opts.RetryFor)
	}
	client.Attempt(job).AssertReleasedAfter(time.Minute)
	client.Attempt(job, queuetest.Number(3)).AssertFailedWith(payments.ErrUnavailable)
	client.AssertDatabaseHas("orders", db.Values{"id": order.ID, "status": "payment_failed"})
}

// ✅ Attempt does not call Failed, so the test calls it and checks what it did
func TestAFailedRefundMarksTheOrder(t *testing.T) {
	client := tests.New(t)
	order := client.Create(factories.Order)
	job := jobs.RefundOrder{OrderID: order.ID}

	client.Attempt(job).AssertFailedWith(jobs.ErrDeclined)
	if err := job.Failed(client.Context(), jobs.ErrDeclined); err != nil {
		t.Fatal(err)
	}
	client.AssertDatabaseHas("orders", db.Values{"id": order.ID, "status": "refund_failed"})
}
```

## Why

- **The job's branches have tests**: the retry, the give-up on the last attempt `Tries` allows, and the cleanup (the worker's own checks before an attempt, such as an expired `RetryFor`, are tested only by running the worker)

Reference: `<docs>/queues.md` (Testing a job, Retries and timeouts, Testing the worker) · Internal: `bg-attempt-retryable`, `bg-attempt-assert-the-effect`

---

## AssertFailed Does Not Say Whether the Worker Will Retry; Check Retryable

**Impact: HIGH (Prevents tests that a declined card is not retried from passing while the worker charges the card again)**

## Why It Matters

- **Two kinds of failure look the same**: a job that returns a plain error fails the attempt and is retried while its `Tries` allow; a job that returns `queue.Fail(err)` fails for good. `AssertFailed` and `AssertFailedWith(target)` ("which checks the error with `errors.Is`") pass for both
- **The result says which**: the attempt's result carries `Retryable` ("Retryable reports whether a worker would retry this failure if the job's options allow another attempt"); check it when a retry would repeat a side effect, such as a charge. Whether the worker then retries also depends on `Tries`, `RetryFor` and `MaxErrors`
- **Tested on go.laravel.com v0.7.0**: with a `Tries: 3` charge job that returned the decline as a plain error, the Incorrect test passed and the Correct test failed on `Retryable`; on a real worker, that job went back on the queue instead of into `failed_jobs`

## Incorrect

```go
package feature_test

import (
	"testing"

	"go.laravel.com/model"

	"app/database/factories"
	"app/jobs"
	"app/models"
	"app/payments"
	"app/tests"
)

// ❌ Passes whether the job gives up or will be retried (and charge the card again)
func TestADeclinedCardIsNotRetried(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	order := models.Order{UserID: user.ID, Email: user.Email, Total: 2500}
	if err := model.Create(client.Context(), &order); err != nil {
		t.Fatal(err)
	}

	client.Attempt(jobs.ChargeOrder{OrderID: order.ID}).AssertFailedWith(payments.ErrDeclined)
}
```

## Correct

```go
package feature_test

import (
	"testing"

	"go.laravel.com/model"

	"app/database/factories"
	"app/jobs"
	"app/models"
	"app/payments"
	"app/tests"
)

// ✅ The failure is final: no worker would retry it
func TestADeclinedCardIsNotRetried(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	order := models.Order{UserID: user.ID, Email: user.Email, Total: 2500}
	if err := model.Create(client.Context(), &order); err != nil {
		t.Fatal(err)
	}

	result := client.Attempt(jobs.ChargeOrder{OrderID: order.ID}).AssertFailedWith(payments.ErrDeclined)
	if result.Retryable {
		t.Fatal("a declined card is retryable: a worker that may still retry the job would charge it again")
	}
}
```

## Why

- **The test states the policy**: this failure is final

Reference: `<docs>/queues.md` (Testing a job, Releasing, deleting, and failing, Retries and timeouts) · Internal: `bg-attempt-retries-and-failed`

---

## Assert Background Work's Errors on the Client

**Impact: HIGH (Prevents tests that pass while the request's background work fails, and flaky checks on the response)**

## Why It Matters

- **Tests wait for background work**: "When a handler starts background work, the request returns once the work has finished, so the test may check what the work did"
- **Its failure does not change the response**: "When the work returns an error or panics, Laravel reports it", but the response was already decided, so a status check passes while the webhook failed
- **Check reports on the client, not the response**: the response collects reports made while it was being built; a report from background work can land after that and be missed, so `res.AssertNothingReported()` catches it only some of the time. The client "checks every error the application reported during the test"
- **Tested on go.laravel.com v0.7.0**: with background work that always failed, the Incorrect test passed; the Correct test's `client.AssertNothingReported()` failed in all 100 runs, while the same check on the response caught it in 16 of 1,200 runs (twelve batches of 100, from 0 to 3 each), so it missed the failure in 1,184 runs. The rate depends on how long the work runs: work that failed before its first query was caught in 452 of 1,200 runs (from 29 to 51 each). The counts vary with machine load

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

---

## Test the Schedule Entry, and a Tick's When, Not Only the Function They Run

**Impact: MEDIUM (Prevents tests that pass while the task is scheduled at the wrong time, or the tick never runs where it is needed)**

## Why It Matters

- **Calling the function tests the function**: the docs say your tests "don't need to run" `schedule:run`, and the skill a new app ships says never to. That leaves the schedule entry itself untested: a task registered `Weekly()` instead of `DailyAt("02:00")`, or not registered at all, passes
- **`schedule:run` works in a test, on the test's clock**: in the source, "time travel in tests runs the tasks due at the simulated time". Travel to a time it must not run and to the minute it is due, run `schedule:run`, and check the effect each time
- **`client.Tick` ignores `When`**: it runs the tick's function directly ("call the client's `Tick` method with the tick's name"), so a tick limited to queue workers passes its test while the HTTP server, where its data lives, never runs it. Check `When` against the host the tick must run in (a nil `When` runs in every host)
- **Tested on go.laravel.com v0.7.0**: with the cleanup scheduled `Weekly()`, calling the function directly passed and the `schedule:run` test failed with "no row in orders has id=1 status=closed"; with a tick limited to workers, `client.Tick` passed and the `When` check failed

## Incorrect

```go
package feature_test

import (
	"testing"

	"go.laravel.com/db"

	"app/commands"
	"app/database/factories"
	"app/tests"
)

// ❌ The function works, but nothing checks that the schedule runs it at 02:00
func TestStaleOrdersAreClosed(t *testing.T) {
	client := tests.New(t)
	order := client.Create(factories.Order)

	if err := commands.CloseStaleOrders(client.Context()); err != nil {
		t.Fatal(err)
	}
	client.AssertDatabaseHas("orders", db.Values{"id": order.ID, "status": "closed"})
}
```

## Correct

```go
package feature_test

import (
	"testing"
	"time"

	"go.laravel.com/db"

	"app/database/factories"
	"app/tests"
)

// ✅ The schedule itself: nothing at 01:00, the orders closed at 02:00 (UTC)
func TestStaleOrdersAreClosedAtTwo(t *testing.T) {
	client := tests.New(t)
	order := client.Create(factories.Order)

	client.TravelTo(time.Date(2030, time.January, 1, 1, 0, 0, 0, time.UTC))
	client.Command("schedule:run").AssertSuccessful()
	client.AssertDatabaseHas("orders", db.Values{"id": order.ID, "status": "pending"})

	client.TravelTo(time.Date(2030, time.January, 1, 2, 0, 0, 0, time.UTC))
	client.Command("schedule:run").AssertSuccessful()
	client.AssertDatabaseHas("orders", db.Values{"id": order.ID, "status": "closed"})
}
```

```go
package feature_test

import (
	"testing"

	laravel "go.laravel.com"
	"go.laravel.com/db"

	"app/bootstrap"
	"app/tests"
)

// ✅ The tick does its work, and it runs in the HTTP server, where the views it flushes are buffered
func TestTheViewsTickRunsInTheServer(t *testing.T) {
	client := tests.New(t)
	if err := client.Tick("flush-views"); err != nil {
		t.Fatal(err)
	}
	client.AssertDatabaseHas("products", db.Values{"name": "views-flushed"})

	for _, tick := range bootstrap.Options().Ticks {
		if tick.Name == "flush-views" {
			if tick.When != nil && !tick.When(laravel.Host{Kind: laravel.HostServer}) {
				t.Fatal("flush-views does not run in the HTTP server")
			}
			return
		}
	}
	t.Fatal("no flush-views tick")
}
```

## Why

- **The test fails when the task does not run at the time it checks, or the tick runs in the wrong place**; check every time that matters (a weekend day for a task that must run daily)

Reference: `<docs>/scheduling.md` (Testing, Frequencies and constraints) · `<docs>/tasks.md` (Ticks, Choosing where ticks run, Testing ticks)

---

## Move the Clock and Compare With client.Now, Not the Wall Clock

**Impact: MEDIUM (Prevents time tests that pass while the app reads time.Now and ignores the test's clock)**

## Why It Matters

- **App code must read the app's clock**: "Always read the time with `date.Now`, not the standard library's `time.Now`, so your tests can move the clock". "In your own code, read the time with `date.Now(ctx)` rather than `time.Now()`, so tests can move it"
- **A wall-clock window cannot tell them apart**: a test that checks the time is set and later than the start of the test passes for code that stamps `time.Now()`, because both clocks agree when the test does not move them
- **Move the clock, then compare exactly**: travel to a fixed time far from now and compare with `client.Now()` ("`Now()` returns the application's current time"). "After it travels, the application's time stands still until you call `TravelBack`", so the comparison is exact; use a whole-second time for columns that store seconds
- **Tested on go.laravel.com v0.7.0**: with a handler that stamped `time.Now()`, the Incorrect test passed; the Correct test failed with the real date of the run instead of 2 January 2030

## Incorrect

```go
package feature_test

import (
	"fmt"
	"testing"
	"time"

	"app/database/factories"
	"app/tests"
)

// ❌ Both clocks agree, so time.Now in the handler passes
func TestPublishingStampsTheTime(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	post := client.Create(factories.Post.For(user))
	start := time.Now().Add(-time.Second)

	client.ActingAs(&user).Post(fmt.Sprintf("/posts/%d/publish-now", post.ID), nil).AssertNoContent()

	client.Refresh(&post)
	if post.PublishedAt == nil || post.PublishedAt.Before(start) {
		t.Fatalf("published_at = %v", post.PublishedAt)
	}
}
```

## Correct

```go
package feature_test

import (
	"fmt"
	"testing"
	"time"

	"app/database/factories"
	"app/tests"
)

// ✅ The app's clock is moved, and the stamp must be exactly the app's time
func TestPublishingStampsTheAppsTime(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	post := client.Create(factories.Post.For(user))
	client.TravelTo(time.Date(2030, time.January, 2, 3, 4, 5, 0, time.UTC))

	client.ActingAs(&user).Post(fmt.Sprintf("/posts/%d/publish-now", post.ID), nil).AssertNoContent()

	client.Refresh(&post)
	if post.PublishedAt == nil || !post.PublishedAt.Equal(client.Now()) {
		t.Fatalf("published_at = %v, want %v", post.PublishedAt, client.Now())
	}
}
```

## Why

- **The test fails if this request stamps the time from the wall clock**; test each place that stores a time the same way

Reference: `<docs>/time.md` (The current time, Testing) · `<docs>/testing.md` (Time travel, Database assertions)
