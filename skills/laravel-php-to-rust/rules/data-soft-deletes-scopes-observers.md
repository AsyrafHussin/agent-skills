---
title: Replace Soft Deletes, Global Scopes and Observers Explicitly
impact: HIGH
impactDescription: Stops deleted or out-of-scope rows from reappearing when the PHP trait or scope is not ported
tags: laravel-rust, laravel-php, porting, soft-deletes, global-scopes, observers, events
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
- **A soft delete is an update**: the `update!` below fires `Updated<Post>`, not `Deleted<Post>`, so a PHP observer's `deleted` (or `trashed`) method becomes an `Updated<Post>` listener that checks `event.changes.has(Post::deleted_at) && event.model.deleted_at.is_some()`. `has` alone also matches a restore, which clears `deleted_at`. `Deleted<Post>` fires only when the row is really removed (tested on 0.4.0: the soft delete below reached only the `Updated<Post>` listener; a hard delete reached the `Deleted<Post>` one; restoring the post did not pass the check above). Keep this check in an inline listener, not `#[listener(queued)]`: a queued listener reloads `event.model` when the worker runs, so a restore or a second soft delete in between flips the check. When the work is slow, make the inline listener do the check and dispatch a job for the rest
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

Tested on laravel-rust 0.4.0: the row was deleted, and the list returned the trashed post.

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

Route model binding does not apply the scope either: a handler that takes `post: Post` loads a trashed post (tested: `200`). That is why `destroy` above takes the ID and loads the post through `visible()`; do the same in every handler that PHP's global scopes protected. Tested on laravel-rust 0.4.0: deleting an already trashed post and deleting an unpublished post both return `404`, and the unpublished post is left unchanged.

## Why

- **Nothing filters silently**: every place that used to rely on the trait or global scope now names the condition, so a search for `visible()` shows them all
- **Listeners are the observer**: they run after the write commits, like `ShouldHandleEventsAfterCommit` observers in PHP

Reference: `<docs>/schema.md` · `<docs>/models.md` (Scopes, Hooks, Events) · `<docs>/model-relationships.md` (Filtered relationships) · Internal: `data-queries`, `async-events-and-scheduling`
