# Laravel PHP to Laravel for Rust - Complete Guide

**Version:** 1.5.0
**Laravel for Rust:** 0.7.x (tested 0.7.0)
**Laravel PHP:** 13.x
**Rust:** 1.99+
**Organization:** AsyrafHussin
**Date:** January 2027

## Overview

Port a Laravel PHP application, or the habits of a Laravel PHP developer, to Laravel for Rust (the `laravel-rust` crate). Contains 29 rules across 9 categories. Every Rust example compiles against `laravel-rust` 0.7.0, and each "Tested" note records what a test or command run on that version showed.

Laravel for Rust is in beta, and its bundled docs never mention PHP, so there is no official porting guide. Check every API against the docs bundled with the installed version (`~/.cargo/registry/src/*/laravel-rust-<version>/docs`, with the version from `Cargo.lock`); to move an app to a newer release, use the `upgrading-laravel-rust` skill that new apps ship, with the bundled `upgrade.md` guide (from 0.5.x it follows the v0.6.0 and v0.7.0 sections: a few default table names changed, login is throttled by default, and `config::app::App` has an `asset_url` field). For auditing a Laravel for Rust app, use `laravel-rust-audit`.

## Categories

This guide is organized into 9 categories:

1. **Porting Method** (CRITICAL) — Porting feature by feature with tests; the PHP features with no equivalent
2. **Data** (CRITICAL) — Models, writes, queries, relationships, migrations, factories, soft deletes, scopes and observers
3. **HTTP** (HIGH) — Routes and controllers, form requests, handler arguments, responses and errors, middleware and sessions
4. **Authentication and Authorization** (HIGH) — Auth and guards, two-factor login and password confirmation, personal access tokens, gates and policies, passwords and verification
5. **Application Services** (HIGH) — Config, env and the container; cache, storage and HTTP; commands, logging and time
6. **Background Work** (HIGH) — Jobs and queues, events and the schedule, mail, notifications and broadcasting
7. **Tests** (HIGH) — Pest to `#[laravel::test]`
8. **Deployment** (HIGH) — A release binary
9. **Views** (MEDIUM) — Blade to MiniJinja, Inertia

### References

- [Laravel for Rust](https://laravel.com/rust)
- [Laravel for Rust documentation](https://laravel.com/rust/docs)
- [laravel/rust skeleton](https://github.com/laravel/rust)
- [Laravel 13 documentation](https://laravel.com/docs/13.x)



---

## Port Feature by Feature, Against the Docs and With Tests

**Impact: CRITICAL (Keeps a port from carrying PHP habits and guessed APIs into code that compiles but behaves differently)**

## Why It Matters

- **Same names, different framework**: Laravel for Rust keeps Laravel's ideas (routes, models, policies, queues, Inertia), but not its PHP APIs. A new app's `AGENTS.md` tells agents never to guess Laravel for Rust APIs from Laravel PHP or other Rust frameworks. The bundled docs never mention PHP, so there is no official porting guide: this skill fills that gap, and every Rust API in it was compiled against `laravel-rust` 0.7.0
- **The compiler catches names, not behaviour**: A port can compile and still differ: a `PATCH` that clears columns, a job dropped on rollback, a scheduler that runs in UTC. The rules in this skill list those differences
- **Beta**: Laravel for Rust is pre-1.0. Check every API against the docs bundled with the version you install

## Steps

1. **Start from a new Laravel for Rust app**, not from an empty crate: `laravel new example-app --rust`. The `laravel` command must be the one from `https://laravel.com/install.sh` (installed in `~/.laravel/bin`): Herd and the Composer `laravel/installer` also provide a `laravel` command, which does not offer `--rust`. Check with `which -a laravel` and put `~/.laravel/bin` first in `PATH`. It comes with `AGENTS.md`, the nine skills in `.agents/skills/` (one of them, `upgrading-laravel-rust`, walks an agent through moving the app to a new `laravel-rust` release), Inertia, React, TypeScript and Tailwind. The React pages of an Inertia app usually move over with few changes; the PHP side is rewritten.
2. **Read the docs for the installed version.** Open the crate's bundled docs in `~/.cargo/registry/src/*/laravel-rust-<version>/docs` (version from `Cargo.lock`) and keep `<docs>/documentation.md` open. Before writing each piece, read the guide for it.
3. **Inventory the PHP app.** List routes (`php artisan route:list --json`), models and relationships, form requests, policies, jobs, listeners, scheduled tasks, mail, notifications, commands, config files and packages (`composer.json`). Mark each with the rule in this skill that covers it, and with `port-missing-features` when Laravel for Rust has no equivalent.
4. **Port in layers**: migrations and models first, then policies, then routes with their handlers and input structs, then jobs, events and the schedule, then mail and notifications.
5. **Port the tests with the code.** For each route, write a `#[laravel::test]` that sends the same request the PHP feature test sends and asserts the same status, redirect, JSON and database rows. A behaviour the PHP test pinned down is the fastest way to catch a difference (`test-pest-to-laravel-test`).
6. **Run the checks the app ships with**: `cargo test`, `cargo clippy --all-targets`, `npm run types:check`, `npm run check`.

## Incorrect

```rust
// ❌ Ported from memory of Laravel PHP: none of these exist in Laravel for Rust
// Route::get('/posts', [PostController::class, 'index'])->name('posts.index');
// $request->input('title');
// Post::where('published', true)->get();
```

## Correct

```rust
// ✅ Written from the docs for the installed version, and covered by a test
use app::models::{Post, User};
use laravel::testing::prelude::*;

#[laravel::test]
async fn the_post_page_shows_the_post(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;
    let post = Post::factory().for_(Post::user, &user).create().await?;

    app.get(format!("/posts/{}", post.id))
        .acting_as(&user)
        .await
        .assert_ok()
        .assert_inertia()
        .component("Posts/Show")
        .equals("post.id", post.id)
        .equals("post.title", &post.title);

    Ok(())
}
```

## Why

- **Behaviour, not syntax**: The PHP feature tests describe what the app must do; porting them first turns every difference into a failing test
- **One layer at a time**: Models compile before handlers can use them, and the compiler then points at every place a renamed column or relationship is used

Reference: `<docs>/installation.md` · `<docs>/development.md` (Developing with AI agents) · `<docs>/testing.md` · Internal: `port-missing-features`, `test-pest-to-laravel-test`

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

---

## Turn Eloquent Models Into Typed Structs

**Impact: HIGH (Avoids leaked columns, missing casts and a search for $hidden, $appends and accessors)**

## In Laravel PHP

```php
class Post extends Model
{
    protected $fillable = ['title', 'body'];
    protected $hidden = ['internal_note'];
    protected $appends = ['excerpt'];

    protected function casts(): array
    {
        return ['published_at' => 'datetime', 'status' => PostStatus::class];
    }

    public function user(): BelongsTo
    {
        return $this->belongsTo(User::class);
    }

    protected function excerpt(): Attribute
    {
        return Attribute::get(fn () => Str::limit($this->body, 100));
    }
}
```

## What Changes

- **Every column is a field**: `#[model] pub struct Post { .. }`. A nullable column must be `Option<T>`. `$table`, `$primaryKey` and `$connection` become `#[model(table = "..", connection = "..")]` and `#[key]`
- **Check each default table name against the PHP table**: the default is "The struct's name in snake case, made plural", and since 0.6.0 "a few models now read from a different table by default" (`Feedback` reads `feedback`, `Medium` reads `media`). The port keeps the PHP tables, so where the default differs from the existing table, name it with `#[model(table = "..")]`, and use `.references("..")` instead of `.constrained()` in new migrations
- **Casts are field types**: dates are `laravel::time::Timestamp`, enums derive `Enum`, JSON columns derive `db::Json`, encrypted columns are `Encrypted<T>`, money is `laravel::numeric::Decimal`
- **Timestamps come from fields**: they are maintained "If your model defines `created_at` and `updated_at` fields"; there is no `$timestamps` flag
- **`$hidden` is `#[serde(skip)]`**: "By default, every column on your struct is included in the serialized output." There is no `$visible` or `$appends`: return a response struct instead
- **Accessors are methods**: write an `impl Post` method, or a `From<Post>` response struct. Mutators that change values on save become hooks: `#[model(hooks)]` and `impl Hooks`
- **`$fillable` lives on the input**: see `data-writes`
- **Field names to avoid**: a field cannot be named `query`, `find`, `create`, `update` or `delete`; use `#[column("query")]`

## Incorrect

```rust
use laravel::model::model;
use laravel::time::Timestamp;

// ❌ A PHP-shaped model: nullable columns as plain types, a computed field stored as a column
#[model]
pub struct Article {
    pub id: i64,
    pub title: String,
    pub summary: String,
    pub excerpt: String,
    pub created_at: Timestamp,
    pub updated_at: Timestamp,
}
```

`summary` is nullable in the database and `excerpt` is not a column at all. Tested on laravel-rust 0.7.0, one mistake per struct: with `summary: String`, loading a row whose summary is `NULL` failed with an error containing ``unexpected null; try decoding as an `Option` ``; with an `excerpt` field and `summary` fixed, loading any row failed with PostgreSQL's `column articles.excerpt does not exist`, because the query selects every field by name.

## Correct

```rust
use laravel::model::model;
use laravel::str::Str;
use laravel::time::Timestamp;
use serde::Serialize;

// ✅ Columns only, nullable as Option; the accessor becomes a method
#[model]
pub struct Article {
    pub id: i64,
    pub title: String,
    pub body: String,
    pub summary: Option<String>,
    #[serde(skip)]
    pub internal_note: Option<String>,
    pub created_at: Timestamp,
    pub updated_at: Timestamp,
}

impl Article {
    pub fn excerpt(&self) -> String {
        self.body.as_str().limit(100)
    }
}

// ✅ $appends becomes a response struct
#[derive(Serialize)]
pub struct ArticleResource {
    pub id: i64,
    pub title: String,
    pub excerpt: String,
}

impl From<Article> for ArticleResource {
    fn from(article: Article) -> Self {
        Self { excerpt: article.excerpt(), id: article.id, title: article.title }
    }
}
```

## Why

- **The struct is the schema**: the compiler checks every column name and type in queries, filters and writes
- **Serialization is explicit**: what reaches JSON or Inertia is the struct's fields minus `#[serde(skip)]`, or exactly what a response struct lists

Reference: `<docs>/models.md` (Declaring models, Serializing models, Hooks) · `<docs>/strings.md` · `<docs>/encryption.md` · Internal: `data-writes`, `view-inertia`

---

## Write Models With Fill Structs, create! and update!

**Impact: CRITICAL (Prevents mass assignment holes and PATCH requests that silently clear columns)**

## In Laravel PHP

```php
$post = $user->posts()->create($request->validated());

$post->update($request->validated()); // PATCH with only the changed fields

$post->title = 'New title';
$post->save();

$post->delete();
```

## What Changes

- **No `$fillable`**: a fill struct, `#[laravel::input(fills = Post)]`, "lists the only columns a request may write. Laravel ignores any submitted field that the struct doesn't declare"
- **`create!` and `update!`**: `create!(Post { user: &user, ..input }).await?` and `update!(post { ..input }).await?`. A missing required column is a compile error, such as ``can't create a `Post` without `user` (or `user_id`) and `title` ``
- **`Option` writes `NULL` when the field is left out**: "A JSON `PATCH` request or an Inertia form sending only changed fields omits untouched fields, so an `Option` field would clear those columns." PHP's `update($request->validated())` only writes the keys present; to keep that behaviour, declare the fields `Sometimes<T>`
- **No `save()` or property assignment**: use `update!`. "If no field values actually changed, Laravel skips the query, hooks, and events completely"
- **No `isDirty`, `wasChanged` or `getOriginal` on the model**: compare the input with the loaded model before calling `update!` (for example, clear `email_verified_at` in the same `update!` when the email differs). For side effects after a write, an `Updated<M>` listener gets `event.changes.has(..)` and `event.changes.old(..)`; an `updating` hook gets `&Changes<Self>`. A queued listener gets only the names of the changed columns: `old` and `new` panic there, so put the old value in the job's payload yourself
- **`delete` takes ownership**: `post.delete().await?` consumes `post`
- **Bulk writes skip hooks and events**: query-level updates and deletes "never instantiate models"
- **`upsert` on MySQL**: since 0.6.0, "MySQL and MariaDB upserts fail with a unique violation, instead of updating a different row, when a row conflicts on another unique index" (from the changelog; not tested here, the lab has no MySQL). PHP's `upsert` there updated whichever row MySQL picked, so a port that relied on that now gets an error
- **A lost connection runs the query again** (0.5.0), as PHP does outside a transaction: "This applies to both reads and writes, except for cursors and queries inside a transaction." "If the database commits a write before the connection drops, the retry can apply it twice", so give a write that must happen once a unique key the server trusts (a provider ID, or an idempotency key that stays the same across attempts) with a unique index, and write it so a repeat is a no-op (with the index alone, the retry of a committed insert fails with the unique violation, as the laravel-rust-best-practices lab reproduced on 0.5.0): `insert_or_ignore`, or `first_or_create` with the user in the lookup. Catching `db::is_unique_violation(&error)` yourself works only outside a transaction, and a plain `upsert` is not "already done": it overwrites the stored row. Tested on laravel-rust 0.7.0 with PostgreSQL 18: a query whose connection was terminated mid-query returned its result on the retry, and the same query inside `db::transaction` returned the error

## Incorrect

```rust
use laravel::model::update;
use laravel::prelude::*;

use crate::models::{Post, PostPolicy};

// ❌ Option for a PATCH form: every field the client leaves out is set to NULL
#[laravel::input(fills = Post)]
#[validate(authorize(PostPolicy::update, route("post")))]
pub struct PatchPost {
    #[validate(max_length(500))]
    pub summary: Option<String>,
}

pub async fn update(mut post: Post, Valid(input): Valid<PatchPost>) -> laravel::Result<Redirect> {
    update!(post { ..input }).await?;

    Ok(Redirect::back())
}
```

Tested on laravel-rust 0.7.0: a `PATCH` with an empty JSON body set `summary` to `NULL`. The version below kept `"keep me"`.

## Correct

```rust
use laravel::model::update;
use laravel::prelude::*;
use laravel::validation::Sometimes;

use crate::models::{Post, PostPolicy};

// ✅ Sometimes: a left-out field keeps its value; an explicit null clears it
#[laravel::input(fills = Post)]
#[validate(authorize(PostPolicy::update, route("post")))]
pub struct PatchPost {
    #[validate(max_length(500))]
    pub summary: Sometimes<Option<String>>,
}

pub async fn update(mut post: Post, Valid(input): Valid<PatchPost>) -> laravel::Result<Redirect> {
    update!(post { ..input }).await?;

    Ok(Redirect::back())
}
```

For a form that submits every field (a classic HTML form), `Option<T>` is right: an emptied input should clear the column.

## Why

- **Mass assignment is closed by construction**: only the fill struct's fields can reach the model
- **PATCH keeps PHP's meaning**: `Sometimes` is the difference between "not sent" and "sent empty", which `$request->validated()` gave you for free

Reference: `<docs>/models.md` (Fill structs, Updating models, Updating only the fields a request sends, Finding or creating models) · `<docs>/validation.md` (Fields a request may leave out) · `<docs>/database.md` (Handling errors) · `<docs>/queries.md` (Inserts) · Internal: `http-form-requests`

---

## Translate Query Builder Calls to Typed Filters

**Impact: MEDIUM (Avoids queries that do not compile, or that select or match differently than in PHP)**

## In Laravel PHP

```php
$posts = Post::where('user_id', $user->id)
    ->where(fn ($q) => $q->whereNotNull('published_at')->orWhere('title', 'like', "%{$term}%"))
    ->latest()
    ->get(['id', 'title']);

$titles = Post::published()->pluck('title');
```

## What Changes

| Laravel PHP | Laravel for Rust |
|---|---|
| `where('votes', '>', 100)` | `.filter(Post::votes.gt(100))` (typed column methods: `eq ne lt le gt ge is_in between is_null like starts_with contains`) |
| `orWhere(..)` | `\|` inside one `filter`; `&` for and; `!` for not |
| `whereNull('x')` | `Post::x.is_null()`, only on `Option` columns |
| `where('title', 'like', "%$term%")` | `Post::title.contains(term)`, which treats `%` and `_` in `term` as plain text (PHP's pattern made them wildcards); `like(..)` is a raw pattern and becomes `ilike` on PostgreSQL. Tested on PostgreSQL 18: `like("%RUST%")` matched `Rust Tips`, `contains("100%")` matched `100% rust` but not `100x rust`, and `contains` was case-insensitive too |
| `latest()` | `.latest(Post::created_at)`: the column is required |
| `find`, `findOrFail`, `first` | `Post::find(id)`, `Post::find_or_fail(id)`, `.first()` |
| `pluck('title')`, `count()`, `exists()`, `sum('votes')` | `.pluck(Post::title)`, `.count()`, `.exists()`, `.sum(Post::votes)` |
| `chunk(100, ..)`, `chunkById(100, ..)`, `lazyById()` | `.chunk(100)` (follows the query's `order_by`), `.chunk_by_id(100)`, `.lazy_by_id(100)` (streams) |
| `whereHas('posts', ..)` | `.has_where(User::posts, ..)`; `withWhereHas('posts', ..)` is `.with_required_where(User::posts, ..)` (`data-relationships`) |
| `when($request->q, fn ($query, $q) => $query->where(..))` | For a `q: Option<String>` query field, `.filter(Post::title.contains_if_some(q))`: `eq_if_some` and `contains_if_some` return `None` for a `None` value, and `filter` skips it (0.4.0) |
| Local scope `scopePublished($q)` | `impl Post { pub fn is_published() -> db::Condition }`, used in `filter` |
| `DB::table('users')` | `db::table("users")` with `col("..")`; its `first_or_fail()` and `find_or_fail(id)` return a `404` when no row matches (0.4.0) |
| `DB::select('.. where id = ?', [$id])` | `db::query!("SELECT .. WHERE id = {id}")` (captured variables are bound) |
| `get(['id', 'title'])` on a model | None: "model queries always select all columns". Use `db::table` into a `FromRow` struct |

## Incorrect

```rust
use laravel::prelude::*;

use crate::models::{Post, User};

// ❌ Two filter calls read like PHP's whereNotNull()->orWhere(), but each filter is its own group
pub async fn search(Authenticated(user): Authenticated<User>, Query(term): Query<SearchTerm>) -> laravel::Result<Json<Vec<Post>>> {
    let posts = Post::query()
        .filter(Post::user_id.eq(user.id))
        .filter(Post::published_at.is_not_null())
        .filter(Post::title.contains(term.q.as_str()))
        .get()
        .await?;

    Ok(Json(posts))
}

#[laravel::query]
pub struct SearchTerm {
    #[default]
    pub q: String,
}
```

This finds posts that are published **and** match, not published **or** matching. It also sends every column, where PHP selected two. Tested on laravel-rust 0.7.0: with a published post titled "hello" and an unpublished post titled "rust tips", both the user's, `?q=rust` returned 0 posts here and 2 with the version below; another user's published post was in neither.

## Correct

```rust
use laravel::prelude::*;
use serde::Serialize;

use crate::models::{Post, User};

// ✅ The owner check is its own filter, the or lives inside one filter with | ,
// and a scope function replaces scopePublished
pub async fn search(Authenticated(user): Authenticated<User>, Query(term): Query<SearchTerm>) -> laravel::Result<Json<Vec<PostTitle>>> {
    let posts = Post::query()
        .filter(Post::user_id.eq(user.id))
        .filter(Post::is_published() | Post::title.contains(term.q.as_str()))
        .order_by(Post::created_at.desc())
        .get()
        .await?;

    Ok(Json(posts.into_iter().map(PostTitle::from).collect()))
}

// ✅ get(['id', 'title']) becomes a response struct: only these two fields are sent
#[derive(Serialize)]
pub struct PostTitle {
    pub id: i64,
    pub title: String,
}

impl From<Post> for PostTitle {
    fn from(post: Post) -> Self {
        Self { id: post.id, title: post.title }
    }
}

#[laravel::query]
pub struct SearchTerm {
    #[default]
    pub q: String,
}
```

## Why

- **Column names and types are checked**: comparing `Post::votes` with a string, or `is_null` on a non-`Option` column, does not compile
- **Grouping is explicit**: each `filter` call is wrapped in parentheses, so an `or` cannot escape into other constraints by accident

Reference: `<docs>/models.md` (Retrieving models, Scopes) · `<docs>/queries.md` · `<docs>/database.md` (Running queries) · Internal: `data-relationships`

---

## Eager Load Every Relationship You Read

**Impact: HIGH (Prevents panics where PHP would lazy-load, and deleting related rows when you meant to unlink them)**

## In Laravel PHP

```php
$post = Post::findOrFail($id);
echo $post->user->name;           // lazy-loads the user
echo $post->comments_count;       // after withCount('comments')

$post->tags()->detach($tag);
$post->tags()->attach([1, 2]);
foreach ($user->roles as $role) {
    echo $role->pivot->expires_at;
}
```

## What Changes

- **No lazy loading**: "Relationships are never lazy-loaded behind the scenes." Reading one you did not load panics with ``Post::comments isn't loaded; add `.with(Post::comments)` to the query``. Check with `is_loaded()` or `try_loaded()` when it may be either
- **Relationships are fields with wrapper types**: `#[belongs_to] user: BelongsTo<User>`, `#[has_many] comments: HasMany<Comment>`, `#[belongs_to_many] tags: BelongsToMany<Tag>`. A nullable foreign key is `BelongsTo<Option<User>>`
- **Eager loading**: `.with(Post::user)`, `.with((Post::user, Post::comments))`, nested with `User::posts.with(..)`
- **Constrained eager loads** (0.4.0): PHP's `with(['posts' => fn ($q) => $q->whereNotNull('published_at')])` is `.with_where(User::posts, Post::published_at.is_not_null())`, which keeps users with no matching posts, as PHP does. `withWhereHas('posts', fn ..)` is `.with_required_where(User::posts, ..)`, which also drops those users, and `has('posts')` plus `with('posts')` is `.with_required(User::posts)`. `withCount(['comments' => fn ..])` is `.with_count_where(Post::comments, ..)`, and `$users->load(['posts' => fn ..])` is `users.load_where(User::posts, ..)`. To sort or limit the related rows, pass `User::posts.query(|q| ..)` to `with` or `load`
- **Counts**: `.with_count(Post::comments)` is read as `post.comments.count()`, not `comments_count` (the JSON key is still `comments_count`)
- **Sums and averages**: `withSum('posts', 'votes')` is `.with_sum(User::posts, Post::votes)`, read as `user.posts.sum(Post::votes)`, which is `0` for a user with no posts where PHP's `posts_sum_votes` is `null`. Since 0.6.0, `orderByDesc('posts_sum_votes')` is `.order_by(User::posts.sum(Post::votes).desc())`, and a `having` on it is a `filter` such as `User::posts.avg(Post::votes).ge(10.0)`
- **Pivot data is `.join`, not `->pivot`**, through a `#[join_row]` struct
- **`syncWithoutDetaching` is `attach_missing`** (0.4.0): `post.tags().attach_missing([2, 3])` links the tags not linked yet and keeps every existing link, as `syncWithoutDetaching` does
- **`post.tags().delete()` deletes the `Tag` rows themselves** (tested on 0.7.0: the tag was gone for every post); to unlink, call `detach`
- **Polymorphic type columns hold snake_case names** (`post`), not class names (`App\Models\Post`); keep old values with `#[model(morph = "..")]`

## Incorrect

```rust
use laravel::prelude::*;

use crate::models::Post;

// ❌ PHP habit: load the post, then read its user. This panics.
pub async fn show(Params(id): Params<i64>) -> laravel::Result<String> {
    let post = Post::find_or_fail(id).await?;

    Ok(post.user.name.clone())
}
```

Tested on laravel-rust 0.7.0: the request returned `500`.

## Correct

```rust
use laravel::prelude::*;
use serde::Deserialize;

use crate::models::{Post, PostPolicy, User};

// ✅ Load what you read, up front (Laravel runs the eager load before returning the post).
// A public page shows only published, untrashed posts (`visible()` in data-soft-deletes-scopes-observers)
pub async fn show(Params(id): Params<i64>) -> laravel::Result<String> {
    let post = Post::query()
        .with(Post::user)
        .filter(Post::id.eq(id) & Post::published_at.is_not_null() & Post::deleted_at.is_null())
        .first_or_fail()
        .await?;

    Ok(post.user.name.clone())
}

#[derive(Deserialize)]
pub struct TagParams {
    tag: i64,
}

// ✅ Unlink a tag without deleting it (route: DELETE /posts/{post}/tags/{tag}, behind Authenticate).
// Binding proves the post exists, not that this user may change it
pub async fn untag(Authenticated(user): Authenticated<User>, post: Post, Params(params): Params<TagParams>) -> laravel::Result<Redirect> {
    user.authorize(PostPolicy::update, &post).await?;

    post.tags().detach(params.tag).await?;

    Ok(Redirect::back())
}
```

A model bound from the route has no relationships loaded either; take it as `mut post: Post` and call `post.load(Post::user).await?`. Tested on laravel-rust 0.7.0: `untag` left the tag row in place; a guest was redirected to the login page and another user got `403`, both with the link kept.

## Why

- **No hidden queries**: N+1 cannot happen through property access, and every query is visible in the handler
- **A panic, not a wrong answer**: a forgotten `.with(..)` fails loudly in development and tests (the request gets a `500`)

Reference: `<docs>/model-relationships.md` (Eager loading, Constraining eager loads, Attaching and syncing join rows) · `<docs>/models.md` · Internal: `data-queries`

---

## Write Forward-Only Migrations That the Build Can See

**Impact: HIGH (Avoids relying on rollbacks that do not exist, and migrations the binary never includes)**

## In Laravel PHP

```php
return new class extends Migration {
    public function up(): void
    {
        Schema::create('posts', function (Blueprint $table) {
            $table->id();
            $table->foreignId('user_id')->constrained()->cascadeOnDelete();
            $table->string('title');
            $table->softDeletes();
            $table->timestamps();
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('posts');
    }
};
```

## What Changes

- **Forward-only**: "there is no `down` function or rollback command". A migration that already ran in a shared environment is never edited or renamed; write a new one. Locally, `laravel migrate:fresh` rebuilds from scratch
- **A function, not a class**: `pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()>`, run inside a transaction. Take `&Connection` instead for statements that cannot run in one (a concurrent PostgreSQL index). Before 0.3 these were `AnyTransaction` and `AnyConnection`; the upgrade guide lists the renames
- **Compiled into the binary**: `laravel::db::migrations!(fn migrations = "database/migrations");` in `src/app.rs` embeds the folder at compile time and defines a `migrations()` function, passed to `.with_migrations(migrations())`. (Before 0.2 it was an expression, `with_migrations(laravel::db::migrations!("database/migrations"))`; the app's `upgrading-laravel-rust` skill walks through that change.) "Subdirectories are not scanned", and the app's `build.rs` must keep `cargo::rerun-if-changed=database/migrations` so new files are picked up
- **Commands**: `laravel make:migration create_posts_table`, `laravel migrate`, `migrate:status`, `migrate:fresh --seed`
- **The schema builder is close to PHP's**, with Rust names: `foreign_id(..).constrained().cascade_on_delete()`, `soft_deletes()`, `timestamps()`, `enumeration`, `date_time`. On MySQL, InnoDB creates an index for a foreign key itself; on PostgreSQL and SQLite, `constrained()` adds no index, so add `table.index(..)` for the column when no existing index already covers it (`data-indexes-and-migrations` in `laravel-rust-best-practices`). On MySQL and MariaDB, DDL is not transactional: keep one table change per migration
- **`migrate:fresh` drops the tables and their rows**, including ones Laravel did not create, so run it only on a local or test database; on PostgreSQL see `<docs>/migrations.md` (Rebuilding the database) for what else it drops

## Incorrect

```rust
// database/migrations/posts/2026_12_02_000000_create_posts_table.rs
// ❌ In a subfolder (never embedded), and a down() nobody will ever call
use laravel::db::Transaction;

pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .create("posts", |table| {
            table.id();
            table.string("title");
        })
        .await
}

pub async fn down(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema().drop_if_exists("posts").await
}
```

Tested on laravel-rust 0.7.0: once the test database was migrated, the table from a migration in `database/migrations/posts/` did not exist, and the one from a migration directly in `database/migrations` did.

## Correct

```rust
// database/migrations/2026_12_02_000000_create_posts_table.rs
// ✅ Directly in database/migrations, forward-only
use laravel::db::Transaction;

pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .create("posts", |table| {
            table.id();
            table.foreign_id("user_id").constrained().cascade_on_delete();
            table.string("title");
            table.soft_deletes();
            table.timestamps();

            // constrained() adds no index on PostgreSQL or SQLite
            table.index("user_id");
        })
        .await
}
```

## Why

- **Deploys only go forward**: a mistake is fixed by a new migration, the same as on any production database where rolling back would lose data
- **The binary is self-contained**: migrations ship inside it, so the server needs no source tree to migrate

Reference: `<docs>/migrations.md` · `<docs>/schema.md` · Internal: `deploy-release-binary`

---

## Port Factories and Seeders as Structs and Functions

**Impact: MEDIUM (Avoids factory chains that do not compile and seeders that fire events or never run)**

## In Laravel PHP

```php
class PostFactory extends Factory
{
    public function definition(): array
    {
        return ['user_id' => User::factory(), 'title' => fake()->sentence()];
    }

    public function published(): static
    {
        return $this->state(fn () => ['published_at' => now()]);
    }
}

Post::factory()->count(3)->published()->for($user)->create();

class DatabaseSeeder extends Seeder
{
    public function run(): void
    {
        $this->call(RoleSeeder::class);
    }
}
```

## What Changes

- **A factory is a struct**: `#[factory(Post)] pub struct PostFactory;` with `fn definition(fake: &mut Faker) -> impl IntoCreate<Post>` returning a `create!` expression. It lives in the model's file
- **`Faker` is not PHP's Faker**: check the docs' Fake data table. `sentence()` and `paragraph()` take no arguments, so PHP's `fake()->sentence(5)` ported as `fake.sentence(5)` does not compile; `words(5)` and `paragraphs(3)` take a count
- **States are methods** that call `self.state(..)`, and "Always call custom factory state methods before `count`": `Post::factory().count(3).published()` does not compile
- **Relationships**: `.for_(Post::user, &user)` and `.has(User::posts, Post::factory().count(3))`; `.sequence(..)` for varying rows
- **A seeder is a function**: `#[seeder(default)] pub async fn database() -> laravel::Result<()>`, from `laravel::db::seeder`. Other seeders are called as functions: `roles().await?`
- **Seeding mutes events** by default for the default seeder, and `db:seed` runs in one transaction
- **Commands**: `laravel db:seed`, `laravel db:seed roles`, `laravel migrate:fresh --seed`

## Incorrect

```rust
use app::models::{Post, User};
use laravel::testing::prelude::*;

#[laravel::test]
async fn three_published_posts(_app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    // ❌ PHP order: ->count(3)->published(). Custom states after count do not compile:
    // Post::factory().count(3).published().for_(Post::user, &user).create().await?;
    Post::factory().for_(Post::user, &user).create().await?;

    Ok(())
}
```

## Correct

```rust
use app::models::{Post, User};
use laravel::testing::prelude::*;

#[laravel::test]
async fn three_published_posts(_app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    // ✅ States first, then count
    Post::factory().published().count(3).for_(Post::user, &user).create().await?;

    let published = Post::query().filter(Post::user_id.eq(user.id) & Post::published_at.is_not_null()).count().await?;
    assert_eq!(published, 3);

    Ok(())
}
```

## Why

- **The compiler enforces the order**: `count` turns the builder into a list builder, which has no custom states
- **Seeders are plain async functions**: they compose with `?` like any other code

Reference: `<docs>/factories.md` · `<docs>/seeding.md` · Internal: `test-pest-to-laravel-test`

---

## Replace Soft Deletes, Global Scopes and Observers Explicitly

**Impact: HIGH (Stops deleted or out-of-scope rows from reappearing when the PHP trait or scope is not ported)**

## In Laravel PHP

```php
#[ObservedBy(PostObserver::class)]
class Post extends Model
{
    use SoftDeletes;

    protected static function booted(): void
    {
        static::addGlobalScope('published', fn ($q) => $q->whereNotNull('published_at'));
    }
}

class PostObserver
{
    public function created(Post $post): void { /* ... */ }
}

$post->delete();          // sets deleted_at
Post::all();               // hides trashed and unpublished posts
```

## What Changes

- **No soft deletes**: there is a `soft_deletes()` schema column, but no model trait, no `withTrashed`, and `post.delete()` removes the row. Port it as a `deleted_at` field, a scope function, and an `update!` that sets the timestamp
- **No global scopes**: every query that PHP filtered automatically must call the scope explicitly. Filtered relationships (`#[has_many(filter = ..)]`) can carry a condition on a relationship
- **No observer classes**: use listeners on model events: `#[listener] async fn ..(event: Event<Created<Post>>)`, with `Created`, `Updated` and `Deleted` from `laravel::model`. They wait for the transaction to commit. For changes before a write, use hooks (`#[model(hooks)]`)
- **A soft delete is an update**: the `update!` below fires `Updated<Post>`, not `Deleted<Post>`, so a PHP observer's `deleted` (or `trashed`) method becomes an `Updated<Post>` listener that checks `event.changes.has(Post::deleted_at) && event.model.deleted_at.is_some()`. `has` alone also matches a restore, which clears `deleted_at`. `Deleted<Post>` fires only when the row is really removed (tested on 0.7.0: the soft delete below reached only the `Updated<Post>` listener; a hard delete reached the `Deleted<Post>` one; restoring the post did not pass the check above). Keep this check in an inline listener, not `#[listener(queued)]`: a queued listener reloads `event.model` when the worker runs, so a restore or a second soft delete in between flips the check. When the work is slow, make the inline listener do the check and dispatch a job for the rest
- **Bulk writes fire no events**: query-level updates and deletes skip hooks and listeners

## Incorrect

```rust
use laravel::prelude::*;

use crate::models::{Post, PostPolicy, User};

// ❌ PHP's $post->delete() was a soft delete; here the row is gone for good
pub async fn destroy(Authenticated(user): Authenticated<User>, post: Post) -> laravel::Result<Redirect> {
    user.authorize(PostPolicy::delete, &post).await?;

    post.delete().await?;

    Ok(Redirect::to("/"))
}

// ❌ No global scope: this now lists unpublished and trashed posts too
pub async fn index() -> laravel::Result<Json<Vec<Post>>> {
    Ok(Json(Post::query().get().await?))
}
```

Tested on laravel-rust 0.7.0: the row was deleted, and the list returned the trashed post.

## Correct

```rust
use laravel::db;
use laravel::event::{Event, listener};
use laravel::model::{Created, update};
use laravel::prelude::*;

use crate::models::{Post, PostPolicy, User};

// ✅ Soft delete: load through the old global scopes (404 for trashed or unpublished), then set deleted_at.
// The row lock makes a second request wait, then find the post trashed (404)
pub async fn destroy(Authenticated(user): Authenticated<User>, Params(id): Params<i64>) -> laravel::Result<Redirect> {
    db::transaction(async move |_| {
        let mut post = Post::query().filter(Post::id.eq(id) & visible()).lock_for_update().first_or_fail().await?;

        user.authorize(PostPolicy::delete, &post).await?;

        update!(post { deleted_at: laravel::now() }).await?;

        Ok(())
    })
    .await?;

    Ok(Redirect::to("/"))
}

// ✅ The old global scopes, applied explicitly
pub fn visible() -> db::Condition {
    Post::published_at.is_not_null() & Post::deleted_at.is_null()
}

pub async fn index() -> laravel::Result<Json<Vec<Post>>> {
    Ok(Json(Post::query().filter(visible()).get().await?))
}

// ✅ PostObserver::created becomes a listener
#[listener]
pub async fn post_created(event: Event<Created<Post>>) -> laravel::Result<()> {
    tracing::info!(post.id = event.model.id, "post created");

    Ok(())
}
```

Route model binding does not apply the scope either: a handler that takes `post: Post` loads a trashed post (tested: `200`). That is why `destroy` above takes the ID and loads the post through `visible()`; do the same in every handler that PHP's global scopes protected. Tested on laravel-rust 0.7.0: deleting an already trashed post and deleting an unpublished post both return `404`, and the unpublished post is left unchanged.

## Why

- **Nothing filters silently**: every place that used to rely on the trait or global scope now names the condition, so a search for `visible()` shows them all
- **Listeners are the observer**: they run after the write commits, like `ShouldHandleEventsAfterCommit` observers in PHP

Reference: `<docs>/schema.md` · `<docs>/models.md` (Scopes, Hooks, Events) · `<docs>/model-relationships.md` (Filtered relationships) · Internal: `data-queries`, `async-events-and-scheduling`

---

## Turn Controllers Into Handler Modules, and Link Routes by Handler

**Impact: HIGH (Avoids searching for route names, controller classes and apiResource, which do not exist)**

## In Laravel PHP

```php
// routes/web.php
Route::middleware('auth')->group(function () {
    Route::resource('posts', PostController::class);
});

// app/Http/Controllers/PostController.php
class PostController extends Controller
{
    public function show(Post $post): Response
    {
        Gate::authorize('view', $post);

        return Inertia::render('Posts/Show', ['post' => $post]);
    }
}

// Anywhere
return redirect()->route('posts.show', $post);
```

## What Changes

- **Route files are functions**: `pub fn routes(route: &mut Router)` in `src/routes/web.rs` and `src/routes/api.rs`, registered in `src/app.rs`. The `api` file gets the `/api` prefix, no session and no CSRF. An SPA that called the API with Sanctum's session cookies calls `middleware.stateful_api()` (0.6.0), which gives `api` requests that carry the session cookie the session and the CSRF check (`auth-api-tokens`)
- **No controller classes**: A controller becomes a module of async functions in `src/http/handlers/`, declared with `pub mod posts;`. `__invoke` controllers are just one function
- **No route names**: "You link to a route by its handler". Use `route!(posts::show, &post)?` and `redirect!(posts::show, &post)`, which the compiler checks
- **`resource!` replaces both `Route::resource` and `apiResource`**: "A module without `create` or `edit` (for example, an API module) gets only the other routes". A folder path is read as a parent resource: `resource!(admin::users)` routes `/admin/{admin}/users`
- **Matching is by specificity, not order**: "A fixed segment (`create`) beats a parameter (`{user}`) ... even if you registered `/users/{user}` first"
- **Redirect and view routes need no handler**: `Route::redirect('settings', '/settings/profile')` is `route.redirect("/settings", "/settings/profile")`; also `permanent_redirect`, `view` and `inertia`
- **Route model binding works by parameter name**: `{post}` binds `post: Post`; `{post:slug}` binds by `slug`
- **Fallbacks and unknown API URIs**: `Route::fallback(..)` is `route.fallback(..)`, and like PHP's it answers only `GET` and `HEAD`; any other method to an unknown URI "gets a `404` without running the fallback or its middleware". When the app has API routes, as new apps do, "Laravel already answers unknown URIs under `/api` with a JSON `404`". Tested on laravel-rust 0.7.0: a cross-site `POST` to a missing page got `404` (not the CSRF `403`), and `GET /api/missing` with `Accept: text/html` got `{"message":"Not Found"}`

## Incorrect

```rust
// ❌ A transliterated controller method: the route takes a raw ID, so there is no model binding (no 404 for a missing post) and no resource routes
use laravel::prelude::*;

pub fn routes(route: &mut Router) {
    route.get("/posts/{post}", post_controller_show);
}

pub async fn post_controller_show(Params(id): Params<i64>) -> String {
    format!("post {id}")
}
```

## Correct

```rust
// src/http/handlers/posts.rs: the old PostController, as functions named after the actions
use laravel::inertia::{self, Page, props};
use laravel::prelude::*;

use crate::models::{Post, PostPolicy, User};

// Gate::authorize('view', $post): signing in is not permission to read this post
pub async fn show(Authenticated(user): Authenticated<User>, post: Post) -> laravel::Result<Page> {
    user.authorize(PostPolicy::view, &post).await?;

    Ok(inertia::render("Posts/Show", props! { post }))
}

pub async fn destroy(Authenticated(user): Authenticated<User>, post: Post) -> laravel::Result<Redirect> {
    user.authorize(PostPolicy::delete, &post).await?;

    post.delete().await?;

    Ok(Redirect::to("/"))
}
```

```rust
// src/routes/web.rs
use laravel::auth::Authenticate;
use laravel::prelude::*;
use laravel::routing::resource;

use crate::http::handlers::posts;

pub fn routes(route: &mut Router) {
    route.middleware(Authenticate).group(|route| {
        resource!(posts);
    });
}
```

`resource!` registers a route for each action the module defines, here `GET /posts/{post}` and `DELETE /posts/{post}`. To link to the post, use `route!(posts::show, &post)?`.

## Why

- **Checked links**: Renaming a handler breaks every `route!` that names it at compile time, instead of a broken `route('...')` string at runtime
- **The model arrives bound**: `post: Post` returns a `404` for a missing ID before the handler runs, as implicit binding does in PHP
- **Templates are the exception**: route names inside `.html` templates are strings, so "renaming a handler or module breaks any template that names it"

Reference: `<docs>/routing.md` · `<docs>/handlers.md` · `<docs>/urls.md` · `<docs>/models.md` (Route model binding) · Internal: `http-handler-arguments`, `auth-policies`

---

## Turn Form Requests Into Input Structs, and Rename the Rules

**Impact: HIGH (Avoids rules that do not exist, a missing authorization declaration, and PATCH requests that clear columns)**

## In Laravel PHP

```php
class UpdatePostRequest extends FormRequest
{
    public function authorize(): bool
    {
        return $this->user()->can('update', $this->route('post'));
    }

    public function rules(): array
    {
        return [
            'title' => ['sometimes', 'required', 'string', 'max:255'],
            'summary' => ['nullable', 'string', 'max:500'],
            'status' => ['required', 'in:draft,published'],
        ];
    }
}
```

## What Changes

- **A struct, not a class**: `#[laravel::input]` (or `#[laravel::input(fills = Post)]` when it writes a model) with `#[validate(..)]` on each field
- **Authorization is mandatory**: "a handler that validates a type without `anyone`, `authenticated`, or an `authorize` function doesn't compile". `authorize()` becomes `#[validate(authorize(PostPolicy::update, route("post")))]`. When it fails, "a guest gets a `403` rather than a redirect to your login page"
- **Types replace some rules**: `string`, `integer` and `boolean` come from the field type. `nullable` is an `Option<T>` field. `sometimes` is `Sometimes<T>`
- **Rule names differ**:

| Laravel PHP | Laravel for Rust |
|---|---|
| `max:255`, `min:3` (strings) | `max_length(255)`, `min_length(3)` |
| `max`, `min`, `between` (numbers) | `max_value(..)`, `min_value(..)`, `between(..)` |
| `max` (files, kilobytes) | `max_kilobytes(..)` |
| `max`, `min` (arrays) | `max_items(..)`, `min_items(..)` |
| `in:a,b`, `not_in:a,b` | `one_of(["a", "b"])`, `not_one_of([..])`: the choices go in brackets, even a single one |
| `unique:posts,slug`, `exists:categories,id` | `unique(Post::slug)`, `exists(Category::id)` (typed columns) |
| `Rule::unique('users')->ignore($user->id)` | `unique(User::email, ignore = user)` (the signed-in user), or `ignore = route("team")` |
| `'roles' => 'distinct'`, `'invitees.*.email' => 'distinct'` | `distinct` on the list, or `distinct(email)` on a `Vec` of structs (0.6.0): both go on the list field, not on an item |
| `current_password` | `current_password` on a `laravel::hash::Password` field |
| `regex:/^[a-z]+$/` | `regex(r"\A[a-z]+\z")`: no delimiters, matches anywhere unless anchored |
| `mimes:csv` | `extensions("csv")`: "`mimes("csv")` rejects every CSV file". `extensions` checks only the file name, while PHP's `mimes:csv` also inspects the contents; parse and reject bad rows in the handler |

- **`unique` follows the column's collation**: "A MySQL column with a case-insensitive collation finds `Taylor@example.com` when the row has `taylor@example.com`, while PostgreSQL and SQLite compare text exactly." A PHP app on MySQL that relied on that gets different uniqueness on a PostgreSQL text column; decide how the port compares emails before moving the data. Tested on laravel-rust 0.7.0 on PostgreSQL 18: with a row holding `taylor@example.com`, `unique(User::email)` accepted `Taylor@example.com` (`200`) and rejected `taylor@example.com` (`422`)
- **A `rules()` that reads the request** (the route's model, the user) becomes `#[validate(authenticated, rules = Self::rules)]` (or with `anyone` or `authorize(..)`) and an `async fn rules(&self, request: &Request, rules: Rules) -> laravel::Result<Rules>` in the struct's `impl` (0.4.0)
- **Precognition**: PHP's `HandlePrecognitiveRequests` middleware is `.precognitive()` on the route or group (0.4.0). A request with the `Precognition: true` header runs the route's middleware, the authorization and the rules, then stops before the handler: "If the fields pass, Laravel responds with an empty `204 No Content` response; if they fail, it returns a `422` JSON response". Inertia's `useForm` sends these requests itself
- **`prepareForValidation`**: none. Use `#[transform(lowercase)]` on a field, or middleware with `request.transform_input`
- **`messages()`**: chain `.message("..")` on a rule, or set `label = ".."`

## Incorrect

```rust
// ❌ PHP shapes: Option for a PATCH field, and any signed-in user may submit
#[laravel::input]
#[validate(authenticated)]
pub struct UpdatePost {
    #[validate(max_length(255))]
    pub title: Option<String>,
    #[validate(max_length(500))]
    pub summary: Option<String>,
}
```

## Correct

```rust
use laravel::validation::Sometimes;

use crate::models::PostPolicy;

// ✅ The policy decides who may submit; Sometimes keeps untouched fields as they are
#[laravel::input]
#[validate(authorize(PostPolicy::update, route("post")))]
pub struct UpdatePost {
    #[validate(required, max_length(255))]
    pub title: Sometimes<String>,
    #[validate(max_length(500))]
    pub summary: Sometimes<Option<String>>,
    #[validate(required, one_of(["draft", "published"]))]
    pub status: String,
}
```

"An `Option` field can't tell a field the request left out from one it sent empty." A field the request leaves out is `Sometimes::Missing`, and "validation skips all of its rules, `required` included".

## Why

- **The same guarantees as PHP, checked earlier**: Who may submit is decided at compile time, and typed `unique`/`exists` columns cannot name a column that does not exist
- **PATCH safety**: `Sometimes<T>` is the port of `sometimes`; `Option<T>` is the port of `nullable`. Mixing them up clears data (see `data-writes`)

Reference: `<docs>/validation.md` (Adding rules from the request, Live validation with Precognition, Contains and distinct) · `<docs>/requests.md` · Internal: `auth-policies`, `data-writes`, `http-handler-arguments`

---

## Read Input Through Typed Extractors, With the Body Last

**Impact: HIGH (Avoids handlers that do not compile, untyped input, and query strings that return 400 instead of a redirect)**

## In Laravel PHP

```php
public function index(Request $request)
{
    $search = $request->query('search');
    $page = (int) $request->query('page', 1);
}

public function store(Request $request, StorePostRequest $form)
{
    $ip = $request->ip();
    $title = $request->input('title');
}
```

## What Changes

- **No input bag**: There is no `$request->input()`, `all()` or `only()`. "define a struct for the fields your handler expects"
- **Body and query string are separate**: `Valid<T>` and `request.parse()` read only the body; `Query<T>` (with `#[laravel::query]`) and `request.query()` read only the query string
- **The body extractor goes last**: "`Valid<T>` and `Request` both read the request's body ... a handler may take only one of them, and it must be the handler's last argument". Use `ValidRequest<T>` when you need both. A handler in the wrong order fails to compile with "this function can't handle requests"
- **Bad query strings**: fields with `Option<T>` or `#[default]` fall back quietly. A required query field that is missing or invalid returns `400 Bad Request` ("a browser receives an HTML error page rather than a redirect")
- **Not Axum's extractors**: Axum's `Form`, `Json` and `Query` skip Laravel's validation errors (see `laravel-rust-audit`, rule `input-laravel-extractors`)

## Incorrect

```rust
use laravel::prelude::*;

#[laravel::query]
pub struct PostFilters {
    pub search: String,
    pub page: u32,
}

// ❌ Every query field required: /posts with no query string returns 400
pub async fn index(Query(filters): Query<PostFilters>) -> String {
    format!("{} {}", filters.search, filters.page)
}
```

Tested on laravel-rust 0.7.0: `GET /posts` with no query string returned `400 Bad Request`.

## Correct

```rust
use laravel::prelude::*;
use laravel::validation::ValidRequest;

#[laravel::query]
pub struct PostFilters {
    #[default]
    pub search: String,
    #[default = 1]
    #[validate(min_value(1))]
    pub page: u32,
}

// ✅ Lenient filters, like $request->query('page', 1)
pub async fn index(Query(filters): Query<PostFilters>) -> String {
    format!("{} {}", filters.search, filters.page)
}

#[laravel::input]
#[validate(authenticated)]
pub struct StorePost {
    #[validate(required, max_length(255))]
    pub title: String,
}

// ✅ Needs the request too: ValidRequest, as the last argument
pub async fn store(input: ValidRequest<StorePost>) -> String {
    let (form, request) = input.into_parts();

    format!("{} from {}", form.title, request.ip())
}
```

## Why

- **Typed input**: The struct is the documentation of what the endpoint accepts, and the compiler checks every use
- **Close to the PHP defaults**: `#[default]` fields behave like `$request->query('page', 1)` when the parameter is missing. A bad `?page=abc` falls back to the default here, while PHP's `(int)` cast gives `0`

Reference: `<docs>/handlers.md` · `<docs>/requests.md` · `<docs>/validation.md` · Internal: `http-form-requests`

---

## Return Redirects, JSON and Errors the Laravel for Rust Way

**Impact: MEDIUM (Avoids error messages that never reach the user, flashes Inertia cannot see, and aborts that do not stop the handler)**

## In Laravel PHP

```php
public function store(StorePostRequest $request)
{
    $post = Post::create($request->validated());

    return response()->json($post, 201);
}

public function show(int $id)
{
    $user = User::findOrFail($id);
    abort_if($user->banned, 404);

    return redirect()->back()->with('status', 'Saved!');
}
```

## What Changes

| Laravel PHP | Laravel for Rust |
|---|---|
| `response()->json($post, 201)` | `Created(post)` (from `laravel::http`); `Json(value)` for `200` |
| `response()->noContent()` | `NoContent` |
| `redirect()->back()->with('status', '..')` | `Redirect::back().with("status", "..")` (web routes only) |
| `redirect()->route('cart.show')->withErrors($errors)` | `redirect!(cart::show).with_errors(errors)` |
| `redirect()->intended('/dashboard')` | `Redirect::intended(dashboard::show, ())`: the fallback is a handler, not a path |
| `abort(404)`, `abort_if($cond, 403)` | `laravel::abort!(404)` (returns), `laravel::abort_if(cond, 403)?` |
| `Model::findOrFail` | `Post::find_or_fail(id)` or `Post::find(id).await?.or_abort(404)?` |
| A custom exception with a status | A `thiserror` type with `#[derive(Status)] #[status(409)]` |

- **`abort!` returns; `abort()` does not**: "The `abort` and `abort_with` functions build an `Error` without returning it"
- **500 messages are hidden**: an `Error::msg("..")` shows "Server Error" in production. To show a message to the client, use `laravel::abort_with(503, "..")`
- **Inertia does not see `with()`**: "An Inertia page can read a value from `Redirect::with` only if you pass it as a prop". Use `inertia::flash("toast", ..)` for Inertia pages

## Incorrect

```rust
use laravel::prelude::*;

use crate::models::User;

// ❌ abort() builds an error and drops it: a banned user is still returned
pub async fn show(Params(id): Params<i64>) -> laravel::Result<Json<User>> {
    let user = User::find_or_fail(id).await?;

    if user.banned {
        let _ = laravel::abort(404);
    }

    Ok(Json(user))
}
```

Tested on laravel-rust 0.7.0: the banned user's page returned `200`; with the version below it returned `404`.

## Correct

```rust
use laravel::prelude::*;
use serde::Serialize;

use crate::models::User;

// ✅ abort! returns from the handler, like PHP's abort()
pub async fn show(Params(id): Params<i64>) -> laravel::Result<Json<PublicUser>> {
    let user = User::find_or_fail(id).await?;

    if user.banned {
        laravel::abort!(404);
    }

    Ok(Json(PublicUser { id: user.id, name: user.name }))
}

// ✅ Only the fields this endpoint shows; Json(user) would send every column without #[serde(skip)], email included
#[derive(Serialize)]
pub struct PublicUser {
    pub id: u64,
    pub name: String,
}
```

## Why

- **The macro is the PHP behaviour**: `abort!` stops the handler and renders the error page or JSON, as `abort()` does in PHP
- **Errors carry their own status**: a `#[derive(Status)]` error returned with `?` becomes the right response without a central handler

Reference: `<docs>/responses.md` · `<docs>/errors.md` · `<docs>/inertia.md` (Flash data) · Internal: `view-inertia`

---

## Write Middleware as Functions, and Keep Sessions on Web Routes

**Impact: MEDIUM (Avoids middleware that cannot see the user or the form, and session calls that fail on API routes)**

## In Laravel PHP

```php
class EnsureUserIsSignedIn
{
    public function handle(Request $request, Closure $next): Response
    {
        if (! $request->user()) {
            abort(403);
        }

        return $next($request);
    }
}

// bootstrap/app.php
$middleware->alias(['signed-in' => EnsureUserIsSignedIn::class]);
```

## What Changes

- **A function, not a class**: `#[middleware] pub async fn ..(request: Request, next: Next) -> laravel::Result<Response>`, from `laravel::http`. Extractors such as `Auth<User>`, `Inject<T>` or `Section<T>` go **before** `request`; route parameters such as a required role (`.middleware(ensure_role(Role::Admin))`) go **after** `next`
- **No aliases**: refer to middleware by name or type: `.middleware(only_signed_in)`. Groups are `MiddlewareGroup::new().with(a).with(b)`
- **Global middleware is different**: "`without_middleware` can't exclude a global middleware", and global middleware "can't see the session or the logged-in user". Add middleware that needs them to the `web` group or the route
- **Form input is not loaded yet**: middleware "won't see the fields of a form or JSON body at first"; call `load_input` first
- **Sessions only on web routes**: "Taking `Session` on a route that doesn't run `StartSession`, like an `api` route, fails the request with a server error". The default `SESSION_DRIVER` is `cookie`, limited to 4 KB
- **Cookies outside the web group are not encrypted**

## Incorrect

```rust
use laravel::http::{Next, Request, Response, middleware};

// ❌ Reads the signed-in user from a global middleware: it is never there
#[middleware]
pub async fn only_signed_in(request: Request, next: Next) -> laravel::Result<Response> {
    if !request.authenticated().await? {
        laravel::abort!(403);
    }

    Ok(next.run(request).await)
}
```

Registered with `middleware.append(only_signed_in)` in `src/app.rs`, this runs before the session starts, so every request looks like a guest. Tested on laravel-rust 0.7.0 with a real session login: a global middleware saw no user, and the same middleware in the `web` group saw the user. A test using `acting_as` hides this, because `acting_as` puts the user on the request directly, without the session.

## Correct

```rust
use laravel::http::{Next, Request, Response, middleware};

// ✅ The same function, attached to a web route or group, runs after StartSession
#[middleware]
pub async fn only_signed_in(request: Request, next: Next) -> laravel::Result<Response> {
    if !request.authenticated().await? {
        laravel::abort!(403);
    }

    Ok(next.run(request).await)
}
```

Attach it with `route.middleware(only_signed_in).group(..)` in `src/routes/web.rs`, or `middleware.web(|web| web.append(only_signed_in))` in `src/app.rs`.

## Why

- **The order is the PHP order**: In PHP, `auth` runs inside the `web` group too; global middleware never had the session there either, but PHP apps often register everything as route middleware by alias
- **No string lookups**: Middleware are referenced by Rust name, so a typo is a compile error

Reference: `<docs>/middleware.md` · `<docs>/session.md` · `<docs>/cookies.md` · `<docs>/requests.md` (Input in middleware) · Internal: `auth-guards-and-login`

---

## Port the Auth Facade to Auth, Authenticated and Marked Pages

**Impact: HIGH (Avoids login code that expects a boolean, guards that cannot exist, and guest redirects that go nowhere)**

## In Laravel PHP

```php
public function store(LoginRequest $request)
{
    if (! Auth::attempt($request->only('email', 'password'), $request->boolean('remember'))) {
        return back()->withErrors(['email' => 'These credentials do not match our records.']);
    }

    $request->session()->regenerate();

    return redirect()->intended(route('dashboard'));
}

// config/auth.php: guards 'web' and 'admin', providers 'users' and 'admins'
```

## What Changes

- **No facade**: take `Auth<User>` as a handler argument. `Authenticated<User>` for routes that require a user; `Option<Authenticated<User>>` ("`None` for guests", new in 0.4.0) or `Auth<User>` (then `auth.user().await?`) when guests are allowed
- **A failed `attempt` is an error, not `false`**: "When the email or password is wrong, `attempt` returns a validation error. The browser goes back to the form with "These credentials do not match our records." on the `email` field, and a JSON client gets a `422`." On success it "regenerates the session ID", so no manual `regenerate()`
- **One session guard**: "An application registers a single session guard for one user type." An admin guard becomes a role on `User`, checked in policies (`auth-policies`). Token APIs use the built-in personal access tokens (`auth-api-tokens`)
- **Pages are marked, not named**: guest redirects and links in reset and verification emails find their routes through `#[laravel::auth::page(login)]`, `(home)`, `(reset_password)`, `(verification_notice)`, `(verify_email)`, and since 0.6.0 `(two_factor_challenge)` and `(confirm_password)`
- **Logout is one call**: PHP's `Auth::logout(); $request->session()->invalidate(); $request->session()->regenerateToken();` is `auth.logout().await?`, which "clears the session, regenerates the session ID and CSRF token, and invalidates the user's "remember me" cookies across all devices". PHP's `Auth::logoutCurrentDevice()` is `auth.logout_current_device()`, which keeps the other devices' cookies, and `Auth::logoutOtherDevices($password)` is `auth.logout_other_devices(&password)`
- **Remember me**: `attempt(..).remember(bool)` as in PHP. PHP's `setRememberDuration` is `.remember_for(30.days())` on the session guard in `src/app.rs`: `auth.session::<model::Users<User>>().remember_for(30.days())`
- **Auth events**: PHP's `Illuminate\Auth\Events` have counterparts in `laravel::auth::events`: `Login` is `LoggedIn<User>`, `Failed` is `LoginFailed<User>`, `Lockout` is `LoginThrottled`, `Logout` is `LoggedOut<User>`, and `Registered`, `PasswordReset` and `Verified` (`EmailVerified<User>`) exist too. Listen with `#[listener]` as for any event. A request guard does not fire them, and neither does `acting_as` in a test
- **Middleware**: `auth` is `Authenticate`, `guest` is `RedirectIfAuthenticated`, `verified` is `RequireVerifiedEmail`, all from `laravel::auth`
- **No Breeze or Fortify package**: you write the login, registration and logout handlers. Laravel's official `laravel-rust-flux-react` starter has working ones to copy from. Fortify's two-factor authentication and `password.confirm` map to built-ins (`auth-two-factor-and-password-confirmation`)
- **Throttling is built in (0.6.0)**: Breeze's `LoginRequest` throttling (five tries, then a `Lockout` event and a validation error) needs no port: "`attempt` and `validate` allow five attempts per minute for each login from the same client network", and a throttled try fires `LoginThrottled`. "Laravel counts attempts by IPv4 address or IPv6 `/64` network", where PHP's `throttleKey()` used the full IP, so a client cannot reset the count by moving to another address in its IPv6 `/64`. "Once the user reaches the limit, Laravel sends them back to the form with a message on the login field telling them how many seconds to wait. JSON clients receive the same message with a `429` status", where PHP's `ensureIsNotRateLimited` gave JSON a `422`. Chain `.throttle(Limit::per_minute(n))` only to change the limit. A port written for 0.5.0 or earlier that counts attempts itself: "If you count attempts yourself with `rate_limit::attempt`, remove that code."

## Incorrect

```rust
use laravel::auth::Auth;
use laravel::hash::Password;
use laravel::prelude::*;

use crate::models::User;

#[laravel::input]
#[validate(anyone)]
pub struct Login {
    #[transform(lowercase)]
    #[validate(required, email)]
    pub email: String,
    #[validate(required)]
    pub password: Password,
}

// ❌ PHP's `if (! Auth::attempt(..))` ported literally: the error branch never runs as intended
pub async fn login(auth: Auth<User>, form: Valid<Login>) -> laravel::Result<Redirect> {
    if auth.attempt(&form.email, &form.password).await.is_err() {
        return Ok(Redirect::back());
    }

    Ok(Redirect::to("/dashboard"))
}
```

`is_err()` throws away the validation error, so the user lands back on the form with no message about the wrong password. Tested on laravel-rust 0.7.0: a wrong password redirected back with no errors; the version below redirected back with an error on `email`, and a JSON request got `422`.

## Correct

```rust
use laravel::auth::Auth;
use laravel::hash::Password;
use laravel::prelude::*;

use crate::http::handlers::dashboard;
use crate::models::User;

#[laravel::input]
#[validate(anyone)]
pub struct Login {
    #[transform(lowercase)]
    #[validate(required, email)]
    pub email: String,
    #[validate(required)]
    pub password: Password,
    #[serde(default)]
    pub remember: bool,
}

#[laravel::auth::page(login)]
pub async fn show_login() -> &'static str {
    "login form"
}

// ✅ `?` returns attempt's validation error: the form gets the message, JSON gets 422.
// The built-in limit allows 5 tries per email and network, then one more every 12 seconds.
// remember() and Redirect::intended keep PHP's "remember me" and intended URL
pub async fn login(auth: Auth<User>, form: Valid<Login>) -> laravel::Result<Redirect> {
    auth.attempt(&form.email, &form.password)
        .remember(form.remember)
        .await?;

    Ok(Redirect::intended(dashboard::show, ()))
}
```

The fallback is a handler that has a route (here `dashboard::show` for `/dashboard`). A handler with no route makes the redirect fail with a `500` whenever the session holds no intended URL, which is the usual case for a login started from the login page. The count lives in the default cache store, so set a shared store (`database` or `redis`) when more than one process serves logins. Tested on laravel-rust 0.7.0: with an unrouted fallback handler, login returned `500`; with the routed one, it redirected to `/dashboard`. A sixth try sent right after five wrong passwords redirected back with an error on `email` that gave the seconds to wait (a JSON request got `429`), even when that sixth try used the right password; 13 seconds later one more try was checked, and the next was blocked again; after a successful login, five more wrong passwords were allowed again. After five wrong passwords from addresses in one IPv6 `/64`, a try from another address in that `/64` was blocked, while one from another `/64` and one from an IPv4 address were checked.

## Why

- **The framework already does the PHP branch**: the error message, the redirect back, the session regeneration and the lockout all happen inside `attempt`
- **`Password` keeps the plain text out of logs**, and rejects passwords too long to hash

Reference: `<docs>/authentication.md` (Throttling login attempts, Logging out other devices, Events) · `<docs>/upgrade.md` (v0.6.0) · `<docs>/hashing.md` (Password fields) · Internal: `auth-policies`, `auth-api-tokens`, `auth-two-factor-and-password-confirmation`, `http-middleware-session`

---

## Port Fortify's Two-Factor Login and password.confirm to the Built-In Flows

**Impact: HIGH (Stops custom logins that skip the second factor, users whose Fortify two-factor setup silently stops applying, and security settings open to any holder of a session)**

## In Laravel PHP

```php
// app/Providers/FortifyServiceProvider.php: Fortify still asks for the code after this
Fortify::authenticateUsing(function (Request $request) {
    $user = User::where('email', $request->email)->first();

    if ($user && ! $user->banned && Hash::check($request->password, $user->password)) {
        return $user;
    }
});

// app/Models/User.php: two_factor_secret, two_factor_recovery_codes, two_factor_confirmed_at
class User extends Authenticatable
{
    use TwoFactorAuthenticatable;
}

// routes/web.php
Route::delete('/settings/two-factor', [TwoFactorController::class, 'destroy'])
    ->middleware(['auth', 'password.confirm']);
```

## What Changes

| Laravel PHP (Fortify) | Laravel for Rust |
|---|---|
| `TwoFactorAuthenticatable` and its three columns | one nullable `two_factor` text column and a `#[serde(skip)] pub two_factor: Option<Encrypted<TwoFactorCredentials>>` field |
| Fortify's login pipeline sending enrolled users to the challenge | `auth.attempt(..)` does it: a form goes to the page marked `#[laravel::auth::page(two_factor_challenge)]`, JSON gets `{"two_factor": true}` |
| `TwoFactorAuthenticatedSessionController` | a handler that calls `two_factor.challenge(&form.code)` with `TwoFactor<User>` |
| `Fortify::authenticateUsing(...)` | `auth.validate(..)`, your own checks, then `auth.login(&user).with_two_factor()` |
| Enable, confirm, recovery codes, disable | `two_factor.enable()`, `pending()`, `confirm(&code)`, `regenerate_recovery_codes()`, `disable()` |
| The `password.confirm` middleware (`password_timeout`, three hours) | `RequirePassword::default()` (three hours), or `RequirePassword::within(15.minutes())` |
| `ConfirmablePasswordController` | a page marked `#[laravel::auth::page(confirm_password)]` and a handler that calls `auth.confirm_password(&password)` |
| `Auth::logoutOtherDevices($password)` | `auth.logout_other_devices(&password)` |

- **Built in since 0.6.0**: the two-factor guide covers the column, the challenge page and the settings routes. The login handler from `auth-guards-and-login` stays the same, because `attempt` asks for the code itself
- **A custom login skips the code unless you ask for it**: Fortify applied its two-factor step after `authenticateUsing`. Here "Calling `login` directly signs the user in immediately." Use `auth.login(&user).with_two_factor().await?` in a login of your own and after a password reset. A mobile login that issues a token has no session, so it calls `two_factor.verify(&user, code)` before `PersonalAccessToken::create`, as the API guide shows (`auth-api-tokens`)
- **Fortify's secrets do not carry over**: Laravel for Rust reads only its own `two_factor` column, and the docs have no import from Fortify's columns. A user who confirmed two-factor authentication in the PHP app has `has_two_factor()` false after the port and signs in with the password alone. Before the switch, list them (`two_factor_confirmed_at` is not null), tell them, and ask them to set it up again; decide what to do for accounts that must not be reachable with a password alone until they have
- **The user type needs a challenge page**: once `User` has the `two_factor` field, an app without a page marked `two_factor_challenge` refuses requests and names the missing page. Codes have their own limit: "Laravel limits each account to five code attempts per minute, even if the user starts a new login"
- **`RequirePassword` is `password.confirm`**: a user who has not confirmed recently is redirected to the `confirm_password` page, and JSON requests get `423`. Keep the confirmation routes outside the protected group. `confirm_password` does not count wrong passwords, so give its `POST` route a limit, as the docs do with `Throttle::per_minute(5)`. In tests, `.acting_as(&user).password_confirmed()` skips the form
- **Protect the two-factor settings**: put the settings routes behind `RequirePassword`; `two_factor.disable()` asks for nothing itself

## Incorrect

```rust
use laravel::auth::Auth;
use laravel::hash::Password;
use laravel::prelude::*;
use laravel::validation::invalid;

use crate::http::handlers::dashboard;
use crate::models::User;

#[laravel::input]
#[validate(anyone)]
pub struct Login {
    #[transform(lowercase)]
    #[validate(required, email)]
    pub email: String,
    #[validate(required)]
    pub password: Password,
}

// ❌ Ports Fortify::authenticateUsing, then signs the user in at once: no code is asked for
pub async fn login(auth: Auth<User>, form: Valid<Login>) -> laravel::Result<Redirect> {
    let Some(user) = auth.validate(&form.email, &form.password).await? else {
        invalid!(email => "These credentials do not match our records.");
    };
    if user.banned {
        invalid!(email => "These credentials do not match our records.");
    }
    auth.login(&user).await?;

    Ok(Redirect::intended(dashboard::show, ()))
}
```

Tested on laravel-rust 0.7.0: for a user with two-factor authentication, this login redirected to `/dashboard` and the session was signed in with the password alone.

## Correct

```rust
use laravel::auth::Auth;
use laravel::hash::Password;
use laravel::prelude::*;
use laravel::validation::invalid;

use crate::http::handlers::dashboard;
use crate::models::User;

#[laravel::input]
#[validate(anyone)]
pub struct Login {
    #[transform(lowercase)]
    #[validate(required, email)]
    pub email: String,
    #[validate(required)]
    pub password: Password,
}

// ✅ Same checks; an enrolled user is sent to the challenge page and stays a guest
pub async fn login(auth: Auth<User>, form: Valid<Login>) -> laravel::Result<Redirect> {
    let Some(user) = auth.validate(&form.email, &form.password).await? else {
        invalid!(email => "These credentials do not match our records.");
    };
    if user.banned {
        invalid!(email => "These credentials do not match our records.");
    }
    auth.login(&user).with_two_factor().await?;

    Ok(Redirect::intended(dashboard::show, ()))
}
```

And the settings routes, with the confirmation form outside the protected group:

```rust
use laravel::auth::{Authenticate, RequirePassword};
use laravel::http::middleware::Throttle;
use laravel::prelude::*;

use crate::http::handlers::{password, two_factor};

// ✅ password.confirm becomes RequirePassword; the confirm form has its own limit
pub fn routes(route: &mut Router) {
    route.middleware(Authenticate).group(|route| {
        route.get("/confirm-password", password::show);
        route
            .post("/confirm-password", password::confirm)
            .middleware(Throttle::per_minute(5).bucket("confirm-password"));

        route.middleware(RequirePassword::default()).group(|route| {
            route.get("/settings/two-factor", two_factor::show);
            route.post("/settings/two-factor", two_factor::enable);
            route.post("/settings/two-factor/confirm", two_factor::confirm);
            route.delete("/settings/two-factor", two_factor::disable);
        });
    });
}
```

Tested on laravel-rust 0.7.0: with this login, a form post redirected to `/two-factor-challenge` and the session stayed a guest, a JSON post got `{"two_factor": true}`, a wrong code got `422` and the current code signed the user in; a user without two-factor authentication was signed in at once, and a banned user got `422` and stayed a guest. With the `two_factor` field and no `two_factor_challenge` page, the first request failed and named the missing page. Behind `RequirePassword`, a JSON `DELETE /settings/two-factor` got `423` and left two-factor authentication on, and after `password_confirmed()` it turned it off. With the throttle, the sixth wrong password to `/confirm-password` in a minute got `429`. Converting Fortify's columns was not tested: the docs describe no way to do it.

## Why

- **The second factor stays on every way in**: password login, a custom login, a reset and a mobile token
- **A stolen session cannot turn it off** without the password

Reference: `<docs>/two-factor-authentication.md` (Challenging users at login, Managing two-factor authentication, Testing) · `<docs>/authentication.md` (Password confirmation, Handling a failed login yourself, Logging out other devices) · `<docs>/passwords.md` (Logging the user in after a reset) · `<docs>/api-authentication.md` (Authenticating mobile apps) · Internal: `auth-guards-and-login`, `auth-api-tokens`, `auth-passwords-verification`, `laravel-rust-audit` (rule auth-two-factor-and-password-confirmation)

---

## Replace Sanctum With the Built-In Personal Access Tokens

**Impact: HIGH (Avoids token APIs whose abilities are never checked, hand-rolled token guards, and Sanctum tokens that stop working without warning)**

## In Laravel PHP

```php
// routes/api.php
Route::middleware('auth:sanctum')->group(function () {
    Route::get('/orders', [OrderController::class, 'index'])->middleware('abilities:orders:read');
    Route::post('/orders', [OrderController::class, 'store'])->middleware('ability:orders:create,orders:admin');
});

$token = $user->createToken('cli', ['orders:read'], now()->addDays(30))->plainTextToken;
$request->user()->currentAccessToken()->delete();
```

## What Changes

Since 0.6.0 Laravel for Rust has personal access tokens built in. Enable them with `auth.tokens()` in the `with_auth` closure and create their table with a migration that holds one line, `laravel::auth::tokens_table!();`.

| Laravel PHP (Sanctum) | Laravel for Rust |
|---|---|
| `HasApiTokens`, `auth:sanctum` | `auth.tokens()` in `src/app.rs`, then the same `Authenticate` middleware on `api` routes |
| `$user->createToken($name, $abilities, $expiresAt)` | `PersonalAccessToken::create(&user, name).scopes([..]).expires_in(30.days()).await?`, then `token.plain_text()` |
| Abilities, `['*']` by default | Scopes: "By default, a personal access token is granted every scope." |
| `abilities:..` middleware (all) / `ability:..` (any) | `RequireScopes::all([..])` / `RequireScopes::any([..])` on the route |
| `$user->tokenCan('orders:create')` | `user.token_can("orders:create")`, or `auth.token_can(..)` |
| `$request->user()->currentAccessToken()->delete()` | `auth.token().await?.or_abort(401)?.revoke().await?` |
| `$user->tokens()->delete()`, `$user->tokens` | `PersonalAccessToken::revoke_all(&user)`, `PersonalAccessToken::of(&user)` |
| `sanctum:prune-expired` | `laravel auth:prune-tokens` |
| Sanctum's stateful SPA mode, `$middleware->statefulApi()` | `middleware.stateful_api()` |
| `Sanctum::actingAs($user, ['orders:read'])` | `.acting_as(&user).with_scopes(["orders:read"])` |

- **Scopes are checked only where you check them**: porting `auth:sanctum` to `Authenticate` and dropping the `abilities` middleware, because Sanctum is gone, lets a read-only token do everything its user can. Put `RequireScopes` on every route a scope protects. `token_can` alone is not enough in a policy: "For requests authenticated by a browser session, `user.token_can(...)` always returns `true`", as Sanctum's `tokenCan` does for a session, so keep the ownership check beside it
- **Existing Sanctum tokens stop working**: the token format and the table differ (Sanctum's `tokenable_type`/`tokenable_id` and `abilities` against `user_id` and `scopes`), so plan for clients to create new tokens after the switch
- **Create tokens from a browser session**: the docs register the create route "in `src/routes/web.rs` so creating a token requires a browser session". Put `RequirePassword::default()` on that route too (the `password.confirm` port in `auth-two-factor-and-password-confirmation`), so a stolen session cookie cannot mint a token that outlives a password reset. A mobile app that signs in with email and password uses `auth.validate` and `TwoFactor::verify` before `PersonalAccessToken::create` (`auth-two-factor-and-password-confirmation`); `validate` is limited to five tries a minute by default
- **Password changes leave tokens alone**: "Tokens work until you revoke them, even if the user changes or resets their password", as with Sanctum. If the PHP app deleted tokens on a password reset, port that as `PersonalAccessToken::revoke_all(&user)`
- **A request guard is still possible**: a port made before 0.6.0 may have its own `RequestGuard` over a hashed `api_token` column. The built-in tokens replace it; keep a guard only for a token format of your own

## Incorrect

```rust
use laravel::auth::Authenticate;
use laravel::prelude::*;

use crate::http::handlers::orders;

// ❌ auth:sanctum became Authenticate, and the abilities middleware was dropped
pub fn routes(route: &mut Router) {
    route.middleware(Authenticate).group(|route| {
        route.get("/orders", orders::index);
        route.post("/orders", orders::store);
    });
}
```

Tested on laravel-rust 0.7.0: a token created with `.scopes(["orders:read"])` created an order (`201`). A Sanctum-format token (`1|` followed by 40 letters) got `401`.

## Correct

```rust
use laravel::auth::{Authenticate, RequireScopes};
use laravel::prelude::*;

use crate::http::handlers::orders;

// ✅ Each route names the scopes a token needs, as Sanctum's abilities middleware did
pub fn routes(route: &mut Router) {
    route.middleware(Authenticate).group(|route| {
        route
            .get("/orders", orders::index)
            .middleware(RequireScopes::all(["orders:read"]));
        route
            .post("/orders", orders::store)
            .middleware(RequireScopes::any(["orders:create", "orders:admin"]));
    });
}
```

Tested on laravel-rust 0.7.0: the `orders:read` token listed orders (`200`) and got `403` with `WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:create orders:admin"` on `POST`; a token created without `.scopes(..)` created an order (`201`); a test user with `.with_scopes(["orders:read"])` got `403` on `POST`. After a password reset the token still worked, and after `auth.token()` was revoked it got `401`.

## Why

- **The framework stores and checks the token**: a SHA-256 hash in one table, with expiry, revocation and `last_used_at`
- **Scopes stay visible in the route file**, where a review finds a missing one

Reference: `<docs>/api-authentication.md` (Getting started, Issuing tokens, Token scopes, Token expiration, Checking scopes, Revoking tokens, Pruning expired tokens, Logging out, Authenticating single-page apps, Testing) · `<docs>/upgrade.md` (v0.6.0) · Internal: `auth-guards-and-login`, `auth-two-factor-and-password-confirmation`, `laravel-rust-audit` (rule auth-personal-access-tokens)

---

## Port Gates and Policies to Policy Methods You Pass by Name

**Impact: HIGH (Avoids a search for Gate and @can, and authorization that never runs because nothing maps a model to its policy)**

## In Laravel PHP

```php
// AppServiceProvider::boot
Gate::define('view-dashboard', fn (User $user) => $user->is_admin);

class PostPolicy
{
    public function before(User $user): ?bool
    {
        return $user->is_admin ? true : null;
    }

    public function update(User $user, Post $post): bool
    {
        return $user->id === $post->user_id;
    }
}

Gate::authorize('update', $post);         // controller (Laravel 11+)
@can('update', $post) ... @endcan        // Blade
```

## What Changes

- **A policy is an `impl` with `#[policy]`**, usually in the model's file. "Because you pass the policy method itself when checking an ability, misspelled names or mismatched model types are caught at compile time." There is no discovery from model to policy
- **Checking**: `Gate::authorize('update', $post)` becomes `user.authorize(PostPolicy::update, &post).await?` (`403` on failure), `user.can(..)` for a `bool`, or `#[validate(authorize(PostPolicy::update, route("post")))]` on an input struct
- **`Gate::define` becomes a policy ability without a record**: `fn view_dashboard(user: &User) -> bool`, checked with `user.authorize(AdminPolicy::view_dashboard, ()).await?`
- **`before`**: `fn before(user: &User) -> Option<bool>`, optionally with `ability: &str`. It is skipped for guests
- **Guests**: an ability that accepts `Option<&User>`
- **Denials**: return `Access::deny("..")` for a message, or `Access::deny_as_not_found()` for a `404`
- **No `@can`**: "evaluate the abilities in your handler" and pass the booleans to the view or as Inertia props. A hidden button does not protect the route; the handler must still authorize

## Incorrect

```rust
use laravel::inertia::{self, Page, props};
use laravel::prelude::*;

use crate::models::{Post, User};

// ❌ The PHP Blade check moved to the page only: the route itself is open
pub async fn edit(Authenticated(user): Authenticated<User>, post: Post) -> Page {
    let can_update = user.id == post.user_id;

    inertia::render("Posts/Edit", props! { post, can_update })
}
```

## Correct

```rust
use laravel::inertia::{self, Page, props};
use laravel::prelude::*;
use serde::Serialize;

use crate::models::{Post, PostPolicy, User};

// ✅ Authorize the route, then pass what the page may show
pub async fn edit(Authenticated(user): Authenticated<User>, post: Post) -> laravel::Result<Page> {
    user.authorize(PostPolicy::update, &post).await?;

    let can_delete = user.can(PostPolicy::delete, &post).await?;
    let post = PostForm { id: post.id, title: post.title, body: post.body };

    Ok(inertia::render("Posts/Edit", props! { post, can_delete }))
}

// ✅ The fields the form uses, not every column of the post
#[derive(Serialize)]
pub struct PostForm {
    pub id: i64,
    pub title: String,
    pub body: String,
}
```

## Why

- **The compiler checks the ability**: a renamed policy method breaks every call site at compile time, instead of a string that silently denies
- **One place decides**: the policy is called from the handler or the input struct, and the page only displays the result

Reference: `<docs>/authorization.md` · `<docs>/validation.md` (Authorizing the request) · Internal: `http-form-requests`, `port-missing-features`

---

## Port Password Resets, Hashing and Email Verification

**Impact: HIGH (Avoids reset emails that never send, double-hashed passwords, and a verified middleware that lets everyone in)**

## In Laravel PHP

```php
$status = Password::sendResetLink($request->only('email'));

User::create(['email' => $email, 'password' => Hash::make($request->password)]);

class User extends Authenticatable implements MustVerifyEmail {}
Route::middleware(['auth', 'verified'])->group(/* ... */);
```

## What Changes

- **Resets**: the `Passwords<User>` extractor: `passwords.send_reset_link(&email)` and `passwords.reset(&email, &token, &password)`. "Reset emails are queued", so a queue worker must run, and tokens live in the default cache store, which must not be `memory` on more than one server. `reset` "doesn't log the user in". To sign the user in after a reset, as Breeze and Fortify apps often do with `Auth::login($user)`, call `auth.login(&user).with_two_factor().await?` so a user with two-factor authentication still enters a code (`auth-two-factor-and-password-confirmation`)
- **Recipients**: mail to a user needs `impl From<&User> for Address` in `src/models/user.rs`
- **Hashing is automatic on write**: `create!` and `update!` hash the plain text you pass to a `PasswordHash` field (`Password`, `&str`, `String`). PHP's `Hash::make` returns a string, so a port that passes `hash::make(..)` on as a string hashes it twice. Passing the `PasswordHash` itself is not rehashed, but it is redundant. Declare form fields as `laravel::hash::Password`. `hash::make` and `hash::check` are async
- **Verification needs the derive**: `#[derive(Authenticatable, MustVerifyEmail)]`. "If `User` doesn't derive `MustVerifyEmail`, `RequireVerifiedEmail` allows every logged-in user through." With the derive, the app also needs handlers marked `#[laravel::auth::page(verification_notice)]` and `(verify_email)`, or it refuses to start. PHP sends the first link from a listener on the `Registered` event; here no listener does: call `verification.send_link(&user)` (the `EmailVerification<User>` extractor) in the sign-up handler. Dispatching `laravel::auth::events::Registered` (0.4.0) runs only your own listeners
- **Changing the email**: clear `email_verified_at` in the same update and send a new link. As in PHP, `verify` checks the link against the user it loaded, then writes `email_verified_at` by ID alone (read in the 0.7.0 source), so an email change that commits between those two steps leaves the new address marked verified, and clearing it after `verify` returns is too late. Where that matters, lock the user's row in both handlers. Open each transaction on the connection the `User` model uses (for a model with its own `connection`, `db::connection("..")?.transaction(..)`: only queries on the transaction's connection join it). To change the email, inside that transaction (`db::transaction` when `User` uses the default connection) load the user again with `User::query().lock_for_update().find_or_fail(user.id)` and `update!` that copy: it holds any verification made since the request loaded the user, so one update writes the new email and `NULL` together. To verify, mark the `verify_email` handler yourself instead of calling `verify`: check the link with `laravel::abort_unless(request.has_valid_signature(), 403)?` and its `{id}` against the logged-in user, then in the same kind of transaction load `let mut row = User::query().lock_for_update().find_or_fail(user.id).await?` and compare `{hash}` with the hex SHA-1 of `row.email` in Rust (`cargo add sha1 hex`), which is byte-exact whatever the column's collation. Answer `403` when they differ; otherwise, if the row is unverified, `update!(row { email_verified_at: laravel::now() })`. Model updates keep the `updating` hook and `Updated<User>` event that `verify` runs; `verify` also dispatches `EmailVerified<User>` (0.4.0), so dispatch it yourself after the update if a listener needs it. SQLite has no row locks; the docs suggest retrying contested transactions with `db::transaction_with_attempts`. Tested on laravel-rust 0.7.0 with PostgreSQL 18 (in the `laravel-rust-audit` lab), one step after another: updating the request's copy of a user verified after it was loaded kept the verification, and the locked reload followed by one update cleared it; after an email change, the old address's link got `403` and the user stayed unverified, as did another user's link; the current link verified the user and dispatched `Updated<User>`. With both transactions run at once (from a test app without `refresh_database`, because a test's own transaction holds its single connection), each locked reload waited until the other transaction committed (about 450 ms, for a 600 ms hold that started 150 ms earlier) and then saw its write: a verification read the new address, and an email change saw the verification and its one update left the new address unverified
- **`$user instanceof MustVerifyEmail`** has no runtime check: the derive decides it at compile time, so a prop like `mustVerifyEmail` becomes a constant

## Incorrect

```rust
use laravel::hash::{self, Password};
use laravel::model::create;
use laravel::prelude::*;

use crate::models::User;

#[laravel::input]
#[validate(anyone)]
pub struct Register {
    #[validate(required, max_length(255))]
    pub name: String,
    #[transform(lowercase)]
    #[validate(required, email, unique(User::email))]
    pub email: String,
    #[validate(required, password, confirmed)]
    pub password: Password,
}

// ❌ PHP's Hash::make ported literally, as a string: create! hashes the hash
pub async fn register(Valid(form): Valid<Register>) -> laravel::Result<Redirect> {
    let hashed = hash::make(&form.password).await?;

    create!(User { name: &form.name, email: &form.email, password: hashed.as_str() }).await?;

    Ok(Redirect::to("/login"))
}
```

Tested on laravel-rust 0.7.0: logging in with the registered password failed after this handler, and succeeded after the version below. Passing `hashed` (the `PasswordHash`) instead of `hashed.as_str()` kept the hash as it is: the stored hash matched the plain password, and login signed in as that user.

## Correct

```rust
use laravel::auth::EmailVerification;
use laravel::hash::Password;
use laravel::model::create;
use laravel::prelude::*;

use crate::models::User;

#[laravel::input]
#[validate(anyone)]
pub struct Register {
    #[validate(required, max_length(255))]
    pub name: String,
    #[transform(lowercase)]
    #[validate(required, email, unique(User::email))]
    pub email: String,
    #[validate(required, password, confirmed)]
    pub password: Password,
}

// ✅ Pass the password; create! hashes it once. Then send the first verification link
pub async fn register(verification: EmailVerification<User>, Valid(form): Valid<Register>) -> laravel::Result<Redirect> {
    let user = create!(User { name: &form.name, email: &form.email, password: &form.password }).await?;

    verification.send_link(&user).await?;

    Ok(Redirect::to("/login"))
}
```

## Why

- **One hash**: a twice-hashed password never matches at login; let `create!` do the hashing
- **Verification that verifies**: the derive is what makes `RequireVerifiedEmail` check `email_verified_at`

Reference: `<docs>/passwords.md` (Logging the user in after a reset) · `<docs>/hashing.md` · `<docs>/verification.md` · `<docs>/authentication.md` (Events) · `<docs>/mail.md` (Recipients) · Internal: `auth-guards-and-login`, `auth-two-factor-and-password-confirmation`, `async-jobs-and-queues`

---

## Replace config(), env() and the Container With Typed Sections and Inject

**Impact: HIGH (Avoids settings read at runtime that the app never validates, and singletons that leak data between requests)**

## In Laravel PHP

```php
// config/services.php
'stripe' => ['key' => env('STRIPE_KEY'), 'timeout' => env('STRIPE_TIMEOUT', 10)],

// AppServiceProvider
$this->app->singleton(Stripe::class, fn () => new Stripe(config('services.stripe.key')));

// Anywhere
$key = config('services.stripe.key');
app(Stripe::class)->charge(2000);
Cache::put('k', 'v'); // a facade
```

## What Changes

- **No string keys**: a config file is a `#[config::section]` function in `src/config/*.rs`; your own settings are a `#[derive(Clone, Section)]` struct with `#[env("STRIPE_KEY", required)]` fields. "a misspelled setting is a compile error"
- **`env()` only in config**: environment variables are read once, at start-up. "When a required variable is missing, or a variable has a value that doesn't make sense ... your application refuses to start and lists every problem." When `APP_ENV` is not set, the app runs as `production`
- **Reading config**: the `Section<Stripe>` extractor in handlers, or `laravel::config().section::<Stripe>()` elsewhere
- **The container**: `.with_services(|app| ..)` in `src/app.rs` with `app.singleton(..)`, `app.instance(..)`, `app.bind(..)`, or `#[singleton]` on a type. Resolve with `Inject<T>` or `laravel::resolve::<T>().await?`. Register `Stripe`, not `Arc<Stripe>`
- **No facades**: module functions and extractors instead (`cache::put`, `mail::to`, `Auth<User>`)
- **The server is always running**: like Octane, not like PHP-FPM. "A singleton serves every request", so it must never hold per-request data; use `#[laravel::once]` for per-request memoization

## Incorrect

```rust
// ❌ PHP's env() at runtime: an unset or mistyped variable is silently replaced by a default, and nothing checks it at start-up
pub async fn store() -> laravel::Result<String> {
    let key = std::env::var("STRIPE_KEY").unwrap_or_default();
    let timeout: u64 = std::env::var("STRIPE_TIMEOUT").ok().and_then(|v| v.parse().ok()).unwrap_or(10);

    Ok(format!("{} {}", key.len(), timeout))
}
```

## Correct

```rust
use laravel::config::Section;
use laravel::time::ExactDuration;

// ✅ Read and checked once at start-up
#[derive(Clone, Section)]
pub struct Stripe {
    #[env("STRIPE_KEY", required)]
    pub key: String,

    #[env("STRIPE_TIMEOUT", seconds, default = 10)]
    pub timeout: ExactDuration,
}

pub async fn store(stripe: Section<Stripe>) -> laravel::Result<String> {
    Ok(format!("{} {:?}", stripe.key.len(), stripe.timeout))
}
```

## Why

- **Fails at deploy, not on a customer's request**: a missing `STRIPE_KEY` stops the app from starting, with every problem listed
- **One typed source**: the struct documents every setting, its variable and its default

Reference: `<docs>/configuration.md` · `<docs>/container.md` · `<docs>/context.md` · Internal: `app-cache-storage-http`, `deploy-release-binary`

---

## Port Cache, Storage and Http Facade Calls, Minding the Defaults

**Impact: HIGH (Avoids failed HTTP calls treated as success, a cache that is not shared between processes, and locks that never release)**

## In Laravel PHP

```php
$titles = Cache::remember('posts:titles', 3600, fn () => Post::pluck('title'));

Cache::tags(['posts'])->flush();

Storage::disk('public')->put('avatars/1.png', $contents);

$response = Http::withToken($token)->retry(3, 100)->post($url, $payload)->throw();
```

## What Changes

- **Cache**: `cache::remember(key, 1.hour(), async || ..)`, `cache::put(key, value, ttl)`, `cache::forget`, `cache::lock(..)`. "Every cached item requires an expiration duration." There are no tags
- **The default cache store is `memory`**: it is per process, so two servers or a web process and a worker do not share it. Rate limits, locks, reset tokens and `queue:restart` all depend on the cache; set `CACHE_STORE=database` or `redis` in production
- **Locks are not released on drop**: "Dropping a lock or panicking does not release it"; call `release`, or use `get(..)` which releases for you
- **Storage**: `storage::put`, `storage::get`, `storage::disk("s3")?`, `.url(..)`, `temporary_url(..)`. The `public` disk is served at `/storage`; there is no `storage:link`. `get` rejects files over 8 MiB; paths with `..` or a leading `/` are rejected
- **HTTP client**: `client::get(url)`, `client::post(url).json(..)`, `.token(..)`, `.retry(3, 100.milliseconds())`. "HTTP error statuses like `404` or `500` still return `Ok(response)`." PHP's `->throw()` is `.ensure_successful()`, which is stricter: it turns "any non-2xx status into `Error::Status`", so a `304` or a redirect the client did not follow is an error too, where PHP threw only on 4xx and 5xx. When those statuses are expected, check `response.status()` first and call `response.ensure_successful()?` after
- **Processes**: `process::run([..])`; "A non-zero exit code returns `Ok(result)` rather than an error", and the default timeout is 60 seconds

## Incorrect

```rust
use laravel::http::client;

// ❌ PHP habit: assume a failed call throws. A 500 from the API returns Ok here
pub async fn sync_order() -> laravel::Result<&'static str> {
    client::post("https://api.example.com/orders").json(serde_json::json!({ "id": 1 })).await?;

    Ok("synced")
}
```

Tested on laravel-rust 0.7.0: with the API faked to answer `500`, this handler returned `200 synced`; the version below returned `500`.

## Correct

```rust
use laravel::http::client;

// ✅ ensure_successful is the port of PHP's ->throw(): any non-2xx status becomes an error
pub async fn sync_order() -> laravel::Result<&'static str> {
    client::post("https://api.example.com/orders")
        .json(serde_json::json!({ "id": 1 }))
        .ensure_successful()
        .await?;

    Ok("synced")
}
```

## Why

- **Failures are visible**: the handler, job or workflow step fails, retries or reports, instead of recording success
- **Shared state is really shared**: a database or Redis cache store makes locks, limits and tokens work across processes

Reference: `<docs>/cache.md` · `<docs>/filesystem.md` · `<docs>/http-client.md` (Error handling) · `<docs>/processes.md` · Internal: `app-config-env-container`, `async-jobs-and-queues`

---

## Port Artisan Commands, Logging and Carbon

**Impact: MEDIUM (Avoids dates printed as literal format letters, times in the wrong zone, and commands that are never discovered)**

## In Laravel PHP

```php
// app/Console/Commands/PublishPost.php
protected $signature = 'posts:publish {id} {--force}';

Log::info('Post published', ['post' => $post->id]);

now()->format('Y-m-d');
now()->addWeek()->diffForHumans();
config('app.timezone'); // 'Asia/Kuala_Lumpur'
```

## What Changes

- **Commands are functions**: `#[command("posts:publish")] pub async fn publish_post(id: i64, #[arg(long)] force: bool, console: &mut Console)`. Arguments and options are typed clap arguments; there is no `$signature` string. The doc comment becomes the description. Like jobs and listeners, they are discovered only in modules Rust compiles
- **`Isolatable` is an attribute** (0.4.0): `#[command("posts:publish", isolatable)]` adds the `--isolated` option, as PHP's `Isolatable` interface does, and `isolated` instead takes the lock on every run. A second run prints `The [posts:publish] command is already running.` and exits `0`. The lock is in the default cache store, and "The default `memory` store only coordinates runs within a single process". PHP's `isolationLockExpiresAt()` is `isolated_for = 10.minutes()` in the attribute (0.6.0), or an `isolated_for` method on a command struct; without it, "the lock expires automatically after one hour"
- **Prompts**: Laravel Prompts' `search()` is `console.search("Which user?", |query: String| async move { .. })` (0.4.0), whose closure returns `Choice` items and which returns the picked value. "Because a search prompt can't define a default value, it fails with `PromptError::NonInteractive`" when the command runs unattended, so take the value as an argument too. Tests answer it with `.expects_search("Which user?", "tay", 1)` on `app.command(..)`
- **Generators**: only `make:migration` exists (the app's `list` command shows every command); write other files by hand, following sibling files
- **Logging is `tracing`**: `tracing::info!(post.id = post.id, "Post published")`. Channels are `stderr`, `stdout` and `daily` (`LOG_CHANNEL=stderr,daily`); "Laravel doesn't write log files unless you enable the `daily` channel". Other destinations need a `tracing` layer
- **Time is Jiff, in UTC**: `laravel::now()` returns a `ZonedDateTime`. "Laravel has no application-wide timezone setting"; convert with `in_tz("Asia/Kuala_Lumpur")` when displaying. Formats use strftime (`%Y-%m-%d`), not PHP's letters; an invalid format panics
- **Read the time through Laravel**: `laravel::now()`, not `ZonedDateTime::now()` or `SystemTime::now()`, so tests can travel

## Incorrect

```rust
use laravel::prelude::*;

// ❌ PHP format letters: these are not strftime directives
pub async fn today() -> String {
    laravel::now().format("Y-m-d").to_string()
}
```

Tested on laravel-rust 0.7.0: this returned the text `Y-m-d`; the version below returned a `YYYY-MM-DD` date.

## Correct

```rust
use laravel::prelude::*;

// ✅ strftime directives, converted to the user's timezone for display
pub async fn today() -> laravel::Result<String> {
    let local = laravel::now().in_tz("Asia/Kuala_Lumpur")?;

    Ok(local.format("%Y-%m-%d").to_string())
}
```

## Why

- **Correct dates**: `%Y-%m-%d` is the strftime form of PHP's `Y-m-d`; without the `%`, the letters are printed as they are
- **UTC everywhere else**: storing and calculating in UTC, and converting only for display, matches what the scheduler and tests use

Reference: `<docs>/console.md` (Isolatable commands, Searching) · `<docs>/logging.md` · `<docs>/time.md` · Internal: `async-events-and-scheduling`, `laravel-rust-audit` (rule background-declare-modules)

---

## Port Jobs to Queueable Structs, and Learn the New Failure Modes

**Impact: HIGH (Avoids jobs that are dropped silently, lost on rename, or never killed by their timeout)**

## In Laravel PHP

```php
class ProcessPodcast implements ShouldQueue, ShouldBeUnique
{
    use Queueable;

    public $tries = 3;
    public $backoff = [10, 60];
    public $timeout = 120;

    public function __construct(public Podcast $podcast) {}

    public function handle(): void { /* ... */ }

    public function failed(Throwable $e): void { /* ... */ }
}

ProcessPodcast::dispatch($podcast)->onQueue('podcasts')->delay(now()->addMinutes(10));
Bus::chain([new A, new B])->dispatch();
```

## What Changes

- **A struct and an impl**: `#[derive(Queueable)] pub struct ProcessPodcast { .. }` and `#[job(queue = "podcasts", tries = 3, backoff = [10.seconds(), 1.minutes()], timeout = 2.minutes())] impl ProcessPodcast { async fn handle(self) -> laravel::Result<()> }`. `failed` is `async fn failed(self, error: &laravel::Error) -> laravel::Result<()>`
- **Dispatch**: `ProcessPodcast { podcast }.dispatch().await?`, with `.on_queue(..)`, `.delay(..)`, `.dispatch_sync()`. Chains and batches: `queue::chain((a, b))`, `queue::batch([..])`; their callbacks are `Queueable` structs, not closures
- **Deleted models drop the job quietly**: "If a model's row no longer exists when the job runs, the worker deletes the job without running it." It is logged at `info` level and reported as `MissingModels` on `JobProcessed`, but nothing reaches `failed_jobs`. Opt out with `fail_when_missing_models`
- **Renaming breaks queued jobs**: the payload stores the type path, so "If you rename or move the struct, jobs already sitting on the queue will fail to resolve". Pin it with `#[job(name = "..")]`
- **Transactions**: jobs dispatched inside `db::transaction` wait for the commit "and discards it if the transaction rolls back". `dispatch_sync` is the exception: "it executes immediately even inside an open database transaction"
- **Timeouts cancel only at `.await`**: blocking code keeps running and stalls the worker; move it to `task::spawn_blocking`. That frees the worker, but it does not stop the work: "Once a blocking closure starts running, it cannot be cancelled mid-flight", so after a timeout it keeps running, and a retry of the job, if it has tries left, can start while it does. Give the blocking call its own deadline, or make its side effects safe to repeat
- **No Horizon**: run `laravel queue:work --queue=high,default --concurrency=4` under systemd or Supervisor, and restart workers on every deploy ("workers keep running the binary they started with")
- **`ShouldBeUnique` is `#[job(unique)]`** (0.4.0): as in PHP, a dispatch while the same job is queued or running is ignored, and "The lock is released automatically once the job finishes or fails permanently." Since 0.5.0, awaiting the dispatch tells you: `Some(JobId)` when it was queued, `None` when it was skipped (`queue::bulk` gives `Vec<Option<JobId>>` and `queue::chain` an `Option<ChainDispatched>`), so code that stores or returns the ID handles `None`. Tested on laravel-rust 0.7.0 with `queue::fake()`: a second dispatch with the same `unique_id` returned `None`, and one for another record returned `Some`. `uniqueId()` becomes a method in the `#[job]` impl that returns any `Display` type, such as `fn unique_id(&self) -> i64 { self.post_id }`, and `$uniqueFor` becomes `#[job(unique_for = 1.hours())]`. The lock is a cache lock, so the web process and every worker need the same shared default store (`database` or `redis`), not `memory`. Jobs in a batch and `dispatch_sync` calls skip the check, and the docs show no counterpart to `ShouldBeUniqueUntilProcessing`. `#[job(debounce_for = ..)]` is the opposite choice: it keeps the **latest** dispatch
- **No `afterResponse`**: `task::background(..)` "starts immediately while your handler returns its response", so it may run before the response is sent, and it is not durable or retried. Dispatch a job when the work must survive a crash

## Incorrect

```rust
use laravel::queue::{Queueable, job};

use crate::models::Post;

// ❌ Ported from PHP: holding the model. If the post is deleted first, the job is dropped: an info log line, no failed job
#[derive(Queueable)]
pub struct NotifySubscribers {
    pub post: Post,
}

#[job]
impl NotifySubscribers {
    pub async fn handle(self) -> laravel::Result<()> {
        tracing::info!(post.id = self.post.id, "notifying subscribers");

        Ok(())
    }
}
```

## Correct

```rust
use laravel::queue::{Queueable, job};

use crate::models::Post;

// ✅ Fail loudly when the post is gone, pin the name, set retries and a timeout
#[derive(Queueable)]
pub struct NotifySubscribers {
    pub post: Post,
}

#[job(name = "notify-subscribers", tries = 3, timeout = 2.minutes(), fail_when_missing_models)]
impl NotifySubscribers {
    pub async fn handle(self) -> laravel::Result<()> {
        tracing::info!(post.id = self.post.id, "notifying subscribers");

        Ok(())
    }

    async fn failed(self, error: &laravel::Error) -> laravel::Result<()> {
        tracing::error!(%error, "notifying subscribers failed");

        Ok(())
    }
}
```

With `fail_when_missing_models`, a missing post fails the job with a `MissingModels` error, but "the failed job's `failed` hook does not run, since the worker can't load the job's models"; `failed` still runs for other errors. Dropping a job for a deleted record is often what you want (the docs' example: no reason to process a deleted podcast). Decide per job, and write the choice down.

## Why

- **Failures you can see**: a failed job lands in `failed_jobs` and `queue:failed`, instead of disappearing
- **Deploys do not orphan jobs**: a pinned name keeps queued payloads resolvable after a refactor

Reference: `<docs>/queues.md` (Unique jobs) · `<docs>/tasks.md` · `<docs>/workflows.md` · Internal: `async-events-and-scheduling`, `deploy-release-binary`

---

## Port Events, Listeners and the Schedule, in UTC

**Impact: HIGH (Avoids scheduled tasks that run at the wrong hour, listeners that never run, and one failing listener stopping the rest)**

## In Laravel PHP

```php
// app/Listeners/SendReceipt.php, discovered automatically
class SendReceipt implements ShouldQueue
{
    public function handle(OrderPlaced $event): void { /* ... */ }
}

OrderPlaced::dispatch($order);

// routes/console.php, with config('app.timezone') = 'Asia/Kuala_Lumpur'
Schedule::command('reports:send')->dailyAt('08:00')->withoutOverlapping()->onOneServer();
```

## What Changes

- **Events and listeners**: `#[derive(Event)] pub struct OrderPlaced { .. }` and `#[listener] pub async fn send_receipt(event: Event<OrderPlaced>) -> laravel::Result<()>`. Dispatch with `OrderPlaced { .. }.dispatch().await?`
- **Discovery needs a `mod` line**: listeners are found only "as long as `src/lib.rs` declares the module" (see `laravel-rust-audit`, rule `background-declare-modules`). As in PHP, `laravel event:list` lists the registered listeners under each event, in the order they run (0.4.0)
- **Queued listeners**: `#[listener(queued)]`, and "the event must also derive `Queueable`"
- **A failing listener stops the others**: "If a listener returns an error, any remaining listeners are skipped and `dispatch` returns that error"
- **The schedule is a function**: `#[schedule::tasks] fn schedule(schedule: &mut Schedule)` in `src/console/mod.rs`, with snake_case frequencies (`daily_at`, `every_five_minutes`, `weekly_on`), `.without_overlapping()` and `.on_one_runner()` (PHP's `onOneServer`)
- **UTC only**: "all frequencies are evaluated in UTC", and there is no app timezone. Convert local times by hand
- **Concurrent**: "Due tasks run concurrently"; mark a task `.blocking()` when order matters
- **Locks need a shared cache**: `without_overlapping` and `on_one_runner` cannot coordinate with the default `memory` store; closures using them need a `name`
- **Cron**: `* * * * * cd /path && ./your-app schedule:run`; locally `laravel schedule:work`. `laravel schedule:list` shows each task's cron expression and next run in UTC, and refuses a schedule that names a command the app does not register

## Incorrect

```rust
use laravel::schedule::{self, Schedule};

// ❌ Ported from a PHP app in Asia/Kuala_Lumpur: this runs at 08:00 UTC, which is 16:00 there
#[schedule::tasks]
fn schedule(schedule: &mut Schedule) {
    schedule.command("reports:send").daily_at("08:00");
}
```

Tested on laravel-rust 0.7.0: `schedule:list` showed this task as `0 8 * * *` in the `Schedule` column, with the next run at `08:00:00` under `Next run (UTC)`; the version below showed `0 0 * * *`.

## Correct

```rust
use laravel::schedule::{self, Schedule};

// ✅ 08:00 in Kuala Lumpur (UTC+8, no daylight saving) is 00:00 UTC.
// The locks live in a cache every server shares (the database store needs its lock table)
#[schedule::tasks]
fn schedule(schedule: &mut Schedule) {
    schedule.use_cache("database");

    schedule.command("reports:send").daily_at("00:00").without_overlapping().on_one_runner();
}
```

For a zone with daylight saving, the docs schedule both candidate UTC hours and add a `when` check on the local time.

## Why

- **Same wall-clock time as before**: the port keeps the time users expect
- **Same guarantees as `withoutOverlapping()->onOneServer()`**: `on_one_runner` lets one server run the task for that minute, and `without_overlapping` stops a long run from overlapping the next one. Both coordinate only through a shared store, so with `memory` every server would send the report

Reference: `<docs>/events.md` (Listing listeners) · `<docs>/scheduling.md` (Timezones) · `<docs>/time.md` · Internal: `app-console-logging-time`, `app-cache-storage-http`

---

## Port Mail, Notifications and Broadcasting to What Exists

**Impact: HIGH (Avoids a production app that logs its email instead of sending it, notification channels that do not exist, and Echo listeners that never fire)**

## In Laravel PHP

```php
// .env
MAIL_MAILER=smtp

Mail::to($order->user)->queue(new OrderShipped($order));

class InvoicePaid extends Notification
{
    public function via($notifiable): array { return ['mail', 'database', 'broadcast']; }
}

// resources/js: Echo.private(`orders.${id}`).listen('OrderShipped', ...)
```

## What Changes

- **No SMTP**: "Laravel does not bundle an SMTP transport out of the box." The transports are `resend`, `ses`, `failover` and `log`, and "The `log` mailer is the default, so a new application sends nothing until you choose a provider"
- **Mailables**: `#[derive(Mailable)] #[mail(subject = "..")] pub struct OrderShipped { .. }` renders `resources/views/mail/order-shipped.html`. Send with `mail::to(&user).queue(..)` or `.send(..)`; a user recipient needs `impl From<&User> for Address`. Queued mail is rendered when queued. Markdown mail is replaced by the `laravel::mail.message` layout and its components
- **Translated mail** (0.5.0): "Subjects defined in a mailable's `#[mail(subject = "...")]` attribute are translated automatically", so PHP's `__('Welcome to :app', ..)` in `envelope()` becomes the plain attribute plus an entry in `lang/es.json` keyed by the subject exactly as written, `{app_name}` included. A subject with plurals or conditions is a method, `#[mail(subject = Self::subject)]`, that calls `lang::choice!`. `Mail::to($user)->locale('es')` is `mail::to(&user).locale("es")`, and PHP's `HasLocalePreference` is `.with_locale(..)` on the `Address` built in `impl From<&User> for Address`. Notifications use that locale only for email channels; "For other channels such as SMS, implement `preferred_locale` on the channel's recipient trait" (`ReceivesSms` for SMS). One email to several recipients uses their language "only if every recipient shares the same locale". Tested on laravel-rust 0.7.0: with `"Welcome to {app_name}": "Bienvenido a {app_name}"` in `lang/es.json`, the `Welcome` mailable below, queued with `.locale("es")` under `mail::fake()`, was recorded with the subject `Bienvenido a Acme`
- **Notifications**: a struct with a `#[notification] impl` whose `mail`, `sms` or `slack` methods build each message; `channels(..)` replaces `via()`. There are no `database` or `broadcast` channels, and SMS goes through Telnyx, not Vonage. Channel methods are synchronous, so load data before sending
- **Broadcasting**: `#[event(broadcast(private = "orders.{order_id}"))]` on an event; channels in `src/routes/channels.rs`. Only `pub` fields are sent. If `BROADCAST_CONNECTION` is not set, broadcasts are dropped. Reverb runs locally with `laravel reverb:start`
- **Echo**: configure it with `namespace: false`, because "Echo prefixes event names with `App.Events`, which Laravel Rust's events do not use"

## Incorrect

```ini
# .env ported from the PHP app
# ❌ There is no smtp transport, and the default mailer only writes to the log
MAIL_MAILER=smtp
MAIL_HOST=smtp.example.com
MAIL_PORT=587
```

## Correct

```ini
# ✅ A transport Laravel for Rust ships, with its key
MAIL_MAILER=resend
RESEND_API_KEY=re_...
MAIL_FROM_ADDRESS=hello@example.com
```

```rust
use laravel::mail::{self, Mailable};
use laravel::prelude::*;

use crate::models::User;

#[derive(Mailable)]
#[mail(subject = "Welcome to {app_name}")]
pub struct Welcome {
    pub app_name: String,
    pub name: String,
}

pub async fn send_welcome(Authenticated(user): Authenticated<User>) -> laravel::Result<Redirect> {
    mail::to(&user).queue(Welcome { app_name: "Acme".into(), name: user.name.clone() }).await?;

    Ok(Redirect::back())
}
```

The mailable renders `resources/views/mail/welcome.html`, which reads `{{ name }}`. Each request queues an email, so give the route its own limit: `route.post("/welcome", send_welcome).middleware(Throttle::per_minute(3).bucket("welcome"))` (`laravel::http::middleware::Throttle`), which counts per user ID for a signed-in user.

## Why

- **Mail that leaves the server**: an explicit transport, checked in staging, instead of the default `log` mailer in production
- **Notifications that compile**: each channel is a method, and sending to a type without the right routing trait does not compile

Reference: `<docs>/mail.md` · `<docs>/localization.md` (Mail subjects, Writing in the recipient's language) · `<docs>/notifications.md` · `<docs>/sms.md` · `<docs>/broadcasting.md` · Internal: `async-jobs-and-queues`, `auth-passwords-verification`

---

## Port Pest and PHPUnit Tests to #[laravel::test], Knowing What the Fakes and acting_as Skip

**Impact: HIGH (Avoids tests that pass because a fake or acting_as hid the behaviour the PHP test was checking)**

## In Laravel PHP

```php
uses(RefreshDatabase::class);

it('queues the receipt', function () {
    Queue::fake();

    OrderPlaced::dispatch($order);

    Queue::assertPushed(SendReceipt::class);
});
```

## What Changes

| Pest / PHPUnit | Laravel for Rust |
|---|---|
| `uses(RefreshDatabase::class)` | `.refresh_database()` in `src/testing.rs` (on by default in new apps) |
| `it(..)`, `test(..)`, a PHPUnit `test_..` method | `#[laravel::test] async fn ..(app: Application)` in `tests/*.rs` |
| `actingAs($user)->post(..)`, `$this->actingAs($user)` | `app.post(..).acting_as(&user)` on every request (it does not carry over to the next one) |
| `->post('/x', [..])` on a web route | `.form([..])`; `.json(..)` gets a `422` instead of a redirect |
| `assertSessionHasNoErrors()` | `.assert_valid(&[])` (the default form and JSON errors); add `.assert_session_missing("errors")` when a named form must have none either |
| `->from('/x')->post(..)` + `assertSessionHasErrors('email')` | `.from("/x")` + `.assert_redirect_back_with_errors(&["email"])` |
| `assertRedirect(route('profile.edit'))` | `.assert_redirect_to_route(profile::edit, ())` |
| `assertGuest()`, `assertAuthenticatedAs($user)` | `.assert_guest()`, `.assert_authenticated_as(&user)` |
| `$user->refresh()`, `$user->fresh()` | `user.refresh().await?`, `user.fresh().await?` (an `Option`) |
| `->assertStatus(201)`, `assertJson`, `assertInertia` | `.assert_status(201)`, `.assert_json(json!({..}))`, `.assert_inertia()` |
| `assertSeeText('Saved')`, `assertDontSeeText(..)`, `assertSeeTextInOrder([..])` | `.assert_see_text("Saved")`, `.assert_dont_see_text(..)`, `.assert_see_text_in_order(&[..])` (0.4.0) |
| `Mail::assertQueued(OrderShipped::class, fn ($mail) => $mail->hasTo($user))` | `mail.assert_queued_to::<OrderShipped>(&user)`, or `assert_sent_to` for mail sent at once (0.4.0) |
| `assertDatabaseHas` | `app.assert_database_has("orders", json!({..})).await` |
| `Queue::fake()`, `Mail::fake()`, `Event::fake()`, `Http::fake()` | `let queue = queue::fake();` and the same for `mail`, `event`, `client` (bind the guard) |
| `travel(5)->days()`, `freezeTime()` | `app.travel(5.days())`, `app.freeze_time()` |
| `php artisan test --parallel` | `cargo test` (parallel by default, a database copy per test) |

- **A fake is a guard you must keep**: PHP's `Queue::fake();` is a statement; in Rust, `queue::fake();` returns a guard that is dropped at the semicolon, so the fake is off before the next line. "Each fake function returns a guard handle that stays active until dropped"
- **Fakes swallow each other, as in PHP**: "Because `event::fake()` prevents listeners from running at all, nothing reaches the queue"
- **`acting_as` skips the session**: it puts the user on the request directly, so a global middleware that cannot see the session-based user in production still sees the user in the test. Log in through a real request when the test is about middleware
- **Jobs run inline**: tests send every job to the default connection (`sync`) unless faked
- **IDs keep counting**: "Auto-increment IDs keep counting from one test to the next, because a rollback doesn't reset them." Never hardcode them. Tested on laravel-rust 0.7.0 with PostgreSQL 18: two tests run one after the other on the same database copy got IDs 1 and 2, and 3 and 4 on the next run, because the copies stay between runs

## Incorrect

```rust
use app::events::OrderPlaced;
use laravel::testing::prelude::*;
use laravel::{cache, queue};

// ❌ PHP's `Queue::fake();` ported as a statement: the guard is dropped at once, and the real job runs
#[laravel::test]
async fn placing_an_order_queues_the_receipt(_app: Application) -> laravel::Result<()> {
    queue::fake();

    OrderPlaced { order_id: 1 }.dispatch().await?;

    assert_eq!(cache::get::<bool>("receipt:1").await?, Some(true));

    Ok(())
}
```

Tested on laravel-rust 0.7.0: the receipt job ran for real (its cache entry exists), and the compiler only warned ``unused `QueueFake` that must be used``, with a note to bind the queue fake to a name. There is no handle left to call `assert_pushed` on.

## Correct

```rust
use app::events::OrderPlaced;
use app::jobs::SendReceipt;
use laravel::testing::prelude::*;
use laravel::{cache, queue};

// ✅ Bind the guard for the whole test, then assert on it
#[laravel::test]
async fn placing_an_order_queues_the_receipt(_app: Application) -> laravel::Result<()> {
    let queue = queue::fake();

    OrderPlaced { order_id: 1 }.dispatch().await?;

    queue.assert_pushed_times::<SendReceipt>(1);
    queue.assert_pushed_where::<SendReceipt>(|job| job.order_id == 1);
    assert_eq!(cache::get::<bool>("receipt:1").await?, None);

    Ok(())
}
```

## Why

- **The assertion the PHP test meant**: the job is intercepted and asserted, through the real listener, for the right order and exactly once
- **Bind every fake**, even one you do not assert on: `let _mail = mail::fake();` keeps it alive; `let _ = mail::fake();` does not

Reference: `<docs>/testing.md` · `<docs>/events.md` (Testing events) · `<docs>/queues.md` (Testing) · Internal: `port-plan`, `http-middleware-session`

---

## Deploy a Release Binary, Not a PHP Release Directory

**Impact: HIGH (Avoids a server that only listens on localhost, missing views and assets, and workers running last week's code)**

## In Laravel PHP

```bash
composer install --no-dev --optimize-autoloader
php artisan migrate --force
php artisan optimize          # config, route and view caches
php artisan storage:link
php artisan queue:restart
npm run build
```

## What Changes

- **Build a binary**: `cargo build --release` and `npm run build`. The app is a compiled program; there is no `optimize`, `config:cache` or `route:cache` to run
- **Ship the files beside it**: deploy `public/`, `resources/views/`, `storage/` and, when the app has translations, `lang/` next to the binary. Views and the Inertia root view are read from disk at runtime, and "Laravel loads your translation files when the application starts" (0.5.0). Tested on laravel-rust 0.7.0: the same binary printed `Tablero` for `lang::get!("Dashboard")` in Spanish when started from the app's directory, and `Dashboard` when started from a directory without `lang/`
- **Assets from a CDN** (0.7.0): PHP's `ASSET_URL` works again: "set `ASSET_URL` both where you run `npm run build` and where your application runs", then upload `public/build` to the CDN as `/build` and keep the manifest on the server
- **Listen on every interface**: "The server listens on `127.0.0.1:8000` by default." In a container, or behind a load balancer on another machine, set `SERVER_HOST=0.0.0.0`
- **Idle connections close after 75 seconds** (since 0.3.0, `SERVER_IDLE_TIMEOUT`): behind nginx or a load balancer that keeps upstream connections open, "keep `SERVER_IDLE_TIMEOUT` above the proxy's upstream idle timeout so the proxy does not reuse a closing connection"
- **Slow request bodies get `408`**: "a request whose body arrives slower than 16 KB per 60 seconds on average fails with a `408` response". Where a PHP app left that limit to nginx or PHP-FPM, set `SERVER_BODY_TIMEOUT` (seconds, `0` turns it off) for clients that upload with long pauses
- **Migrate with the binary**: `./example-app migrate --force`
- **Workers**: run `./example-app queue:work` under systemd or Supervisor, and restart them on every deploy, because "workers keep running the binary they started with"
- **Scheduler**: one cron entry, `* * * * * cd /path && ./example-app schedule:run`
- **Graceful shutdown**: on `SIGTERM` the server stops accepting connections and waits for in-flight requests; "`SERVER_SHUTDOWN_TIMEOUT` controls how long the server waits, defaulting to 20 seconds. Any request still running when the timeout expires receives a `503` response." Keep it shorter than the process manager's kill timeout
- **Build time**: a release build compiles every dependency, so a cold build takes minutes where a PHP deploy takes seconds. Cache `~/.cargo/registry` and `target/` in CI
- **No `storage:link`**: the `public` disk is served at `/storage`
- **Packages**: no auto-discovery or `vendor:publish`; register providers with `with_providers` and override package config in code
- **Laravel Cloud**: the app listens on the address Cloud gives it (no `SERVER_HOST`), and "each environment gets its own `APP_KEY`". You add `cargo build --release` and `npm ci && npm run build` to the build commands and `example-app migrate --force` to the deploy commands. Queues use the `sqs` feature with `QUEUE_CONNECTION=cloud`, and the scheduler is a toggle on the environment

## Incorrect

```bash
# ❌ PHP deploy steps on a Rust app: none of these apply, and the server only accepts local connections
php artisan optimize
php artisan storage:link
./example-app &
```

## Correct

```bash
# ✅ Build, ship the runtime files, migrate, and restart the long-running processes.
# set -e stops at the first failing step, so a failed migration never restarts the services
set -euo pipefail
cargo build --release
npm run build
# copy target/release/example-app, public/, resources/views/, storage/ and lang/ to /srv/example-app
cd /srv/example-app
./example-app migrate --force
systemctl restart example-app example-app-queue   # the server and queue:work, on every deploy
```

```ini
# /etc/systemd/system/example-app.service (the worker unit is the same with `queue:work`)
[Service]
WorkingDirectory=/srv/example-app
Environment=APP_ENV=production SERVER_HOST=0.0.0.0
ExecStart=/srv/example-app/example-app
Restart=always
KillSignal=SIGTERM
```

`WorkingDirectory` matters: "Laravel looks for these directories in the directory your application starts from", and `.env` is read from there too.

## Why

- **Nothing to cache**: configuration and routes are compiled into the binary or loaded at start-up, and outside debug mode "Laravel compiles each view the first time it is rendered and caches it until the application restarts", so the PHP cache commands have no counterpart. A start-up alone does not render every template, so a broken view still shows up on its first request
- **Fresh code everywhere**: the web process and every worker run the new binary after the deploy

Reference: `<docs>/deployment.md` · `<docs>/installation.md` · `<docs>/templates.md` (Serving assets from a CDN) · `<docs>/localization.md` (Writing translations) · `<docs>/queues.md` (Running the worker) · `<docs>/scheduling.md` · `<docs>/packages.md` · Internal: `async-jobs-and-queues`, `data-migrations`

---

## Rewrite Blade Views as MiniJinja Templates

**Impact: MEDIUM (Avoids Blade syntax that renders as plain text, forms without a CSRF token, and views that fail on a missing variable)**

## In Laravel PHP

```php
{{-- resources/views/profile.blade.php --}}
@extends('layouts.app')

@section('content')
    <form method="POST" action="/profile">
        @csrf
        <input name="name" value="{{ old('name', $user->name) }}">
        @error('name') <p>{{ $message }}</p> @enderror
    </form>

    @can('delete', $user) <button>Delete</button> @endcan
@endsection
```

## What Changes

- **No Blade**: views are `.html` files in `resources/views/` rendered by MiniJinja, a Jinja dialect. `view("profile", data! { user })` from a handler
- **Syntax**: `{% extends "layouts.app" %}` and `{% block content %}`, `{% if %}`, `{% for %}` with `loop.index`, `{% macro %}` and `{% import %}` for components. Variables have no `$`; properties use `.` (`user.name`)
- **Helpers**: `{{ csrf_field() }}` for `@csrf`, `old(..)`, `error(..)`, `session(..)`, `route("posts::show", post)`
- **A bad token is a `403`, not PHP's `419`**: when a request must carry the token (one that fails the `Sec-Fetch-Site` check) and the token is missing or wrong, "the middleware rejects the request with a `403` response carrying an `X-CSRF-Error: token-mismatch` header". Frontend code ported from PHP that checks for status `419` (an Inertia `httpException` listener, a `fetch` handler) must check that header instead, or an expired form looks like an authorization denial. Laravel for Rust before 0.3 also answered `419`; the upgrade guide shows the `TokenMismatch` error to match in `src/app.rs`. Tested on laravel-rust 0.7.0: a form post marked cross-site, without a token, got `403` with that header
- **Escaping**: `{{ .. }}` escapes; `|safe` does not. There is no `{!! !!}`
- **Missing variables fail**: "Referencing or looping over a variable that wasn't passed to the view fails with an error rather than rendering an empty string." Use `is defined`
- **No `@can`**: evaluate abilities in the handler and pass booleans (`auth-policies`)
- **Route names in templates are strings**: "renaming a handler or module breaks any template that names it"
- **Deployed beside the binary**: views are read from disk at runtime

Most Inertia apps only have the root view `resources/views/app.html` and mail views; the pages are React.

## Incorrect

```html
<!-- resources/views/profile.html -->
<!-- ❌ Blade directives are not MiniJinja: @csrf is printed as text, and no token is sent -->
<form method="POST" action="/profile">
    @csrf
    <input name="name" value="{{ name }}">
</form>
```

Tested on laravel-rust 0.7.0: the page contained the text `@csrf` and no `_token` input; the version below rendered `<input type="hidden" name="_token" ..>`.

## Correct

```html
<!-- resources/views/profile.html -->
<!-- ✅ MiniJinja helpers -->
<form method="POST" action="/profile">
    {{ csrf_field() }}
    <input name="name" value="{{ old("name", name) }}">
    {% if error("name") %}<p>{{ error("name") }}</p>{% endif %}
</form>
```

## Why

- **The form posts with a token**: `csrf_field()` renders the hidden `_token` input that requests without a same-origin `Sec-Fetch-Site` need
- **Templates fail loudly**: a variable missing from `data! {}` is an error in development, instead of an empty string in production

Reference: `<docs>/views.md` · `<docs>/templates.md` · `<docs>/csrf.md` · Internal: `view-inertia`, `auth-policies`

---

## Port Inertia Controllers, and Mind the Prop Helpers That Changed Meaning

**Impact: MEDIUM (Avoids props that load on every visit, shared data that leaks columns, and flash messages pages never see)**

## In Laravel PHP

```php
return Inertia::render('Users/Show', [
    'user' => $user,
    'stats' => Inertia::optional(fn () => $this->expensiveStats($user)),
    'posts' => Inertia::defer(fn () => $user->posts),
]);
// Apps on Inertia Laravel 1.x or 2.x wrote Inertia::lazy(..) for optional

// HandleInertiaRequests::share
return ['auth' => ['user' => $request->user()]];

return back()->with('toast', 'Saved!');
```

## What Changes

- **Render**: `inertia::render("Users/Show", props! { user, posts => .. })` from `laravel::inertia`. React pages in `resources/js/pages/` usually move over unchanged
- **`inertia::lazy` is not PHP's `Inertia::lazy`**: in Inertia Laravel 1.x and 2.x, a `lazy` prop was sent only on a partial reload that asked for it; 2.x deprecated it for `optional`, and 3.x (used by Laravel 13 starters) has only `optional`. Here `inertia::lazy` is "Evaluated only when the prop is included in the response", so it is sent on a full visit. Port both PHP `lazy` and `optional` to `inertia::optional(..)`
- **Deferred props**: `inertia::defer(async move || ..)`. "Because prop callbacks run after your handler returns, they can't borrow local variables from the handler"
- **Shared data**: `impl inertia::Middleware for HandleInertiaRequests { async fn share(&self, request: &Request) -> laravel::Result<Props> }`. A whole `User` model there sends every field not marked `#[serde(skip)]`, such as `email`, on every page; share the fields the pages use (see `laravel-rust-audit`, rule `data-serialize-models`). The same goes for page props
- **Flash**: "An Inertia page can read a value from `Redirect::with` only if you pass it as a prop." Use `inertia::flash("toast", "Saved!")?`, read with `usePage().flash`
- **Web routes only**: `inertia::render` outside the `web` group returns a server error. Prop keys are not camelCased
- **Tests**: `assert_inertia().component("settings/profile")` "also verifies that a matching page file exists in `resources/js/pages`", so it fails until the React page is ported. Flash is not a prop: assert it with `.flash("toast.message", ..)`, not `.equals("flash..")`
- **SSR**: `INERTIA_SSR=true`, `npm run build:ssr`, then `node bootstrap/ssr/app.js`

## Incorrect

```rust
use laravel::inertia::{self, Page, props};

use crate::models::User;

// ❌ An older app's Inertia::lazy ported by name: stats is computed and sent on every full visit
pub async fn show(user: User) -> Page {
    let user_id = user.id;

    inertia::render("Users/Show", props! {
        user,
        stats => inertia::lazy(async move || format!("stats for {user_id}")),
    })
}
```

Tested on laravel-rust 0.7.0: on a full visit the page props included `stats`; with the version below they did not.

## Correct

```rust
use laravel::inertia::{self, Page, props};
use serde::Serialize;

use crate::models::{Post, User};

// ✅ optional: sent only when a partial reload asks for it; posts stay deferred.
// Props carry only the fields the page shows, and the query applies the scopes PHP applied for you
pub async fn show(user: User) -> Page {
    let user_id = user.id;

    inertia::render("Users/Show", props! {
        user => UserCard { id: user.id, name: user.name },
        stats => inertia::optional(async move || format!("stats for {user_id}")),
        posts => inertia::defer(async move || {
            let posts = Post::query()
                .filter(Post::user_id.eq(user_id) & Post::published_at.is_not_null() & Post::deleted_at.is_null())
                .get()
                .await;

            posts.map(|posts| posts.into_iter().map(|post| PostTitle { id: post.id, title: post.title }).collect::<Vec<_>>())
        }),
    })
}

#[derive(Serialize)]
pub struct UserCard {
    pub id: u64,
    pub name: String,
}

#[derive(Serialize)]
pub struct PostTitle {
    pub id: i64,
    pub title: String,
}
```

## Why

- **Same loading behaviour as the PHP page**: expensive props stay off the first visit
- **Owned values in callbacks**: `async move` with a copied `user_id` is the Rust form of capturing `$user` in a PHP closure

Reference: `<docs>/inertia.md` (Lazy and other props, Deferred props, Shared data, Flash data) · Internal: `data-models`, `http-responses-errors`
