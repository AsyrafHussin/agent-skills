---
title: Eager Load Every Relationship a List Reads
impact: CRITICAL
impactDescription: Prevents handlers that panic into a 500 on an unloaded relationship, and N+1 query loops
tags: laravel-rust, rust, eloquent, relationships, eager-loading, n-plus-one
---

## Eager Load Every Relationship a List Reads

**Impact: CRITICAL (Prevents handlers that panic into a 500 on an unloaded relationship, and N+1 query loops)**

## Why It Matters

- **No lazy loading**: "Relationships are never lazy-loaded behind the scenes. Load the relationships you need up front with `with`." Reading `post.user` on a post loaded without `.with(Post::user)` **panics** with ``Post::user isn't loaded; add `.with(Post::user)` to the query``. In a handler the panic becomes a `500`
- **The loop workaround is N+1**: querying each post's author in a loop "would run 26 queries" for 25 posts; "Eager loading reduces this to two queries"
- **Nested and constrained**: `User::posts.with(Post::comments)` loads two levels; `User::posts.query(|q| ..)` filters or limits the related rows. "`limit` and `offset` inside an eager load apply per parent record ... Always include an `order_by` when limiting an eager load"
- **Models you already have**: `posts.load(Post::user)` always queries; `load_missing` skips models that already have it
- **Reading defensively**: `post.user.try_loaded()` returns an `Option` instead of panicking, for code that may receive either
- **Tested on laravel-rust 0.3.0**: a list handler that read `post.user` without `with` returned `500`; with `with(Post::user)` it returned `200`

## Incorrect

```rust
use laravel::prelude::*;

use crate::models::Post;

// ❌ Panics ("Post::user isn't loaded") on the first post: a 500 for every request
pub async fn index() -> laravel::Result<Json<Vec<String>>> {
    let posts = Post::query().order_by(Post::id.desc()).limit(20).get().await?;

    Ok(Json(posts.iter().map(|post| format!("{} by {}", post.title, post.user.name)).collect()))
}
```

## Correct

```rust
use laravel::prelude::*;

use crate::models::{Post, User};

// ✅ Two queries in total, whatever the number of posts
pub async fn index() -> laravel::Result<Json<Vec<String>>> {
    let posts = Post::query().with(Post::user).order_by(Post::id.desc()).limit(20).get().await?;

    Ok(Json(posts.iter().map(|post| format!("{} by {}", post.title, post.user.name)).collect()))
}

// ✅ A page of authors, each with their three latest published posts and those posts' comments
pub async fn authors() -> laravel::Result<Json<Vec<(String, Vec<(String, usize)>)>>> {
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
                .with(Post::comments),
        )
        .order_by(User::id.asc())
        .limit(20)
        .get()
        .await?;

    Ok(Json(
        users
            .iter()
            .map(|user| (user.name.clone(), user.posts.iter().map(|p| (p.title.clone(), p.comments.len())).collect()))
            .collect(),
    ))
}
```

## Why

- **No surprise 500s**: every relationship a template or serializer reads is loaded
- **Predictable query counts**: one query per relationship, not one per row

Reference: `<docs>/model-relationships.md` (Eager loading, Nested eager loading, Constraining eager loads, Loading into models you already have) · Internal: `data-relationship-counts`, `data-pagination-order`
