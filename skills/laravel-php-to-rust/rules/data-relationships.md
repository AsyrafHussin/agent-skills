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

- **No lazy loading**: "Relationships are never lazy-loaded behind the scenes." Reading one you did not load panics: "`Post::comments isn't loaded; add .with(Post::comments) to the query`". Check with `is_loaded()` or `try_loaded()` when it may be either
- **Relationships are fields with wrapper types**: `#[belongs_to] user: BelongsTo<User>`, `#[has_many] comments: HasMany<Comment>`, `#[belongs_to_many] tags: BelongsToMany<Tag>`. A nullable foreign key is `BelongsTo<Option<User>>`
- **Eager loading**: `.with(Post::user)`, `.with((Post::user, Post::comments))`, nested with `User::posts.with(..)`, constrained with `User::posts.query(|q| ..)`
- **Counts**: `.with_count(Post::comments)` is read as `post.comments.count()`, not `comments_count` (the JSON key is still `comments_count`)
- **Pivot data is `.join`, not `->pivot`**, through a `#[join_row]` struct
- **`post.tags().delete()` deletes the `Tag` rows themselves** (tested on 0.1.4: the tag was gone for every post); to unlink, call `detach`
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

Tested on laravel-rust 0.1.4: the request returned `500`.

## Correct

```rust
use laravel::prelude::*;
use serde::Deserialize;

use crate::models::{Post, PostPolicy, User};

// ✅ Load what you read, up front (Laravel runs the eager load before returning the post)
pub async fn show(Params(id): Params<i64>) -> laravel::Result<String> {
    let post = Post::query().with(Post::user).find_or_fail(id).await?;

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

A model bound from the route has no relationships loaded either; take it as `mut post: Post` and call `post.load(Post::user).await?`. Tested on laravel-rust 0.1.4: `untag` left the tag row in place; a guest was redirected to the login page and another user got `403`, both with the link kept.

## Why

- **No hidden queries**: N+1 cannot happen through property access, and every query is visible in the handler
- **A panic, not a wrong answer**: a forgotten `.with(..)` fails loudly in development and tests (the request gets a `500`)

Reference: `<docs>/model-relationships.md` (Eager loading, Attaching and syncing join rows) · `<docs>/models.md` · Internal: `data-queries`
