---
title: Know Which Laravel PHP Features Have No Equivalent, and What Replaces Them
impact: CRITICAL
impactDescription: Stops a port from searching for, or inventing, APIs that do not exist in Laravel for Rust
tags: laravel-rust, laravel-php, porting, missing-features, migration
---

## Know Which Laravel PHP Features Have No Equivalent, and What Replaces Them

**Impact: CRITICAL (Stops a port from searching for, or inventing, APIs that do not exist in Laravel for Rust)**

## Why It Matters

- **Risk**: An agent asked to port a feature that has no equivalent tends to invent one: a `SoftDeletes` trait, a `Gate::define`, a `route('posts.index')`. It does not compile, or worse, a look-alike is written that behaves differently
- **What to do**: Decide each gap up front, from this table, and say in the port's notes what replaced it

## The Gaps (laravel-rust 0.7.0)

| Laravel PHP | In Laravel for Rust | Replace with | Rule |
|---|---|---|---|
| Facades (`Auth::`, `Cache::`, `Mail::` ...) | None | Extractors (`Auth<User>`) and module functions (`cache::put`, `mail::to`) | `app-config-env-container` |
| Route names, `route('posts.show')` | None | Link by handler: `route!(posts::show, &post)?` | `http-routes-and-handlers` |
| `Route::apiResource` | None | `resource!(posts)` on a module without `create` and `edit` | `http-routes-and-handlers` |
| `$fillable`, `$guarded` | None | A fill struct: `#[laravel::input(fills = Post)]` | `data-writes` |
| `$hidden`, `$appends`, accessors | None | `#[serde(skip)]`, a response struct, `impl` methods | `data-models` |
| `SoftDeletes`, `withTrashed` | Only a `soft_deletes()` column | A `deleted_at` column, a scope and `update!` | `data-soft-deletes-scopes-observers` |
| Global scopes | None | Named scopes applied explicitly, or filtered relationships | `data-soft-deletes-scopes-observers` |
| Observer classes | None | Listeners on `Created<M>`, `Updated<M>`, `Deleted<M>` | `data-soft-deletes-scopes-observers` |
| `migrate:rollback`, `down()` | None | Forward-only migrations | `data-migrations` |
| Sanctum | Built in (0.6.0) | Personal access tokens: `auth.tokens()`, `PersonalAccessToken`, `RequireScopes`; `stateful_api()` for an SPA | `auth-api-tokens` |
| Fortify, Breeze | Login throttling, two-factor authentication and password confirmation are built in (0.6.0) | Your own login, registration and reset handlers (Laravel's `laravel-rust-flux-react` starter has working ones), `TwoFactor<User>`, `RequirePassword` | `auth-guards-and-login`, `auth-two-factor-and-password-confirmation` |
| `Gate::define` | None | A policy without a record, such as `AdminPolicy::view_dashboard` | `auth-policies` |
| `@can` in Blade | None | Evaluate abilities in the handler and pass booleans | `auth-policies` |
| Blade | None | MiniJinja templates in `resources/views/*.html` | `view-blade-to-templates` |
| Horizon | None | `queue:work`, and `queue::manager().sizes(..)` for queue depth | `async-jobs-and-queues` |
| `dispatch()->afterResponse()` | None | `task::background(..)` or `dispatch_background()`: they start immediately, and are not durable | `async-jobs-and-queues` |
| Cache tags | None | Key prefixes you manage | `app-cache-storage-http` |
| Markdown mail | None | The `laravel::mail.message` layout and its components | `async-mail-notifications-broadcasting` |
| `database` and `broadcast` notification channels | None | Email, SMS (Telnyx), Slack, or a custom channel | `async-mail-notifications-broadcasting` |
| SMTP mailer | Not bundled | `resend`, `ses`, `failover`, `log`, or a custom transport | `async-mail-notifications-broadcasting` |
| `make:controller`, `make:model` ... | Only `make:migration` | Write the file by hand, following sibling files | `app-console-logging-time` |
| Translation files in `lang/en/*.php`, read with short keys such as `__('messages.welcome')` | Only JSON files | `lang/es.json` keyed by the English text, read with `lang::get!` and `lang::choice!` (`__` and `trans_choice` in templates); move each PHP string into the JSON files, and ship `lang/` with the binary. `App::setLocale()` is `lang::set_locale(..)`, which applies to the current request only: call it in a middleware before the handler, for example with `request.preferred_locale()`, which matches `Accept-Language` against `APP_LOCALE` and the files in `lang/` (tested on 0.7.0: with that middleware on the route, `Accept-Language: es-MX` got the `lang/es.json` text, and no header got the English) | `async-mail-notifications-broadcasting`, `deploy-release-binary` |
| An app timezone (`config/app.php`) | None | Everything is UTC; convert with `in_tz` when displaying | `app-console-logging-time` |
| `optimize`, `config:cache`, `storage:link` | Not needed | A release binary; the `public` disk is served at `/storage` | `deploy-release-binary` |
| Package discovery, `vendor:publish` | None | Register providers with `with_providers`; override config in code | `deploy-release-binary` |

## Incorrect

```rust
// ❌ Inventing PHP-shaped APIs: none of these exist
// Gate::define('view-dashboard', fn (User $user) => $user->is_admin);
// Post::withTrashed()->find($id);
// Cache::tags(['posts'])->flush();
```

## Correct

```rust
use laravel::auth::policy;

use crate::models::User;

// ✅ Gate::define becomes a policy whose ability takes no record
pub struct AdminPolicy;

#[policy]
impl AdminPolicy {
    pub fn view_dashboard(user: &User) -> bool {
        user.is_admin
    }
}

// Checked with: user.authorize(AdminPolicy::view_dashboard, ()).await?;
```

## Why

- **Decide once**: Each gap gets one replacement for the whole port, instead of a different workaround in every file
- **No invented APIs**: Everything in the right-hand column is documented for 0.7.0
- **Recheck on upgrade**: 0.4.0 closed gaps that 0.3.0 had, such as `ShouldBeUnique` (`#[job(unique)]`, `async-jobs-and-queues`), login throttling (`auth-guards-and-login`) and constrained eager loads (`data-relationships`). 0.5.0 added translations (`<docs>/localization.md`) and an AI SDK for apps that used PHP's `laravel/ai` package (the `ai` Cargo feature, `<docs>/ai.md`). 0.6.0 added personal access tokens, two-factor authentication, `RequirePassword`, login throttling by default and `logout_other_devices` (`auth-api-tokens`, `auth-two-factor-and-password-confirmation`), and relationship sums and averages (`data-relationships`). Read `<docs>/upgrade.md` for each version the port skips

Reference: `<docs>/documentation.md` and the guide named in each row · `<docs>/localization.md` (Choosing the language of a request) · Internal: every rule in this skill
