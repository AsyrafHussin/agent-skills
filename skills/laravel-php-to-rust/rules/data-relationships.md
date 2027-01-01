---
title: Eager Load Every Relationship You Read
impact: HIGH
impactDescription: Prevents panics where PHP would lazy-load, and deleting related rows when you meant to unlink them
tags: laravel-rust, laravel-php, porting, eloquent, relationships, eager-loading, n-plus-one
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
