---
title: Authorize Every Record Action, and Scope Nested Routes
impact: CRITICAL
impactDescription: Prevents any logged-in user from reading, changing or deleting another user's records
tags: laravel-rust, rust, authorization, policies, scope-bindings, idor
---

## Authorize Every Record Action, and Scope Nested Routes

**Impact: CRITICAL (Prevents any logged-in user from reading, changing or deleting another user's records)**

## Why It Matters

- **Login is not permission**: every input struct a handler validates (with `Valid<T>` or `request.validate()`) must say who may submit it, or the handler does not compile (a struct nested inside it does not need its own declaration). `#[validate(authenticated)]` satisfies that check, but it "lets any logged-in user submit it". For a record, authorize with a policy: `#[validate(authorize(PostPolicy::update, route("post")))]` on the input, or `user.authorize(PostPolicy::delete, &post).await?` in the handler
- **Nested routes bind the child on its own**: "When the child parameter binds by primary key (`/users/{user}/posts/{post}`), Laravel binds it independently by default." Add `scope_bindings()` so the post must belong to the user (a child bound by a custom key such as `{post:slug}` is scoped automatically). Name the parent parameter after the parent model (`{user}`) or the child's `#[belongs_to]` field: with any other name, such as `{author}` for `Post::user`, "Laravel cannot match the two models and binds the child without scoping". When the handler binds both models and no relationship lets Laravel scope one to the other, a scoped route answers `500` instead (since 0.4.0). Scoping checks the URL, not the caller: still authorize the caller against the parent or the post
- **Hide other tenants' records**: return `Access::deny_as_not_found()` from the policy to answer `404` instead of `403`
- **Personal access tokens** (since 0.6.0): a token acts as its user, and a policy that checks only the user lets a token scoped to `posts:read` edit that user's posts. Check `user.token_can("posts:write")` in the policy (it "always returns `true`" for a browser session, so one policy serves both), or require the scope on the route (`auth-personal-access-token-scopes`)
- **A hidden button is not protection**: "the handler for the action must still call `authorize`"
- **Tested on laravel-rust 0.7.0**: with `#[validate(authenticated)]` on the update input, another user's request changed the post's title; with the policy it got `403` and the row was unchanged. A nested route without `scope_bindings` returned another user's post with `200`, and `404` with it; with the caller check, a user requesting another owner's matching URL got `404` and the owner `200`. With `scope_bindings`, `/authors/{author}/posts/{post}` still returned another user's post with `200`, and `/tags/{tag}/posts/{post}`, with a handler binding both and no `Tag::posts` or `#[belongs_to]` tag field to scope by, returned `500`. A token created with only `posts:read` changed its owner's post through a policy that checked only the user; with `token_can("posts:write")` in the policy, or `RequireScopes::all(["posts:write"])` on the route, it got `403`

## Incorrect

```rust
use laravel::model::update;
use laravel::prelude::*;

use crate::models::Post;

// ❌ Compiles: "authenticated" satisfies the who-may-submit check, but any user can edit any post
#[laravel::input(fills = Post)]
#[validate(authenticated)]
pub struct UpdatePost {
    #[validate(required, max_length(255))]
    pub title: String,
}

pub async fn update(mut post: Post, Valid(input): Valid<UpdatePost>) -> laravel::Result<Redirect> {
    update!(post { ..input }).await?;

    Ok(Redirect::back())
}
```

## Correct

```rust
use laravel::model::update;
use laravel::prelude::*;

use crate::models::{Post, PostPolicy, User};

// ✅ The input checks the policy for the post in the route before validating
#[laravel::input(fills = Post)]
#[validate(authorize(PostPolicy::update, route("post")))]
pub struct UpdatePost {
    #[validate(required, max_length(255))]
    pub title: String,
}

pub async fn update(mut post: Post, Valid(input): Valid<UpdatePost>) -> laravel::Result<Redirect> {
    update!(post { ..input }).await?;

    Ok(Redirect::back())
}

// ✅ A nested route requires the post to belong to the user in the URL,
// and the caller must be that user
pub fn routes(route: &mut Router) {
    route.middleware(laravel::auth::Authenticate).scope_bindings().group(|route| {
        route.get("/users/{user}/posts/{post}", show);
    });
}

pub async fn show(Authenticated(viewer): Authenticated<User>, user: User, post: Post) -> laravel::Result<Json<String>> {
    if viewer.id != user.id {
        laravel::abort!(404);
    }

    Ok(Json(post.title))
}
```

For a nested `resource!`, call `resource!(users::posts).scope_bindings();`. A policy method that should hide the record returns `Access::deny_as_not_found()`.

## Why

- **Every write is checked against the record**, not only against being logged in
- **Nested URLs mean ownership**: `/users/1/posts/9` cannot show user 2's post

For a full security review of a Laravel for Rust app, use the `laravel-rust-audit` skill.

Reference: `<docs>/authorization.md` (Writing policies, Policy responses, Authorizing a form) · `<docs>/validation.md` (Authorizing the request, Nested objects) · `<docs>/models.md` (Nested models) · `<docs>/api-authentication.md` (Checking scopes) · Internal: `arch-resource-handlers`, `http-input-structs`, `auth-personal-access-token-scopes`
