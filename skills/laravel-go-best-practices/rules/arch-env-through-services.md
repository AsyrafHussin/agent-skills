---
title: Read Settings in services.New, Not with os.Getenv in Handlers
impact: HIGH
impactDescription: Prevents settings tests cannot change, and missing keys that surface as 500s instead of a startup error
tags: laravel-go, configuration, environment, services, os-getenv, testing
---

## Read Settings in services.New, Not with os.Getenv in Handlers

**Impact: HIGH (Prevents settings tests cannot change, and missing keys that surface as 500s instead of a startup error)**

## Why It Matters

- **Tests do not see `.env` through `os.Getenv`**: "Before it builds your application, `laravel.Run` copies variables from your `.env` file into the process's environment. That way, a library that calls `os.Getenv` can read them as soon as `services.New` runs". Tests build the app with `tests.New` and never call `laravel.Run`, so nothing copies `.env` for them. A handler that calls `os.Getenv("STRIPE_KEY")` reads an empty string in tests (unless the shell running them exports it) while working in production
- **And a test cannot change it**: "To change a variable for one test, pass `laraveltest.Env` to `tests.New`. It applies to both Laravel's settings and your own settings", meaning what Laravel reads through its `*config.Env`, not `os.Getenv`
- **A missing key should stop the start, not one request**: "Use `Require` for a variable your application can't start without. If it's missing, Laravel reports it alongside any other invalid variables at startup". With `os.Getenv`, the first customer to pay finds out
- **Build clients once**: "When your application talks to an external service such as Stripe, write the client in a package of its own, such as `billing`, and wire an instance of it in `services/services.go`"
- **Tested on go.laravel.com v0.7.0**: with `laraveltest.Env(map[string]string{"STRIPE_KEY": "stripe-test-key"})`, the `os.Getenv` handler found no key and returned `500`, the `services` handler found it, and `services.From(ctx).StripeKey` was `stripe-test-key`; with `STRIPE_KEY` only in `.env`, `os.Getenv` in a test returned an empty string

## Incorrect

```go
package billing

import (
	"errors"
	"os"

	"go.laravel.com/web"
)

// ❌ Empty in tests unless the shell exports it, unchangeable by laraveltest.Env, and a missing key
// is a 500 at checkout
func Store(r *web.Request) *web.Response {
	key := os.Getenv("STRIPE_KEY")
	if key == "" {
		return web.Fail(errors.New("billing: STRIPE_KEY is not set"))
	}

	return web.JSON(map[string]bool{"configured": true})
}
```

## Correct

```go
package services

import (
	"context"

	laravel "go.laravel.com"
	"go.laravel.com/config"
)

type Services struct {
	StripeKey string
}

// ✅ Read once at startup through Laravel's env; a missing key stops the app from starting
func New(env *config.Env, app *laravel.App) Services {
	return Services{StripeKey: env.Require("STRIPE_KEY")}
}

func From(ctx context.Context) *Services {
	return laravel.ServicesOf[*Services](ctx)
}
```

```go
package billing

import (
	"go.laravel.com/web"

	"app/services"
)

// ✅ The handler reads the setting the app was built with; tests set it with laraveltest.Env
func Store(r *web.Request) *web.Response {
	key := services.From(r).StripeKey

	return web.JSON(map[string]bool{"configured": key != ""})
}
```

## Why

- **One place reads the environment**, at startup, and fails fast when something is missing
- **Tests control every setting** through `laraveltest.Env`
- **In real code, store the client, not the key**: `Billing *billing.Client` built in `services.New`, as the docs' Stripe example does

Reference: `<docs>/configuration.md` (Environment configuration, Reading environment variables, Configuration in tests) · `<docs>/lifecycle.md` (Creating the application) · `<docs>/services.md` (Building your services, Testing with services) · Internal: `arch-services-hold-no-request-state`
