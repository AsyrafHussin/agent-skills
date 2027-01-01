---
title: Port env(), config() and the Container to Typed Config and services.New
impact: HIGH
impactDescription: Prevents settings that tests cannot change, apps that refuse to start on a fresh clone, and framework calls that panic without the application's context
tags: laravel-go, laravel-php, porting, config, env, services, container, facades, context
---

## Port env(), config() and the Container to Typed Config and services.New

**Impact: HIGH (Prevents settings that tests cannot change, apps that refuse to start on a fresh clone, and framework calls that panic without the application's context)**

## In Laravel PHP

```php
// config/services.php
'stripe' => ['key' => env('STRIPE_KEY')],

// app/Providers/AppServiceProvider.php
$this->app->singleton(StripeClient::class, fn () => new StripeClient(config('services.stripe.key')));

// routes/web.php: Route::post('/orders/{order}/pay', [PaymentController::class, 'store'])->middleware('auth');
public function store(Request $request, Order $order)
{
    abort_unless($order->user_id === $request->user()->id, 404);

    Http::withToken(config('services.stripe.key'))
        ->asForm()
        ->post('https://api.stripe.com/v1/payment_intents', ['amount' => $order->total, 'currency' => 'usd'])
        ->throw();

    return back();
}

// tests/Feature/PaymentTest.php
config(['services.stripe.key' => 'sk_test_123']);
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `.env` and `env('X', 'default')` in `config/*.php` | Laravel reads `.env`; your own settings use `env.String`, `env.Int`, `env.Bool`, `env.List`, `env.Value`, `env.Require` in `services.New` (`env.String("X", "default")`; without a fallback, `""`, `0` or `false`) |
| `config('app.name')` | `config.From(ctx).App.Name` (a typed struct) |
| `config(['key' => 'value'])` at runtime | none: the config is shared by every request, so treat it as read-only |
| `config/services.php` | fields on `services.Services` |
| Service providers, `singleton`, `bind` | `services.New`, called once at startup; read with `services.From(ctx)` |
| Facades (`Cache::`, `Http::`, `Storage::`) | package functions that take a context first: `cache.Get(r, ...)`, `httpclient.Get(r, ...)` |
| `config([...])` or `$this->instance()` in a test | `laraveltest.Env` passed to `tests.New`, or a field set on `services.From(client.Context())` |
| `php artisan config:cache` | none; settings are read once when the app starts |

- **Typed config**: "Laravel gives your code its settings as a typed `config.Config` struct, so a misspelled setting fails to compile instead of quietly reading an empty value"
- **Read your own settings in `services.New`, not with `os.Getenv`**: tests don't copy `.env` into the process, and `laraveltest.Env` changes only the test's own application, so `os.Getenv` never sees it. A test could set the process variable with `t.Setenv`, but that changes it for the whole test binary, and Go refuses `t.Setenv` in a test that calls `t.Parallel`. In production `os.Getenv` would see `.env` ("Laravel also copies the `.env` file's variables into the process's environment, so a library that calls `os.Getenv` (like a payment provider's SDK) sees them too"), so the bug shows up in tests
- **Read secrets without failing at startup**: "Read a secret such as `STRIPE_KEY` with `env.String("STRIPE_KEY")` and return an error naming the variable when the code that needs it finds it empty. Laravel builds your services for every command, so failing in `services.New` would prevent `key:generate` from running on a fresh clone with no `.env` file yet." Keep `env.Require` for settings without which nothing can run
- **One instance, shared**: "Every HTTP request, queued job, listener, and console command shares the same `*services.Services` instance that `services.New` built." "Never store per-request values, such as the logged-in user or a request's locale, in fields on a service struct"
- **No global container**: there is no `app()` or facade to reach from anywhere. Pass the request `r` in a handler and the `ctx` your job, listener or command received. `context.Background()` carries no application, and functions such as `cache.Put` and `httpclient.Get` panic when given it
- **A constructor may return a pointer**: since v0.6.0, "If your constructor returns a pointer or an interface, Laravel now stores it as returned instead of a pointer to it. Read it with the type the constructor returns." The starter's `services.New` returns a `Services` value and `services.From` reads `*Services`; a constructor ported to return `*Services` is read with `laravel.ServicesOf[*Services]` too, never `**Services`
- **No auto-wiring**: construct each dependency in `services.New` and pass it into the next constructor; the compiler checks the arguments
- **No equivalent**: runtime `config([...])` writes, contextual binding, and constructor injection
- **Tested on go.laravel.com v0.7.0**: with `laraveltest.Env{"STRIPE_KEY": "override-stripe-key"}` (and a different key in `.env`), the Incorrect `os.Getenv` handler answered the order's owner with 500 and the error `payments: STRIPE_KEY is not set`, and sent nothing. The Correct handler answered a guest with 401 and another user with 404, sending nothing, and for the owner sent exactly one request, with `Authorization: Bearer override-stripe-key` and `amount` `2000`, and reported no error. With `t.Setenv("STRIPE_KEY", ...)`, the Incorrect handler did send the request. With `STRIPE_KEY` empty, the app built and the Correct handler answered 500 with the same error. Two requests and `client.Context()` got the same `*Services`. A constructor that returned `*Services` was read back with `laravel.ServicesOf[*Services]`, the same pointer each time. `cache.Put(context.Background(), ...)` panicked with "cache.Put needs the application's context, but ctx doesn't carry it: pass the request, the ctx that your job, listener, or command received, or client.Context() in a test, not context.Background() or t.Context()", and `httpclient.Get` with the same message

## Incorrect

```go
package payments

import (
	"errors"
	"net/url"
	"os"
	"strconv"

	"go.laravel.com/auth"
	"go.laravel.com/httpclient"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

// Pay creates a Stripe PaymentIntent for the logged-in user's own order:
// a guest gets 401, another user's order 404
func Pay(r *web.Request) *web.Response {
	user := models.CurrentUser(r)
	if user == nil {
		return web.Fail(auth.ErrUnauthenticated)
	}
	id, err := r.PathInt("order")
	if err != nil {
		return web.Fail(err)
	}
	order, err := model.Query[models.Order]().WhereEq("id", id).WhereEq("user_id", user.ID).First(r)
	if err != nil {
		return web.Fail(err)
	}

	// ❌ env('STRIPE_KEY') ported as os.Getenv: laraveltest.Env never reaches it
	key := os.Getenv("STRIPE_KEY")
	if key == "" {
		return web.Fail(errors.New("payments: STRIPE_KEY is not set"))
	}

	_, err = httpclient.Token(key).
		Form(url.Values{"amount": {strconv.FormatInt(order.Total, 10)}, "currency": {"usd"}}).
		EnsureSuccessful().
		Post(r, "https://api.stripe.com/v1/payment_intents")
	if err != nil {
		return web.Fail(err)
	}

	return web.Back()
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

// ✅ Read once at startup through Laravel's env. A missing key reads as "", so commands such as
// key:generate still work on a fresh clone; the code that uses the key checks it
func New(env *config.Env, app *laravel.App) Services {
	return Services{StripeKey: env.String("STRIPE_KEY")}
}

func From(ctx context.Context) *Services {
	return laravel.ServicesOf[*Services](ctx)
}
```

```go
package payments

import (
	"errors"
	"net/url"
	"strconv"

	"go.laravel.com/auth"
	"go.laravel.com/httpclient"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
	"app/services"
)

// Pay creates a Stripe PaymentIntent for the logged-in user's own order:
// a guest gets 401, another user's order 404
func Pay(r *web.Request) *web.Response {
	user := models.CurrentUser(r)
	if user == nil {
		return web.Fail(auth.ErrUnauthenticated)
	}
	id, err := r.PathInt("order")
	if err != nil {
		return web.Fail(err)
	}
	order, err := model.Query[models.Order]().WhereEq("id", id).WhereEq("user_id", user.ID).First(r)
	if err != nil {
		return web.Fail(err)
	}

	// ✅ The key services.New read through Laravel's env when the app started
	key := services.From(r).StripeKey
	if key == "" {
		return web.Fail(errors.New("payments: STRIPE_KEY is not set"))
	}

	_, err = httpclient.Token(key).
		Form(url.Values{"amount": {strconv.FormatInt(order.Total, 10)}, "currency": {"usd"}}).
		EnsureSuccessful().
		Post(r, "https://api.stripe.com/v1/payment_intents")
	if err != nil {
		return web.Fail(err)
	}

	return web.Back()
}
```

The route is `route.Post("/orders/{order}/pay", payments.Pay)` in `routes/web.go`; the handler itself turns away guests and other users' orders, so it stays safe on any route. `bootstrap/app.go` registers the constructor with `Services: laravel.BuildServices(services.New)`. When the integration grows, move it to a client type of its own (a `billing.Client`) and build that in `services.New` instead of a bare string.

Reference: `<docs>/configuration.md` (Introduction, Environment configuration, Reading environment variables, Your own settings, Configuration in tests) · `<docs>/services.md` (Building your services, Shared state and concurrency, Testing with services) · `<docs>/context.md` (Introduction) · `<docs>/upgrade.md` (`laravel.BuildServices` stores pointers as they are) · Internal: `app-cache-storage-http`, `test-pest-to-go-test`, `port-plan`
