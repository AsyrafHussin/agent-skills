---
title: Prevent Stray HTTP Requests and Processes, and Assert What Was Sent
impact: HIGH
impactDescription: Prevents tests that pass while the code calls the wrong URL or runs a mistyped command
tags: laravel-go, testing, httpclienttest, processtest, stray-requests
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
