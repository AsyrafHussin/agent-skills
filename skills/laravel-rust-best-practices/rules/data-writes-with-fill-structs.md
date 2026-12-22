---
title: Write Through Fill Structs, Increment Atomically, and Know Which Writes Skip Events
impact: CRITICAL
impactDescription: Prevents mass assignment, lost concurrent updates, deleted tags, and bulk writes that silently skip hooks, events and search
tags: laravel-rust, rust, models, fill-structs, mass-assignment, increments, events
---

## Write Through Fill Structs, Increment Atomically, and Know Which Writes Skip Events

**Impact: CRITICAL (Prevents mass assignment, lost concurrent updates, deleted tags, and bulk writes that silently skip hooks, events and search)**

## Why It Matters

- **One fill struct per form**: "Because a fill struct only writes the fields you declare on it, columns like `user_id` cannot be tampered with ... Define a dedicated fill struct for each form." Put ownership and flags (`user`, `is_admin`) in `create!` from the server side, never in the struct
- **Increment in the database**: "Using `+=` or `-=` inside `update!` emits an atomic database update ... so concurrent increments never overwrite each other, and updates the in-memory model afterward." `update!(post { views: post.views + 1 })` reads, adds and writes, and loses concurrent updates. Atomic is not exactly once: since 0.5.0 a retry after a lost connection can add twice; where an exact count matters, record each event as a row with a unique key (`jobs-payloads-retries-idempotency`)
- **Bulk writes skip model events**: "bulk query updates never instantiate models, they do not run hooks or dispatch events". Query `update!`, `update`, `delete`, `insert` and `upsert` skip hooks, listeners and search syncing. Save models one at a time when listeners or search depend on the change
- **`tags().delete()` deletes tags**: "calling `post.tags().delete()` on a `#[belongs_to_many]` relationship deletes the `Tag` rows themselves; to only unlink tags ... call `detach`"
- **Required columns are a compile error**: leaving one out of `create!` fails with "can't create a `Post` without `user` (or `user_id`)"
- **Tested on laravel-rust 0.5.0**: `post.tags().delete()` removed the `Tag` row itself; `post.tags().sync(..)` with an empty list left the tag and removed only the link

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
