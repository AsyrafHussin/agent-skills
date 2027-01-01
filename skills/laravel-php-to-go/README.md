# Laravel PHP to Laravel for Go

Port a Laravel PHP (Laravel 13) application, or Laravel PHP habits, to [Laravel for Go](https://laravel.com/go) (`go.laravel.com` 0.7.x). 33 rules across 9 categories.

**Version:** 1.5.0 (January 2027)

**Targets:** Laravel PHP 13.x to `go.laravel.com` 0.7.x on Go 1.27+; every Go example is a file of a test app that compiles against v0.7.0, and each rule says which claims a test there asserted and which rest on the docs

## Overview

The bundled Laravel for Go docs never mention PHP, so there is no official porting guide. Many PHP habits compile in Go and behave differently. Each rule maps the PHP concepts to their Go equivalents, lists what has no equivalent, and shows the habit with the version to write. For example, each of these compiles:

- A listener the PHP app found by discovery, not listed in `listeners.All`, never runs, and the dispatch returns no error
- `model.Save` after setting a field writes every column but the key and `created_at`, so another request's change is lost
- Rows the PHP app stored with the morph type `App\Models\Post` are invisible to Go's default `post`
- `First` on an empty result turns the page into a `404` where PHP's `first()` gave null
- A form's `Authorize` runs before the body is bound, so a PHP `authorize()` that reads the input sees zero values
- `web.Abort(403)` or `auth.Authorize(...)` without `return` lets the request carry on
- A Sanctum `id|plaintext` token gets `401` from the built-in tokens, and a custom login that calls `auth.Login` skips Fortify's two-factor step
- `time.Now()` ignores the test clock, and `DailyAt("08:00")` is UTC
- A job field ported from a PHP `private` property arrives at the worker empty
- `client.ActingAs(&user)` on its own line changes nothing

Complements `laravel-go-best-practices` (code with no PHP original), `laravel-go-testing` (tests) and the nine skills a new app ships in `.agents/skills/`, including `upgrading-laravel-go` for moving the app to a newer release. For Laravel for Rust use `laravel-php-to-rust`.

## Rules

| Rule | Category | What a literal port gets wrong |
|---|---|---|
| `port-plan` | Porting Method | Start from a new app, read the bundled docs, list every listener and job; an unlisted listener never runs |
| `port-missing-features` | Porting Method | The PHP packages and commands with no equivalent, and the built-in replacements |
| `data-models` | Data | Plain structs; accessors and `$appends` need a response struct; `GitHubID` maps to `git_hub_id`; Go date layouts |
| `data-fillable-and-defaults` | Data | Form structs instead of `$fillable`; `false` on a `db:",default"` field stores the default |
| `data-writes` | Data | `model.Save` writes every column except the primary key and `created_at`, and never inserts; use `model.Update` for changes and `model.Create` for new rows |
| `data-queries-and-pagination` | Data | `First` returns an error where PHP gave null; paginator methods return a new value |
| `data-relationships` | Data | Nothing lazy-loads: reading through an unloaded belongs-to or has-one panics, and an unloaded has-many is empty |
| `data-polymorphic-types` | Data | Rows the PHP app stored as `App\Models\Post` are invisible without `MorphName` |
| `data-soft-deletes-and-scopes` | Data | No soft deletes or global scopes; `model.Delete` deletes the row |
| `data-observers-to-hooks` | Data | A model event listener (registered with `Listen`) inside a transaction runs after the commit and cannot undo the write; use a hook (or `laravel.ListenAtDispatch`, whose error rolls the transaction back when the callback returns it) |
| `data-transactions` | Data | Pass the callback's `ctx` to every call; `r` inside `db.Transaction` runs outside it |
| `data-migrations` | Data | Keep the PHP migration names; forward-only; listed in `migrations.All` |
| `data-factories-seeders` | Data | Seeders fire model events unless they set `WithoutEvents` |
| `http-routes-and-handlers` | HTTP | Nested records are not scoped; `urls.Route` takes models, or names and values (an ID needs its name when the route has several parameters) |
| `http-form-requests` | HTTP | `Authorize` runs before the body is bound |
| `http-input` | HTTP | `r.FormValue` misses JSON; the body and the query string are read apart |
| `http-responses-errors` | HTTP | `web.Abort` must be returned; `web.JSON(model)` has no `data` wrapper |
| `http-middleware-session` | HTTP | Middleware values; a session number reads back as `float64` |
| `auth-login-and-guards` | Authentication and Authorization | One session guard; commands and jobs have no user; `auth.Attempt` throttles the login, and JSON clients get `429` |
| `auth-api-tokens` | Authentication and Authorization | Built-in tokens replace Sanctum: old tokens stop working, the table name clashes, and routes without scope checks accept any token |
| `auth-two-factor-and-confirmation` | Authentication and Authorization | A custom login must call `auth.LoginWithTwoFactor`; Fortify's secrets do not carry over; throttle `auth.ConfirmPassword` |
| `auth-policies` | Authentication and Authorization | An `auth.Authorize` result that is not returned authorizes nothing |
| `auth-passwords-verification` | Authentication and Authorization | PHP bcrypt hashes work (Argon2 hashes do not); `auth.UpdatePassword` keeps the current device logged in |
| `app-config-env-services` | Application Services | `os.Getenv` ignores test overrides; services are shared by every request |
| `app-cache-storage-http` | Application Services | The cache stores JSON, so hidden fields are dropped; processes run without a shell |
| `app-console-logging-time` | Application Services | `time.Now()` ignores the test clock; `slog` without `ctx` loses context |
| `async-jobs-and-queues` | Background Work | Unexported job fields arrive empty; missing models delete the job |
| `async-events-and-scheduling` | Background Work | Inside a transaction, listeners wait for the commit (unless registered with `ListenAtDispatch`, or the event's `AtDispatch()` returns true); the schedule runs in UTC |
| `async-mail-notifications-broadcasting` | Background Work | Queued mail is rendered when queued |
| `test-pest-to-go-test` | Tests | `ActingAs` returns a new client; as a statement it does nothing |
| `deploy-binary` | Deployment | One binary; `optimize` and `queue:work --tries` do not exist |
| `view-blade-to-templates` | Views | A nil pointer renders `<nil>`; a misspelled field is a `500` |
| `view-inertia` | Views | `inertia.Lazy` is sent on the first visit; `inertia.Optional` is PHP's lazy prop |

## Categories

1. **Porting Method** (Critical): porting feature by feature against the bundled docs, registries instead of discovery, the packages and commands with no equivalent
2. **Data** (Critical): models, mass assignment and defaults, writes, queries and pagination, relationships, morph types, soft deletes and scopes, observers, transactions, migrations, factories and seeders
3. **HTTP** (High): routes and handlers, form requests, typed input, responses and errors, middleware and sessions
4. **Authentication and Authorization** (High): logins and guards, Sanctum tokens, Fortify two-factor login and password confirmation, policies, passwords and verification
5. **Application Services** (High): config, env and services; cache, storage, the HTTP client and processes; commands, logging and time
6. **Background Work** (High): jobs and queues, events, listeners and the schedule, mail, notifications and broadcasting
7. **Tests** (High): Pest and PHPUnit to `go test` and `laraveltest`
8. **Deployment** (High): one binary, workers and the scheduler
9. **Views** (Medium): Blade to Go templates, Inertia props

## Installation

```bash
npx skills add AsyrafHussin/agent-skills --skill laravel-php-to-go
```

## References

- [Laravel for Go](https://laravel.com/go)
- [Laravel for Go documentation](https://laravel.com/go/docs)
- [laravel/go skeleton](https://github.com/laravel/go)
- [laravel/go-framework](https://github.com/laravel/go-framework)
- [Laravel 13 documentation](https://laravel.com/docs/13.x)

## License

MIT
