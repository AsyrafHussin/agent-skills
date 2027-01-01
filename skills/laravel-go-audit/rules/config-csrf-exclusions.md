---
title: Check Every CSRF Exclusion Against the Routes It Matches
impact: HIGH
impactDescription: Stops another site from making a signed-in user's browser cancel, change or delete through a route left outside CSRF protection
tags: laravel-go, audit, csrf, middleware, webhooks, routes
---

## Check Every CSRF Exclusion Against the Routes It Matches

**Impact: HIGH (Stops another site from making a signed-in user's browser cancel, change or delete through a route left outside CSRF protection)**

## Why It Matters

- **Risk**: `ValidateCSRFToken` in the `web` group is what stops forged form posts. An exclusion is a pattern, and "A `*` matches any part of a URI, so `stripe/*` excludes `/stripe/webhook`, `/stripe/refunds`, and every other URI under `/stripe`". A pattern written for one webhook also opens every session route that shares its prefix, today or after a later route is added. The pattern is matched against the path of each request, so it can also cover a route listed with a parameter: `orders/*/cancel` matches `/orders/{order}/cancel`
- **A refusal is a `403` since v0.3.0**: a missing or wrong token gets "a `403` response carrying an `X-CSRF-Error: token-mismatch` header" (on 0.2.x it was a `419`). A policy denial is a `403` too, so a proof checks that header and the row
- **GET routes are never checked**: the middleware "checks every request except `GET`, `HEAD`, and `OPTIONS` requests", so a `GET` route that writes is open whatever the exclusions say
- **The two modes go opposite ways**: `OriginOnly` is stricter: "Requests without a matching Sec-Fetch-Site header receive a 403 Forbidden response, which blocks non-browser clients". `AllowSameSite` is looser: it accepts `same-site` requests, from every sibling subdomain, without a token, so it is a finding when a subdomain serves pages someone else controls
- **What the browser adds**: the session cookie is `SameSite=lax` unless `SESSION_SAME_SITE` says otherwise. By browser rules (not shown by the framework or these tests), a lax cookie is sent with a `POST` from a sibling subdomain (`same-site`) but not from an unrelated site, so with default settings an excluded route is exploitable from a subdomain someone else controls, from any site when `SESSION_SAME_SITE=none`, and from an unrelated site only in browsers that ignore `SameSite`. State which case you have; for an unrelated site with a lax cookie, mark the finding **Needs validation**
- **How to find it**:
  - `grep -rnE 'ValidateCSRFToken\{|Without\(middleware\.ValidateCSRFToken' --include='*.go' .` lists every exclusion
  - `laravel route:list --json | jq -r '.[] | select(.middleware | index("go.laravel.com/middleware.StartSession")) | select((.methods // []) as $m | ($m | length) == 0 or ($m | any(. != "GET" and . != "HEAD" and . != "OPTIONS"))) | "\(.methods // [] | join("|")) \(.uri) csrf=\(.middleware | index("go.laravel.com/middleware.ValidateCSRFToken") != null)"'` lists the candidate routes: those whose own middleware list starts a session and that accept a method other than `GET`, `HEAD` and `OPTIONS`, including `route.Any` routes, which the listing prints with `"methods":[]`. Since v0.3.0 fallbacks are listed as `GET|HEAD` and handle nothing else, so they drop out of this list. `csrf=false` means the route's middleware list has no `ValidateCSRFToken`, which `Without` causes and so does a group or `m.Web` change: read `bootstrap/app.go` to see which. The list only sees middleware attached to routes, so a session started by global middleware or a wrapper of your own does not show; read those too. The listing still shows `ValidateCSRFToken` on routes its `Except` skips, so match each `Except` pattern against the paths these routes serve (a `*` matches any text, and a `{parameter}` in a URI stands for any value the pattern may name). Every match whose handler acts as the session user, rather than checking a provider's signature, is a finding
  - `laravel route:list --json | jq -r '.[] | select((.methods // []) as $m | ($m | length) == 0 or ($m | index("GET"))) | "\(.uri) \(.handler)"'`, then read each handler for writes (`model.Create`, `model.Update`, `model.Delete`, `.Update(`, `.Delete(`, `queue.Dispatch`)
  - `AllowSameSite: true`: list the app's subdomains and who can publish pages on them
- **Tested on go.laravel.com v0.7.0** (signed in with a real session; the test client sends the cookie on every request, so this shows what the server accepts, not what a browser sends): with the Incorrect `Except: []string{"billing/*"}`, a `POST /billing/cancel` with no token and `Sec-Fetch-Site: cross-site`, and again with `same-site`, answered `204` and set `subscribed` to false. With the Correct exclusion both answered `403` with `CSRF token mismatch.` and `X-CSRF-Error: token-mismatch`, and the user stayed subscribed, the same request from the app's own page (`same-origin`) answered `204`, and `POST /billing/webhook` still reached its handler from either. With `OriginOnly`, cross-site, same-site and header-less posts got `403` with "Origin mismatch." and no `X-CSRF-Error` header; with `AllowSameSite`, a same-site post got `204`, and cross-site and header-less ones the token-mismatch `403`; the default gave the token-mismatch `403` to all three. `route:list --json` listed `go.laravel.com/middleware.ValidateCSRFToken` on `/billing/cancel` under the Incorrect `Except`, and listed `/hooks/stripe`, excluded with `Without`, without it. `Except: []string{"orders/*/cancel"}` let a cross-site `POST /orders/42/cancel` through (`204`) on a route registered as `/orders/{order}/cancel`, while `/orders/42/refund` got the token-mismatch `403`. The jq query above, run on the v0.7.0 route list, printed `POST /billing/cancel csrf=true` and `POST /hooks/stripe csrf=false`, listed a `route.Any` at `/anything` with no methods, and listed no fallback. Since v0.6.0 `%2F` stays inside a path segment when Laravel matches an exclusion: with `Except: []string{"billing/webhook"}`, a cross-site `POST /billing%2Fwebhook` to a `/{slug}` route got the token-mismatch `403`

## Incorrect

```go
package billing

import (
	laravel "go.laravel.com"
	"go.laravel.com/auth"
	"go.laravel.com/config"
	"go.laravel.com/db"
	"go.laravel.com/middleware"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

// ❌ Meant for the provider's webhook at /billing/webhook, but it also excludes /billing/cancel
func Middleware(m *laravel.Middleware, cfg *config.Config) {
	m.Replace(middleware.ValidateCSRFToken{Except: []string{"billing/*"}})
}

func Routes(route *routing.Router) {
	route.Middleware(auth.Authenticate{}).Post("/billing/cancel", Cancel)
}

func Cancel(r *web.Request) *web.Response {
	if err := model.Update(r, models.CurrentUser(r), db.Values{"subscribed": false}); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Correct

```go
package billing

import (
	laravel "go.laravel.com"
	"go.laravel.com/auth"
	"go.laravel.com/config"
	"go.laravel.com/db"
	"go.laravel.com/middleware"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

// ✅ Only the webhook, which checks the provider's signature instead of a CSRF token
func Middleware(m *laravel.Middleware, cfg *config.Config) {
	m.Replace(middleware.ValidateCSRFToken{Except: []string{"billing/webhook"}})
}

func Routes(route *routing.Router) {
	route.Middleware(auth.Authenticate{}).Post("/billing/cancel", Cancel)
}

func Cancel(r *web.Request) *web.Response {
	if err := model.Update(r, models.CurrentUser(r), db.Values{"subscribed": false}); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

The webhook handler at `/billing/webhook` checks the provider's signature. A webhook rarely needs the session, so moving it to `routes/api.go`, which CSRF protection does not cover, removes the need for an exclusion at all.

## Why

- **An exact URI cannot grow**: a new route under `/billing` stays protected
- **Signature instead of token**: a provider cannot send your CSRF token, so the route it posts to must check its signature; a route used by your own pages must not be excluded
- **Writes on GET**: report them even with no exclusions, and cite laravel-go-best-practices `http-no-writes-on-get` for the fix

Reference: `<docs>/csrf.md` (Introduction, How Laravel protects your application, Excluding URIs from protection, Accepting requests from subdomains) · `<docs>/middleware.md` (Customizing the defaults) · Internal: `audit-recon`, `laravel-go-best-practices`
