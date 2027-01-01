---
title: Write Models With Fill Structs, create! and update!
impact: CRITICAL
impactDescription: Prevents mass assignment holes and PATCH requests that silently clear columns
tags: laravel-rust, laravel-php, porting, eloquent, mass-assignment, create, update, patch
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
