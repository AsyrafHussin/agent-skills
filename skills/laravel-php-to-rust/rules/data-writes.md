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
- **`create!` and `update!`**: `create!(Post { user: &user, ..input }).await?` and `update!(post { ..input }).await?`. A missing required column is a compile error, such as "can't create a Post without user (or user_id) and title"
- **`Option` writes `NULL` when the field is left out**: "A JSON `PATCH` request or an Inertia form sending only changed fields omits untouched fields, so an `Option` field would clear those columns." PHP's `update($request->validated())` only writes the keys present; to keep that behaviour, declare the fields `Sometimes<T>`
- **No `save()` or property assignment**: use `update!`. "If no field values actually changed, Laravel skips the query, hooks, and events completely"
- **No `isDirty`, `wasChanged` or `getOriginal` on the model**: compare the input with the loaded model before calling `update!` (for example, clear `email_verified_at` in the same `update!` when the email differs). For side effects after a write, an `Updated<M>` listener gets `event.changes.has(..)` and `event.changes.old(..)`; an `updating` hook gets `&Changes<Self>`. A queued listener gets only the names of the changed columns: `old` and `new` panic there, so put the old value in the job's payload yourself
- **`delete` takes ownership**: `post.delete().await?` consumes `post`
- **Bulk writes skip hooks and events**: query-level updates and deletes "never instantiate models"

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

Tested on laravel-rust 0.3.0: a `PATCH` with an empty JSON body set `summary` to `NULL`. The version below kept `"keep me"`.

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

Reference: `<docs>/models.md` (Fill structs, Updating models, Updating only the fields a request sends) · `<docs>/validation.md` (Fields a request may leave out) · Internal: `http-form-requests`
