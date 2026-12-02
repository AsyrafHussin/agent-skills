---
title: Count and Aggregate Related Rows Without Loading Them
impact: HIGH
impactDescription: Avoids loading every related row into memory to count it, and N+1 count queries
tags: laravel-rust, rust, eloquent, with-count, aggregates, performance
---

## Count and Aggregate Related Rows Without Loading Them

**Impact: HIGH (Avoids loading every related row into memory to count it, and N+1 count queries)**

## Why It Matters

- **The practice**: "To retrieve the number of related records without loading the records themselves, call `with_count`", and read it with `post.comments.count()`. The same works for `with_exists`, `with_sum`, `with_max`, `with_min` and `with_avg`
- **Filter and sort by a count** in the query: `User::posts.count().ge(3)` and `order_by(User::posts.count().desc())`
- **What goes wrong**: `.with(Post::comments)` only to call `.len()` loads every comment; `post.comments().count().await` in a loop is one query per post
- **Counts are not loads**: "Having a count from `with_count` does not mark the relationship itself as loaded", so iterating `post.comments` after `with_count` panics, and reading a count that was not requested panics too ("`Post::comments isn't counted; add `.with_count(Post::comments)` to the query`")
- **In JSON** the count is serialized as `comments_count`

## Incorrect

```rust
use laravel::prelude::*;

use crate::models::Post;

// ❌ One count query per post
pub async fn index() -> laravel::Result<Json<Vec<(String, u64)>>> {
    let posts = Post::query().order_by(Post::id.desc()).limit(20).get().await?;

    let mut rows = Vec::new();
    for post in &posts {
        rows.push((post.title.clone(), post.comments().count().await?));
    }

    Ok(Json(rows))
}
```

## Correct

```rust
use laravel::prelude::*;

use crate::models::{Post, User};

// ✅ One query, with the count computed by the database
pub async fn index() -> laravel::Result<Json<Vec<(String, u64)>>> {
    let posts = Post::query().with_count(Post::comments).order_by(Post::id.desc()).limit(20).get().await?;

    Ok(Json(posts.iter().map(|post| (post.title.clone(), post.comments.count())).collect()))
}

// ✅ Filter and sort by the count in SQL
pub async fn prolific() -> laravel::Result<Json<Vec<String>>> {
    let users = User::query()
        .filter(User::posts.count().ge(3))
        .order_by(User::posts.count().desc())
        .limit(20)
        .get()
        .await?;

    Ok(Json(users.into_iter().map(|user| user.name).collect()))
}
```

## Why

- **Less memory**: the database counts; the app receives one number per returned row instead of the related rows
- **Fewer queries**: the count rides on the main query

Reference: `<docs>/model-relationships.md` (Counting related rows, Sums extremes averages and existence, Querying relationship existence) · Internal: `data-eager-load`
