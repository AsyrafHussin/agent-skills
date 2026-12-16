---
title: Eager Load Every Relationship a List Reads
impact: CRITICAL
impactDescription: Prevents handlers that panic into a 500 on an unloaded relationship, and N+1 query loops
tags: laravel-rust, rust, eloquent, relationships, eager-loading, n-plus-one
---

## Eager Load Every Relationship a List Reads

**Impact: CRITICAL (Prevents handlers that panic into a 500 on an unloaded relationship, and N+1 query loops)**

## Why It Matters

- **No lazy loading**: "Relationships are never lazy-loaded behind the scenes." Load what you need up front with `with`, or query a relationship directly, as with `post.comments()`. Reading `post.user` on a post loaded without `.with(Post::user)` **panics** with ``Post::user isn't loaded; add `.with(Post::user)` to the query``. In a handler the panic becomes a `500`
- **The loop workaround is N+1**: querying each post's author in a loop "would run 26 queries" for 25 posts; "Eager loading reduces this to two queries"
- **Nested and filtered**: `User::posts.with(Post::comments)` loads two levels. `with_where(User::posts, Post::published_at.is_not_null())` loads only the matching posts and keeps every user; `with_required(User::posts)` keeps only users with at least one post; `with_required_where` does both. To sort or limit the related rows, use `User::posts.query(|q| ..)`: "`limit` and `offset` inside an eager load apply per parent record ... Always include an `order_by` when limiting an eager load"
- **Models you already have**: `posts.load(Post::user)` always queries; `load_missing` skips models that already have it; `users.load_where(User::posts, ..)` loads only matching rows
- **Reading defensively**: `post.user.try_loaded()` returns an `Option` instead of panicking, for code that may receive either
- **Tested on laravel-rust 0.4.0**: a list handler that read `post.user` without `with` returned `500`; with `with(Post::user)` it returned `200`. `with_where` kept a user with no published posts (with an empty list), `with_required` dropped a user with no posts, and `with_required_where` kept only the user with a published post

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
