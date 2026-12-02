---
title: Give Expected Errors a Status; Plain Errors Are 500s
impact: HIGH
impactDescription: Prevents user mistakes from showing as "Server Error", being logged as failures and waking up on-call
tags: laravel-go, errors, status-code, web-fail, errorf, reporting
---

## Give Expected Errors a Status; Plain Errors Are 500s

**Impact: HIGH (Prevents user mistakes from showing as "Server Error", being logged as failures and waking up on-call)**

## Why It Matters

- **An error without a status is a server failure** (apart from a few the framework maps itself, such as a request body over the size limit): "Unless the error chooses a status code, Laravel responds with `500 Internal Server Error`". "When a handler fails with this error, Laravel treats it as a `500` failure, logging the message while showing "Server Error" to users outside debug mode"
- **So a rule the user broke looks like a crash**: `errors.New("The amount is below the minimum.")` from domain code reaches the user as "Server Error", and the error tracker counts it as a failure
- **Two kinds of error**: "**Failures** have a `5xx` server status ... Laravel reports them by logging the error and passing it to your report hook, and hides their message from users outside debug mode". "**Expected outcomes** have any other status ... Laravel doesn't report them. JSON responses include the error's message"
- **Give the error its status where it is defined**: "give the error a `StatusCode` method. Every handler that fails with the error then responds with that status". "A sentinel error from `errors.New` has no methods of its own, so a sentinel that needs a status is a value of an unexported type instead". Below the handler, `web.Errorf(status, ..)` does the same for a one-off error
- **Tested on go.laravel.com v0.1.0** (`APP_DEBUG=false`): an `errors.New` sentinel returned `500` with the message "Server Error" and was reported; the same message on a type with `StatusCode() int` returned `422` with the message and was not reported

## Incorrect

```go
package billing

import (
	"context"
	"errors"

	"go.laravel.com/web"
)

// ❌ No status: every handler that returns it answers 500 "Server Error" and reports a failure
var ErrBelowMinimum = errors.New("The amount is below the minimum.")

func Charge(ctx context.Context, amount int64) error {
	if amount < 50 {
		return ErrBelowMinimum
	}
	return nil
}

type ChargeForm struct {
	Amount int64 `json:"amount"`
}

func Store(r *web.Request) *web.Response {
	form, err := r.Bind[ChargeForm]()
	if err != nil {
		return web.Fail(err)
	}
	if err := Charge(r, form.Amount); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Correct

```go
package billing

import (
	"context"
	"net/http"

	"go.laravel.com/web"
)

// ✅ The sentinel carries its status: a 422 with the message, not reported as a failure
var ErrBelowMinimum = belowMinimum{}

type belowMinimum struct{}

func (belowMinimum) Error() string   { return "The amount is below the minimum." }
func (belowMinimum) StatusCode() int { return http.StatusUnprocessableEntity }

func Charge(ctx context.Context, amount int64) error {
	if amount < 50 {
		return ErrBelowMinimum
	}
	return nil
}

type ChargeForm struct {
	Amount int64 `json:"amount"`
}

func Store(r *web.Request) *web.Response {
	form, err := r.Bind[ChargeForm]()
	if err != nil {
		return web.Fail(err)
	}
	if err := Charge(r, form.Amount); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Why

- **Users see what they did wrong**, and the logs and error tracker show only real failures
- **`errors.Is(err, ErrBelowMinimum)` still works**, because the sentinel is still one comparable value
- **Keep secrets out of messages that have a 4xx status**: they are sent to the client (`ops-debug-and-error-messages`)

Reference: `<docs>/errors.md` (Returning errors, Defining your own errors, Errors with their own status, HTTP errors, Failures and expected outcomes) · Internal: `ops-debug-and-error-messages`
