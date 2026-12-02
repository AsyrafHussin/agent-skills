---
title: Check the HTTP Status, Bound the Time, and Retry Only Safe Requests
impact: HIGH
impactDescription: Prevents failed calls treated as success, pages stuck on slow services, and double charges from retries
tags: laravel-go, http-client, ensuresuccessful, retries, timeouts, idempotency
---

## Check the HTTP Status, Bound the Time, and Retry Only Safe Requests

**Impact: HIGH (Prevents failed calls treated as success, pages stuck on slow services, and double charges from retries)**

## Why It Matters

- **A 500 is not an error**: "You get the response back whatever its status, so a `404` or a `500` isn't an error. The error is non-nil only when the request couldn't be sent or never got a response". Code that checks only `err` treats a failed webhook or a refused payment as done
- **Ask for the error**: "To treat a failed status as an error, call `EnsureSuccessful` on the client. Sending then returns a `*httpclient.StatusError` for any status outside 2xx"
- **The default wait is long**: "By default, a request waits up to 30 seconds for its whole response, and up to 10 seconds to connect". A page that calls a slow service needs its own `Timeout`, and "Each attempt gets its own timeout, so several retries can keep a page waiting far longer than you'd like. To limit the attempts and the waits between them together, use `TotalTimeout`"
- **A retry repeats the request**: "A retry sends the same request again. Retry only requests that are safe to repeat, such as a read or a payment with an idempotency key". A charge that succeeded but answered `502` is charged again
- **Tested on go.laravel.com v0.1.0** (with `httpclienttest`): a `500` came back with `err == nil` without `EnsureSuccessful`, and as a `*httpclient.StatusError` with it; `Retry(3, ..)` on a charge that got `502` then `200` sent the charge twice, and with the idempotency key both attempts carried the same key

## Incorrect

```go
package warehouse

import (
	"context"
	"time"

	"go.laravel.com/httpclient"
)

// ❌ A 500 from the warehouse returns err == nil, so the caller marks the order as notified
func NotifyShipped(ctx context.Context, orderID int64) error {
	_, err := httpclient.JSON(map[string]int64{"order_id": orderID}).
		Post(ctx, "https://warehouse.example.com/webhooks/shipped")

	return err
}

// ❌ A charge that went through but answered 502 is sent again: the customer pays twice
func Charge(ctx context.Context, orderID, amount int64) error {
	_, err := httpclient.JSON(map[string]int64{"order_id": orderID, "amount": amount}).
		Retry(3, 200*time.Millisecond).
		Post(ctx, "https://payments.example.com/charges")

	return err
}
```

## Correct

```go
package warehouse

import (
	"context"
	"fmt"
	"time"

	"go.laravel.com/httpclient"
)

// ✅ A failed status is an error, and the call cannot hold the caller for 30 seconds
func NotifyShipped(ctx context.Context, orderID int64) error {
	_, err := httpclient.Timeout(5*time.Second).
		JSON(map[string]int64{"order_id": orderID}).
		EnsureSuccessful().
		Post(ctx, "https://warehouse.example.com/webhooks/shipped")

	return err
}

// ✅ Every attempt carries the same idempotency key, so the provider charges once;
// TotalTimeout bounds all attempts together
func Charge(ctx context.Context, orderID, amount int64) error {
	_, err := httpclient.Header("Idempotency-Key", fmt.Sprintf("order-%d", orderID)).
		Timeout(2*time.Second).
		JSON(map[string]int64{"order_id": orderID, "amount": amount}).
		Retry(3, 200*time.Millisecond, 800*time.Millisecond).
		TotalTimeout(5*time.Second).
		EnsureSuccessful().
		Post(ctx, "https://payments.example.com/charges")

	return err
}
```

## Why

- **Success means the other side said yes**
- **Retries help without repeating side effects**: use a key the provider dedupes on, or retry only requests that are safe to repeat (reads, a PUT that replaces a resource). `RetryWhen` narrows which failures retry, but it cannot tell whether the provider already acted on the request
- **For work that must eventually succeed**, put the call in a queued job with `Tries`, so retries survive a deploy (`jobs-retries-are-opt-in`)

Reference: `<docs>/http-client.md` (Making requests, Timeouts, Retries, Error handling) · Internal: `jobs-retries-are-opt-in`
