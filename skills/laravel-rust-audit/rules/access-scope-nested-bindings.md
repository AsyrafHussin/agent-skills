---
title: Scope Nested Route Bindings to Their Parent
impact: CRITICAL
impactDescription: Stops a nested URL from returning a child record that belongs to a different parent
tags: laravel-rust, audit, routing, route-model-binding, idor, multi-tenant
---

## Scope Nested Route Bindings to Their Parent

**Impact: CRITICAL (Stops a nested URL from returning a child record that belongs to a different parent)**

## Why It Matters

- **Risk**: For `/users/{user}/posts/{post}` (or `/teams/{team}/projects/{project}`), Laravel binds `{post}` by primary key on its own. Without `scope_bindings`, `/users/2/posts/1` returns post 1 even when it belongs to user 1. Handlers that authorize the parent (`team` membership) and trust the child are exposed
- **Impact**: Cross-user or cross-tenant reads and writes through a URL that looks scoped
- **How to find it**: `route:list` does not show scoping. Grep `src/routes/` for URIs with two or more `{..}` model parameters, then check for `.scope_bindings()` on the route, its `resource!`, or an enclosing `route.scope_bindings().group(..)`. A child bound by a custom key, such as `{post:slug}`, is scoped automatically. Either way, scoping needs a relationship between the two models and a parent parameter named after it, so check the models too:
  - Since 0.4.0, when "the handler binds both models and no relationship exists between them, Laravel also responds with a `500` error instead of binding a record the parent does not own". On 0.3.x that child bound without scoping
  - A handler that binds only the child, with no relationship, still gets the child unscoped
  - Laravel scopes the child only to the parameter right before it. "When the preceding parameter is a plain parameter rather than a bound model, such as `/locales/{locale}/posts/{post}`, the child binds without scoping", even when an earlier parameter is a bound model
  - "If you use a parent parameter name that matches neither the parent model's parameter name nor a `#[belongs_to]` relationship on the child, Laravel cannot match the two models and binds the child without scoping". `/owners/{owner}/posts/{post}` is not scoped by a `user` relationship

## Incorrect

```rust
// src/routes/web.rs
// ❌ {post} is found by ID alone; {user} is never checked against it
route.get("/users/{user}/posts/{post}", posts::show);
```

```rust
pub async fn show(_user: User, post: Post) -> Json<Post> {
    Json(post)
}
```

Tested on laravel-rust 0.7.0: `GET /users/{other}/posts/{post}` returned `200` with another user's post.

## Correct

```rust
// src/routes/web.rs
// ✅ The child must belong to the parent, or the route returns 404
route.get("/users/{user}/posts/{post}", posts::show).scope_bindings();
```

To scope a whole group, call `scope_bindings` before `group`:

```rust
route.scope_bindings().group(|route| {
    route.get("/users/{user}/posts/{post}", posts::show);
    route.get("/teams/{team}/members/{user}", members::show);
});
```

Laravel resolves the scoped child through a relationship between the two models, such as `#[belongs_to] user: BelongsTo<User>` on `Post`. With it, the same request returns `404`.

Tested on laravel-rust 0.7.0 with `scope_bindings`: a handler binding a `User` and a `Tag`, a model with no relationship to `User`, answered `500` ("no relationship connects `Tag` to `User`"), a handler binding only the `Tag` answered `200` for any parent, so did one binding both on `/users/{user}/locales/{locale}/tags/{tag}`, and `/owners/{owner}/posts/{post}`, with a handler that extracted `post: Post` and loaded the owner with `request.model::<User>("owner")`, returned another user's post with `200`.

Scoping only checks that the pair matches. Anyone signed in can still request a matching pair, so the handler authorizes the post and sends a shape, not the model:

```rust
use laravel::prelude::*;

use crate::http::resources::PostSummary; // the allow-list struct from data-serialize-models
use crate::models::{Post, PostPolicy, User};

// ✅ The matching pair is only shown to a user the policy allows
pub async fn show(
    Authenticated(viewer): Authenticated<User>,
    _user: User,
    post: Post,
) -> laravel::Result<Json<PostSummary>> {
    viewer.authorize(PostPolicy::view, &post).await?;

    Ok(Json(post.into()))
}
```

Tested on laravel-rust 0.7.0: with `scope_bindings` and this handler, another user's matching pair got `403`, a mismatched pair `404`, and the owner `200` without `internal_note`.

## Why

- **Closes the hole where the URL is defined**: Every handler on the route gets the check
- **Still authorize the record**: Scoping proves the post belongs to `{user}`; it does not prove the signed-in user may see either. Pair it with a policy (`access-authorize-records`)
- **Watch opt-outs**: A route inside a scoped group can opt out with `without_scoped_bindings`
- **Prove it**: A test like the one in `audit-prove-with-tests` that requests another parent's child should get `404`, and another user requesting a matching pair should get `403`

Reference: `<docs>/models.md` (Nested models) · `<docs>/routing.md` (Nest a resource in its parent's module) · Internal: `access-authorize-records`, `data-serialize-models`
