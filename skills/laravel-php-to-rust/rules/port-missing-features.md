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

## The Gaps (laravel-rust 0.1.4)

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
| Sanctum | None | Your own `RequestGuard` with hashed tokens | `auth-api-tokens` |
| Fortify, Breeze | None | Your own handlers; Laravel's `laravel-rust-flux-react` starter has login, registration and password reset | `auth-guards-and-login` |
| `Gate::define` | None | A policy without a record, such as `AdminPolicy::view_dashboard` | `auth-policies` |
| `@can` in Blade | None | Evaluate abilities in the handler and pass booleans | `auth-policies` |
| Blade | None | MiniJinja templates in `resources/views/*.html` | `view-blade-to-templates` |
| Horizon | None | `queue:work`, and `queue::manager().sizes(..)` for queue depth | `async-jobs-and-queues` |
| `ShouldBeUnique` | None | A workflow `.unique(key)` (first wins, as in PHP); a lock middleware only prevents overlapping runs; `#[job(debounce_for = ..)]` keeps the latest instead | `async-jobs-and-queues` |
| `dispatch()->afterResponse()` | None | `task::background(..)` or `dispatch_background()`: they start immediately, and are not durable | `async-jobs-and-queues` |
| Cache tags | None | Key prefixes you manage | `app-cache-storage-http` |
| Markdown mail | None | The `laravel::mail.message` layout and its components | `async-mail-notifications-broadcasting` |
| `database` and `broadcast` notification channels | None | Email, SMS (Telnyx), Slack, or a custom channel | `async-mail-notifications-broadcasting` |
| SMTP mailer | Not bundled | `resend`, `ses`, `failover`, `log`, or a custom transport | `async-mail-notifications-broadcasting` |
| `make:controller`, `make:model` ... | Only `make:migration` and `make:user` | Write the file by hand, following sibling files | `app-console-logging-time` |
| Translations (`__()`, `trans()`, `lang/`) | None in the 0.1.4 docs | Plain strings, or your own lookup; decide before porting a multilingual app | `port-plan` |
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
        user.email.ends_with("@example.com")
    }
}

// Checked with: user.authorize(AdminPolicy::view_dashboard, ()).await?;
```

## Why

- **Decide once**: Each gap gets one replacement for the whole port, instead of a different workaround in every file
- **No invented APIs**: Everything in the right-hand column is documented for 0.1.4

Reference: `<docs>/documentation.md` and the guide named in each row · Internal: every rule in this skill
