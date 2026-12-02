---
title: Port Gates and Policies to Policy Methods You Pass by Name
impact: HIGH
impactDescription: Avoids a search for Gate and @can, and authorization that never runs because nothing maps a model to its policy
tags: laravel-rust, laravel-php, porting, authorization, policies, gates
---

## Port Gates and Policies to Policy Methods You Pass by Name

**Impact: HIGH (Avoids a search for Gate and @can, and authorization that never runs because nothing maps a model to its policy)**

## In Laravel PHP

```php
// AppServiceProvider::boot
Gate::define('view-dashboard', fn (User $user) => $user->is_admin);

class PostPolicy
{
    public function before(User $user): ?bool
    {
        return $user->is_admin ? true : null;
    }

    public function update(User $user, Post $post): bool
    {
        return $user->id === $post->user_id;
    }
}

Gate::authorize('update', $post);         // controller (Laravel 11+)
@can('update', $post) ... @endcan        // Blade
```

## What Changes

- **A policy is an `impl` with `#[policy]`**, usually in the model's file. "Because you pass the policy method itself when checking an ability, misspelled names or mismatched model types are caught at compile time." There is no discovery from model to policy
- **Checking**: `Gate::authorize('update', $post)` becomes `user.authorize(PostPolicy::update, &post).await?` (`403` on failure), `user.can(..)` for a `bool`, or `#[validate(authorize(PostPolicy::update, route("post")))]` on an input struct
- **`Gate::define` becomes a policy ability without a record**: `fn view_dashboard(user: &User) -> bool`, checked with `user.authorize(AdminPolicy::view_dashboard, ()).await?`
- **`before`**: `fn before(user: &User) -> Option<bool>`, optionally with `ability: &str`. It is skipped for guests
- **Guests**: an ability that accepts `Option<&User>`
- **Denials**: return `Access::deny("..")` for a message, or `Access::deny_as_not_found()` for a `404`
- **No `@can`**: "Evaluate the abilities in your handler" and pass the booleans to the view or as Inertia props. A hidden button does not protect the route; the handler must still authorize

## Incorrect

```rust
use laravel::inertia::{self, Page, props};
use laravel::prelude::*;

use crate::models::{Post, User};

// ❌ The PHP Blade check moved to the page only: the route itself is open
pub async fn edit(Authenticated(user): Authenticated<User>, post: Post) -> Page {
    let can_update = user.id == post.user_id;

    inertia::render("Posts/Edit", props! { post, can_update })
}
```

## Correct

```rust
use laravel::inertia::{self, Page, props};
use laravel::prelude::*;
use serde::Serialize;

use crate::models::{Post, PostPolicy, User};

// ✅ Authorize the route, then pass what the page may show
pub async fn edit(Authenticated(user): Authenticated<User>, post: Post) -> laravel::Result<Page> {
    user.authorize(PostPolicy::update, &post).await?;

    let can_delete = user.can(PostPolicy::delete, &post).await?;
    let post = PostForm { id: post.id, title: post.title, body: post.body };

    Ok(inertia::render("Posts/Edit", props! { post, can_delete }))
}

// ✅ The fields the form uses, not every column of the post
#[derive(Serialize)]
pub struct PostForm {
    pub id: i64,
    pub title: String,
    pub body: String,
}
```

## Why

- **The compiler checks the ability**: a renamed policy method breaks every call site at compile time, instead of a string that silently denies
- **One place decides**: the policy is called from the handler or the input struct, and the page only displays the result

Reference: `<docs>/authorization.md` · `<docs>/validation.md` (Authorizing the request) · Internal: `http-form-requests`, `port-missing-features`
