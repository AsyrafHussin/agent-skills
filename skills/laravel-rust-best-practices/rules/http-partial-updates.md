---
title: Use Sometimes<T> for Partial Updates
impact: HIGH
impactDescription: Prevents a PATCH or a changed-fields-only form from clearing every column the client did not send
tags: laravel-rust, rust, validation, patch, sometimes, update
---

## Use Sometimes<T> for Partial Updates

**Impact: HIGH (Prevents a PATCH or a changed-fields-only form from clearing every column the client did not send)**

## Why It Matters

- **What goes wrong**: "An `Option` field writes `NULL` when omitted from the request. This matches HTML forms, which submit every field ... A JSON `PATCH` request or an Inertia form sending only changed fields omits untouched fields, so an `Option` field would clear those columns." It compiles and returns success
- **The fix**: declare those fields `Sometimes<T>`. "Omitted fields decode as `Sometimes::Missing` and are skipped by `..input`, preserving their existing column values." For a nullable column, `Sometimes<Option<T>>`: an explicit `null` "decodes as `Present(None)` and clears the column"
- **`required` changes meaning**: on a `Sometimes` field it means "not empty, if sent". So a PATCH input makes required fields `Sometimes<String>` too; a plain `String` field would reject a PATCH that leaves it out with `422`
- **When `Option` is right**: a classic HTML form that always submits every field
- **Not for create forms**: "`create!` also skips missing `Sometimes` fields so their columns receive database defaults. Omit `Sometimes` on fields that a creation form must always supply"
- **Tested on laravel-rust 0.1.4**: a PATCH with `{"title": "new"}` cleared the omitted `Option` column (`summary`) and kept the `Sometimes` one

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
