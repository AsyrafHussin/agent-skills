---
title: Services Are Shared by Every Request: Keep Request Values Out of Them
impact: HIGH
impactDescription: Prevents one user's value leaking into another user's request, and data races on shared service fields
tags: laravel-go, services, concurrency, data-race, shared-state
---

## Services Are Shared by Every Request: Keep Request Values Out of Them

**Impact: HIGH (Prevents one user's value leaking into another user's request, and data races on shared service fields)**

## Why It Matters

- **One instance for everything**: "Every HTTP request, queued job, listener, and console command shares the same `*services.Services` instance that `services.New` built. Each service you store on `Services` must therefore be safe to call from several goroutines at once"
- **So a field set for one request is seen by all of them**: "Never store per-request values, such as the logged-in user or a request's locale, in fields on a service struct. Pass request-specific values as method arguments or read them from the `ctx` argument instead"
- **It is a data race as well as a leak**: "If a service holds mutable in-memory state, such as a cache map or a metrics buffer, protect that state with a `sync.Mutex` or atomic values, and run your test suite with `go test -race ./...` to catch data races early"
- **Tested on go.laravel.com v0.1.0**: every request received the same `*Services` pointer; with the client below, a request that set its customer and then charged sent another request's customer when that request set its own in between; run concurrently under `go test -race`, the same code reported `DATA RACE`

## Incorrect

```go
package billing

import (
	"context"

	"go.laravel.com/httpclient"
)

// Client is built once in services.New and shared by every request
type Client struct {
	key      string
	customer string
}

func NewClient(key string) *Client { return &Client{key: key} }

// ❌ Stores the request's customer on the shared client
func (c *Client) ForCustomer(id string) *Client {
	c.customer = id
	return c
}

// ❌ Charges whichever customer the last request set
func (c *Client) Charge(ctx context.Context, cents int64) error {
	_, err := httpclient.Token(c.key).
		JSON(map[string]any{"customer": c.customer, "amount": cents}).
		EnsureSuccessful().
		Post(ctx, "https://payments.example.com/charges")
	return err
}
```

## Correct

```go
package billing

import (
	"context"

	"go.laravel.com/httpclient"
)

// Client is built once in services.New and shared by every request
type Client struct {
	key string
}

func NewClient(key string) *Client { return &Client{key: key} }

// ✅ The customer is an argument, so each call carries its own
func (c *Client) Charge(ctx context.Context, customer string, cents int64) error {
	_, err := httpclient.Token(c.key).
		JSON(map[string]any{"customer": customer, "amount": cents}).
		EnsureSuccessful().
		Post(ctx, "https://payments.example.com/charges")
	return err
}
```

## Why

- **A service holds only what every request shares**: keys, clients, connections, and state guarded by a mutex
- **Request values travel as arguments or in `ctx`**, so concurrent requests cannot see each other's

Reference: `<docs>/services.md` (Building your services, Shared state and concurrency) · `<docs>/lifecycle.md` (Creating the application) · Internal: `arch-env-through-services`
