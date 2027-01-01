---
title: Translate Query Builder Calls to Typed Filters
impact: MEDIUM
impactDescription: Avoids queries that do not compile, or that select or match differently than in PHP
tags: laravel-rust, laravel-php, porting, eloquent, queries, scopes
---

## Translate Query Builder Calls to Typed Filters

**Impact: MEDIUM (Avoids queries that do not compile, or that select or match differently than in PHP)**

## In Laravel PHP

```php
$posts = Post::where('user_id', $user->id)
    ->where(fn ($q) => $q->whereNotNull('published_at')->orWhere('title', 'like', "%{$term}%"))
    ->latest()
    ->get(['id', 'title']);

$titles = Post::published()->pluck('title');
```

## What Changes

| Laravel PHP | Laravel for Rust |
|---|---|
| `where('votes', '>', 100)` | `.filter(Post::votes.gt(100))` (typed column methods: `eq ne lt le gt ge is_in between is_null like starts_with contains`) |
| `orWhere(..)` | `\|` inside one `filter`; `&` for and; `!` for not |
| `whereNull('x')` | `Post::x.is_null()`, only on `Option` columns |
| `where('title', 'like', "%$term%")` | `Post::title.contains(term)`, which treats `%` and `_` in `term` as plain text (PHP's pattern made them wildcards); `like(..)` is a raw pattern and becomes `ilike` on PostgreSQL. Tested on PostgreSQL 18: `like("%RUST%")` matched `Rust Tips`, `contains("100%")` matched `100% rust` but not `100x rust`, and `contains` was case-insensitive too |
| `latest()` | `.latest(Post::created_at)`: the column is required |
| `find`, `findOrFail`, `first` | `Post::find(id)`, `Post::find_or_fail(id)`, `.first()` |
| `pluck('title')`, `count()`, `exists()`, `sum('votes')` | `.pluck(Post::title)`, `.count()`, `.exists()`, `.sum(Post::votes)` |
| `chunk(100, ..)`, `chunkById(100, ..)`, `lazyById()` | `.chunk(100)` (follows the query's `order_by`), `.chunk_by_id(100)`, `.lazy_by_id(100)` (streams) |
| `whereHas('posts', ..)` | `.has_where(User::posts, ..)`; `withWhereHas('posts', ..)` is `.with_required_where(User::posts, ..)` (`data-relationships`) |
| `when($request->q, fn ($query, $q) => $query->where(..))` | For a `q: Option<String>` query field, `.filter(Post::title.contains_if_some(q))`: `eq_if_some` and `contains_if_some` return `None` for a `None` value, and `filter` skips it (0.4.0) |
| Local scope `scopePublished($q)` | `impl Post { pub fn is_published() -> db::Condition }`, used in `filter` |
| `DB::table('users')` | `db::table("users")` with `col("..")`; its `first_or_fail()` and `find_or_fail(id)` return a `404` when no row matches (0.4.0) |
| `DB::select('.. where id = ?', [$id])` | `db::query!("SELECT .. WHERE id = {id}")` (captured variables are bound) |
| `get(['id', 'title'])` on a model | None: "model queries always select all columns". Use `db::table` into a `FromRow` struct |

## Incorrect

```rust
use laravel::prelude::*;

use crate::models::{Post, User};

// ❌ Two filter calls read like PHP's whereNotNull()->orWhere(), but each filter is its own group
pub async fn search(Authenticated(user): Authenticated<User>, Query(term): Query<SearchTerm>) -> laravel::Result<Json<Vec<Post>>> {
    let posts = Post::query()
        .filter(Post::user_id.eq(user.id))
        .filter(Post::published_at.is_not_null())
        .filter(Post::title.contains(term.q.as_str()))
        .get()
        .await?;

    Ok(Json(posts))
}

#[laravel::query]
pub struct SearchTerm {
    #[default]
    pub q: String,
}
```

This finds posts that are published **and** match, not published **or** matching. It also sends every column, where PHP selected two. Tested on laravel-rust 0.7.0: with a published post titled "hello" and an unpublished post titled "rust tips", both the user's, `?q=rust` returned 0 posts here and 2 with the version below; another user's published post was in neither.

## Correct

```rust
use laravel::prelude::*;
use serde::Serialize;

use crate::models::{Post, User};

// ✅ The owner check is its own filter, the or lives inside one filter with | ,
// and a scope function replaces scopePublished
pub async fn search(Authenticated(user): Authenticated<User>, Query(term): Query<SearchTerm>) -> laravel::Result<Json<Vec<PostTitle>>> {
    let posts = Post::query()
        .filter(Post::user_id.eq(user.id))
        .filter(Post::is_published() | Post::title.contains(term.q.as_str()))
        .order_by(Post::created_at.desc())
        .get()
        .await?;

    Ok(Json(posts.into_iter().map(PostTitle::from).collect()))
}

// ✅ get(['id', 'title']) becomes a response struct: only these two fields are sent
#[derive(Serialize)]
pub struct PostTitle {
    pub id: i64,
    pub title: String,
}

impl From<Post> for PostTitle {
    fn from(post: Post) -> Self {
        Self { id: post.id, title: post.title }
    }
}

#[laravel::query]
pub struct SearchTerm {
    #[default]
    pub q: String,
}
```

## Why

- **Column names and types are checked**: comparing `Post::votes` with a string, or `is_null` on a non-`Option` column, does not compile
- **Grouping is explicit**: each `filter` call is wrapped in parentheses, so an `or` cannot escape into other constraints by accident

Reference: `<docs>/models.md` (Retrieving models, Scopes) · `<docs>/queries.md` · `<docs>/database.md` (Running queries) · Internal: `data-relationships`
