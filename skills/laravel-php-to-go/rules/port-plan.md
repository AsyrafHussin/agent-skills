---
title: Port Feature by Feature, Against the Bundled Docs, and List Everything
impact: CRITICAL
impactDescription: Prevents ported listeners that never run, APIs guessed from Laravel PHP, and a port with no test to say when a feature works
tags: laravel-go, laravel-php, porting, plan, bootstrap, listeners, jobs, commands, discovery
---

## Port Feature by Feature, Against the Bundled Docs, and List Everything

**Impact: CRITICAL (Prevents ported listeners that never run, APIs guessed from Laravel PHP, and a port with no test to say when a feature works)**

## In Laravel PHP

```php
// app/Listeners/SendReceipt.php: found by listener discovery, registered nowhere
class SendReceipt
{
    public function handle(OrderPlaced $event): void
    {
        $order = Order::findOrFail($event->orderId);
        Mail::to($order->email)->send(new OrderReceipt($order));
    }
}

// app/Jobs/ShipOrder.php: any ShouldQueue class can be dispatched
ShipOrder::dispatch($order->id);

// app/Console/Commands/PrunePosts.php: picked up from the directory
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `composer create-project`, then move files across | `laravel new example-app`, choose Go; run it with `laravel dev` (server, queue worker and Vite) |
| Laravel docs on laravel.com | the Markdown guides inside the installed `go.laravel.com` module (`<docs>/documentation.md` is the index) |
| Classes in `app/` loaded by Composer | Go packages under the module `app` (`app/models`, `app/billing`), one package per concern |
| Listener discovery in `app/Listeners` | `listeners.All`, with `laravel.Listen(fn)` for each listener |
| Any `ShouldQueue` class can be dispatched | a value of each job type in `jobs.All` (`laravel make:job` adds it) |
| Commands discovered in `app/Console/Commands` | `commands.All` (`laravel make:command` adds it) |
| Service providers | `bootstrap.Options` and `services.New` (see `app-config-env-services`) |
| `php artisan <cmd>` | `laravel <cmd>` locally, the built binary in production (`./app <cmd>`) |
| `composer require vendor/package` | `go get` |

- **Start from the starter, not from the PHP tree**: create the app with `laravel new` and port into it. The docs say "Your application's Go module is always named `app`, whatever you call your project, so imports of your own packages start with `app/`"
- **Read the docs of the installed version, not Laravel PHP's**: "the `go.laravel.com` module bundles the complete Markdown guides for the exact version your application depends on". The starter's `.agents/skills/writing-laravel-go-apps/scripts/docs-path.sh` prints their path. Many names match Laravel PHP and behave differently (the other rules of this skill list them)
- **Nothing is discovered**: "Laravel doesn't look through your directories, so it runs only the code that `bootstrap.Options` lists." A job, a listener, a command and a feature flag each need listing; a mailable or a policy does not, because your own code calls it
- **A forgotten job fails, a forgotten listener is silent**: "If you forget to list a job, dispatching it returns an error that tells you to add it. If you forget to list a listener, though, Laravel never calls the listener, and nothing warns you." A ported `app/Listeners` folder can be dead code that compiles
- **Port one feature at a time, end to end**: the migration, the model, the handler, its jobs and listeners, and its Pest test as a Go feature test (see `test-pest-to-go-test`). Register each job, listener and command in the same change, and port the next feature when the test passes
- **Check what has no equivalent before you start** (`port-missing-features`), so a package such as Sanctum or Horizon does not surprise you halfway through
- **Tested on go.laravel.com v0.1.0**: with the Incorrect `listeners.All`, `event.Dispatch` of `OrderPlaced` returned `nil` and `mailtest` recorded 0 receipts; with the Correct one, 1 receipt. Dispatching a job type that `jobs.All` does not list returned `queue: struct { OrderID int64 } isn't a job the application knows: add struct { OrderID int64 }{} to laravel.Options.Jobs`

## Incorrect

```go
package listeners

import (
	"context"

	laravel "go.laravel.com"
	"go.laravel.com/mail"
	"go.laravel.com/model"

	"app/events"
	"app/mails"
	"app/models"
)

// Ported from app/Listeners/SendReceipt.php
func SendReceipt(ctx context.Context, e events.OrderPlaced) error {
	order, err := model.Find[models.Order](ctx, e.OrderID)
	if err != nil {
		return err
	}
	return mail.To(mail.Addr(order.Email)).Send(ctx, mails.OrderReceipt{Order: order})
}

// ❌ Nothing is discovered: SendReceipt is not listed, so it never runs, and nothing warns you
var All = []laravel.Listener{}
```

## Correct

```go
package listeners

import (
	"context"

	laravel "go.laravel.com"
	"go.laravel.com/mail"
	"go.laravel.com/model"

	"app/events"
	"app/mails"
	"app/models"
)

// Ported from app/Listeners/SendReceipt.php
func SendReceipt(ctx context.Context, e events.OrderPlaced) error {
	order, err := model.Find[models.Order](ctx, e.OrderID)
	if err != nil {
		return err
	}
	return mail.To(mail.Addr(order.Email)).Send(ctx, mails.OrderReceipt{Order: order})
}

// ✅ Listed in the same change that ports it; bootstrap passes All to laravel.Options.Listeners
var All = []laravel.Listener{
	laravel.Listen(SendReceipt),
}
```

`app/events`, `app/mails` and `app/models` are the app's own packages: `events.OrderPlaced` has `OrderID` and `Email` fields, and `mails.OrderReceipt` is a mailable with an `Order` field.

Reference: `<docs>/structure.md` (Adding your own packages, Events and listeners, Jobs) · `<docs>/events.md` (Registering listeners) · `<docs>/installation.md` (Creating your application) · `<docs>/development.md` (Version-matched framework documentation) · Internal: `port-missing-features`, `test-pest-to-go-test`, `app-config-env-services`, `async-jobs-and-queues`
