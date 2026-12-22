---
title: With Read Replicas, Read Your Own Writes From the Writer
impact: MEDIUM
impactDescription: Prevents users seeing their old data right after saving, and decisions made on a lagging replica
tags: laravel-rust, rust, postgresql, read-replicas, sticky, consistency, middleware
---

## With Read Replicas, Read Your Own Writes From the Writer

**Impact: MEDIUM (Prevents users seeing their old data right after saving, and decisions made on a lagging replica)**

## Why It Matters

- **Where queries go**: with `DB_READ_HOSTS` set, "`select`, `select_one`, `scalar`, and cursors read from a replica. Writes, the returning methods, and every query in a transaction use the writer". "Locking queries always run against the primary writer connection"
- **Within one request, job or command it is handled**: "once a request, queued job, or console command writes to the connection, subsequent reads use the writer for the remainder of that request, job, or command" (`DB_STICKY`, on by default)
- **Across requests it is not**: "If a user updates a post and then reloads the page, a read replica may still show the old title. The `sticky` option ends when the update request ends." Append `PreventStaleDatabaseReads` to the `web` group: "For two seconds after a write to the default connection, the middleware sends reads on that connection to the writer for requests in the same session." It is temporary routing: after two seconds (or the duration passed to `PreventStaleDatabaseReads::new(..)`), in another session, or on another connection, reads go to the replicas again. The docs say it "must run after `StartSession`", which the `web` group already has
- **Reloading a model reads the writer**: since 0.4.0, `fresh` and `refresh` read from the write connection, so a model reloaded after a write does not come back stale from a replica (the v0.4.0 changelog)
- **Reads that decide something**: an ownership check (for a write or for what a user may see), a balance before a charge, or a row written by another request belongs on the writer. Put the owner check in the write itself (a query `update!` filtered by `user_id` runs on the writer and changes nothing if the post is not the user's), or read with `use_write_connection()` or inside the transaction that acts on it, with a lock where needed (`lock-read-modify-write`). In the Incorrect handler, the ownership check is a read on a replica that may still list the old owner
- **Tested on laravel-rust 0.5.0 on PostgreSQL 18**, with `DB_READ_HOSTS` pointing at a second database that never received the writes (so a read that saw a new row went to the writer): a plain `find` of a row written by another process returned `None`; `use_write_connection()`, a read inside `db::transaction` and a `lock_for_update` read returned it. After another process changed a post's title, a plain `find` still returned the old title, while `fresh` and `refresh` on the loaded post returned the new one. After the app wrote any row, a plain `find` in the same test returned the new row too. Over HTTP, with the same Incorrect handlers (replica reads), a `GET` right after the session's `POST` changed a title returned the old title without the middleware and the new title with `PreventStaleDatabaseReads`. The Correct handlers also returned the new title. The Correct `update` returned `404` for another user's post and left it unchanged. With the post's owner changed on the writer only, the Correct `show` returned `404` to the old owner, and `current_balance` returned `None` for another user's account; the Incorrect `show`, reading the replica, still returned `200` to the old owner (observed)

## Incorrect

```rust
use laravel::auth::Authenticated;
use laravel::model::update;
use laravel::prelude::*;

use crate::models::{Post, User};

#[laravel::input]
#[validate(authenticated)]
pub struct Retitle {
    #[validate(required, max_length(255))]
    pub title: String,
}

// ❌ No middleware: the next request's read of this post goes to a replica that may not have
// the new title yet
pub async fn update(
    Authenticated(user): Authenticated<User>,
    Params(id): Params<i64>,
    Valid(input): Valid<Retitle>,
) -> laravel::Result<Json<String>> {
    let mut post = Post::query().filter(Post::id.eq(id) & Post::user_id.eq(user.id)).first_or_fail().await?;

    update!(post { title: input.title }).await?;

    Ok(Json(post.title))
}

pub async fn show(Authenticated(user): Authenticated<User>, Params(id): Params<i64>) -> laravel::Result<Json<String>> {
    let post = Post::query().filter(Post::id.eq(id) & Post::user_id.eq(user.id)).first_or_fail().await?;

    Ok(Json(post.title))
}
```

## Correct

```rust
use laravel::auth::Authenticated;
use laravel::foundation::ApplicationBuilder;
use laravel::http::middleware::PreventStaleDatabaseReads;
use laravel::model::update;
use laravel::prelude::*;

use crate::models::{Post, User};

// ✅ In src/app.rs: for two seconds after a write, this session's reads go to the writer
pub fn prevent_stale_reads(app: ApplicationBuilder) -> ApplicationBuilder {
    app.with_middleware(|middleware, _| {
        middleware.web(|web| {
            web.append(PreventStaleDatabaseReads::default());
        });
    })
}

#[laravel::input]
#[validate(authenticated)]
pub struct Retitle {
    #[validate(required, max_length(255), not_regex(r"\x00"))]
    pub title: String,
}

// ✅ The owner check is part of the write, which runs on the writer
pub async fn update(
    Authenticated(user): Authenticated<User>,
    Params(id): Params<i64>,
    Valid(input): Valid<Retitle>,
) -> laravel::Result<Json<String>> {
    let changed = update!(Post::query().filter(Post::id.eq(id) & Post::user_id.eq(user.id)) {
        title: &input.title,
    })
    .await?;

    (changed == 1).then_some(()).or_abort(404)?;

    Ok(Json(input.title))
}

// ✅ The owner check decides what the user may see, so it reads from the writer too
pub async fn show(Authenticated(user): Authenticated<User>, Params(id): Params<i64>) -> laravel::Result<Json<String>> {
    let post = Post::query()
        .filter(Post::id.eq(id) & Post::user_id.eq(user.id))
        .use_write_connection()
        .first_or_fail()
        .await?;

    Ok(Json(post.title))
}
```

```rust
use crate::models::Account;

// ✅ A read that decides something goes to the writer, scoped to its owner there
pub async fn current_balance(user_id: u64, account_id: i64) -> laravel::Result<Option<Account>> {
    Account::query()
        .filter(Account::id.eq(account_id) & Account::user_id.eq(user_id))
        .use_write_connection()
        .first()
        .await
}
```

## Why

- **For two seconds after a save, the same session reads what it saved**, while other reads keep going to the replicas
- **Decisions use current data**, not whatever the replica has applied so far. A query `update!` skips model events (`data-writes-with-fill-structs` in `laravel-rust-best-practices`); load and save the model on the writer when listeners depend on it

Reference: `<docs>/database.md` (Read and write connections, Preventing stale reads across requests) · `<docs>/queries.md` (Pessimistic locking, Connections and transactions) · Internal: `lock-read-modify-write`, `laravel-rust-best-practices`
