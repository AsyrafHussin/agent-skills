---
title: Authorize Every Record a Handler Reads or Changes, Not Just the Login
impact: CRITICAL
impactDescription: Stops any signed-in user from reading, editing or deleting records that belong to someone else
tags: laravel-rust, audit, authorization, policy, idor, access-control
---

## Authorize Every Record a Handler Reads or Changes, Not Just the Login

**Impact: CRITICAL (Stops any signed-in user from reading, editing or deleting records that belong to someone else)**

## Why It Matters

- **Risk**: `#[validate(authenticated)]` satisfies the compiler, and the docs say what it does: it "lets any logged-in user submit it". On an update form for `/posts/{post}`, that means any user can change any post. A `destroy` handler takes no input struct at all, so nothing forces a check there
- **Impact**: Cross-user reads, writes and deletes, the most common critical finding in web apps
- **Reads count too**: `GET /invoices/{invoice}`, an `edit` page or a file download that binds a private record and never authorizes it lets any signed-in user read it
- **Guests too**: Since 0.4.0 a handler may take `Option<Authenticated<User>>`, which is `None` for a guest, and a request guard chained with `.optional()` lets guests through. Check what such a handler does with `None` before it reads or writes a record
- **How to find it**: List every route with a model parameter from `route:list --json`, whatever its method. For each handler, look for `#[validate(authorize(..))]` on its input struct, `user.authorize(..)`, `auth.authorize(..)` or `request.authorize(..)` before it reads or writes the record, or a query scoped to the user

## Incorrect

```rust
use laravel::auth::Authenticated;
use laravel::model::update;
use laravel::prelude::*;

use crate::models::{Post, User};

// ❌ Compiles, but any signed-in user may submit it for any {post}
#[laravel::input(fills = Post)]
#[validate(authenticated)]
pub struct UpdatePost {
    #[validate(required, max_length(255))]
    pub title: String,
    #[validate(required)]
    pub body: String,
}

pub async fn update(mut post: Post, Valid(input): Valid<UpdatePost>) -> laravel::Result<Redirect> {
    update!(post { ..input }).await?;

    Ok(Redirect::to("/"))
}

// ❌ Authenticated, never authorized
pub async fn destroy(Authenticated(_user): Authenticated<User>, post: Post) -> laravel::Result<Redirect> {
    post.delete().await?;

    Ok(Redirect::to("/"))
}
```

Tested on laravel-rust 0.4.0: a second user's `PUT /posts/{post}` changed the title, and their `DELETE` removed the row.

## Correct

```rust
use laravel::auth::Authenticated;
use laravel::model::update;
use laravel::prelude::*;

use crate::models::{Post, PostPolicy, User};

// ✅ The input struct runs the policy against the bound {post} before validation
#[laravel::input(fills = Post)]
#[validate(authorize(PostPolicy::update, route("post")))]
pub struct UpdatePost {
    #[validate(required, max_length(255))]
    pub title: String,
    #[validate(required)]
    pub body: String,
}

pub async fn update(mut post: Post, Valid(input): Valid<UpdatePost>) -> laravel::Result<Redirect> {
    update!(post { ..input }).await?;

    Ok(Redirect::to("/"))
}

// ✅ No input struct, so authorize in the handler
pub async fn destroy(Authenticated(user): Authenticated<User>, post: Post) -> laravel::Result<Redirect> {
    user.authorize(PostPolicy::delete, &post).await?;

    post.delete().await?;

    Ok(Redirect::to("/"))
}
```

With the policy comparing `user.id == post.user_id`, the same requests get `403`. Return `Access::deny_as_not_found()` from the policy when another tenant must not learn that the record exists.

## Why

- **At the decision point**: The policy runs for every route that uses the struct or the call, whatever the frontend shows
- **Checked by the compiler**: Passing `PostPolicy::update` itself means a misspelled ability or the wrong model type does not compile
- **Not a finding**: A form any user may submit about themselves, such as changing their own password, is correctly `#[validate(authenticated)]`

Reference: `<docs>/authorization.md` · `<docs>/validation.md` (Authorizing the request) · Internal: `access-scope-nested-bindings`, `audit-prove-with-tests`
