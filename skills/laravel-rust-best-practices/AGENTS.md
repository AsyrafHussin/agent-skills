# Laravel for Rust Best Practices - Complete Guide

**Version:** 1.5.0
**Laravel for Rust:** 0.7.x (tested 0.7.0)
**Rust:** 1.99+
**Organization:** AsyrafHussin
**Date:** January 2027

## Overview

Best practices for apps built with Laravel for Rust (the `laravel-rust` crate). Contains 32 rules across 7 categories. Each rule shows the common version, usually code that compiles but behaves wrongly, and the version to write. Every Rust example compiles against `laravel-rust` 0.7.0, and each "Tested on laravel-rust 0.7.0" note records what a test on that version showed.

Laravel for Rust is in beta: check APIs against the docs bundled with the installed version (`~/.cargo/registry/src/*/laravel-rust-<version>/docs`, with the version from `Cargo.lock`). This guide complements the nine skills a new app ships in `.agents/skills/` (to move to a new release, use the shipped `upgrading-laravel-rust` skill; from 0.5.x, it follows the v0.6.0 and v0.7.0 sections of the upgrade guide; the shipped auth skill covers two-factor authentication, personal access tokens and password confirmation). For a security audit use `laravel-rust-audit`; for porting from Laravel PHP, `laravel-php-to-rust`; for the Rust language itself, `rust-for-laravel-developers`.

## Categories

This guide is organized into 7 categories:

1. **Data** (CRITICAL) — Eager loading, transactions, typed queries, writes, pagination, chunking, indexes
2. **Authorization** (CRITICAL) — Policies for every record action, scoped nested routes, two-factor on every login path, token scopes
3. **Architecture** (HIGH) — Resource handlers, config sections, container services
4. **HTTP** (HIGH) — Input extractors, partial updates, errors with a status, responses, middleware placement
5. **Runtime** (HIGH) — Concurrency, blocking work, background tasks versus queues, the HTTP client, the clock
6. **Background Work** (HIGH) — Job retries and idempotency, the scheduler, listeners
7. **Operations** (MEDIUM) — Logging, Cargo features, cache and locks, deployment

## Reviewing Laravel for Rust Code

1. **Build and lint**: `cargo build`, `cargo clippy --all-targets`, and `cargo test` where the environment allows. The compiler already rejects input structs that a handler validates (`Valid<T>`, `request.validate()`) without a who-may-submit declaration, extractors in the wrong order, required columns missing from `create!`, and calls into a driver module whose feature is off (but not a configured driver whose feature is off: see `ops-cargo-features-and-drivers`)
2. **Search for these patterns.** A match is a place to read, not a finding

| Search for | What to confirm | Rule |
|---|---|---|
| `#[validate(authenticated)]` or `anyone` on update or delete input; handlers that take a model and write or delete it | A policy check for the record | `auth-authorize-records` |
| Nested routes `/{a}/.../{b}` and nested `resource!` | The child is scoped to the parent (`scope_bindings()`, or a custom key), the parent parameter is named after the parent model or the child's `belongs_to`, and the caller is authorized | `auth-authorize-records` |
| Reads of relationship fields (`post.user`, `post.comments`) | The query has `.with(..)`, or the code calls `load` or `load_missing` first; counts need `with_count` | `data-eager-load` |
| `.await` on a query inside a `for` loop | A `with`, `with_count`, `is_in` or single query instead | `data-eager-load`, `data-relationship-counts` |
| `paginate`, `simple_paginate`, `cursor_paginate` | An `order_by` whose columns together are unique | `data-pagination-order` |
| Routes in `src/routes/api.rs` behind `Authenticate` when the app issues personal access tokens (`auth.tokens()`) | Each route that writes requires its scope (`RequireScopes`, or `token_can` in the policy) | `auth-personal-access-token-scopes` |
| `PersonalAccessToken::create` | `.scopes(..)` from a fixed list; `.expires_in(..)` for temporary integrations | `auth-personal-access-token-scopes` |
| `auth.login(&user)` after a password reset or outside sign-up; `auth.validate(..)` before creating a token | `.with_two_factor()`, or `two_factor.verify` when `user.has_two_factor()` | `auth-two-factor-on-every-login` |
| `.get()` or `::all()` in jobs and commands | `chunk_by_id` for large tables | `data-chunk-large-sets` |
| Several writes in one handler, `.send(` of mail, HTTP calls next to writes | `db::transaction`, and what runs before the commit | `data-transactions` |
| `AssertSqlSafe`, `order_by(` with a `String` | Only constants become SQL; sort keys are allow-listed | `data-typed-queries-and-raw-sql` |
| `user_id`, `is_admin` in an input struct; `x: post.x + 1`; `.tags().delete()`; query `update!` or `delete` | Server-side ownership; `+=`; `detach` or `sync`; events not needed | `data-writes-with-fill-structs` |
| `foreign_id(..).constrained()` without an index; new filters or sorts on large tables; edited old migrations | Indexes for the queries; a new migration instead of an edit | `data-indexes-and-migrations` |
| `#[model]` structs without `table` whose names are irregular or uncountable (`Feedback`, `Medium`, `Travel`); `.constrained()` to such a table; `String` fields for `ip_address` columns on PostgreSQL | The table name each model reads since 0.6.0; `IpAddr` for `inet` | `data-indexes-and-migrations` |
| `.get()` followed by `.is_empty()`, `[0]` or a single-field `map` | `exists`, `first`, `pluck` | `data-select-only-needed` |
| `Option<T>` fields (and required `String` fields) in update or PATCH input | `Sometimes<T>`, unless every client always sends every field (a plain HTML form) | `http-partial-updates` |
| `request.parse` on structs with `#[validate]`; Axum `Form`, `Json` or `Query` extractors | `Valid<T>`, `Query<T>` or `request.validate()` | `http-input-structs` |
| `thiserror::Error` types without `Status`; `Error::msg`; `.unwrap()` on input | A status for expected outcomes | `http-errors-with-status` |
| A model, a `Vec` of models or a paginator of models in `props!`, `Json` or shared props (including relationships loaded with `with`) | A response struct | `http-responses-send-only-needed` |
| `middleware.append(..)` in `src/app.rs` for middleware that reads the user or session | Route middleware, or the `web` group for middleware that does not turn guests away | `http-middleware-placement` |
| `pub async fn` in a handler module that is not one of the seven action names; `Redirect::to(format!(..))`; `resource!(folder::module)` | A sub-resource; `redirect!`; a prefix group | `arch-resource-handlers` |
| `std::env::var` | A `Section` | `arch-config-sections` |
| Fields with `Mutex<Option<..>>` or user data in `#[singleton]` types; `Arc<T>` registered | Shared-only state; `T` registered | `arch-container-services` |
| `tokio::spawn`; sequential awaits of independent queries or calls; loops of API calls | `task::try_join!`, `task::map` (not inside a transaction), `task::spawn` | `run-concurrent-work` |
| `std::thread::sleep`, `std::fs::`, heavy loops in async code | `spawn_blocking` | `run-blocking-work` |
| `task::background`, `dispatch_background`, `send_background`; `QUEUE_CONNECTION` in production | Only best-effort work in the background; a durable queue driver with a worker | `run-background-vs-queue` |
| `client::` calls without `ensure_successful` or `.timeout(`; `.retry(` on a non-idempotent call | Error statuses handled; bounded time; retries only when idempotent | `run-http-client` |
| `SystemTime::now`, `ZonedDateTime::now`; `is_today` on a stored timestamp | `laravel::now()`; the user's timezone for dates | `run-time-and-clock` |
| `#[job]` without `tries`; `handle` with side effects; no `name`; a `JobId` kept from a dispatch | Retries; idempotency (a conditional update or a key); stable name; `None` handled for a skipped unique job | `jobs-payloads-retries-idempotency` |
| `schedule.call(async ..` closures; `without_overlapping`, `on_one_runner`; the scheduler's cache store | Named functions; `name(..)`; a shared cache store; `on_one_runner()` on each task when several servers run the scheduler; bounded work | `jobs-thin-schedule` |
| `#[listener]` that sends mail or calls APIs; `events.listen` for a `#[listener]` function | `queued`; registered once | `jobs-events-and-listeners` |
| `tracing::*!("{}", ..)` with secrets; `#[tracing::instrument]` without `skip_all` | Structured fields, no secrets | `ops-logging-and-tracing` |
| Production `CACHE_STORE`, `QUEUE_CONNECTION`, `MAIL_MAILER`, `FILESYSTEM_DISK`, `DB_CONNECTION` | A matching `laravel-rust` Cargo feature for each | `ops-cargo-features-and-drivers` |
| `acquire()` on cache locks; `CACHE_STORE=memory` with several processes | `get`; a shared store | `ops-cache-and-locks` |
| Deploy scripts and process-manager units; `ASSET_URL` | Release build, `APP_DEBUG=false`, migrate once, restart server and workers, stop timeouts; `lang/` shipped; assets uploaded before `ASSET_URL` points at them | `ops-deploy-checklist` |
| `#[job]`, `#[listener]`, `#[singleton]`, `#[schedule::tasks]` in files no `mod` declares | The module is declared, or the item is never registered | `laravel-rust-audit` (`background-declare-modules`) |

3. **Report each finding** with the file and line, what happens (with the status code or the data affected), the rule, and the fix from the rule's Correct example. For a security audit, use `laravel-rust-audit`.

### References

- [Laravel for Rust](https://laravel.com/rust)
- [Laravel for Rust documentation](https://laravel.com/rust/docs)
- [laravel/rust skeleton](https://github.com/laravel/rust)
- [laravel-rust on crates.io](https://crates.io/crates/laravel-rust)


---

## Eager Load Every Relationship a List Reads

**Impact: CRITICAL (Prevents handlers that panic into a 500 on an unloaded relationship, and N+1 query loops)**

## Why It Matters

- **No lazy loading**: "Relationships are never lazy-loaded behind the scenes." Load what you need up front with `with`, or query a relationship directly, as with `post.comments()`. Reading `post.user` on a post loaded without `.with(Post::user)` **panics** with ``Post::user isn't loaded; add `.with(Post::user)` to the query``. In a handler the panic becomes a `500`
- **The loop workaround is N+1**: querying each post's author in a loop "would run 26 queries" for 25 posts; "Eager loading reduces this to two queries"
- **Nested and filtered**: `User::posts.with(Post::comments)` loads two levels. `with_where(User::posts, Post::published_at.is_not_null())` loads only the matching posts and keeps every user; `with_required(User::posts)` keeps only users with at least one post; `with_required_where` does both. To sort or limit the related rows, use `User::posts.query(|q| ..)`: "`limit` and `offset` inside an eager load apply per parent record ... Always include an `order_by` when limiting an eager load"
- **Models you already have**: `posts.load(Post::user)` always queries; `load_missing` skips models that already have it; `users.load_where(User::posts, ..)` loads only matching rows
- **Reading defensively**: `post.user.try_loaded()` returns an `Option` instead of panicking, for code that may receive either
- **Tested on laravel-rust 0.7.0**: a list handler that read `post.user` without `with` returned `500`; with `with(Post::user)` it returned `200`. `with_where` kept a user with no published posts (with an empty list), `with_required` dropped a user with no posts, and `with_required_where` kept only the user with a published post

## Incorrect

```rust
use laravel::prelude::*;

use crate::models::Post;

// ❌ Panics ("Post::user isn't loaded") on the first post: a 500 for every request
pub async fn index() -> laravel::Result<Json<Vec<String>>> {
    let posts = Post::query().filter(Post::published_at.is_not_null()).order_by(Post::id.desc()).limit(20).get().await?;

    Ok(Json(posts.iter().map(|post| format!("{} by {}", post.title, post.user.name)).collect()))
}
```

## Correct

```rust
use laravel::prelude::*;

use crate::models::{Comment, Post, User};

// ✅ Two queries in total, whatever the number of posts
pub async fn index() -> laravel::Result<Json<Vec<String>>> {
    let posts = Post::query()
        .filter(Post::published_at.is_not_null())
        .with(Post::user)
        .order_by(Post::id.desc())
        .limit(20)
        .get()
        .await?;

    Ok(Json(posts.iter().map(|post| format!("{} by {}", post.title, post.user.name)).collect()))
}

// ✅ Authors with at least one published post, each with only those posts' titles (drafts never load)
pub async fn directory() -> laravel::Result<Json<Vec<(String, Vec<String>)>>> {
    let users = User::query()
        .with_required_where(User::posts, Post::published_at.is_not_null())
        .order_by(User::id.asc())
        .limit(50)
        .get()
        .await?;

    Ok(Json(users.iter().map(|user| (user.name.clone(), user.posts.iter().map(|p| p.title.clone()).collect())).collect()))
}

// ✅ A page of authors, each with their three latest published posts and those posts' approved comments
pub async fn authors() -> laravel::Result<Json<Vec<(String, Vec<(String, Vec<String>)>)>>> {
    let users = User::query()
        .with(
            User::posts
                .query(|posts| {
                    posts
                        .filter(Post::published_at.is_not_null())
                        .order_by(Post::published_at.desc())
                        .order_by(Post::id.desc())
                        .limit(3)
                })
                .with(Post::comments.query(|comments| comments.filter(Comment::approved.eq(true)))),
        )
        .order_by(User::id.asc())
        .limit(20)
        .get()
        .await?;

    Ok(Json(
        users
            .iter()
            .map(|user| {
                let posts = user.posts.iter().map(|p| (p.title.clone(), p.comments.iter().map(|c| c.body.clone()).collect()));

                (user.name.clone(), posts.collect())
            })
            .collect(),
    ))
}
```

## Why

- **No surprise 500s**: every relationship a template or serializer reads is loaded
- **Predictable query counts**: one query per relationship, not one per row

Reference: `<docs>/model-relationships.md` (Eager loading, Nested eager loading, Constraining eager loads, Loading into models you already have) · Internal: `data-relationship-counts`, `data-pagination-order`

---

## Wrap Related Writes in a Transaction, and Know What Waits for the Commit

**Impact: CRITICAL (Prevents half-written data, and emails or calls that go out for changes that were rolled back)**

## Why It Matters

- **The practice**: writes that must succeed together go in `db::transaction`; "Laravel commits automatically when the closure returns `Ok` and rolls back on error". Every query on the transaction's connection joins it, "even queries that don't go through `tx`"
- **Deferred until commit, dropped on rollback**: jobs ("discards it if the transaction rolls back"), events and model-event listeners, queued mail and notifications, broadcasts, workflow starts and search syncs
- **Not deferred**:
  - `mail::to(..).send(..)`, which sends at once
  - `dispatch_sync`, which "executes immediately even inside an open database transaction"
  - `#[listener(at_dispatch)]` listeners
  - HTTP calls and anything outside the database
  - a query from `task::spawn`, which fails ("the task could outlive the transaction")
- **After the commit**: use `db::after_commit(..)` for in-process follow-ups. If a deferred step fails after the commit, the data stays committed and you get an `AfterCommitError`: "Avoid retrying the transaction", or the order is created twice
- **Lost connections are not retried inside a transaction**: since 0.5.0, a query whose connection drops is run once more on a new connection, "except for cursors and queries inside a transaction". Inside `db::transaction` a drop returns the lost-connection error, and a drop during the commit leaves the outcome unknown: a transaction observer yields "`Unknown` if the connection drops before the database replies", and jobs held for the commit are discarded. So a transaction stops Laravel's own retry, not a retry by the client, a job or the user: make its writes safe to repeat (`jobs-payloads-retries-idempotency`)
- **Tested on laravel-rust 0.7.0** (with `queue::fake()`): a job dispatched inside a transaction was not pushed while the transaction was open, and was never pushed when the transaction then failed with the closure's own error; after a commit it was pushed. On PostgreSQL 18, an insert inside `db::transaction` whose connection was terminated mid-query returned the lost-connection error, and no row was written

## Incorrect

```rust
use laravel::model::{create, update};

use crate::models::{Post, User};

// ❌ Two writes without a transaction: if the second fails, the post exists without the counter change
pub async fn publish_first_post(user: &User, title: &str) -> laravel::Result<Post> {
    let mut post = create!(Post { user: user, title: title, body: "" }).await?;

    update!(post { published_at: laravel::now(), views += 1 }).await?;

    Ok(post)
}
```

## Correct

```rust
use laravel::db;
use laravel::model::{create, update};
use laravel::queue::{Queueable, job};

use crate::models::{Post, User};

#[derive(Queueable)]
pub struct NotifyFollowers {
    pub post_id: i64,
}

#[job(name = "posts.notify-followers", tries = 3)]
impl NotifyFollowers {
    async fn handle(self) -> laravel::Result<()> {
        Ok(())
    }
}

// ✅ Both writes commit together; the job is pushed only after the commit, and dropped on rollback
pub async fn publish_first_post(user: &User, title: &str) -> laravel::Result<Post> {
    db::transaction(async |_tx| {
        let mut post = create!(Post { user: user, title: title, body: "" }).await?;

        update!(post { published_at: laravel::now(), views += 1 }).await?;

        NotifyFollowers { post_id: post.id }.dispatch().await?;

        Ok(post)
    })
    .await
}
```

## Why

- **All or nothing** for data that belongs together
- **No messages about changes that never happened**: queued work follows the commit, so roll back and it is as if nothing was sent

Reference: `<docs>/database.md` (Transactions, After-commit work, Observing a transaction, Handling errors) · `<docs>/queues.md` (Database transactions) · `<docs>/events.md` (Database transactions) · `<docs>/mail.md` (Queueing mail) · Internal: `jobs-payloads-retries-idempotency`, `run-background-vs-queue`

---

## Query With Typed Columns; Bind Raw SQL; Allow-List User Sort Columns

**Impact: CRITICAL (Prevents SQL injection through formatted SQL, and users sorting or filtering by columns they should not see)**

## Why It Matters

- **Typed columns first**: `Post::title.contains(&term)` and `Post::created_at.desc()` are checked when you compile: "comparing a column against the wrong type fails at compile time", and a misspelled column does not exist
- **Raw SQL binds its variables**: `db::query!("... WHERE id = {id}")` "binds each one as a query parameter, so a variable can never inject SQL". The macro takes only a string literal, so `db::query!(format!(..))` does not compile. Its SQL is not checked against the schema: "a misspelled column is an error when the query runs"
- **The escape hatch is the hole**: `AssertSqlSafe(format!(..))` "embeds the string verbatim". Use it only for SQL built from your own constants
- **Sorting by request input**: `order_by` also accepts a `String`, so `order_by(request_value)` compiles. The name is quoted, so it is not injection, but "passing untrusted request input as a column name can still expose columns users shouldn't be able to read or sort by" (sorting by `password` reveals its order), and an unknown name is a `500`. Map the input to typed orders with a `match`
- **Searching**: `contains`, `starts_with` and `ends_with` escape `%` and `_` in the value, so user input matches literally

## Incorrect

```rust
use laravel::prelude::*;

use crate::models::Post;

#[laravel::query]
pub struct PostFilters {
    #[default]
    pub sort: String,
}

// ❌ Any column name the user sends becomes the sort order
pub async fn index(Query(filters): Query<PostFilters>) -> laravel::Result<Json<Vec<Post>>> {
    let posts = Post::query().filter(Post::published_at.is_not_null()).order_by(filters.sort).get().await?;

    Ok(Json(posts))
}
```

## Correct

```rust
use laravel::db::{self, Order};
use laravel::prelude::*;

use crate::models::Post;

#[laravel::query]
pub struct PostFilters {
    #[default]
    pub sort: Option<String>,
    #[default]
    pub search: String,
}

// ✅ User input chooses among typed orders; the search value is matched literally
pub async fn index(Query(filters): Query<PostFilters>) -> laravel::Result<Json<Vec<(i64, String)>>> {
    let order: Order = match filters.sort.as_deref() {
        Some("title") => Post::title.asc(),
        Some("oldest") => Post::created_at.asc(),
        _ => Post::created_at.desc(),
    };

    let posts = Post::query()
        .filter(Post::published_at.is_not_null() & Post::title.contains(&filters.search))
        .order_by(order)
        .order_by(Post::id.desc())
        .limit(50)
        .get()
        .await?;

    Ok(Json(posts.into_iter().map(|post| (post.id, post.title)).collect()))
}

// ✅ Raw SQL with bound variables
pub async fn title_of(Params(id): Params<i64>) -> laravel::Result<String> {
    let row = db::query!("SELECT title FROM posts WHERE id = {id} AND published_at IS NOT NULL").select_one().await?.or_abort(404)?;

    row.try_get("title")
}
```

## Why

- **No injection path**: values are always bound; only constants become SQL
- **Users sort by what the UI offers**, and an unknown value falls back to a default instead of a `500`

For a security review of raw SQL across an app, use the `laravel-rust-audit` skill.

Reference: `<docs>/database.md` (Running queries) · `<docs>/queries.md` (Select statements, Ordering, grouping, limit, and offset, Raw expressions) · `<docs>/models.md` (Filtering with typed columns) · Internal: `data-pagination-order`

---

## Write Through Fill Structs, Increment Atomically, and Know Which Writes Skip Events

**Impact: CRITICAL (Prevents mass assignment, lost concurrent updates, deleted tags, and bulk writes that silently skip hooks, events and search)**

## Why It Matters

- **One fill struct per form**: "Because a fill struct only writes the fields you declare on it, columns like `user_id` cannot be tampered with ... Define a dedicated fill struct for each form." Put ownership and flags (`user`, `is_admin`) in `create!` from the server side, never in the struct
- **Increment in the database**: "Using `+=` or `-=` inside `update!` emits an atomic database update ... so concurrent increments never overwrite each other, and updates the in-memory model afterward." `update!(post { views: post.views + 1 })` reads, adds and writes, and loses concurrent updates. Atomic is not exactly once: since 0.5.0 a retry after a lost connection can add twice; where an exact count matters, record each event as a row with a unique key (`jobs-payloads-retries-idempotency`)
- **Bulk writes skip model events**: "bulk query updates never instantiate models, they do not run hooks or dispatch events". Query `update!`, `update`, `delete`, `insert` and `upsert` skip hooks, listeners and search syncing. Save models one at a time when listeners or search depend on the change
- **`tags().delete()` deletes tags**: "calling `post.tags().delete()` on a `#[belongs_to_many]` relationship deletes the `Tag` rows themselves; to only unlink tags ... call `detach`"
- **Required columns are a compile error**: leaving one out of `create!` fails with "can't create a `Post` without `user` (or `user_id`)"
- **Tested on laravel-rust 0.7.0**: `post.tags().delete()` removed the `Tag` row itself; `post.tags().sync(..)` with an empty list left the tag and removed only the link

## Incorrect

```rust
use laravel::model::update;
use laravel::prelude::*;

use crate::models::Post;

// ❌ Read-add-write: two concurrent views both write the same number
pub async fn show(mut post: Post) -> laravel::Result<Json<i64>> {
    if post.published_at.is_none() {
        laravel::abort!(404);
    }

    let views = post.views + 1;
    update!(post { views: views }).await?;

    Ok(Json(post.views))
}

// ❌ Deletes the Tag rows for every post, not just this post's links
pub async fn clear_tags(post: &Post) -> laravel::Result<()> {
    post.tags().delete().await?;

    Ok(())
}
```

## Correct

```rust
use laravel::model::{create, update};
use laravel::prelude::*;

use crate::models::{Post, User};

#[laravel::input(fills = Post)]
#[validate(authenticated)]
pub struct NewPost {
    #[validate(required, max_length(255))]
    pub title: String,
    #[validate(required)]
    pub body: String,
}

// ✅ The owner comes from the session, not from the form
pub async fn store(Authenticated(user): Authenticated<User>, Valid(input): Valid<NewPost>) -> laravel::Result<Json<Post>> {
    Ok(Json(create!(Post { user: &user, ..input }).await?))
}

// ✅ An atomic increment, on published posts only
pub async fn show(mut post: Post) -> laravel::Result<Json<i64>> {
    if post.published_at.is_none() {
        laravel::abort!(404);
    }

    update!(post { views += 1 }).await?;

    Ok(Json(post.views))
}

// ✅ Unlink all of this post's tags in one call; the tags stay. A helper, called after
// the handler has authorized the change (`auth-authorize-records`)
pub async fn clear_tags(post: &Post) -> laravel::Result<()> {
    post.tags().sync(&Vec::<i64>::new()).await?;

    Ok(())
}
```

## Why

- **Clients write only what the form allows**
- **Counters do not lose concurrent increments**, and related rows survive an unlink

Reference: `<docs>/models.md` (Fill structs, Incrementing a column, Updating many rows, Events) · `<docs>/model-relationships.md` (Attaching and syncing join rows) · `<docs>/search.md` · Internal: `http-partial-updates`, `auth-authorize-records`

---

## Paginate With a Unique, Deterministic Order

**Impact: HIGH (Prevents rows that repeat or vanish between pages, and slow deep pages)**

## Why It Matters

- **Always order**: "Always include an explicit `order_by` clause so rows stay on consistent pages across requests." `paginate` and `simple_paginate` add no order of their own (only `cursor_paginate` falls back to the primary key), so without `order_by` the database may return rows in any order on each page
- **Make the order unique**: ordering only by `created_at` leaves ties in an undefined order. "Order by a combination of columns that uniquely identifies every row, such as a timestamp followed by the primary key"
- **Pick the paginator**: `paginate` first counts all matching rows, then fetches the page unless it is past the end; `simple_paginate` skips the count (next and previous only); `cursor_paginate` "We recommend cursor pagination for feeds, infinite scroll, and large tables", because offset pages scan and discard every skipped row, and rows inserted meanwhile shift and "may appear twice"
- **Cursor columns cannot be NULL**: ordering a cursor page by an `Option` column returns an error before any query runs
- **Keep filters in links**: call `.with_query_string()` (or `.appends(..)`) so page 2 keeps the search and sort

## Incorrect

```rust
use laravel::prelude::*;
use laravel::pagination::Paginator;

use crate::models::Post;

// ❌ No order: pages are whatever order the database picks, so rows repeat or go missing
pub async fn index() -> laravel::Result<Json<Paginator<Post>>> {
    Ok(Json(Post::query().paginate(15).await?))
}
```

## Correct

```rust
use laravel::prelude::*;
use laravel::pagination::{CursorPaginator, Paginator};
use serde::Serialize;

use crate::models::Post;

#[derive(Serialize)]
pub struct PostRow {
    pub id: i64,
    pub title: String,
    pub author: String,
}

// ✅ Published posts, newest first, with the id as the tie-breaker; each row mapped to what the page shows
pub async fn index() -> laravel::Result<Json<Paginator<PostRow>>> {
    let posts = Post::query()
        .filter(Post::published_at.is_not_null())
        .with(Post::user)
        .order_by(Post::created_at.desc())
        .order_by(Post::id.desc())
        .paginate(15)
        .await?
        .map(|post| PostRow { id: post.id, author: post.user.name.clone(), title: post.title });

    Ok(Json(posts))
}

// ✅ A feed: cursor pagination, no count query; with an index on (created_at, id),
// a deep page starts at the cursor through the index
pub async fn feed() -> laravel::Result<Json<CursorPaginator<PostRow>>> {
    let posts = Post::query()
        .filter(Post::published_at.is_not_null())
        .with(Post::user)
        .order_by(Post::created_at.desc())
        .order_by(Post::id.desc())
        .cursor_paginate(15)
        .await?
        .map(|post| PostRow { id: post.id, author: post.user.name.clone(), title: post.title });

    Ok(Json(posts))
}
```

## Why

- **Stable pages**: ties no longer reorder between requests (offset pages can still shift when rows are inserted or deleted meanwhile, which cursor pagination avoids)
- **Fast deep pages**: a cursor page starts at the last row through an index on the ordered columns, in that order, instead of skipping thousands. On PostgreSQL and SQLite, when every ordered column sorts the same way, `cursor_paginate` sends a row comparison (`(created_at, id) < ($1, $2)`) that PostgreSQL uses as the index condition (before 0.4.0 it sent an `or` condition that PostgreSQL applied as a filter); see `query-large-table-pagination` in `laravel-rust-database` for the index. Tested on laravel-rust 0.7.0 on PostgreSQL 18 (200,000 posts, a cursor 99,980 rows deep, an index on `created_at, id`): ordered by `created_at` and `id`, the index scan read 16 rows and removed none by filter, both as a one-off plan and as a generic prepared plan; ordered by `id` alone, the primary key scan read 16 rows

Reference: `<docs>/pagination.md` (Paginating query results, Cursor pagination, Customizing pagination URLs) · Internal: `data-eager-load`, `data-indexes-and-migrations`

---

## Count and Aggregate Related Rows Without Loading Them

**Impact: HIGH (Avoids loading every related row into memory to count it, and N+1 count queries)**

## Why It Matters

- **The practice**: "To retrieve the number of related records without loading the records themselves, call `with_count`", and read it with `post.comments.count()`. The same works for `with_exists`, `with_sum`, `with_max`, `with_min` and `with_avg`. For a filtered count, "Use `with_count_where` to count only the rows that meet a condition": `with_count_where(Post::comments, Comment::approved.eq(true))`
- **Filter and sort by a count** in the query: `User::posts.count().ge(3)` and `order_by(User::posts.count().desc())`
- **Sums and averages too** (since 0.6.0): `order_by(User::posts.sum(Post::votes).desc())` and `User::posts.avg(Post::votes).ge(10.0)`. "For models with no related rows, `sum` evaluates to `0` while `avg`, `min`, and `max` evaluate to `NULL`", so a `NULL` average fails every comparison and sorts as the database puts `NULL`s (first in a descending sort on PostgreSQL); add `.has(..)` to leave those users out
- **What goes wrong**: `.with(Post::comments)` only to call `.len()` loads every comment; `post.comments().count().await` in a loop is one query per post
- **Counts are not loads**: "Having a count from `with_count` does not mark the relationship itself as loaded", so iterating `post.comments` after `with_count` panics. Without `with_count`, `post.comments.count()` returns the number of loaded rows (after a filtered or limited load, not the total in the database), and panics when the relationship is neither counted nor loaded (``Post::comments isn't counted; add `.with_count(Post::comments)` to the query``). Use `with_count` when you need the total
- **In JSON** the count is serialized as `comments_count`

## Incorrect

```rust
use laravel::prelude::*;

use crate::models::Post;

// ❌ One count query per post
pub async fn index() -> laravel::Result<Json<Vec<(String, u64)>>> {
    let posts = Post::query().filter(Post::published_at.is_not_null()).order_by(Post::id.desc()).limit(20).get().await?;

    let mut rows = Vec::new();
    for post in &posts {
        rows.push((post.title.clone(), post.comments().count().await?));
    }

    Ok(Json(rows))
}
```

## Correct

```rust
use laravel::prelude::*;

use crate::models::{Post, User};

// ✅ One query, with the count computed by the database
pub async fn index() -> laravel::Result<Json<Vec<(String, u64)>>> {
    let posts = Post::query()
        .filter(Post::published_at.is_not_null())
        .with_count(Post::comments)
        .order_by(Post::id.desc())
        .limit(20)
        .get()
        .await?;

    Ok(Json(posts.iter().map(|post| (post.title.clone(), post.comments.count())).collect()))
}

// ✅ Filter and sort by the count in SQL
pub async fn prolific() -> laravel::Result<Json<Vec<String>>> {
    let users = User::query()
        .filter(User::posts.count().ge(3))
        .order_by(User::posts.count().desc())
        .limit(20)
        .get()
        .await?;

    Ok(Json(users.into_iter().map(|user| user.name).collect()))
}

// ✅ Authors ranked by their posts' total votes, computed and sorted by the database
pub async fn top_voted() -> laravel::Result<Json<Vec<(String, i64)>>> {
    let users = User::query()
        .with_sum(User::posts, Post::votes)
        .order_by(User::posts.sum(Post::votes).desc())
        .order_by(User::id.asc())
        .limit(20)
        .get()
        .await?;

    Ok(Json(users.iter().map(|user| (user.name.clone(), user.posts.sum(Post::votes))).collect()))
}
```

## Why

- **Less memory**: the database counts; the app receives one number per returned row instead of the related rows
- **Fewer queries**: the count rides on the main query

Reference: `<docs>/model-relationships.md` (Counting related rows, Sums, extremes, averages, and existence, Querying related models, Filtering by the number of related rows) · Internal: `data-eager-load`

---

## Stream Large Tables With chunk_by_id, Not get()

**Impact: HIGH (Prevents jobs and commands loading whole tables into memory, and offset chunks that skip rows the loop changes)**

## Why It Matters

- **The practice**: "When a console command or background job needs to process tens of thousands of models, loading them all into memory at once is impractical. Instead, stream models in pages with `chunk_by_id`, which paginates by primary key so it remains safe even if your loop updates or deletes rows as it goes"
- **Which method**: `chunk_by_id` (pages) and `lazy_by_id` (one model at a time) page by primary key and eager-load `with` relationships per page. On `db::table`, name the key column (`chunk_by_id::<Row>(500, "id")`); it may be any "unique, non-null key, such as an integer, UUID, ULID, or string" (a text key paged in order in a test on laravel-rust 0.7.0). `chunk` pages by limit and offset, "so the query needs an `order_by`. Use it only when the loop doesn't change which rows match." `cursor` streams one query and "cannot eager-load relationships"
- **What goes wrong**:
  - `.get()` or `Post::all()` over a large table holds every row in memory at once
  - `chunk` while the loop changes the filtered column skips rows, because the offset moves past rows that shifted
  - `chunk` without `order_by`, or `cursor` with `with`, returns an error as the stream's first item
- **Raw queries**: `db::query!(..)` with `.each(..)` or `.cursor()` instead of `.select()`, which "loads every matching row into memory at once"

## Incorrect

```rust
use laravel::model::update;

use crate::models::Post;

// ❌ Loads every draft into memory before touching the first one
pub async fn publish_all_drafts() -> laravel::Result<u64> {
    let drafts = Post::query().filter(Post::published_at.is_null()).get().await?;

    let mut published = 0;
    for mut post in drafts {
        update!(post { published_at: laravel::now() }).await?;
        published += 1;
    }

    Ok(published)
}
```

## Correct

```rust
use laravel::model::update;
use laravel::stream::TryStreamExt;

use crate::models::Post;

// ✅ 500 posts in memory at a time; safe although the loop changes published_at,
// the column the query filters on
pub async fn publish_all_drafts() -> laravel::Result<u64> {
    let mut pages = Post::query().filter(Post::published_at.is_null()).chunk_by_id(500);

    let mut published = 0;
    while let Some(posts) = pages.try_next().await? {
        for mut post in posts {
            update!(post { published_at: laravel::now() }).await?;
            published += 1;
        }
    }

    Ok(published)
}
```

## Why

- **Flat memory** whatever the table size
- **No rows skipped by the loop's own changes**: paging by id is not thrown off when the loop updates the column it filters on. It is not a lock: if another worker may process the same rows, claim them with a conditional update

Reference: `<docs>/models.md` (Chunking and streaming) · `<docs>/queries.md` (Chunking and streaming) · `<docs>/database.md` (Streaming results) · Internal: `jobs-payloads-retries-idempotency`

---

## Index What You Filter, Sort and Join On, and Never Edit a Migration That Ran

**Impact: HIGH (Prevents full-table scans behind every list and lookup, duplicate rows from first_or_create, and schema changes that never apply)**

## Why It Matters

- **Indexes**: "Indexes let the database locate matching rows without scanning the entire table." Add one for each column set your queries filter and sort on together, in that order, such as `["user_id", "published_at"]` for a list of one user's posts, newest first
- **A foreign key is not an index**: `foreign_id("user_id").constrained()` adds the column and the constraint; it does not add an index. MySQL (InnoDB) creates one for a foreign key itself; PostgreSQL and SQLite do not. Add `table.index([..])` (or `.index()` on the column) for the joins and lookups you run. Tested on laravel-rust 0.7.0 on PostgreSQL 18: after `foreign_id("user_id").constrained()`, `pg_indexes` listed only `posts_pkey`, beside the `posts_user_id_foreign` constraint
- **Unique indexes behind uniqueness**: for `first_or_create` and `upsert`, "Add a unique index on the lookup columns ... so concurrent requests cannot insert duplicate rows". For `upsert`, "The identifying columns must have a unique index" on every database since 0.6.0, and a row that conflicts on another unique index fails with a unique violation (MySQL and MariaDB used to update that other row). On PostgreSQL 18, `upsert` on a column without one failed with the error `there is no unique or exclusion constraint matching the ON CONFLICT specification`. Since 0.5.0, a write retried after a lost connection can apply twice; with a unique index the retry fails with the unique violation instead, so write it as a no-op on repeat (`insert_or_ignore`, or `first_or_create` with the user in the lookup), as `jobs-payloads-retries-idempotency` explains
- **Forward only**: "Migrations are forward-only: there is no `down` function or rollback command". After a migration has run anywhere, "never edit or rename it: an edited migration will not run again, and a renamed migration will run a second time." Write a new migration instead
- **Names from 0.6.0 on**: default table names follow new plural rules, so a few models read another table than before (`Feedback` reads `feedback`, not `feedbacks`; `Medium` reads `media`). It still compiles; the first query fails on a missing table. "The `constrained` method in migrations follows the same rules". Keep an existing table with `#[model(table = "feedbacks")]`, and in new migrations name it with `.references("feedbacks")`
- **IP addresses on PostgreSQL** (since 0.6.0): `table.ip_address(..)` creates an `inet` column. "A `String` field can't read an `inet` column", so read it into `std::net::IpAddr`
- **Large PostgreSQL tables**: build indexes with `.online()` in a migration that takes `&Connection` instead of `&mut Transaction<'_>` (it cannot run inside a transaction). On PostgreSQL 18, `.online()` inside `db::transaction` failed with the error `CREATE INDEX CONCURRENTLY cannot run inside a transaction block`, and on `db::default_connection()?` it built the index

## Incorrect

```rust
use laravel::db::Transaction;

// ❌ The foreign key has no index, and the list query (user's posts, newest first) has none either
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .create("articles", |table| {
            table.id();
            table.foreign_id("user_id").constrained().cascade_on_delete();
            table.string("title");
            table.timestamp("published_at").nullable();
            table.timestamps();
        })
        .await
}
```

## Correct

```rust
use laravel::db::Transaction;

// ✅ One composite index serves "this user's articles, newest first" and the user_id lookup
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .create("articles", |table| {
            table.id();
            table.foreign_id("user_id").constrained().cascade_on_delete();
            table.string("slug").unique();
            table.string("title");
            table.timestamp("published_at").nullable();
            table.timestamps();

            table.index(["user_id", "published_at"]);
        })
        .await
}
```

## Why

- **Queries stay fast as tables grow**, without rewriting them
- **The schema history is reliable**: every environment runs the same migrations in the same order

Reference: `<docs>/migrations.md` (Migration structure, Changing a migration that has run) · `<docs>/schema.md` (Indexes, Foreign keys, Changing large tables) · `<docs>/models.md` (Finding or creating models, Inserting many rows) · `<docs>/database.md` (Handling errors, IP addresses) · `<docs>/upgrade.md` (v0.6.0) · Internal: `data-pagination-order`, `jobs-payloads-retries-idempotency`

---

## Load Only What You Use: pluck, exists, first and Projections

**Impact: MEDIUM (Avoids loading whole rows and whole tables to read one column, check existence or take one record)**

## Why It Matters

- **Model queries select every column**: "model queries always select all columns and do not expose `select` or `add_select` ... To select only a subset of columns into a custom struct, use `db::table` instead." `Post::query().select(..)` does not compile
- **One column**: "To retrieve a single column's values without hydrating full models, pass a typed column to `pluck` ... or `value`"
- **Yes or no**: `.exists()` runs an `EXISTS` query; `.get().await?.is_empty()` fetches every matching row first
- **One row**: `.first()` adds a limit; `.get()` followed by indexing `[0]` loads every match and panics on an empty result
- **Aggregates in the database**: `Post::query().count()`, `.sum(Post::views)`, and relationship counts (`data-relationship-counts`)
- **Large text columns in lists**: project the list columns with `db::table("posts").select([..])`, and load the full model only on the detail page

## Incorrect

```rust
use laravel::prelude::*;

use crate::models::{Post, User};

// ❌ Loads every draft (all columns) to answer yes or no, and every post to list titles
pub async fn summary(Authenticated(user): Authenticated<User>) -> laravel::Result<Json<(bool, Vec<String>)>> {
    let mine = Post::user_id.eq(user.id);
    let has_drafts = !Post::query().filter(mine.clone() & Post::published_at.is_null()).get().await?.is_empty();
    let titles = Post::query().filter(mine).order_by(Post::title.asc()).get().await?.into_iter().map(|p| p.title).collect();

    Ok(Json((has_drafts, titles)))
}
```

## Correct

```rust
use laravel::db;
use laravel::prelude::*;

use crate::models::{Post, User};

// ✅ EXISTS and a single-column query, over the signed-in user's own posts
pub async fn summary(Authenticated(user): Authenticated<User>) -> laravel::Result<Json<(bool, Vec<String>)>> {
    let mine = Post::user_id.eq(user.id);
    let has_drafts = Post::query().filter(mine.clone() & Post::published_at.is_null()).exists().await?;
    let titles = Post::query().filter(mine).order_by(Post::title.asc()).pluck(Post::title).await?;

    Ok(Json((has_drafts, titles)))
}

// ✅ A public list of published posts, without the body column
pub async fn list() -> laravel::Result<Json<Vec<(i64, String)>>> {
    let rows = db::table("posts")
        .select(["id", "title"])
        .filter(db::col("published_at").is_not_null())
        .order_by("id")
        .limit(50)
        .get::<(i64, String)>()
        .await?;

    Ok(Json(rows))
}
```

## Why

- **Less memory and bandwidth** between the database and the app
- **Queries say what they need**, which also keeps private columns out of responses

Reference: `<docs>/models.md` (Retrieving models, Aggregates) · `<docs>/queries.md` (Select statements) · Internal: `data-relationship-counts`, `http-responses-send-only-needed`

---

## Authorize Every Record Action, and Scope Nested Routes

**Impact: CRITICAL (Prevents any logged-in user from reading, changing or deleting another user's records)**

## Why It Matters

- **Login is not permission**: every input struct a handler validates (with `Valid<T>` or `request.validate()`) must say who may submit it, or the handler does not compile (a struct nested inside it does not need its own declaration). `#[validate(authenticated)]` satisfies that check, but it "lets any logged-in user submit it". For a record, authorize with a policy: `#[validate(authorize(PostPolicy::update, route("post")))]` on the input, or `user.authorize(PostPolicy::delete, &post).await?` in the handler
- **Nested routes bind the child on its own**: "When the child parameter binds by primary key (`/users/{user}/posts/{post}`), Laravel binds it independently by default." Add `scope_bindings()` so the post must belong to the user (a child bound by a custom key such as `{post:slug}` is scoped automatically). Name the parent parameter after the parent model (`{user}`) or the child's `#[belongs_to]` field: with any other name, such as `{author}` for `Post::user`, "Laravel cannot match the two models and binds the child without scoping". When the handler binds both models and no relationship lets Laravel scope one to the other, a scoped route answers `500` instead (since 0.4.0). Scoping checks the URL, not the caller: still authorize the caller against the parent or the post
- **Hide other tenants' records**: return `Access::deny_as_not_found()` from the policy to answer `404` instead of `403`
- **Personal access tokens** (since 0.6.0): a token acts as its user, and a policy that checks only the user lets a token scoped to `posts:read` edit that user's posts. Check `user.token_can("posts:write")` in the policy (it "always returns `true`" for a browser session, so one policy serves both), or require the scope on the route (`auth-personal-access-token-scopes`)
- **A hidden button is not protection**: "the handler for the action must still call `authorize`"
- **Tested on laravel-rust 0.7.0**: with `#[validate(authenticated)]` on the update input, another user's request changed the post's title; with the policy it got `403` and the row was unchanged. A nested route without `scope_bindings` returned another user's post with `200`, and `404` with it; with the caller check, a user requesting another owner's matching URL got `404` and the owner `200`. With `scope_bindings`, `/authors/{author}/posts/{post}` still returned another user's post with `200`, and `/tags/{tag}/posts/{post}`, with a handler binding both and no `Tag::posts` or `#[belongs_to]` tag field to scope by, returned `500`. A token created with only `posts:read` changed its owner's post through a policy that checked only the user; with `token_can("posts:write")` in the policy, or `RequireScopes::all(["posts:write"])` on the route, it got `403`

## Incorrect

```rust
use laravel::model::update;
use laravel::prelude::*;

use crate::models::Post;

// ❌ Compiles: "authenticated" satisfies the who-may-submit check, but any user can edit any post
#[laravel::input(fills = Post)]
#[validate(authenticated)]
pub struct UpdatePost {
    #[validate(required, max_length(255))]
    pub title: String,
}

pub async fn update(mut post: Post, Valid(input): Valid<UpdatePost>) -> laravel::Result<Redirect> {
    update!(post { ..input }).await?;

    Ok(Redirect::back())
}
```

## Correct

```rust
use laravel::model::update;
use laravel::prelude::*;

use crate::models::{Post, PostPolicy, User};

// ✅ The input checks the policy for the post in the route before validating
#[laravel::input(fills = Post)]
#[validate(authorize(PostPolicy::update, route("post")))]
pub struct UpdatePost {
    #[validate(required, max_length(255))]
    pub title: String,
}

pub async fn update(mut post: Post, Valid(input): Valid<UpdatePost>) -> laravel::Result<Redirect> {
    update!(post { ..input }).await?;

    Ok(Redirect::back())
}

// ✅ A nested route requires the post to belong to the user in the URL,
// and the caller must be that user
pub fn routes(route: &mut Router) {
    route.middleware(laravel::auth::Authenticate).scope_bindings().group(|route| {
        route.get("/users/{user}/posts/{post}", show);
    });
}

pub async fn show(Authenticated(viewer): Authenticated<User>, user: User, post: Post) -> laravel::Result<Json<String>> {
    if viewer.id != user.id {
        laravel::abort!(404);
    }

    Ok(Json(post.title))
}
```

For a nested `resource!`, call `resource!(users::posts).scope_bindings();`. A policy method that should hide the record returns `Access::deny_as_not_found()`.

## Why

- **Every write is checked against the record**, not only against being logged in
- **Nested URLs mean ownership**: `/users/1/posts/9` cannot show user 2's post

For a full security review of a Laravel for Rust app, use the `laravel-rust-audit` skill.

Reference: `<docs>/authorization.md` (Writing policies, Policy responses, Authorizing a form) · `<docs>/validation.md` (Authorizing the request, Nested objects) · `<docs>/models.md` (Nested models) · `<docs>/api-authentication.md` (Checking scopes) · Internal: `arch-resource-handlers`, `http-input-structs`, `auth-personal-access-token-scopes`

---

## Ask for the Two-Factor Code on Every Path That Signs a User In

**Impact: CRITICAL (Prevents password resets and token logins that sign in users who turned on two-factor authentication with the password alone)**

## Why It Matters

- **Only `attempt` asks for the code by itself**: "When a user has enabled two-factor authentication, `attempt` redirects them to your challenge page. The user remains a guest until they enter a valid code." Every other path is yours to check
- **`login` skips the second factor**: "Calling `login` directly signs the user in immediately. If you sign a user in manually, such as in a password reset handler, use `auth.login(&user).with_two_factor().await?` to ask for a code when the user has enabled two-factor authentication." A password reset that ends in `auth.login(&user)` lets anyone who can read the user's email sign in without the phone. Before 0.6.0 there was no two-factor support and the docs' reset example called `login`, so older apps copied it
- **`validate` checks the password only**: "Because `validate` only checks the email address and password, include an optional `code` field when your application supports two-factor authentication". A mobile login that calls `PersonalAccessToken::create` after `validate` hands out a token that works until it is revoked ("Tokens work until you revoke them, even if the user changes or resets their password")
- **Tested on laravel-rust 0.7.0**: for a user with two-factor authentication, the Incorrect reset signed the user in (the next request to `/dashboard` got `200`) and the Incorrect token login returned a token that read `/api/user`; the Correct reset redirected to `/two-factor-challenge` with the user still a guest, the Correct token login answered `{"two_factor": true}` without a code and `422` for a wrong code, and returned a token for the current code; a user without two-factor authentication was signed in by both

## Incorrect

```rust
use laravel::auth::{Auth, Passwords, PersonalAccessToken};
use laravel::hash::Password;
use laravel::prelude::*;
use laravel::validation::invalid;
use serde_json::{Value, json};

use crate::models::User;

#[laravel::input]
#[validate(anyone)]
pub struct ResetPassword {
    #[validate(required)]
    token: String,
    #[transform(lowercase)]
    #[validate(required, email)]
    email: String,
    #[validate(required, password, confirmed)]
    password: Password,
}

// ❌ login signs the user in without asking for the two-factor code
pub async fn reset_password(
    passwords: Passwords<User>,
    auth: Auth<User>,
    Valid(form): Valid<ResetPassword>,
) -> laravel::Result<Redirect> {
    let user = passwords.reset(&form.email, &form.token, &form.password).await?;
    auth.login(&user).await?;

    Ok(Redirect::to("/dashboard"))
}

#[laravel::input]
#[validate(anyone)]
pub struct TokenLogin {
    #[transform(lowercase)]
    #[validate(required, email)]
    email: String,
    #[validate(required)]
    password: Password,
    #[validate(required, max_length(255))]
    device_name: String,
}

// ❌ The password alone buys a token that works until it is revoked
pub async fn issue_token(auth: Auth<User>, Valid(form): Valid<TokenLogin>) -> laravel::Result<Json<Value>> {
    let Some(user) = auth.validate(&form.email, &form.password).await? else {
        invalid!(email => "These credentials do not match our records.");
    };
    let token = PersonalAccessToken::create(&user, &form.device_name).await?;

    Ok(Json(json!({ "token": token.plain_text() })))
}
```

## Correct

```rust
use laravel::auth::{Auth, Passwords, PersonalAccessToken, TwoFactor};
use laravel::hash::Password;
use laravel::prelude::*;
use laravel::validation::invalid;
use serde_json::{Value, json};

use crate::models::User;

#[laravel::input]
#[validate(anyone)]
pub struct ResetPassword {
    #[validate(required)]
    token: String,
    #[transform(lowercase)]
    #[validate(required, email)]
    email: String,
    #[validate(required, password, confirmed)]
    password: Password,
}

// ✅ A user with two-factor authentication is sent to the challenge page and stays a guest
pub async fn reset_password(
    passwords: Passwords<User>,
    auth: Auth<User>,
    Valid(form): Valid<ResetPassword>,
) -> laravel::Result<Redirect> {
    let user = passwords.reset(&form.email, &form.token, &form.password).await?;
    auth.login(&user).with_two_factor().await?;

    Ok(Redirect::to("/dashboard"))
}

#[laravel::input]
#[validate(anyone)]
pub struct TokenLogin {
    #[transform(lowercase)]
    #[validate(required, email)]
    email: String,
    #[validate(required)]
    password: Password,
    #[validate(required, max_length(255))]
    device_name: String,
    code: Option<Password>,
}

// ✅ The code is checked (and used up) before a token is created
pub async fn issue_token(
    auth: Auth<User>,
    two_factor: TwoFactor<User>,
    Valid(form): Valid<TokenLogin>,
) -> laravel::Result<Json<Value>> {
    let Some(user) = auth.validate(&form.email, &form.password).await? else {
        invalid!(email => "These credentials do not match our records.");
    };
    if user.has_two_factor() {
        let Some(code) = &form.code else {
            return Ok(Json(json!({ "two_factor": true })));
        };
        two_factor.verify(&user, code).await?;
    }
    let token = PersonalAccessToken::create(&user, &form.device_name).await?;

    Ok(Json(json!({ "token": token.plain_text() })))
}
```

`User` has the `two_factor` field and the app marks its challenge page with `#[laravel::auth::page(two_factor_challenge)]`, as the shipped auth skill and the two-factor docs show. `issue_token` sits in `src/routes/api.rs`; give its tokens scopes as `auth-personal-access-token-scopes` shows.

## Why

- **The second factor protects every way in**: the login form, a reset link, and a token for a phone
- **Keep a plain `login` for the moment right after sign-up**, when the account has no second factor yet
- **Review rule**: search for `.login(&`, `.validate(&` and `PersonalAccessToken::create`; each path from a password (or a reset link) to a session or a token goes through `with_two_factor()` or `two_factor.verify`

Reference: `<docs>/two-factor-authentication.md` (Challenging users at login) · `<docs>/passwords.md` (Logging the user in after a reset) · `<docs>/api-authentication.md` (Authenticating mobile apps, Token expiration) · Internal: `auth-personal-access-token-scopes`

---

## Give Personal Access Tokens Scopes, and Check the Scope on Every Route That Writes

**Impact: HIGH (Prevents a read-only integration token from deleting data, and tokens that outlive a password change)**

## Why It Matters

- **A token can do everything by default**: "By default, a personal access token is granted every scope. If you want to restrict what a token is allowed to do, chain `.scopes(...)` when creating it"
- **A scope protects only the routes that check it**: a token made with `posts:read` passes every route that has `Authenticate` and no scope check, so the read-only token a user gave a reporting tool can delete posts. Use `RequireScopes::all` or `RequireScopes::any` on the route: "If the token lacks a required scope, Laravel returns a `403` response whose `WWW-Authenticate` header tells the client which scopes the route needs"
- **Scopes do not replace the policy**: "Scopes limit what a token can do on behalf of its owner, so you should still use a policy to verify the user's own permissions." For a browser session, `user.token_can(...)` "always returns `true`", so one policy can check both (see `auth-authorize-records`)
- **A password change does not end a token**: "Tokens work until you revoke them, even if the user changes or resets their password." Give temporary integrations `.expires_in(...)`, and call `PersonalAccessToken::revoke_all(&user)` when an account may be compromised
- **Tested on laravel-rust 0.7.0**: a token created without `.scopes` passed `token_can("posts:delete")`; a token with only `posts:read` deleted a post (`204`) on the Incorrect route, and got `403` with `WWW-Authenticate: Bearer error="insufficient_scope", scope="posts:delete"` on the Correct one while the post stayed; another user's token with `posts:delete` got `403` from the policy; a token kept working after `update_password` and got `401` after `revoke_all`; a token made with `expires_in(1.hours())` got `401` after travelling two hours

## Incorrect

```rust
use laravel::auth::{Authenticate, PersonalAccessToken};
use laravel::http::NoContent;
use laravel::prelude::*;
use serde_json::{Value, json};

use crate::models::{Post, PostPolicy, User};

#[laravel::input]
#[validate(authenticated)]
pub struct CreateToken {
    #[validate(required, max_length(255))]
    name: String,
}

// ❌ No scopes: the token may do everything its owner may do
pub async fn store(Authenticated(user): Authenticated<User>, form: Valid<CreateToken>) -> laravel::Result<Json<Value>> {
    let token = PersonalAccessToken::create(&user, &form.name).await?;

    Ok(Json(json!({ "token": token.plain_text() })))
}

// ❌ Any token of the owner can delete, whatever scopes it was given
pub fn routes(route: &mut Router) {
    route.middleware(Authenticate).group(|route| {
        route.delete("/posts/{post}", destroy);
    });
}

pub async fn destroy(Authenticated(user): Authenticated<User>, post: Post) -> laravel::Result<NoContent> {
    user.authorize(PostPolicy::delete, &post).await?;
    post.delete().await?;

    Ok(NoContent)
}
```

## Correct

```rust
use laravel::auth::{Authenticate, PersonalAccessToken, RequireScopes};
use laravel::http::NoContent;
use laravel::prelude::*;
use serde_json::{Value, json};

use crate::models::{Post, PostPolicy, User};

#[laravel::input]
#[validate(authenticated)]
pub struct CreateToken {
    #[validate(required, max_length(255))]
    name: String,
    #[validate(min_items(1), distinct, each(one_of(["posts:read", "posts:delete"])))]
    scopes: Vec<String>,
}

// ✅ The user picks scopes from a fixed list
pub async fn store(Authenticated(user): Authenticated<User>, form: Valid<CreateToken>) -> laravel::Result<Json<Value>> {
    let token = PersonalAccessToken::create(&user, &form.name).scopes(&form.scopes).await?;

    Ok(Json(json!({ "token": token.plain_text() })))
}

// ✅ The route needs the scope, and the policy still checks the owner
pub fn routes(route: &mut Router) {
    route.middleware(Authenticate).group(|route| {
        route.delete("/posts/{post}", destroy).middleware(RequireScopes::all(["posts:delete"]));
    });
}

pub async fn destroy(Authenticated(user): Authenticated<User>, post: Post) -> laravel::Result<NoContent> {
    user.authorize(PostPolicy::delete, &post).await?;
    post.delete().await?;

    Ok(NoContent)
}
```

Register `store` in `src/routes/web.rs` behind `Authenticate` and `RequirePassword::default()`, so only a browser session that has just confirmed the password can create tokens (a stolen session cookie alone cannot mint a token that outlives a password reset), and `routes` in `src/routes/api.rs`.

## Why

- **A token does only what its name says**: a leaked reporting token cannot delete anything
- **Review rule**: for each route in `src/routes/api.rs` that writes, find the `RequireScopes` on the route or the `token_can` in its policy, and for each `PersonalAccessToken::create`, the `.scopes(..)`

Reference: `<docs>/api-authentication.md` (Token scopes, Token expiration, Checking scopes, Revoking tokens) · Internal: `auth-authorize-records`, `auth-two-factor-on-every-login`

---

## Keep Handlers to the Seven Actions, and Make Other Operations Their Own Resource

**Impact: HIGH (Avoids handlers that resource! never routes, and modules that grow into controllers with a dozen verbs)**

## Why It Matters

- **The practice**: one module per resource under `src/http/handlers/`, using only the action names `index`, `create`, `store`, `show`, `edit`, `update` and `destroy`. An operation that is not one of them, such as publishing a post, becomes a resource of its own (`published_posts::store` and `published_posts::destroy`)
- **What goes wrong**: `resource!(posts)` routes only functions with an action's name: "Each public function in `photos` that has an action's name gets that action's route". A `pub async fn publish` in `posts.rs` compiles, and no route reaches it. Nothing warns
- **Folders are not parents**: `resource!(admin::users)` treats `admin` as a parent resource and routes `/admin/{admin}/users`. Import the module and add the prefix with a group instead
- **Typed links**: link and redirect with `route!` and `redirect!` and the handler function, not a string URL: "renaming or removing a handler produces a compile-time error instead of a broken link". `route!` can still fail at runtime (a `500`) when the handler has no route, for example one excluded from `resource!`

## Incorrect

```rust
// src/http/handlers/posts.rs
use laravel::model::update;
use laravel::prelude::*;

use crate::models::{Post, PostPolicy, User};

pub async fn show(post: Post) -> laravel::Result<Json<String>> {
    if post.published_at.is_none() {
        laravel::abort!(404);
    }

    Ok(Json(post.title))
}

// ❌ A custom verb next to the actions: resource!(posts) never routes it,
// and a string URL breaks silently when the route changes
pub async fn publish(Authenticated(user): Authenticated<User>, mut post: Post) -> laravel::Result<Redirect> {
    user.authorize(PostPolicy::update, &post).await?;

    update!(post { published_at: laravel::now() }).await?;

    Ok(Redirect::to(format!("/posts/{}", post.id)))
}
```

## Correct

```rust
// src/http/handlers/published_posts.rs: publishing is a resource with the standard action names
use laravel::model::update;
use laravel::prelude::*;

use crate::http::handlers::posts;
use crate::models::{Post, PostPolicy, User};

pub async fn store(Authenticated(user): Authenticated<User>, mut post: Post) -> laravel::Result<Redirect> {
    user.authorize(PostPolicy::update, &post).await?;

    update!(post { published_at: laravel::now() }).await?;

    Ok(redirect!(posts::show, &post))
}
```

```rust
// src/routes/web.rs: posts.rs defines show, so resource!(posts) routes the redirect target;
// the sub-resource gets an explicit route next to it (an unpublish action would be
// published_posts::destroy on route.delete)
use laravel::prelude::*;
use laravel::routing::resource;

use crate::http::handlers::{posts, published_posts};

pub fn routes(route: &mut Router) {
    resource!(posts);
    route.post("/posts/{post}/publish", published_posts::store);
}
```

For a folder of handlers that is not a resource, such as admin pages: `route.prefix("/admin").group(|route| { resource!(users); });` after `use crate::http::handlers::admin::users;`.

## Why

- **Every handler is reachable**: the module's functions match the routes `resource!` creates, or have a route of their own
- **Small, predictable modules**: each operation has a home, instead of `posts.rs` collecting `publish`, `archive` and `export`

Reference: `<docs>/routing.md` (Resource routes, Nest a resource in its parent's module, Prefixes) · `<docs>/urls.md` (URLs for routes) · `<docs>/handlers.md` · Internal: `auth-authorize-records`

---

## Read Settings Through Config Sections, Never std::env::var

**Impact: HIGH (Catches missing settings at boot instead of as a 500, and keeps tests' settings visible to the code)**

## Why It Matters

- **The practice**: give each service's settings a struct that derives `Section`, with each field naming its variable: "a struct that derives `Section`, with each field naming the environment variable it reads". Handlers take `Section<T>`; jobs and commands read `laravel::config().section::<T>()`
- **Checked at boot**: with `required`, "your application won't start without it", and an invalid value such as `APP_DEBUG=maybe` lists every problem before the server starts
- **What goes wrong with `std::env::var`**: it works in production (since 0.7.0 the app loads `.env` into the process environment before it is built, without replacing variables already set), but a missing key surfaces only when a request reaches it, as a panic or an error and a `500`. In tests it ignores the test's settings: the test app reads `.env`, `.env.testing` and `with_env` into its own configuration and leaves the process environment unchanged, so those values never reach `std::env::var`
- **Not every value**: framework settings (database, cache, mail) already have sections; add your own for your services
- **Tested on laravel-rust 0.7.0**: in a test app built with `.with_env("STRIPE_KEY", ..)`, the `std::env::var` handler returned `500` and the `Section` handler saw the test's key

## Incorrect

```rust
// ❌ Read from the process environment: unchecked at boot, invisible to the test's settings
pub async fn store() -> laravel::Result<String> {
    let key = std::env::var("STRIPE_KEY").expect("STRIPE_KEY is set");

    Ok(format!("charging with a key of {} characters", key.len()))
}
```

## Correct

```rust
// src/config/services.rs
use laravel::config::Section;
use laravel::time::ExactDuration;

#[derive(Clone, Section)]
pub struct Stripe {
    #[env("STRIPE_KEY", required)]
    pub key: String,
    #[env("STRIPE_TIMEOUT", seconds, default = 10)]
    pub timeout: ExactDuration,
}

// ✅ A handler takes the section; the app refuses to start without STRIPE_KEY
pub async fn store(stripe: Section<Stripe>) -> laravel::Result<String> {
    Ok(format!("charging with {} (timeout {:?})", stripe.key.len(), stripe.timeout))
}

// ✅ A job or command reads the same section
pub fn stripe_key() -> String {
    laravel::config().section::<Stripe>().key.clone()
}
```

In a test, set the value with an app factory: `app::testing::configure().with_env("STRIPE_KEY", "test-key").create()`, and the handler sees it.

## Why

- **Fail fast**: a missing or invalid setting stops the deploy, not a customer's request
- **One source of truth**: every setting has a name, a type and a default in one struct, and tests can change it

Reference: `<docs>/configuration.md` (Your own configuration sections, Reading environment variables, Configuration in tests) · `<docs>/testing.md` · Internal: `arch-container-services`

---

## Register Clients as Container Services, and Keep Domain Actions as Plain Functions

**Impact: HIGH (Prevents per-user data leaking through shared services, 500s from services registered under the wrong type, and empty service structs)**

## Why It Matters

- **What belongs in the container**: "Reserve the container for types that hold configuration, external clients, shared state, or a trait contract you want to swap in tests." Register them with `#[singleton]` (one instance) or `#[bind]` (a fresh one each time) next to their code, and take them as `Inject<T>`
- **What does not**: "Stateless domain logic, such as placing an order or building an export, doesn't need an empty struct registered as a singleton. Write plain `pub async fn` functions", in `src/actions/` or a domain module
- **A singleton is shared by every request**: "a service's fields hold what every request shares, never anything about one request. Pass the current user and other per-request values to its methods instead." A field set by one request is read by another, from another user
- **Register `T`, not `Arc<T>`**: "`Inject<Stripe>` looks for it under `Stripe`." Registered as `Arc<Stripe>`, every request that injects `Stripe` fails with a server error
- **Built on first use**: "If a factory fails, such as when its server is down, the first request that needs the service fails", and the next request tries again

## Incorrect

```rust
use std::sync::Mutex;

use laravel::container::singleton;

use crate::models::User;

// ❌ Per-request data in a singleton: concurrent requests overwrite each other's user
pub struct Checkout {
    current_user: Mutex<Option<User>>,
}

#[singleton]
async fn checkout() -> laravel::Result<Checkout> {
    Ok(Checkout { current_user: Mutex::new(None) })
}

impl Checkout {
    pub fn set_user(&self, user: User) {
        *self.current_user.lock().expect("checkout lock") = Some(user);
    }

    pub fn customer_email(&self) -> Option<String> {
        self.current_user.lock().expect("checkout lock").as_ref().map(|u| u.email.clone())
    }
}
```

## Correct

```rust
use laravel::container::singleton;
use laravel::prelude::*;

use crate::models::User;

// ✅ The singleton holds only what every request shares; the user is an argument
pub struct Checkout {
    currency: String,
}

#[singleton]
async fn checkout() -> laravel::Result<Checkout> {
    Ok(Checkout { currency: "usd".to_owned() })
}

impl Checkout {
    pub fn describe(&self, user: &User, cents: i64) -> String {
        format!("{} pays {cents} {}", user.email, self.currency)
    }
}

pub async fn store(Authenticated(user): Authenticated<User>, checkout: Inject<Checkout>) -> String {
    checkout.describe(&user, 2_000)
}

// ✅ Stateless domain logic is a plain function, not a service
pub async fn publish(mut post: crate::models::Post) -> laravel::Result<crate::models::Post> {
    laravel::model::update!(post { published_at: laravel::now() }).await?;

    Ok(post)
}
```

In tests, replace a service before the first request that uses it, with a value of the same type: `let checkout = app.swap(Checkout::fake());`, where `Checkout::fake()` returns a `Checkout`. `swap` registers its argument under that argument's own type, so swapping in a separate `FakeCheckout` struct leaves handlers that take `Inject<Checkout>` on the real one. For a trait contract, handlers take `Inject<dyn Billing>` and tests use `app.swap_as(fake as Arc<dyn Billing>)`.

## Why

- **No cross-user leaks**: shared state holds only shared things
- **Less ceremony**: plain functions for domain steps can be called from handlers, jobs and commands, and tested directly

Reference: `<docs>/container.md` (Singletons and shared state, Registering services with attributes, Building a fresh service each time, Trait contracts) · `<docs>/testing.md` (Swapping services) · Internal: `arch-config-sections`

---

## Read Input Through Valid<T> and Query<T>, Never parse for Validated Structs

**Impact: HIGH (Prevents validation and authorization being skipped silently, and handlers that do not compile for argument order)**

## Why It Matters

- **The practice**: a request body goes through a `#[laravel::input]` struct with `#[validate(..)]` rules, taken as `Valid<T>`; a query string goes through `#[laravel::query]` and `Query<T>`
- **Who may submit is required**: "a handler that validates a type without `anyone`, `authenticated`, or an `authorize` function doesn't compile." Choose deliberately: `authenticated` is not authorization (`auth-authorize-records`)
- **Argument order**: "`Valid<T>` and `Request` both read the request's body, and a body can only be read once. So a handler may take only one of them, and it must be the handler's last argument." In the wrong place, the route fails to compile with "this function can't handle requests". Take `ValidRequest<T>` when you also need the request
- **`parse` skips the rules**: `request.parse::<T>()` only deserializes, for structs "When you don't need validation rules". On a struct with `#[validate]` rules and an `authorize` check, it compiles and runs **neither**. Use `request.validate::<T>()` when you need the request first
- **Not Axum's extractors**: Axum's `Form`, `Json` and `Query` "respond with plain text and skip your application's error handling, so the user never sees their errors"
- **Query errors are `400`**: a missing or invalid required query field returns `400 Bad Request`, not `422`
- **Tested on laravel-rust 0.7.0**: a 600-character body passed through `parse` despite `max_length(500)` (`200`); through `request.validate()` it got `422`

## Incorrect

```rust
use laravel::prelude::*;

#[laravel::input]
#[validate(authenticated)]
pub struct StoreComment {
    #[validate(required, max_length(500))]
    pub body: String,
}

// ❌ parse deserializes only: max_length never runs, and neither would an authorize check
pub async fn store(request: Request) -> laravel::Result<String> {
    let comment: StoreComment = request.parse()?;

    Ok(format!("saved {} characters", comment.body.len()))
}
```

## Correct

```rust
use laravel::prelude::*;

#[laravel::input]
#[validate(authenticated)]
pub struct StoreComment {
    #[validate(required, max_length(500))]
    pub body: String,
}

#[laravel::query]
pub struct CommentFilters {
    #[default = 1]
    #[validate(min_value(1))]
    pub page: u32,
}

// ✅ Valid<T> runs the rules and the who-may-submit check, and comes last
pub async fn store(Query(filters): Query<CommentFilters>, Valid(comment): Valid<StoreComment>) -> String {
    format!("saved {} characters from page {}", comment.body.len(), filters.page)
}

// ✅ When the handler needs the request first, validate through it
pub async fn store_with_request(request: Request) -> laravel::Result<String> {
    let comment: StoreComment = request.validate().await?;

    Ok(format!("saved {} characters", comment.body.len()))
}
```

## Why

- **Rules always run**: every body that reaches the handler passed validation and the access check
- **Users see their errors**: failed validation redirects back with errors and old input, or returns `422` JSON

Reference: `<docs>/validation.md` (Authorization and rules from the request, Validating in a handler) · `<docs>/handlers.md` (Handler arguments) · `<docs>/requests.md` (Input, Query string input) · Internal: `auth-authorize-records`, `http-partial-updates`

---

## Use Sometimes<T> for Partial Updates

**Impact: HIGH (Prevents a PATCH or a changed-fields-only form from clearing every column the client did not send)**

## Why It Matters

- **What goes wrong**: "An `Option` field writes `NULL` when omitted from the request. This matches HTML forms, which submit every field ... A JSON `PATCH` request or an Inertia form sending only changed fields omits untouched fields, so an `Option` field would clear those columns." It compiles and returns success
- **The fix**: declare those fields `Sometimes<T>`. "Omitted fields decode as `Sometimes::Missing` and are skipped by `..input`, preserving their existing column values." For a nullable column, `Sometimes<Option<T>>`: an explicit `null` "decodes as `Present(None)` and clears the column"
- **`required` changes meaning**: on a `Sometimes` field it means "not empty, if sent". So a PATCH input makes required fields `Sometimes<String>` too; a plain `String` field would reject a PATCH that leaves it out with `422`
- **When `Option` is right**: a classic HTML form that always submits every field
- **Not for create forms**: "`create!` also skips missing `Sometimes` fields so their columns receive database defaults. Omit `Sometimes` on fields that a creation form must always supply"
- **Tested on laravel-rust 0.7.0**: a PATCH with `{"title": "new"}` cleared the omitted `Option` column (`summary`) and kept the `Sometimes` one

## Incorrect

```rust
use laravel::model::update;
use laravel::prelude::*;

use crate::models::{Post, PostPolicy};

// ❌ An Option field: a PATCH that sends only the title sets summary to NULL
#[laravel::input(fills = Post)]
#[validate(authorize(PostPolicy::update, route("post")))]
pub struct UpdatePost {
    #[validate(required, max_length(255))]
    pub title: String,
    pub summary: Option<String>,
}

pub async fn update(mut post: Post, Valid(input): Valid<UpdatePost>) -> laravel::Result<Json<Post>> {
    update!(post { ..input }).await?;

    Ok(Json(post))
}
```

## Correct

```rust
use laravel::model::update;
use laravel::prelude::*;
use laravel::validation::Sometimes;

use crate::models::{Post, PostPolicy};

// ✅ Omitted fields are left alone; an explicit null clears summary
#[laravel::input(fills = Post)]
#[validate(authorize(PostPolicy::update, route("post")))]
pub struct UpdatePost {
    #[validate(required, max_length(255))]
    pub title: Sometimes<String>,
    pub summary: Sometimes<Option<String>>,
}

pub async fn update(mut post: Post, Valid(input): Valid<UpdatePost>) -> laravel::Result<Json<Post>> {
    update!(post { ..input }).await?;

    Ok(Json(post))
}
```

## Why

- **The write matches the request**: only the fields the client sent change, as PHP's `update($request->validated())` did
- **Three states, not two**: "not sent", "sent as null" and "sent with a value" are different requests

Reference: `<docs>/models.md` (Fill structs, Updating only the fields a request sends) · `<docs>/validation.md` (Optional fields) · Internal: `data-writes-with-fill-structs`, `http-input-structs`

---

## Give Expected Errors a Status, and Keep 500 for Failures

**Impact: HIGH (Stops expected outcomes such as conflicts and missing records being reported as server errors and shown as "Server Error")**

## Why It Matters

- **Default is 500**: "Unless the error specifies a status code, Laravel responds with `500 Internal Server Error`." A domain error returned with `?` without a status is logged and reported as a failure, and with `APP_DEBUG=false` "Laravel replaces failure messages with `"Server Error"`", so the user never sees "This time slot is already booked"
- **The fix**: "derive `Status` and add `#[status(..)]`". Expected outcomes, "any non-`5xx` status", are not reported, and JSON responses include the error's message
- **Missing records**: `find_or_fail` and `first_or_fail` return `ModelNotFound`, which "carries a status of `404`"; on `db::table` queries, `find_or_fail` and `first_or_fail` also answer `404` (since 0.4.0); on an `Option`, use `.or_abort(404)?`
- **Panics**: `.unwrap()` on request data "catches the panic, logs the file and line where it happened, and renders a `500`". Return an error instead
- **Tests hide the difference**: the test configuration runs with `APP_DEBUG=true`, so assert the status (`assert_status(409)`), not only the message
- **Tested on laravel-rust 0.7.0**: the error without `Status` returned `500`; with `#[status(409)]`, `409`. A missing row from `Post::find_or_fail`, `db::table("posts").find_or_fail(id)` and `db::table("posts").filter(..).first_or_fail()` returned `404`

## Incorrect

```rust
use laravel::prelude::*;

// ❌ No status: a double booking is a 500 server error, reported and logged as a failure
#[derive(Debug, thiserror::Error)]
#[error("This time slot is already booked")]
pub struct BookingConflict;

pub async fn store(Params(slot): Params<u32>) -> laravel::Result<String> {
    if slot == 9 {
        return Err(BookingConflict.into());
    }

    Ok(format!("booked {slot}"))
}
```

## Correct

```rust
use laravel::errors::Status;
use laravel::prelude::*;

use crate::models::Post;

// ✅ The status travels with the error: a 409 with its message, not reported as a failure
#[derive(Debug, thiserror::Error, Status)]
#[error("This time slot is already booked")]
#[status(409)]
pub struct BookingConflict;

pub async fn store(Params(slot): Params<u32>) -> laravel::Result<String> {
    if slot == 9 {
        return Err(BookingConflict.into());
    }

    Ok(format!("booked {slot}"))
}

// ✅ A missing (or unpublished) post is a 404, from first_or_fail or or_abort
pub async fn show(Params(id): Params<i64>) -> laravel::Result<Json<String>> {
    let post = Post::query().filter(Post::id.eq(id) & Post::published_at.is_not_null()).first_or_fail().await?;

    Ok(Json(post.title))
}

pub async fn latest() -> laravel::Result<Json<String>> {
    let post = Post::query()
        .filter(Post::published_at.is_not_null())
        .order_by(Post::id.desc())
        .first()
        .await?
        .or_abort(404)?;

    Ok(Json(post.title))
}
```

## Why

- **Users see the right message**: a conflict says so, with a `409`
- **Error reports mean bugs**: only real failures reach the logs and your error tracker

Reference: `<docs>/errors.md` (Errors with their own status, Aborting when a condition holds, Panics, Debug mode) · `<docs>/models.md` (Retrieving models) · `<docs>/queries.md` (Retrieving rows) · `<docs>/testing.md` (Available assertions) · Internal: `http-input-structs`

---

## Send Pages and API Clients Only the Fields They Need

**Impact: HIGH (Prevents every model column, including private ones, reaching the browser through props or JSON)**

## Why It Matters

- **Models serialize every column**: "Because `#[model]` derives `Serialize` automatically, you can return models directly ... By default, every column on your struct is included in the serialized output." `props! { post }` and `Json(post)` send them all, and Inertia embeds the first visit's props in the HTML
- **Props are public**: "Every prop is sent to the browser and visible to anyone inspecting the page. Send only what the page needs and mark private model fields with `#[serde(skip)]`"
- **Secrets are guarded, other columns are not**: `PasswordHash`, `RememberToken` and `Encrypted<T>` do not serialize, and `#[model]` rejects them unless they are marked `#[serde(skip)]` or `#[serde(skip_serializing)]`. An `api_token: String`, an `internal_note` or an `is_admin` flag has no such protection
- **Loaded relationships go too**: only *unloaded* relationships are left out ("omitted from JSON unless you eager-load them with `with`"). `Post::query().with(Post::user)` followed by `props! { posts }` sends every author's columns, such as `email` and `is_admin`
- **Shared props go to every page**: a whole `User` in `HandleInertiaRequests::share` is sent on every request
- **API statuses**: use `Created` (201) after creating and `NoContent` (204) after deleting
- **Tested on laravel-rust 0.7.0**: a page rendered with `props! { post }` sent every column in its props, including `user_id` and `deleted_at`; with the response struct, the `post` prop was exactly `id`, `title` and `body`, and a draft was a `404` for a guest and for a signed-in user

## Incorrect

```rust
use laravel::inertia::{self, Page, props};

use crate::models::Post;

// ❌ The whole model: every column, now and any added later, goes to the browser
pub async fn show(post: Post) -> Page {
    inertia::render("Posts/Show", props! { post })
}
```

## Correct

```rust
use laravel::http::{Created, NoContent};
use laravel::inertia::{self, Page, props};
use laravel::model::create;
use laravel::prelude::*;
use serde::Serialize;

use crate::models::{Post, User};

// ✅ A response struct names exactly what the page and the API send
#[derive(Serialize)]
pub struct PostSummary {
    pub id: i64,
    pub title: String,
    pub body: String,
}

impl From<Post> for PostSummary {
    fn from(post: Post) -> Self {
        Self { id: post.id, title: post.title, body: post.body }
    }
}

// ✅ A public page shows published posts only; a draft is a 404
pub async fn show(post: Post) -> laravel::Result<Page> {
    if post.published_at.is_none() {
        laravel::abort!(404);
    }

    Ok(inertia::render("Posts/Show", props! { post => PostSummary::from(post) }))
}

#[laravel::input(fills = Post)]
#[validate(authenticated)]
pub struct NewPost {
    #[validate(required, max_length(255))]
    pub title: String,
    #[validate(required)]
    pub body: String,
}

pub async fn store(Authenticated(user): Authenticated<User>, Valid(input): Valid<NewPost>) -> laravel::Result<Created<PostSummary>> {
    let post = create!(Post { user: &user, ..input }).await?;

    Ok(Created(post.into()))
}

pub async fn destroy(Authenticated(user): Authenticated<User>, post: Post) -> laravel::Result<NoContent> {
    user.authorize(crate::models::PostPolicy::delete, &post).await?;

    post.delete().await?;

    Ok(NoContent)
}
```

Some other rules return `Json<Post>` to keep their examples short; in an app, apply this rule to them too.

## Why

- **New columns stay private by default**: adding a column to the model does not publish it
- **Smaller pages**: props carry what the page renders, not the whole row

Reference: `<docs>/models.md` (Serializing models) · `<docs>/inertia.md` (Props, Shared data) · `<docs>/responses.md` (Created and no content) · Internal: `auth-authorize-records`, `data-select-only-needed`

---

## Put Middleware That Needs the User or Session in the Web Group or on Routes

**Impact: MEDIUM (Avoids middleware that fails every request, or never sees the user, because it runs before the session starts)**

## Why It Matters

- **Order**: global middleware, then the `web` or `api` group, then route-group middleware, then route middleware
- **Global runs too early**: "Global middleware run before Laravel matches a route ... They also run before the `web` group starts the session, so they can't see the session or the logged-in user. A middleware that needs either one belongs on your routes, or in the `web` group, where it runs after `StartSession`"
- **What goes wrong**: a global middleware that takes `Auth<User>` fails every request with a server error (`can't authenticate the user: this route has no request guard and no session`). One that calls `request.authenticated()` sees a guest every time
- **Global cannot be skipped**: "`without_middleware` can't exclude a global middleware"
- **Body input**: middleware "won't see the fields of a form or JSON body at first"; call `request.load_input().await?` before `parse`
- **Tests can hide it**: `acting_as` puts the user on the request directly, so even a global middleware sees it in a test. Test with a real login when the middleware depends on the session

## Incorrect

```rust
use laravel::foundation::ApplicationBuilder;
use laravel::http::{Next, Request, Response, middleware};

#[middleware]
pub async fn only_signed_in(request: Request, next: Next) -> laravel::Result<Response> {
    if !request.authenticated().await? {
        laravel::abort!(403);
    }

    Ok(next.run(request).await)
}

// ❌ Appended as global middleware: it runs before the session starts, so every visitor is a guest
pub fn register(builder: ApplicationBuilder) -> ApplicationBuilder {
    builder.with_middleware(|middleware, _| {
        middleware.append(only_signed_in);
    })
}
```

## Correct

```rust
use laravel::http::{Next, Request, Response, middleware};
use laravel::prelude::*;

#[middleware]
pub async fn only_signed_in(request: Request, next: Next) -> laravel::Result<Response> {
    if !request.authenticated().await? {
        laravel::abort!(403);
    }

    Ok(next.run(request).await)
}

pub async fn dashboard() -> &'static str {
    "Your dashboard"
}

// ✅ On the routes that need a user: they run after the web group's StartSession,
// and the login, registration and password reset routes stay outside the group
pub fn routes(route: &mut Router) {
    route.middleware(only_signed_in).group(|route| {
        route.get("/dashboard", dashboard);
    });
}
```

Do not append a guard like this to the whole `web` group: it would turn guests away from the login form too. The `web` group (`middleware.web(|web| { web.append(..); })` in `src/app.rs`) suits middleware that reads the user on every page without blocking guests. To send guests to the login page instead of a `403`, use the framework's `laravel::auth::Authenticate`.

## Why

- **Middleware sees what it checks**: the session and the user exist when it runs
- **Guests still reach the login form**: the guard covers only the routes that need a user
- **Exclusions work**: route and group middleware can be skipped with `without_middleware`; global middleware cannot

Reference: `<docs>/middleware.md` (Global middleware, Assigning middleware to routes, Middleware groups, Ordering) · `<docs>/requests.md` (Input in middleware) · `<docs>/session.md` · Internal: `auth-authorize-records`

---

## Run Independent Queries and Calls Concurrently With laravel::task

**Impact: HIGH (Cuts handler latency from the sum of its calls to the slowest one, without losing the application context)**

## Why It Matters

- **The practice**: when a handler needs several independent results, run them together with `task::try_join!` (stops at the first error) or `task::join!`. "Pass the futures without `.await`, since the macro awaits them for you." For a list of items, `task::map(items, limit, ..)` caps how many run at once and "returns the results in the order of the input items"
- **Sequential awaits**: `a.await?; b.await?;` works, but takes the sum of both latencies
- **Not `tokio::spawn`**: "Prefer these helpers over `tokio::spawn`: they propagate the application's context and tracing span." Code in a raw `tokio::spawn` that touches `laravel::config()`, the container or the cache panics: `` `laravel::config()` can only be used inside the application ``
- **Not inside a transaction**: a transaction holds one connection, so joined queries inside it still take turns (in the crate source, the connection sits behind a lock), and "A query from a task started with `task::spawn` fails, because the task could outlive the transaction"
- **`map` limit**: a limit of `0` panics

## Incorrect

```rust
use laravel::prelude::*;

use crate::models::{Post, User};

// ❌ Three independent queries, one after the other
pub async fn dashboard() -> laravel::Result<Json<(u64, u64, u64)>> {
    let users = User::query().count().await?;
    let posts = Post::query().count().await?;
    let drafts = Post::query().filter(Post::published_at.is_null()).count().await?;

    Ok(Json((users, posts, drafts)))
}
```

## Correct

```rust
use laravel::prelude::*;
use laravel::task;

use crate::models::{Post, User};

// ✅ The three queries run concurrently; the handler waits for the slowest
pub async fn dashboard() -> laravel::Result<Json<(u64, u64, u64)>> {
    let (users, posts, drafts) = task::try_join!(
        User::query().count(),
        Post::query().count(),
        Post::query().filter(Post::published_at.is_null()).count(),
    )?;

    Ok(Json((users, posts, drafts)))
}

// ✅ Many independent API calls, at most 5 at a time, results in input order
// (for many rows from your own database, one query with is_in is better than many)
pub async fn prices(skus: Vec<String>) -> laravel::Result<Vec<serde_json::Value>> {
    let prices = task::map(skus, 5, async |sku| {
        laravel::http::client::get("https://api.example.com/prices/{sku}")
            .url_parameters([("sku", sku)])
            .timeout(2.seconds())
            .ensure_successful()
            .await?
            .json::<serde_json::Value>()
    })
    .await?;

    Ok(prices)
}
```

## Why

- **Faster pages** for free when the work is independent
- **Context kept**: logs, tracing, config and the container work inside the concurrent tasks

Reference: `<docs>/tasks.md` (Running operations concurrently, Limiting concurrency) · `<docs>/context.md` · `<docs>/database.md` (Transactions) · Internal: `run-blocking-work`, `run-background-vs-queue`

---

## Move Blocking and CPU-Heavy Work to spawn_blocking

**Impact: HIGH (Stops one slow request or job from stalling every other request on the same thread, and blocking code that ignores job timeouts)**

## Why It Matters

- **What blocks**: "CPU-intensive work or synchronous libraries (like image resizing or building a large export) block their OS thread until finished, delaying other requests sharing that thread." So do `std::thread::sleep`, `std::fs` and blocking clients inside async code
- **The fix**: `task::spawn_blocking(move || ..)` "runs the closure on a dedicated blocking thread pool while preserving your application context". Wait with `task::sleep(..)`, never `std::thread::sleep`
- **Not needed for I/O**: "Database queries and HTTP client requests are already async and do not need `spawn_blocking`"
- **Jobs**: a timeout cancels a job "at its next `.await` point", so blocking code on the async thread keeps running past its timeout and holds the worker's thread. In `spawn_blocking` the timeout fires on time and frees the worker, but the closure keeps running (next point), so a retry can overlap it: bound the work itself (a row limit, or a deadline the closure checks) and keep its side effects safe to repeat
- **It cannot be cancelled**: "Once a blocking closure starts running, it cannot be cancelled mid-flight; wrapping its handle in `task::timeout` stops waiting ... but the closure itself still runs to completion", and server shutdown does not wait for it

## Incorrect

```rust
use crate::models::Post;

fn build_csv(titles: &[String]) -> String {
    titles.iter().map(|t| format!("\"{}\"\n", t.replace('"', "\"\""))).collect()
}

// ❌ Building a large export on the async thread: every request on this thread waits
pub async fn export() -> laravel::Result<String> {
    let titles = Post::query().filter(Post::published_at.is_not_null()).order_by(Post::id.asc()).pluck(Post::title).await?;

    Ok(build_csv(&titles))
}
```

## Correct

```rust
use laravel::task;

use crate::models::Post;

fn build_csv(titles: &[String]) -> String {
    titles.iter().map(|t| format!("\"{}\"\n", t.replace('"', "\"\""))).collect()
}

// ✅ The query is async and bounded; the CPU work runs on the blocking pool
pub async fn export() -> laravel::Result<String> {
    let titles = Post::query()
        .filter(Post::published_at.is_not_null())
        .order_by(Post::id.asc())
        .limit(10_000)
        .pluck(Post::title)
        .await?;

    let csv = task::spawn_blocking(move || build_csv(&titles)).await?;

    Ok(csv)
}
```

For complete exports, dispatch a job that reads the rows with `chunk_by_id` and writes the file to storage as it goes, instead of building it in the request.

## Why

- **One slow request stays one slow request**
- **Job timeouts fire on time** when blocking work is off the async thread; the work itself stays bounded by its own limit

Reference: `<docs>/tasks.md` (Blocking work, Time limits and pauses) · `<docs>/queues.md` (Retries and timeouts) · Internal: `run-concurrent-work`, `jobs-payloads-retries-idempotency`

---

## Use Background Tasks Only for Best-Effort Work; Queue What Must Happen

**Impact: HIGH (Prevents receipts, charges and webhooks being lost on a crash or deploy, and tests that race the work they assert)**

## Why It Matters

- **Background is not a queue**: "Background work is not a replacement for a queue. Tasks are not retried on failure and any unfinished work is lost if the process exits unexpectedly. For work that must succeed reliably, such as charging a card or sending a receipt, dispatch a queued job instead"
- **The same holds for** `dispatch_background` events ("kept only in memory and are not retried"), `mail::send_background` ("will not retry or survive a restart"), `db::after_commit` callbacks and `task::spawn`
- **Writing background tasks**: "Capture owned values like IDs with `async move`, and avoid reading the request or session inside the task since it may outlive the HTTP response." Errors the task returns are reported like a handler's ("Laravel reports any errors or panics as it does for handlers"); `task::spawn` errors are not. `task::background(..)` itself returns a `503` error once shutdown has started: propagate it with `?` when the task is the request's main work, but log it when the task is optional and the request has already queued its real work, so a client does not retry (and queue it twice) over a cache warm
- **Queued means durable only on a durable driver**: `database`, `redis` or `sqs` with a running worker. `sync` runs the job inline, and `discard` drops it. Inside a transaction the job is pushed after the commit; if that push fails, `db::transaction` returns the error while the data stays committed ("retry dispatching the job rather than rerunning the transaction"), so work that must eventually happen also needs a record you can reconcile
- **Finish callbacks are not background work**: `context::on_finish(..)` runs cleanup when a request, command or job finishes, even after an error, but "For HTTP requests, finish callbacks run before the response is sent. If you don't want a callback to delay the response, spawn a background task instead." Use it for cleanup such as removing a temporary directory, not to defer work
- **Tests race it**: the handler does not wait for the background work, which may or may not have run when the response arrives, so asserting its side effect right after the request is flaky. Put the work in a named function and test that function, or queue it and assert with `queue::fake()`
- **Tested on laravel-rust 0.7.0**: a request returned its response while the background task it started was still held at a gate, before the task's cache write; the write happened only after the gate opened. A cache write in `context::on_finish` had already happened when the response arrived

## Incorrect

```rust
use laravel::prelude::*;
use laravel::task;

async fn send_receipt(order_id: i64) -> laravel::Result<()> {
    laravel::cache::put(&format!("receipt:{order_id}"), true, 10.minutes()).await
}

// ❌ Called by the checkout handler after it saves the order: the receipt is lost if the
// process restarts before it runs, and never retried on failure
pub async fn order_placed(order_id: i64) -> laravel::Result<()> {
    task::background(async move { send_receipt(order_id).await })?;

    Ok(())
}
```

## Correct

```rust
use laravel::prelude::*;
use laravel::queue::{Queueable, job};
use laravel::task;

#[derive(Queueable)]
pub struct SendReceipt {
    pub order_id: i64,
}

#[job(name = "orders.send-receipt", tries = 5)]
impl SendReceipt {
    async fn handle(self) -> laravel::Result<()> {
        laravel::cache::put(&format!("receipt:{}", self.order_id), true, 10.minutes()).await
    }
}

// ✅ Called by the checkout handler after it saves the order. Must-happen work is queued:
// retried, and visible in failed jobs
pub async fn order_placed(order_id: i64) -> laravel::Result<()> {
    SendReceipt { order_id }.dispatch().await?;

    // Best-effort work, such as warming a cache, may stay in the background; the receipt is
    // already queued, so a background task refused during shutdown is logged, not returned
    if let Err(error) = task::background(async move {
        laravel::cache::put(&format!("recent-order:{order_id}"), true, 1.minutes()).await
    }) {
        tracing::warn!(%error, order_id, "skipped warming the recent-order cache");
    }

    Ok(())
}
```

## Why

- **Important work survives** a deploy or crash, on a durable queue driver with a worker
- **Failures are retried and recorded** instead of disappearing

Reference: `<docs>/tasks.md` (Background work, Spawned tasks) · `<docs>/context.md` (Finish callbacks) · `<docs>/queues.md` (Dispatching jobs, Testing) · `<docs>/events.md` (Background dispatch) · `<docs>/mail.md` · Internal: `jobs-payloads-retries-idempotency`, `data-transactions`

---

## Treat HTTP Error Statuses as Errors, and Bound Every Outgoing Call

**Impact: HIGH (Prevents 500 responses from other services being handled as success, and slow APIs holding requests for 30 seconds or more)**

## Why It Matters

- **Error statuses are `Ok`**: "HTTP error statuses like `404` or `500` still return `Ok(response)`; `?` fails only when the request could not be sent or timed out." Call `ensure_successful()` "to convert any non-2xx status into `Error::Status`"
- **Timeouts**: the defaults are 30 seconds per request and 10 seconds to connect. Set `.timeout(..)` to what the caller can afford. With retries, "each attempt uses its own timeout", so add `.total_timeout(..)` for the whole call
- **Retry only what is safe to repeat**: "Retrying resends the same HTTP request. Only retry idempotent operations or requests protected by an idempotency key"
- **Tests**: `client::fake()` intercepts requests made through `laravel::http::client`, and `.prevent_stray_requests()` fails any request you did not fake. Bind the fake to a variable: `let _ = client::fake()` drops it at once. "Third-party SDKs that create their own internal HTTP client bypass this fake"
- **Tested on laravel-rust 0.7.0**: a faked `500` with a JSON body came back as `Ok` with status 500; with `ensure_successful` (no retries) it was `Error::Status` with status 500, and the Correct `exchange_rate` returned that status error instead of the body

## Incorrect

```rust
use laravel::http::client;
use serde_json::Value;

// ❌ A 500 from the API is Ok: json() then fails on the error page, or parses an error body as data
pub async fn exchange_rate() -> laravel::Result<Value> {
    let rate: Value = client::get("https://api.example.com/rates/usd").await?.json()?;

    Ok(rate)
}
```

## Correct

```rust
use laravel::http::client::{self, Backoff};
use laravel::prelude::*;
use serde_json::Value;

// ✅ Bounded in time, retried with backoff (a GET is safe to repeat), and non-2xx is an error
pub async fn exchange_rate() -> laravel::Result<Value> {
    let rate: Value = client::get("https://api.example.com/rates/usd")
        .timeout(2.seconds())
        .retry(3, Backoff::exponential(200.milliseconds()))
        .total_timeout(5.seconds())
        .ensure_successful()
        .await?
        .json()?;

    Ok(rate)
}
```

## Why

- **Failures are failures**: a broken dependency surfaces as an error you handle, not as wrong data
- **Bounded latency**: a slow API cannot hold your request open indefinitely

Reference: `<docs>/http-client.md` (Error handling, Timeouts, Retries, Testing) · `<docs>/testing.md` (Fakes) · Internal: `run-background-vs-queue`, `http-errors-with-status`

---

## Read Time From laravel::now(), Store UTC, and Convert Only to Display

**Impact: MEDIUM (Keeps time-based logic testable with app.travel, and avoids off-by-a-day bugs around midnight)**

## Why It Matters

- **One clock**: "Always read the time with `laravel::now()`, not Jiff's `ZonedDateTime::now()` or the standard library's `SystemTime::now()`, so your tests can move the clock." `app.travel(..)`, `travel_to` and `freeze_time` move the application clock (`laravel::now()`, cache expiry, signed URL expiry), not `SystemTime::now()` or `ZonedDateTime::now()`
- **UTC everywhere**: "Laravel has no application-wide timezone setting. Its clock, time travel in tests, and scheduled tasks all use UTC." Store `Timestamp`s as they are; convert with `in_tz(..)` only for display
- **Durations**: "Whenever a Laravel API accepts a duration, such as a cache TTL or a job delay, pass a span like `10.minutes()`"
- **Day boundaries**: `is_today()` on a UTC timestamp is wrong for a user in Chicago shortly after midnight UTC; convert to the user's zone before comparing dates
- **Workflows**: "Read the current time and random values inside steps", so replays see the recorded value
- **Tested on laravel-rust 0.7.0**: after `app.travel(31.days())`, the `laravel::now()` version of the trial check returned expired and the `SystemTime` version did not

## Incorrect

```rust
use std::time::{Duration, SystemTime};

// ❌ The system clock: app.travel cannot move it, so a test for the 30-day trial cannot pass
pub fn trial_expired(created_at: SystemTime) -> bool {
    SystemTime::now().duration_since(created_at).unwrap_or_default() > Duration::from_secs(30 * 24 * 3600)
}
```

## Correct

```rust
use laravel::prelude::*;
use laravel::time::Timestamp;

// ✅ The application clock and a span: a test moves time with app.travel(31.days())
pub fn trial_expired(created_at: &Timestamp) -> bool {
    created_at.plus(30.days()).is_past()
}

// ✅ UTC stored, converted only to show it
pub fn local_label(at: &Timestamp, zone: &str) -> laravel::Result<String> {
    Ok(at.in_tz(zone)?.format("%Y-%m-%d %H:%M"))
}
```

## Why

- **Tests control time**, so expiry, trial and TTL logic is actually tested
- **No double conversions**: one stored form, converted at the edge

Reference: `<docs>/time.md` (The current time, Timezones, Lengths of time, Testing) · `<docs>/testing.md` (Time travel) · `<docs>/workflows.md` · Internal: `jobs-thin-schedule`

---

## Give Jobs Small Payloads, Explicit Retries and an Idempotent handle

**Impact: HIGH (Prevents jobs that fail permanently on the first error, charge twice on a retry, or break when the struct is renamed)**

## Why It Matters

- **Retries are off by default**: "By default, a job that returns an error or panics is attempted once and not retried." Set `tries`, `backoff` and `timeout` (default 60 seconds) in `#[job(..)]`, or `retry_for` for a time window
- **Retries repeat `handle`**, and if a worker dies mid-job, "The interrupted run counts as one attempt", so `handle` must be safe to run twice: check state before acting, and pass an idempotency key to external APIs
- **Duplicate dispatches**: `#[job(unique)]` (since 0.4.0) ignores a dispatch while a job of that type is queued or running; add a `unique_id` method for one job per record, and use `unique_for = 1.hours()` to cap the lock. "Unique jobs rely on atomic cache locks, so all dispatchers and workers must share the same default cache store". It does not replace an idempotent `handle`: a retry still runs `handle` again, and "Jobs in batches and direct `dispatch_sync` calls bypass uniqueness". Since 0.5.0, awaiting the dispatch returns `None` "when a unique job is skipped because another dispatch already holds its lock" (`Option<JobId>`; `queue::bulk` returns `Vec<Option<JobId>>` and `queue::chain` `Option<ChainDispatched>`), so code that stores or returns the ID handles `None`
- **A write can repeat within one attempt**: since 0.5.0, "If Laravel loses the connection while running a query, it reconnects and tries the query once more. This applies to both reads and writes, except for cursors and queries inside a transaction." If the first run had committed, the write applies twice: an insert stores a second row or, with a unique index, fails with the unique violation for a write that happened; `n = n + 1` adds twice; a conditional update that applied returns `0`. So a write that must happen once gets a unique key the server trusts (a provider id, or a client idempotency key that stays the same across attempts) and is written so a repeat is a no-op: `insert_or_ignore`, or `first_or_create` with the user in the lookup (never return a row found by a client-supplied key alone). Both also work inside a transaction; catching `db::is_unique_violation` yourself works only outside one (inside, PostgreSQL aborts the transaction), and a plain `upsert` is not "already done": it overwrites the stored row. Code that treats `0` rows as "already done" must allow that the `0` can be its own retried write. A transaction stops Laravel's own retry but not a retry by the job: a drop during the commit leaves the outcome unknown (`data-transactions`), so a side effect that must not be lost after a state change also needs a reconciler that finds changed rows without a sent mark
- **Payloads**: "a job should carry plain data or models rather than database connections or open file handles". A model is stored as its primary key and reloaded before `handle`; "Relationships are not serialized". If the row is gone, "the worker deletes the job without running it" unless `fail_when_missing_models`
- **Payloads outlive deploys**: the stored name defaults to the type's path, so renaming or moving the struct breaks jobs already queued. Set `#[job(name = "..")]`, and give new fields `#[serde(default)]`
- **`failed`** runs after the last attempt for cleanup, and "receives a fresh instance deserialized from the stored payload"
- **Testing**: `queue::fake()` serializes each job, so payload problems fail the test; `app.job(job).await` runs one attempt and asserts on it
- **Tested on laravel-rust 0.7.0**: a `unique` job with a `unique_id` dispatched twice for one record and once for another was pushed twice, and the duplicate dispatch returned `None`, both with `queue::fake()` and on the `database` queue with the `database` cache store; running the Correct `PublishPost` twice left `published_at` as the first run set it. On PostgreSQL 18, a read and an insert whose connections were terminated mid-query both succeeded on the retry (the insert had not committed, so it was written once). Through a proxy that let each write commit, then dropped the reply and the connection: a plain insert on a unique key stored one row and returned the unique violation; the same insert with `db::is_unique_violation` handled (outside a transaction) stored one row and returned `Ok`; `n = n + 1` returned `1` and left `n` at `2`; a conditional update that applied returned `0`

## Incorrect

```rust
use laravel::queue::{Queueable, job};

use crate::models::Post;

#[derive(Queueable)]
pub struct PublishPost {
    pub post: Post,
}

// ❌ One attempt only, a name tied to the module path, and a handle that repeats its side effect on a retry
#[job]
impl PublishPost {
    async fn handle(mut self) -> laravel::Result<()> {
        laravel::model::update!(self.post { published_at: laravel::now(), views += 1 }).await?;

        Ok(())
    }
}
```

## Correct

```rust
use laravel::queue::{Queueable, job};

use crate::models::Post;

#[derive(Queueable)]
pub struct PublishPost {
    pub post: Post,
}

// ✅ A stable name, retries with backoff, and a handle that does nothing the second time:
// one conditional UPDATE, so two runs cannot both publish (a bulk update skips model events).
// 0 rows means an earlier run published it, or this run did and its query was retried
#[job(name = "posts.publish", tries = 3, backoff = [10.seconds(), 1.minutes()], timeout = 30.seconds())]
impl PublishPost {
    async fn handle(self) -> laravel::Result<()> {
        let published = laravel::model::update!(
            Post::query().filter(Post::id.eq(self.post.id) & Post::published_at.is_null()) {
                published_at: laravel::now(),
            }
        )
        .await?;

        if published == 0 {
            tracing::info!(post.id = self.post.id, "nothing to publish: already published");
        }

        Ok(())
    }

    async fn failed(self, error: &laravel::Error) -> laravel::Result<()> {
        tracing::error!(post.id = self.post.id, %error, "publishing failed");

        Ok(())
    }
}
```

## Why

- **Transient failures recover** on their own
- **Retries are harmless**, and queued jobs survive refactors and deploys

Reference: `<docs>/queues.md` (Dispatching jobs, Retries and timeouts, Unique jobs, Models in jobs, Job names, Failed jobs, Testing) · `<docs>/database.md` (Handling errors) · `<docs>/upgrade.md` (v0.5.0) · Internal: `run-background-vs-queue`, `data-transactions`, `data-indexes-and-migrations`

---

## Keep Scheduled Tasks Thin, Named and Protected From Overlap

**Impact: MEDIUM (Prevents scheduled work lost on deploys, untestable inline closures, and tasks that run twice at once)**

## Why It Matters

- **Point at a job or a function**: "Because callbacks run inside the `schedule:run` process, a deploy or crash can interrupt long-running work. For tasks that take more than a few seconds, schedule a queued job with `job`." Short work calls a named `pub async fn`, which a test can call directly
- **Overlap**: "By default, scheduled tasks run even if the previous instance is still executing." Use `without_overlapping_for(..)`; a callback that uses it "must specify a `name`". On several servers, add `on_one_runner()`
- **Locks need a shared cache**: "the default `memory` store is local to a single process and cannot coordinate across invocations", so `without_overlapping` on `memory` prevents nothing across minutes. Use `schedule.use_cache("database")` or Redis
- **UTC**: "all frequencies are evaluated in UTC"
- **One cron line**: `* * * * * cd /path/to/your-app && ./your-app schedule:run >> /dev/null 2>&1`. "The scheduler does not backfill missed minutes"

## Incorrect

```rust
use laravel::schedule::{self, Schedule};

use crate::models::Post;

// ❌ Inline work in the scheduler process, no name, and runs overlap if one is slow
#[schedule::tasks]
fn schedule(schedule: &mut Schedule) {
    schedule
        .call(async || {
            let drafts = Post::query().filter(Post::published_at.is_null()).get().await?;
            for post in drafts {
                post.delete().await?;
            }

            Ok(())
        })
        .hourly();
}
```

## Correct

```rust
use laravel::prelude::*;
use laravel::queue::{Queueable, job};
use laravel::schedule::{self, Schedule, Weekday};

use crate::models::Post;

#[derive(Queueable)]
pub struct SendWeeklyDigest;

#[job(name = "digests.weekly", tries = 3)]
impl SendWeeklyDigest {
    async fn handle(self) -> laravel::Result<()> {
        Ok(())
    }
}

// ✅ A named function a test can call directly
pub async fn prune_stale_drafts() -> laravel::Result<()> {
    let cutoff = laravel::now().minus(30.days());

    Post::query().filter(Post::published_at.is_null() & Post::created_at.lt(cutoff)).delete().await?;

    Ok(())
}

#[schedule::tasks]
fn schedule(schedule: &mut Schedule) {
    schedule.use_cache("database");

    schedule
        .call(prune_stale_drafts)
        .name("prune-stale-drafts")
        .hourly()
        .without_overlapping_for(30.minutes())
        .on_one_runner();

    // Long work goes to the queue, dispatched by one server only
    schedule.job(SendWeeklyDigest).weekly_on(Weekday::Monday, "08:00").on_one_runner();
}
```

`on_one_runner()` stops a second server dispatching the digest in the same minute; a retried job can still send twice, so make the send itself idempotent (`jobs-payloads-retries-idempotency`). The bulk `delete()` here skips model events (`data-writes-with-fill-structs`); delete model by model if listeners must run.

## Why

- **Testable**: the work is a function with a name, not a closure inside the scheduler
- **No overlapping runs** across processes and servers, as long as each run finishes within the lock's time (`without_overlapping_for`); keep the work bounded

Reference: `<docs>/scheduling.md` (Scheduling queued jobs, Preventing overlap, Running on one runner, Timezones, Running the scheduler) · Internal: `jobs-payloads-retries-idempotency`, `ops-cache-and-locks`

---

## Queue Slow Listeners, and Know That Listener Errors Fail the Dispatch

**Impact: MEDIUM (Prevents slow side effects blocking responses, one failing listener failing the request, and listeners that run twice)**

## Why It Matters

- **Listeners run inline by default**: "`dispatch` invokes the event's listeners sequentially and resolves once all of them finish." A listener that sends mail or calls an API makes the request wait for it
- **One error stops the rest**: "If a listener returns an error, any remaining listeners are skipped and `dispatch` returns that error." With `?` in a handler, the user gets an error response for a failed side effect. Report instead when the side effect is optional: `if let Err(error) = event.dispatch().await { laravel::report(error); }`
- **Queue the slow ones**: `#[listener(queued)]` pushes a job; "the event must also derive `Queueable`", and job options such as `tries` apply. Outside a transaction, `dispatch` waits for the push, so a queue that cannot accept the job fails the dispatch; inside one, the job "is pushed only after the transaction commits", so a push that fails at that point surfaces from `db::transaction` after the commit (next bullet). An error while the job runs on the worker is retried there instead. On the `sync` connection (the default in tests) the listener's error reaches the caller instead: `sync` "Runs each job immediately in the current process and returns any error from dispatch". A retry runs the listener again, so what it does must be safe to repeat
- **Transactions**: events "dispatched inside a database transaction wait until the outermost transaction commits ... If the transaction rolls back, the pending events are discarded", and "If a deferred listener fails after commit, `db::transaction` returns an `AfterCommitError` while the database changes remain committed". `#[listener(at_dispatch)]` runs inside the transaction instead; keep those fast
- **Register once**: a `#[listener]` function is discovered automatically. "Do not also pass a `#[listener]` function to `events.listen`, or it will run twice". `laravel event:list` lists each event's listeners in the order they run: "A listener that appears twice runs twice, which `event:list` makes easy to spot."
- **Testing**: `event::fake()` stops listeners from running; to test a queued listener, use `queue::fake()` alone, since with both fakes "nothing reaches the queue"

## Incorrect

```rust
use laravel::event::{Event, listener};

#[derive(Event)]
pub struct PostPublished {
    pub post_id: i64,
}

// ❌ A slow external call inline: the publishing request waits for it, and fails if it fails
#[listener]
pub async fn notify_search_engine(event: Event<PostPublished>) -> laravel::Result<()> {
    laravel::http::client::post("https://search.example.com/ping")
        .json(serde_json::json!({ "post": event.post_id }))
        .ensure_successful()
        .await?;

    Ok(())
}
```

## Correct

```rust
use laravel::event::{Event, listener};
use laravel::queue::Queueable;

#[derive(Event, Queueable)]
pub struct PostPublished {
    pub post_id: i64,
}

// ✅ Queued (on a durable driver with a worker): the request does not wait for the call,
// and a failed call is retried on the worker, not shown to the user. A retry pings again,
// which is safe here because re-indexing the same post twice changes nothing
#[listener(queued, tries = 3)]
pub async fn notify_search_engine(event: Event<PostPublished>) -> laravel::Result<()> {
    laravel::http::client::post("https://search.example.com/ping")
        .json(serde_json::json!({ "post": event.post_id }))
        .ensure_successful()
        .await?;

    Ok(())
}
```

## Why

- **Fast responses**: side effects run on the queue
- **Failures are contained**: on a durable driver, an error while the listener runs is retried on the worker instead of failing the action that caused it

Reference: `<docs>/events.md` (Dispatching events, Listing listeners, Failures, Queued listeners, Database transactions, Testing events) · Internal: `data-transactions`, `run-http-client`

---

## Log Structured Fields, Never Secrets

**Impact: MEDIUM (Makes logs searchable by ID, and keeps passwords, tokens and personal data out of logs and traces)**

## Why It Matters

- **Fields, not formatting**: "pass its IDs as structured fields rather than interpolating them into the message string": `tracing::info!(post.id = post.id, "Post published")`. Other types need a prefix: `%` for `Display`, `?` for `Debug`; "Without a prefix, types like `Timestamp` won't compile"
- **Context is automatic**: "Each message automatically includes the context of the active request, command, or job", and the request ID is returned in `X-Request-Id`. Do not log it by hand
- **Never secrets**: "Don't put secrets in paths, cache keys, or your own log messages." `#[tracing::instrument]` "records every function argument" unless you pass `skip_all`, so a function taking a `User` or a password logs it. Context values appear on every line; add secrets with `add_hidden`. For an outgoing request to a URL with a secret in its path, such as a webhook, call `.redact_url()` so traces, logs and error messages keep only the scheme and host
- **Files and levels**: "Laravel doesn't write log files unless you enable the `daily` channel" (`LOG_CHANNEL=stderr,daily`). Use `LOG_FORMAT=json` in production. A `RUST_LOG` variable in the process environment overrides `LOG_LEVEL`

## Incorrect

```rust
use crate::models::User;

// ❌ The token in the message, and every argument recorded by instrument
#[tracing::instrument]
pub async fn connect_account(user: &User, api_token: &str) -> laravel::Result<()> {
    tracing::info!("connecting {} with token {}", user.email, api_token);

    Ok(())
}
```

## Correct

```rust
use crate::models::User;

// ✅ IDs as fields; arguments skipped; no secret in any message
#[tracing::instrument(skip_all, fields(user.id = user.id))]
pub async fn connect_account(user: &User, api_token: &str) -> laravel::Result<()> {
    tracing::info!(user.id = user.id, token.len = api_token.len(), "connecting account");

    Ok(())
}
```

## Why

- **Searchable logs**: filter by `user.id` or `post.id` across requests
- **No leaks** through logs, log shipping or tracing backends

Reference: `<docs>/logging.md` (Writing log messages, Channels, Adding context) · `<docs>/tracing.md` (Your own spans) · `<docs>/http-client.md` (Authentication) · Internal: `ops-cargo-features-and-drivers`

---

## Match laravel-rust Cargo Features to the Drivers You Configure

**Impact: MEDIUM (Prevents an app that boots in production and then fails on its first cache call, dispatch or email)**

## Why It Matters

- **Optional drivers are Cargo features** on `laravel-rust`: the database drivers (`database-postgres`, `database-mysql`, `database-sqlite`), `redis`, `sqs`, `s3`, `ses`, `opentelemetry` and others. A new app enables `database-postgres`
- **Code that uses a missing feature does not compile**: "Without the feature, the `laravel::redis` module is not compiled"
- **Configuration that names a missing driver does compile**: with `CACHE_STORE=redis` in production and no `redis` feature, the app starts and the cache fails when it is first used. The `redis` queue driver and the SES mail transport also need their features (the crate source returns errors such as ``the `redis` queue driver needs the `redis` feature``)
- **Tests hide it**: the test configuration forces `CACHE_STORE=memory`, `QUEUE_CONNECTION=sync` and `MAIL_MAILER=log`, so a feature mismatch only shows up with production settings
- **Tested on laravel-rust 0.7.0**: an app built with `CACHE_STORE=redis` and no `redis` feature started, and its first `cache::put` returned this error (the whole message, as observed): ``failed to create cache store `redis`: the redis cache store needs the `redis` feature``
- **Check**: compare `Cargo.toml` features with the production `CACHE_STORE`, `QUEUE_CONNECTION`, `MAIL_MAILER`, `FILESYSTEM_DISK` and `DB_CONNECTION`, and smoke-test a release build with the production environment

## Incorrect

```toml
# Cargo.toml
# ❌ Production uses CACHE_STORE=redis and QUEUE_CONNECTION=redis, but the redis feature is off:
# the app boots, then the first cache call or dispatch fails
[dependencies]
laravel-rust = { version = "0.7", features = ["database-postgres"] }
```

## Correct

```toml
# Cargo.toml
# ✅ Every driver the production environment names is compiled in
[dependencies]
laravel-rust = { version = "0.7", features = ["database-postgres", "redis"] }
```

## Why

- **Failures at build time**, not on a customer's first checkout
- **Small binaries**: unused drivers stay out

Reference: `<docs>/database.md` (Drivers) · `<docs>/cache.md` · `<docs>/queues.md` (Drivers) · `<docs>/redis.md` · `<docs>/testing.md` (Configuring your tests) · Internal: `ops-deploy-checklist`

---

## Cache With remember, Lock With get, and Share the Store Across Processes

**Impact: MEDIUM (Prevents stampedes on cache misses, locks held until they expire, and locks that coordinate nothing across servers)**

## Why It Matters

- **Read-through**: `cache::remember(key, ttl, async || ..)` returns the cached value or computes and stores it. "If several concurrent requests miss the cache at the same time, each runs the closure"; `cache::flexible` serves a stale value while one background refresh runs, but a cold or fully expired key still runs the closure for each request, so guard expensive cold values with a lock
- **Locks release themselves only with `get`**: "Locks acquired via `acquire` or by awaiting `block` must be released explicitly with `release`. Dropping a lock or panicking does not release it, so it remains held until its duration expires." and "Using `get` releases the lock automatically, even if the request is cancelled." An early `?` between `acquire` and `release` holds the lock until its TTL ends
- **Shared store**: "Locks on the `memory` store only coordinate within a single process, and the `discard` store does not enforce locks." With more than one process (web plus workers, or several servers), use `database` or `redis` for locks, the scheduler, unique jobs and `queue:restart`
- **Transactions**: "acquire the lock before starting the transaction"
- **Flushing**: "Flushing ignores `CACHE_PREFIX`", and flushing the Redis store deletes the whole Redis database. Forget keys instead
- **Keys**: no secrets in keys (they appear in logs and traces); namespace them, such as `users:{id}:stats`

## Incorrect

```rust
use laravel::cache;
use laravel::prelude::*;

async fn send_invoices() -> laravel::Result<()> {
    Ok(())
}

// ❌ acquire then ?: an error from send_invoices returns before release, and the lock stays held for 2 minutes
pub async fn run_invoices() -> laravel::Result<()> {
    let lock = cache::lock("invoices", 2.minutes())?;

    if lock.acquire().await? {
        send_invoices().await?;
        lock.release().await?;
    }

    Ok(())
}
```

## Correct

```rust
use laravel::cache;
use laravel::prelude::*;

use crate::models::User;

async fn send_invoices() -> laravel::Result<()> {
    Ok(())
}

// ✅ get releases the lock when the closure returns Ok or Err, and in the background if the
// caller is cancelled; None means another process holds it
pub async fn run_invoices() -> laravel::Result<()> {
    let sent: Option<()> = cache::lock("invoices", 2.minutes())?.get(async || send_invoices().await).await?;

    if sent.is_none() {
        tracing::info!("invoices already running elsewhere");
    }

    Ok(())
}

// ✅ Read-through cache with a span TTL
pub async fn user_count() -> laravel::Result<u64> {
    cache::remember("users:count", 10.minutes(), async || User::query().count().await).await
}
```

## Why

- **Locks are released when the work ends**, on success or error, without a `release` call to forget. If the release itself cannot run (the store is down, or the app is shutting down when a cancelled caller's background release would start), the lock frees at its TTL, as it does when the work runs longer than the TTL, so size the TTL to the work
- **Coordination is real** across every process that shares the store

Reference: `<docs>/cache.md` (Retrieve and store, Stale while revalidate, Atomic locks, Removing items) · `<docs>/scheduling.md` (Preventing overlap) · Internal: `jobs-thin-schedule`, `ops-cargo-features-and-drivers`

---

## Deploy a Release Build, and Restart Every Long-Running Process

**Impact: MEDIUM (Prevents debug pages in production, workers running the old binary, and requests cut off mid-flight on restart)**

## Why It Matters

- **Release build, debug off**: "always deploy a release build", and "Always set `APP_DEBUG` to `false` in production"; debug pages show the error, the route and the request to anyone
- **Translations ship too**: "Laravel loads your translation files when the application starts", from `lang/` in the base path. Deploy `lang/` with the binary: "If the directory is missing, your application still starts, but it shows your text in English"
- **`ASSET_URL`** (since 0.7.0): when the environment sets it, "your pages now load their built Vite assets from that URL". Upload `public/build` to the CDN before the new release starts, with `ASSET_URL` set where `npm run build` runs too, and keep the manifest on the server; or remove the variable. Tested on laravel-rust 0.7.0: with `ASSET_URL=https://cdn.example.com`, the page's script tag pointed at `https://cdn.example.com/build/assets/..`
- **Runtime files**: deploy `public/` and `resources/views/` next to the binary, with a writable `storage/` that stays on the server between deploys (copying a local `storage/` over it replaces its logs and files), and start it from that directory (`WorkingDirectory=`) or set `APP_BASE_PATH` in the process manager. Keep uploads on S3 or Cloud storage, not local `storage/`
- **Every process runs the code it started with**: "A worker runs the code it was compiled with, so restart your workers on every deploy, just as you restart the server." `queue:restart` signals through the default cache store, so use a shared store
- **Graceful shutdown**: on `SIGTERM` the server waits for in-flight requests; "`SERVER_SHUTDOWN_TIMEOUT` ... defaulting to 20 seconds. Any request still running when the timeout expires receives a `503` response. Keep this value shorter than your process manager's kill grace period." For workers: "Set your supervisor's stop timeout to more than twice your longest job's `timeout`"
- **Behind a proxy**: the server closes a connection that sends no request for 75 seconds (`SERVER_IDLE_TIMEOUT`, `0` turns it off). "If a reverse proxy or load balancer sits in front of your server, keep `SERVER_IDLE_TIMEOUT` above the proxy's upstream idle timeout so the proxy does not reuse a closing connection"
- **Slow uploads**: "a request whose body arrives slower than 16 KB per 60 seconds on average fails with a `408` response". If clients upload large files over slow networks, raise `SERVER_BODY_TIMEOUT` (seconds; `0` turns it off)
- **Production settings**: at least `APP_KEY` (its own key, not your machine's), `APP_URL`, `DATABASE_URL` and `APP_DEBUG=false`, for the services and for CLI commands such as `migrate`
- **Migrations once**: run `migrate --force` from one server only, and restart only if it succeeds. Apps with sub-minute scheduled tasks also run `schedule:interrupt` on deploy
- **Health**: point load balancer checks at `/up`, which "responds with a `200` once your application has started"

## Incorrect

```bash
# ❌ A debug build, run in the foreground from wherever the shell is, workers never restarted
cargo build
APP_DEBUG=true ./target/debug/example-app
```

## Correct

```bash
# ✅ Build, ship, migrate once, restart the server and the workers
cargo build --release
npm run build
# copy target/release/example-app, public/, resources/views/ and lang/ to /srv/example-app
# (its storage/ stays in place: the app writes there, so do not overwrite it)
cd /srv/example-app && ./example-app migrate --force && systemctl restart example-app example-app-queue
```

```ini
# /etc/systemd/system/example-app.service (the worker unit runs `queue:work`, with TimeoutStopSec above 2x the longest job timeout)
[Service]
WorkingDirectory=/srv/example-app
Environment=APP_ENV=production APP_DEBUG=false SERVER_HOST=0.0.0.0
ExecStart=/srv/example-app/example-app
Restart=always
KillSignal=SIGTERM
TimeoutStopSec=30
```

## Why

- **Every process runs the new code** after a deploy
- **Restarts are graceful**: in-flight requests get up to `SERVER_SHUTDOWN_TIMEOUT` to finish (run several instances and restart them in turn for no gap at all)

For porting a Laravel PHP deployment, `laravel-php-to-rust` covers the PHP steps that no longer apply.

Reference: `<docs>/deployment.md` (Building for production, Running the server, Stopping gracefully, Health checks, Limiting connections, Queue workers and the scheduler) · `<docs>/configuration.md` (The base path) · `<docs>/queues.md` (Running workers in production) · `<docs>/localization.md` (Writing translations) · `<docs>/templates.md` (Serving assets from a CDN) · Internal: `ops-cargo-features-and-drivers`
