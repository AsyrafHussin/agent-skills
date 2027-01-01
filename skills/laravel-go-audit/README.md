# Laravel for Go Audit

Security and correctness audit for apps built with [Laravel for Go](https://laravel.com/go) (`go.laravel.com` 0.7.x). 29 rules across 9 categories.

**Version:** 1.5.1 (January 2027)

**Targets:** `go.laravel.com` 0.7.x on Go 1.27+; every Go example is a file of a test app that compiles against v0.7.0, and each rule records what its tests asserted and what rests on the docs or browser behaviour

## Overview

A four-step audit: confirm the version and read the bundled docs, map the routes with `route:list --json`, collect candidates with the search patterns in `audit-recon`, then prove each finding with a `laraveltest` test before reporting it with a verdict and a calibrated severity. The rules cover the holes that compile and pass `go vet`, for example:

- `auth.Authorize(r, ...)` written as a statement, or `_, err := auth.Can(...)`, lets any user change any record
- A nested route that finds the child by its own ID lets a user delete comments on other users' posts
- `r.Bind[models.Post]` lets the client set `published`, `votes`, even `id`
- `WhereRaw(fmt.Sprintf(...))` leaks other users' rows; `process.Shell` with request input runs commands
- A user-supplied URL fetched by the HTTP client returns an internal server's response
- `StoreAs` with the browser's file name overwrites another user's file; `web.Download` with `../` returns `.env`
- An `inertia.Optional` admin prop is sent to any user who asks for it in a partial reload
- `TrustedProxies: "*"` on a server that can be reached without the load balancer lets a client choose `r.IP()`, so a per-IP throttle never triggers
- A login that checks the password with `hash.Check`, or a token login built on `auth.Validate`, skips the login limit or the two-factor code
- A token with only `orders:read` cancels orders on a route without `RequireScopes`, or creates a token with every scope through the API

`audit-recon` also lists what not to report, because the compiler or the framework already rejects it (bound query values, quoted column names, `html/template` escaping, disk paths with `..`, stripped forwarded headers without trusted proxies, guests on `channel.Private` channels, and more). Apps still on 0.1.x lack two v0.2.0 defaults (guests refused on `channel.Private` and `channel.Presence`, and `"*"` trusting only the calling proxy); on 0.2.x a CSRF failure is a `419`, where 0.3.x and later send a `403` with `X-CSRF-Error: token-mismatch`; on 0.3.x `web.Back` follows another site's `Referer`; on 0.4.x guest throttles and `auth.AttemptThrottled` count each IPv6 address on its own rather than its `/64`; on 0.5.x `auth.Attempt` does not limit attempts. The `upgrading-laravel-go` skill from the current `laravel/go` starter, or every section of `docs/upgrade.md` from the app's version through v0.7.0, oldest first, covers the upgrade.

For writing the code use `laravel-go-best-practices`; for tests use `laravel-go-testing`; for Laravel on PHP use `laravel-owasp-security`.

## Rules

| Rule | Category | What to find |
|---|---|---|
| `audit-recon` | Audit Method | Version, docs, `route:list --json`, registries, search patterns, and what not to report |
| `audit-verdicts` | Audit Method | Confirmed, Needs validation or Hardening; severity from what actually leaks or changes |
| `audit-prove-with-tests` | Audit Method | A test that another user is refused, fails before the fix and passes after |
| `access-authorize-records` | Access Control | An `auth.Authorize` result that is not returned, or `auth.Can` read only for its error, authorizes nothing |
| `access-scope-nested-routes` | Access Control | A child found by its own ID ignores the authorized parent |
| `access-signed-urls` | Access Control | A signed link whose route lacks `ValidateSignature`, or never expires |
| `access-broadcast-channels` | Access Control | A channel callback that never compares the record with the user, or a `PrivateRequest` callback open to guests |
| `access-mass-assignment` | Access Control | `r.Bind` or `r.Validate` into a model lets the client set any field, even `id` |
| `input-raw-sql` | Input and Queries | `fmt.Sprintf` into `WhereRaw` and other raw SQL |
| `input-sort-and-column-names` | Input and Queries | Column names from the request are quoted, but can still select private columns |
| `input-processes` | Input and Queries | `process.Shell` with request input runs commands; arguments starting with `-` are options |
| `input-outbound-urls` | Input and Queries | User URLs fetched without refusing internal addresses, including after redirects |
| `input-template-escaping` | Input and Queries | `template.HTML` and `web.HTML` fed by user text |
| `input-uploads-and-paths` | Input and Queries | `StoreAs` with the browser's name, uploads checked only as files, paths outside a disk |
| `data-serialize-models` | Data Exposure | Whole models in JSON send emails, flags and hashes |
| `data-inertia-props` | Data Exposure | Optional and deferred props reach any user who asks for them |
| `auth-throttle-login` | Authentication | Password checks outside `auth.Attempt` and `auth.Validate`, an unthrottled `auth.ConfirmPassword`, and loose or split limits |
| `auth-two-factor` | Authentication | `auth.Login` or a token login that skips the code, and two-factor settings without `RequirePassword` |
| `auth-verified-email` | Authentication | Routes that trust the email address without `RequireVerifiedEmail` |
| `auth-api-tokens` | Authentication | Routes without scope checks, tokens created through the API, and custom tokens stored in plain text |
| `config-debug-and-secrets` | Configuration | Debug mode, internal messages in errors, `APP_KEY` sent or committed |
| `config-csrf-exclusions` | Configuration | `Except` patterns that match routes a browser session can reach |
| `config-trusted-proxies` | Configuration | `"*"` with the app reachable directly or behind a CDN, or a wide network, lets clients choose or share `r.IP()`; `TrustedHeaders` drops a forwarded host |
| `config-cors-and-headers` | Configuration | Credentials allowed for any origin; removed security headers |
| `background-register-and-authorize` | Background Work | Listeners missing from the registry never run; jobs act on IDs nobody authorized |
| `background-workflow-replay` | Background Work | Side effects outside steps repeat on every advance that reaches them |
| `runtime-goroutines-and-panics` | Runtime | A bare `go` with the request fails after the response, and a panic in it ends the server |
| `runtime-ignored-errors` | Runtime | Discarded errors from model writes, mail and HTTP calls turn failures into success |
| `test-fakes-and-determinism` | Tests | A "nothing happened" proof must send valid input and show the action can happen |

## Installation

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-go-audit
```

## References

- [Laravel for Go](https://laravel.com/go)
- [Laravel for Go documentation](https://laravel.com/go/docs)
- [laravel/go skeleton](https://github.com/laravel/go)
- [laravel/go-framework](https://github.com/laravel/go-framework)
- [OWASP Top 10](https://owasp.org/Top10/)

## License

MIT
