---
title: Send Pages and API Clients Only the Fields They Need
impact: HIGH
impactDescription: Prevents every model column, including private ones, reaching the browser through props or JSON
tags: laravel-rust, rust, inertia, props, json, serialize, responses
---

## Send Pages and API Clients Only the Fields They Need

**Impact: HIGH (Prevents every model column, including private ones, reaching the browser through props or JSON)**

## Why It Matters

- **Models serialize every column**: "Because `#[model]` derives `Serialize` automatically, you can return models directly ... By default, every column on your struct is included in the serialized output." `props! { post }` and `Json(post)` send them all, and Inertia embeds the first visit's props in the HTML
- **Props are public**: "Every prop is sent to the browser and visible to anyone inspecting the page. Send only what the page needs and mark private model fields with `#[serde(skip)]`"
- **Secrets are guarded, other columns are not**: `PasswordHash`, `RememberToken` and `Encrypted<T>` do not serialize, and `#[model]` rejects them unless they are marked `#[serde(skip)]` or `#[serde(skip_serializing)]`. An `api_token: String`, an `internal_note` or an `is_admin` flag has no such protection
- **Loaded relationships go too**: only *unloaded* relationships are left out ("omitted from JSON unless you eager-load them with `with`"). `Post::query().with(Post::user)` followed by `props! { posts }` sends every author's columns, such as `email` and `is_admin`
- **Shared props go to every page**: a whole `User` in `HandleInertiaRequests::share` is sent on every request
- **API statuses**: use `Created` (201) after creating and `NoContent` (204) after deleting
- **Tested on laravel-rust 0.3.0**: a page rendered with `props! { post }` sent every column in its props, including `user_id` and `deleted_at`; with the response struct, the `post` prop was exactly `id`, `title` and `body`, and a draft was a `404` for a guest and for a signed-in user

## Incorrect

```rust
use laravel::inertia::{self, Page, props};

use crate::models::Post;

// ❌ The whole model: every column, now and any added later, goes to the browser
pub async fn show(post: Post) -> Page {
    inertia::render("Posts/Show", props! { post })
}
```

## Correct

```rust
use laravel::http::{Created, NoContent};
use laravel::inertia::{self, Page, props};
use laravel::model::create;
use laravel::prelude::*;
use serde::Serialize;

use crate::models::{Post, User};

// ✅ A response struct names exactly what the page and the API send
#[derive(Serialize)]
pub struct PostSummary {
    pub id: i64,
    pub title: String,
    pub body: String,
}

impl From<Post> for PostSummary {
    fn from(post: Post) -> Self {
        Self { id: post.id, title: post.title, body: post.body }
    }
}

// ✅ A public page shows published posts only; a draft is a 404
pub async fn show(post: Post) -> laravel::Result<Page> {
    if post.published_at.is_none() {
        laravel::abort!(404);
    }

    Ok(inertia::render("Posts/Show", props! { post => PostSummary::from(post) }))
}

#[laravel::input(fills = Post)]
#[validate(authenticated)]
pub struct NewPost {
    #[validate(required, max_length(255))]
    pub title: String,
    #[validate(required)]
    pub body: String,
}

pub async fn store(Authenticated(user): Authenticated<User>, Valid(input): Valid<NewPost>) -> laravel::Result<Created<PostSummary>> {
    let post = create!(Post { user: &user, ..input }).await?;

    Ok(Created(post.into()))
}

pub async fn destroy(Authenticated(user): Authenticated<User>, post: Post) -> laravel::Result<NoContent> {
    user.authorize(crate::models::PostPolicy::delete, &post).await?;

    post.delete().await?;

    Ok(NoContent)
}
```

Some other rules return `Json<Post>` to keep their examples short; in an app, apply this rule to them too.

## Why

- **New columns stay private by default**: adding a column to the model does not publish it
- **Smaller pages**: props carry what the page renders, not the whole row

Reference: `<docs>/models.md` (Serializing models) · `<docs>/inertia.md` (Props, Shared data) · `<docs>/responses.md` (Created and no content) · Internal: `auth-authorize-records`, `data-select-only-needed`
