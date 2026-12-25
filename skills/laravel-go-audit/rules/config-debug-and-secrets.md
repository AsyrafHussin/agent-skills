---
title: Find Debug Mode, Internal Messages in Client Errors, and Secrets Sent or Committed
impact: HIGH
impactDescription: Stops error responses from showing hosts, credentials and SQL, and stops APP_KEY leaking through a response or the repository
tags: laravel-go, audit, configuration, debug, app-key, secrets, errors
---

## Find Debug Mode, Internal Messages in Client Errors, and Secrets Sent or Committed

**Impact: HIGH (Stops error responses from showing hosts, credentials and SQL, and stops APP_KEY leaking through a response or the repository)**

## Why It Matters

- **Risk**: "When `APP_DEBUG=true`, a failure's error page shows the error's message and its Go type, the source around the line that failed or panicked, the errors it wraps, and the request's headers and route". New apps set `APP_DEBUG=true` in `.env.example` and in `tests/tests.go`, so a server `.env` copied from the example has it on. Debug off is not enough on its own: the message given to `web.Abortf` or `web.Errorf` is written for clients and sent with debug off too (`web.Abort` takes only a status and sends its standard text), and "A status you chose with `web.Abort`, `web.Abortf`, or a `web.Error` without an `Err` field isn't a fault, so Laravel doesn't report it, even a `503`". An `err` formatted into that message with `%v` sends the internal text and hides the failure from your error reports. With `%w` the source sets the error's `Err`, so a `5xx` is reported, but the message, built from the whole formatted text, still reaches the client
- **APP_KEY**: the source describes it as "the encryption key used to encrypt cookies, sessions, and payloads, read from APP_KEY", and the encryption guide says "Anyone who has it can read your encrypted values, forge your cookies, and create signed URLs that your application trusts". `config.App` has no JSON tags, so `web.JSON(config.From(r).App)` sends the key. "Your `.env` file holds secrets like your encryption key and database password, so don't commit it to source control"
- **Logs leave the server too**: with tracing on, "Lines you log yourself are exported as you write them, as are URL paths, route parameters, and cache keys, so keep secrets out of them"
- **How to find it**:
  - Debug mode: production decides, not `.env.example`. Do not open the server's `.env` or print the host's environment, since they hold `APP_KEY` and database passwords. Ask the owner what `APP_DEBUG` is in production (`grep -c '^APP_DEBUG=true' .env` on the server prints a count, not values); until they answer, mark the finding **Needs validation**. `git ls-files | grep -E '(^|/)\.env'` should list only `.env.example`; new apps ignore `.env` in `.gitignore`
  - Internal text in client messages: `grep -rnE 'web\.(Abortf|Errorf)\(' --include='*.go' . | grep -E 'err\b|%v|%s'` and `grep -rn 'err\.Error()' --include='*.go' . | grep -E 'web\.(JSON|Text|View)|inertia'`. Each hit that formats an error from a query, an HTTP call or a provider is a leak
  - Error formatters: an `Errors: web.Errors{...}` option whose `Respond` or `Render` builds a body (since v0.4.0 often with `res.WithBody`) from `err.Error()` sends the internal text whatever `APP_DEBUG` says. The docs' formatter uses `web.PublicMessage(r, err)`, which gives "the client-safe message without developer context or internal failure details outside debug mode". `grep -rnE 'Respond:|Render:|WithBody\(|\.Cause\(\)' --include='*.go' .` and read what each puts in the body
  - Settings sent to clients: `grep -rnE 'config\.From\([a-z]+\)(\.[A-Z][A-Za-z]*)?([),}]|$)' --include='*.go' .` lists whole sections or the whole config passed on (`web.JSON(config.From(r).App)`, `inertia.Props{"app": config.From(r).App}`); read where each goes
  - Secrets in logs: `grep -rniE 'slog\.[A-Za-z]+\(.*(key|secret|token|password)' --include='*.go' .`
- **Tested on go.laravel.com v0.5.0**: for a staff user, the Incorrect `RefundOrder` returned `502` with exactly `{"message":"refund failed: dial tcp 10.0.3.7:5432: password authentication failed for user \"billing\""}` and reported nothing; with `APP_DEBUG=true` the body also had `"error":"*web.Error"`. The Correct one returned `500` `{"message":"Server Error"}` with `APP_DEBUG=false` and reported one error holding the internal text; with `APP_DEBUG=true` it sent `"message":"refunding order 1: dial tcp ..."` and `"error":"*errors.errorString"`, which is why debug must be off. The Incorrect `About` returned the app's `APP_KEY` in its JSON; the Correct one returned exactly `name` and `env`. A customer got `403` from both refund routes. With the Correct handler, `APP_DEBUG=false` and a `Respond` formatter that wrote `err.Error()` into the body through `WithBody`, the `500` carried `dial tcp 10.0.3.7:5432`; with `web.PublicMessage(r, err)` instead, it carried `Server Error`

## Incorrect

```go
package billing

import (
	"context"
	"net/http"

	"go.laravel.com/auth"
	"go.laravel.com/config"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
	"app/payments"
)

func Refund(r *web.Request) *web.Response {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.ManageOrders(&order)); err != nil {
		return web.Fail(err)
	}
	if err := RefundOrder(r, order); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

// ❌ The provider's error text becomes the message every client sees, and nothing is reported
func RefundOrder(ctx context.Context, order models.Order) error {
	if err := payments.Refund(ctx, order); err != nil {
		return web.Errorf(http.StatusBadGateway, "refund failed: %v", err)
	}

	return nil
}

// ❌ A status endpoint that sends every App setting, APP_KEY included
func About(r *web.Request) *web.Response {
	return web.JSON(config.From(r).App)
}
```

## Correct

```go
package billing

import (
	"context"
	"fmt"

	"go.laravel.com/auth"
	"go.laravel.com/config"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
	"app/payments"
)

func Refund(r *web.Request) *web.Response {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.ManageOrders(&order)); err != nil {
		return web.Fail(err)
	}
	if err := RefundOrder(r, order); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

// ✅ A failure: reported with its cause, shown as "Server Error" when APP_DEBUG=false
func RefundOrder(ctx context.Context, order models.Order) error {
	if err := payments.Refund(ctx, order); err != nil {
		return fmt.Errorf("refunding order %d: %w", order.ID, err)
	}

	return nil
}

// ✅ Only the fields the page needs
func About(r *web.Request) *web.Response {
	app := config.From(r).App

	return web.JSON(map[string]string{"name": app.Name, "env": string(app.Env)})
}
```

`models.ManageOrders` is the app's policy for staff actions. In production, set `APP_DEBUG=false` in the host's environment.

## Why

- **Writing it right is covered by laravel-go-best-practices `ops-debug-and-error-messages`**; this rule is about finding every place an app breaks it
- **One message for the user, the cause for your logs**: wrapping with `%w` makes the error a failure that is reported, and debug off shows "Server Error"
- **Keep `Abortf` and `Errorf` for text written for the user**, such as a conflict the user can fix
- **Send fields, not settings structs**: pick the values a page needs
- **Severity**: grade a leaked key by what it opens (every session cookie, signed links, values stored with `crypt`) and treat it as rotated only when the old key is no longer in `APP_PREVIOUS_KEYS`, since Laravel keeps accepting previous keys (laravel-go-best-practices `ops-app-key-rotation`). Grade debug mode by what its pages showed you and who can cause a failure

Reference: `<docs>/errors.md` (Debug mode, HTTP errors, Failures and expected outcomes, Formatting JSON error responses) · `<docs>/configuration.md` (Environment configuration, Debug mode) · `<docs>/encryption.md` (Configuration, Rotating your encryption key) · `<docs>/tracing.md` (What spans export) · `<docs>/deployment.md` (Environment configuration) · Internal: `audit-verdicts`, `laravel-go-best-practices`
