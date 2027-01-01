---
title: Recon Before Hunting, and Skip What the Framework Already Rejects
impact: CRITICAL
impactDescription: Points the audit at the routes and patterns that can fail, using the docs and route list of the installed version
tags: laravel-go, audit, recon, route-list, go-vet, docs
---

## Recon Before Hunting, and Skip What the Framework Already Rejects

**Impact: CRITICAL (Points the audit at the routes and patterns that can fail, using the docs and route list of the installed version)**

## Why It Matters

- **Risk**: Laravel for Go is pre-1.0. An audit from memory, from Laravel PHP habits or from another Go framework names APIs that do not exist and misses the ones that do. Reading `routes/web.go` is not enough either: "The original router doesn't change, so the routes you register on `route` afterward have neither the prefix nor the middleware". A `route.Middleware(...)` call whose result is thrown away compiles, passes `go vet`, and protects nothing
- **Impact**: False findings, and real ones dismissed along with them
- **How to find it**: the steps below, then the search table
- **Tested on go.laravel.com v0.7.0**: with the Incorrect routes, `route:list --json` listed `/admin/orders` with only the five `web` middleware (`EncryptCookies`, `StartSession`, `ValidateCSRFToken`, `auth.Session[app/models.User]`, `inertia.Middleware`), a guest's request returned `200` with every customer's email, and `go vet` on that package reported nothing. With the Correct routes the list was the same five followed by `go.laravel.com/auth.Authenticate` and `RequireAdmin`, and a guest got `401`, a non-admin `403`, an admin `200`. No route listed `SecurityHeaders` or `TrimStrings`, yet responses carried `X-Content-Type-Options: nosniff`. Each item under Do Not Report marked as tested has a test in the lab

## Steps

1. **Confirm the version.** `go.mod` requires `go.laravel.com`; `go list -m go.laravel.com` prints the version this checkout builds (`go.laravel.com v0.7.0`). Say which version the audit used. An app on 0.1.x lacks two defaults v0.2.0 added: `channel.Private` and `channel.Presence` refuse guests, and `"*"` in `m.Proxies` trusts only the calling proxy, so check those items as 0.1.x behaves (`access-broadcast-channels`, `config-trusted-proxies`). On 0.2.x, three things read differently from 0.3.x and later (from the v0.3.0 section of `docs/upgrade.md`): a CSRF failure is a `419` there, not a `403` with `X-CSRF-Error: token-mismatch` (`config-csrf-exclusions`); a fallback there also runs for methods other than `GET` and `HEAD`; and Laravel there reads the user's `EmailVerifiedAt` field by name, while since 0.3.0 the user type's `HasVerifiedEmail` method decides (`auth-verified-email`). On 0.3.x (from the v0.4.0 changelog): `web.Back` and validation redirects follow any `Referer`, including another site's; the docs' login handler checks the limit before it counts (`auth-throttle-login`); a request body may stall with no time limit; and several request and WebSocket memory amplification paths that v0.4.0 closed are open, so list the upgrade itself as a finding. On 0.4.x (from the v0.5.0 section of `docs/upgrade.md`): guest throttles and `auth.AttemptThrottled` count each IPv6 address on its own, so a client that moves between addresses in its `/64` gets a fresh count each time (`auth-throttle-login`). On 0.5.x (from the v0.6.0 section of `docs/upgrade.md`): `auth.Attempt` and `auth.Validate` do not limit attempts, so only `auth.AttemptThrottled` or the app's own `rate.Attempt` count guesses (`auth-throttle-login`); there is no built-in two-factor authentication, personal access token or `auth.RequirePassword`, so read the app's own versions of them; the trusted proxy field is `m.Proxies`, and there is no `m.TrustedHeaders` to drop a forwarded host the load balancer passes along (`config-trusted-proxies`); and `workflow.Expires` with a zero or negative duration creates a link that never expires. Since v0.5.0, when a connection drops, "Laravel reconnects and runs the query once more. This includes writes, but not queries inside a transaction", and "If the database committed a write before the connection dropped, the retry can apply it twice" (reproduced in the laravel-go-database lab): a write that must happen once, such as creating an order, needs a key the server trusts with a unique index, written as a no-op on repeat (`InsertOrIgnore`, or `model.FirstOrCreate` with the user in the lookup). Catching `db.IsUniqueViolation` works only outside a transaction, and a transaction stops only Laravel's own retry (laravel-go-database `index-unique-under-concurrency`). Name the `upgrading-laravel-go` skill as the way to move to the new version: apps made with 0.1.x do not have it, so it comes from the current `laravel/go` starter (or follow every section of `docs/upgrade.md` from the app's version through v0.7.0, oldest first, in the v0.7.0 module).
2. **Read the docs for that version.** "the `go.laravel.com` module bundles the complete Markdown guides for the exact version your application depends on". Run `go list -m -f '{{.Dir}}/docs' go.laravel.com` to find them. The starter's `.agents/skills/writing-laravel-go-apps/scripts/docs-path.sh` runs the same command; do not run it, or any script in `.agents/skills/`, without reading it first, since the repository under audit may have changed it. Read `<docs>/documentation.md`, then the guide for each area.
3. **Map the routes.** `laravel route:list --json` (or `go run . route:list --json`) prints one object per route: `domain`, `methods`, `uri`, `name`, `handler` and `middleware`, with package paths such as `go.laravel.com/auth.Authenticate`, `go.laravel.com/middleware.ValidateSignature` or `app/admin.RequireAdmin`; an inline function shows as `app/routes.Web.func1`. Trust this list over the route files. It does **not** show:
   - global middleware (`SecurityHeaders`, `TrustHosts`, `HandleCORS`, `TrimStrings` and anything added with `m.Global`): read the `Middleware` function in `bootstrap/app.go`
   - what the handler checks (`auth.Authorize`, a form's `Authorize`, a query limited to the user)
   - broadcast channels: only `POST /broadcasting/auth` appears; read `routes/channels.go`
   - Inertia shared props: read the `share` function in `bootstrap/app.go`
   - the Reverb server: `reverb:start` runs its own HTTP server, and "Your application's global, `web`, and `api` middleware don't run here"; only middleware added to `m.Reverb` does (since v0.4.0). Read `m.Reverb` before you count on `TrustHosts`, an IP allowlist or a proxy check in front of Reverb
4. **Know the framework's own routes.** `/up` (health check, no middleware), `/broadcasting/auth` (the channels' callbacks, `access-broadcast-channels`), `/api/{fallback...}` (JSON `404`; per `router.go` in the module, added only when the app registers API routes, under the API prefix), `GET|HEAD|PUT /storage/{path...}` and `/storage/private/local/{path...}` (mounted disks, `input-uploads-and-paths`). Since v0.3.0 the fallbacks are listed as `GET|HEAD` only: a `POST` to an unknown path gets a `404` without the fallback's middleware, and under the API prefix an unknown path gets a JSON `404` and a wrong method a JSON `405`; an `OPTIONS` request to a known path with no `OPTIONS` route gets `200` with an `Allow` header (`GET, HEAD` for a `GET` route). They are not findings by themselves.
5. **Read `bootstrap/app.go`.** The `Routes` (`Web`, `API`, `Bare`, `Channels`): `Bare` "registers routes with no URL prefix and without the web or API middleware stacks, such as webhooks that do not use sessions or CSRF tokens". The `Middleware` function (`m.TrustedProxies`, `m.TrustedHeaders`, `m.Tokens`, `m.StatefulAPI`, `Without`, removed defaults). The registries: `Commands: commands.All`, `Listeners: listeners.All`, `Jobs: jobs.All` and the workflows list (`background-register-and-authorize`).
6. **Run `go vet ./...`, and know its limits.** It does not report a dropped `auth.Authorize` error, a dropped `auth.Can` result or a discarded `route.Middleware(...)`. Grep for those.
7. **Grep for the rest.** Each rule lists its own search. The short list:

| Search | Rule |
|---|---|
| `route.Middleware(`, `.Prefix(` as statements whose result is not kept | `audit-recon` |
| Routes with `{` in `route:list`; `^\s*auth\.Authorize\(`, `_, err := auth.Can(` | `access-authorize-records` |
| Routes with two `{` parameters; two `FromRoute[` in one handler, with or without a parameter name | `access-scope-nested-routes` |
| `urls.SignedRoute`, `TemporarySignedRoute`, `ValidateSignature`, `HasValidSignature`, `APP_SIGNED_URL_IGNORE` | `access-signed-urls` |
| `channel.Private(`, `channel.Presence(`, `channel.PrivateRequest(`, `channel.PresenceRequest(` in `routes/channels.go` | `access-broadcast-channels` |
| `r.Bind[models.`, `r.Validate[models.`, `BindInto(&`, `ValidateInto(&` | `access-mass-assignment` |
| `web.JSON(` and `inertia.Props{` with model values; `With("`, `WithWhere(`, `WithRequired(`, `WithRequiredWhere(` | `data-serialize-models` |
| `inertia.Optional(`, `inertia.Defer(`, `inertia.Share(`, the `share` function | `data-inertia-props` |
| `Raw(` (`db.Raw`, `WhereRaw`, `OrderByRaw`, `SelectRaw`, `HavingRaw`), `Unprepared(`, raw `Select`/`SelectOne`/`SelectInto`/`SelectSets`/`Cursor`/`Exec` calls, `ExecContext(`/`QueryContext(`/`QueryRowContext(`/`PrepareContext(` on a `*db.DB`, with SQL built by `fmt.Sprintf` or `+` | `input-raw-sql` |
| Request values passed to `OrderBy`, `Select` or other column names | `input-sort-and-column-names` |
| `process.Run`, `process.Start`, `process.Shell`, `process.Command` | `input-processes` |
| `httpclient.Get(`, `httpclient.Post(` with a URL from input | `input-outbound-urls` |
| `template.HTML` in Go; `dangerouslySetInnerHTML` in `resources/js/` | `input-template-escaping` |
| `StoreAs(`, `.Name` of an upload, disk paths built from input | `input-uploads-and-paths` |
| `hash.Check(`, `bcrypt.Compare`, `auth.ConfirmPassword`, `auth.LogoutOtherDevices`, `auth.AttemptThrottled` and the routes that call them | `auth-throttle-login` |
| `RequireVerifiedEmail`, `HasVerifiedEmail`, `email_verified_at` | `auth-verified-email` |
| `m.Tokens`, `auth.CreateToken`, `auth.WithScopes`, `RequireScopes`, `TokenCan`; `auth.Via(` guards, and `.Or(`, `.OrSession()`, `.Optional()` chained on them | `auth-api-tokens` |
| `TwoFactorAuthenticatable`, `auth.Login(`, `auth.Validate` followed by `auth.CreateToken`, two-factor settings routes without `RequirePassword` | `auth-two-factor` |
| `APP_DEBUG`, tracked `.env` files, `Errors: web.Errors{` with `Respond` or `Render`; `APP_KEY` with `grep -rl` (file names only, so no key value is printed) | `config-debug-and-secrets` |
| `Without(middleware.ValidateCSRFToken`, `Bare` routes | `config-csrf-exclusions` |
| `m.TrustedProxies`, `m.TrustedHeaders` (`m.Proxies` before v0.6.0) | `config-trusted-proxies` |
| `HandleCORS`, `SecurityHeaders`, `TrustHosts` in `bootstrap/app.go` | `config-cors-and-headers` |
| Job, listener, command and workflow types vs `jobs.All`, `listeners.All`, `commands.All` | `background-register-and-authorize` |
| Workflow code with side effects outside steps | `background-workflow-replay` |
| `go func`, `r.Background`, `panic(` | `runtime-goroutines-and-panics` |
| `_ =` and calls whose error is not checked | `runtime-ignored-errors` |

## Do Not Report

Verified on go.laravel.com v0.7.0 in the audit lab, unless marked as docs:

- **A record of the wrong type, or a misspelled policy function, in `auth.Authorize`**: "a misspelled name or a record of the wrong type is caught when your application compiles". Tested: `go vet` failed with `cannot use &order (value of type *models.Order) as *models.Post value in argument to models.UpdatePost` and `undefined: models.UpdatePots`
- **A plain `auth.Ability` that reads `user.ID`, on a route guests can reach, as a nil-pointer panic**: "By default, Laravel denies guests an `auth.Ability` without running it, so the ability always receives a user". Tested: a guest got `403`. (`models.CurrentUser(r).ID` in a handler is a different case and can panic)
- **A `{model}` route parameter as SQL injection**: `model.FromRoute` answered `404` for `abc`, `1 OR 1=1` and `1'` (tested)
- **Fields tagged `json:"-"`** (the starter's `Password` and `RememberToken`) as leaking or bindable: absent from JSON and never set by `Bind` (tested)
- **A query string parameter overriding a form field**: `r.Bind` and `r.Validate` read only the body (tested)
- **A `crypt.Encrypted` field leaking through JSON**: encoding fails with a `500` and the value stays out of the body (tested)
- **A guest subscribing to a channel registered with `channel.Private` or `channel.Presence`**: "Laravel rejects unauthenticated guests with a `403` before running your callback, so `user` is never `nil`." Tested: `403` for both, and the presence callback did not run (v0.2.0 and later; tested on v0.7.0). Still report callbacks registered with `channel.PrivateRequest` or `channel.PresenceRequest` that do not refuse guests themselves, and open callbacks on an app still on 0.1.x (`access-broadcast-channels`)
- **A private or presence channel that is not registered**: "Browsers cannot subscribe to any private or presence channel that has not been registered". Tested: `403`
- **A changed parameter on a route with `ValidateSignature`**: `403` with `Invalid signature.` (tested)
- **`web.Back` sending a user to another site through `Referer`**: since v0.4.0 it ignores a `Referer` that is not on the app's own root or a local path, so `https://evil.example/...`, `//evil.example/x` and `/\evil.example` went to the app's root while `/settings` was kept (tested). On 0.3.x it followed any `Referer` (source); report that there as Low
- **Test requests passing CSRF**: "The client sends `Sec-Fetch-Site: same-origin` with each request, as a browser does for your own pages, so its requests pass CSRF protection without a token". Send `Sec-Fetch-Site: cross-site` to prove a CSRF finding (`audit-prove-with-tests`). The test client sends the session cookie whatever its SameSite setting, so the result shows what the server accepts; say whether a browser would send the cookie (`config-csrf-exclusions`)

- **Values bound with `?`** in `db.Select`, `db.Exec`, the raw methods and `db.Raw`: bound parameters, not injection (tested)
- **Column and table names given to the query builder** (`Select`, `OrderBy`, `Where` columns): quoted, so report them as data exposure under `input-sort-and-column-names`, not as injection (tested)
- **An operator from a variable in `Where`**: "A query with any other operator fails when it runs, so an operator from a variable can't inject SQL" (docs; tested: `500`, no rows)
- **`process.Run` or `process.Start` with input as separate arguments**: no shell runs; check only for a leading `-` (`input-processes`)
- **Plain `{{.Field}}` in views and mail views**: `html/template` escapes it, including `javascript:` URLs in `href` (tested for views; mail views from the docs)
- **Paths given to a storage disk** (`Get`, `Put`, `DiskDownload`, `DiskFile`): `..` and a leading `/` are refused, and local disks do not follow links outside their root (tested)
- **Names from `upload.Store(...)`**: random, with the extension taken from the file's bytes; an upload's `Name` has its directory parts stripped, so report it only when passed to `StoreAs` (tested)
- **Inertia props on the Go side**: JSON, so no escaping hole there; check `dangerouslySetInnerHTML` in `resources/js/` instead (tested)
- **`X-Forwarded-*` headers when `m.TrustedProxies` is unset, outside Laravel Cloud**: stripped from every peer, so they cannot be forged (on Cloud, unset means `"*"`). With a list of only the load balancers' addresses, `r.IP()` is the last address they did not add, so forging the start of `X-Forwarded-For` does nothing. Since v0.2.0 the same holds for `"*"` behind a single load balancer that adds its own `X-Forwarded-For` entry, since `"*"` now trusts only the calling proxy. Report `"*"` when the app can be reached without the load balancer, when a CDN or another proxy sits in front of it, or on 0.1.x; a list wider than the load balancers' own addresses; or no proxies behind a load balancer (tested)
- **A forged `Host` or `X-Forwarded-Host` naming an unrelated domain in production**: `TrustHosts` answers `400`, except on Laravel Cloud, where the default accepts any host Cloud routes and checks only a request with `X-Forwarded-Host`. With `Hosts` empty (the default) it still accepts every subdomain of `APP_URL`'s host, and it never checks the port, so report a host that reaches a subdomain someone else controls, and any setup where `TrustHosts` was removed or lists `"*"` (`config-trusted-proxies`) (tested)
- **CSRF on `GET`, `HEAD` and `OPTIONS`**: skipped by design; report a `GET` route that writes instead. `OriginOnly` is stricter (`403` without a same-origin `Sec-Fetch-Site`); `AllowSameSite` is looser, and is a finding when a sibling subdomain serves pages someone else controls (tested)
- **`HandleCORS` with its zero value**: opens `api/*` to every origin without credentials, which is fine for token APIs (tested)
- **Missing HSTS or CSP**: `SecurityHeaders` sends `X-Frame-Options: SAMEORIGIN` and `nosniff` by default; the rest is Hardening (tested)
- **A panic in a handler, middleware or `r.Background`**: recovered (a `500`, or reported); only a bare `go` goroutine ends the process (tested)
- **A job missing from `jobs.All`**: dispatch fails loudly with `isn't a job the application knows`; a missing listener is the silent case. Queued listeners' job types are registered by Laravel itself (tested)
- **Slow clients holding connections**: "Laravel closes a connection whose request headers take longer than 10 seconds, and ends a request whose body stops arriving for 60 seconds" (since v0.4.0; docs, not tested). Report `SERVER_BODY_TIMEOUT=0` only when no proxy in front of the server enforces its own limit
- **IDs given to a command or scheduled task on the command line**: the operator is trusted, so this is not an authorization finding (a judgment, not a test)

## Incorrect

```go
package admin

import (
	"net/http"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

type OrderRow struct {
	ID    int64  `json:"id"`
	Email string `json:"email"`
	Total int64  `json:"total"`
}

func Index(r *web.Request) *web.Response {
	orders, err := model.Query[models.Order]().OrderBy("id").Get(r)
	if err != nil {
		return web.Fail(err)
	}
	rows := make([]OrderRow, 0, len(orders))
	for _, order := range orders {
		rows = append(rows, OrderRow{ID: order.ID, Email: order.Email, Total: order.Total})
	}

	return web.JSON(rows)
}

func RequireAdmin(r *web.Request, next web.Next) *web.Response {
	if user := models.CurrentUser(r); user == nil || !user.IsAdmin {
		return web.Abort(http.StatusForbidden)
	}

	return next(r)
}

// ❌ Middleware returns a new router, and this one is thrown away: /admin/orders runs without Authenticate and RequireAdmin
func Routes(route *routing.Router) {
	admin := route.Prefix("/admin")
	admin.Middleware(auth.Authenticate{}, web.MiddlewareFunc(RequireAdmin))
	admin.Get("/orders", Index)
}
```

## Correct

```go
package admin

import (
	"net/http"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

type OrderRow struct {
	ID    int64  `json:"id"`
	Email string `json:"email"`
	Total int64  `json:"total"`
}

func Index(r *web.Request) *web.Response {
	orders, err := model.Query[models.Order]().OrderBy("id").Get(r)
	if err != nil {
		return web.Fail(err)
	}
	rows := make([]OrderRow, 0, len(orders))
	for _, order := range orders {
		rows = append(rows, OrderRow{ID: order.ID, Email: order.Email, Total: order.Total})
	}

	return web.JSON(rows)
}

func RequireAdmin(r *web.Request, next web.Next) *web.Response {
	if user := models.CurrentUser(r); user == nil || !user.IsAdmin {
		return web.Abort(http.StatusForbidden)
	}

	return next(r)
}

// ✅ The routes are registered on the router that carries the middleware
func Routes(route *routing.Router) {
	admin := route.Prefix("/admin").Middleware(auth.Authenticate{}, web.MiddlewareFunc(RequireAdmin))
	admin.Get("/orders", Index)
}
```

## Why

- **Version-true**: every API a finding names exists in the version the app runs
- **The route list is what runs**: it shows the middleware each route really has, so a group that looks protected in `routes/web.go` and is not shows up at once
- **Less noise**: the Do Not Report list removes what the compiler and framework already stop

Reference: `<docs>/development.md` (Version-matched framework documentation, Developing with AI agents) · `<docs>/routing.md` (Listing your routes, Route groups) · `<docs>/middleware.md` (Laravel's default middleware) · `<docs>/authorization.md` (Introduction, Guests) · `<docs>/broadcasting.md` (Authorizing subscriptions) · `<docs>/websockets.md` (Middleware) · `<docs>/deployment.md` (Limiting connections) · `<docs>/testing.md` (Making requests) · `<docs>/queries.md` · Internal: `audit-verdicts`, `audit-prove-with-tests`
