---
title: Send Pages a Shape, Not a Whole Model
impact: HIGH
impactDescription: Stops every column of a model from reaching the browser through Inertia props or JSON
tags: laravel-rust, audit, data-exposure, inertia, json, serialization, models
---

## Send Pages a Shape, Not a Whole Model

**Impact: HIGH (Stops every column of a model from reaching the browser through Inertia props or JSON)**

## Why It Matters

- **Risk**: `#[model]` derives `Serialize`, and the docs say: "By default, every column on your struct is included in the serialized output." `props! { post }`, `Json(post)` and shared props in `HandleInertiaRequests::share` send all of them. On a first visit the props are inside the HTML document, so they show in View Source even when the React page never renders them
- **Impact**: Internal notes, emails, phone numbers, tokens stored as `String`, billing IDs and flags such as `is_admin` reach anyone who can open the page or call the endpoint
- **How to find it**: Grep `props! {` and `Json(` for model values (and `Vec<Model>`), `data! {` with a model whose template outputs it whole (such as `{{ post|tojson }}`), and typed prop structs passed to `inertia::render` that hold a model field. For each model, list its columns without `#[serde(skip)]` and ask whether this page's viewer may see each one. Check `share` in `src/http/middleware/handle_inertia_requests.rs` first: it runs on every page
- **Already safe**: `PasswordHash`, `RememberToken` and `Encrypted<T>` cannot be serialized; `#[model]` refuses to compile until they are skipped

## Incorrect

```rust
use laravel::inertia::{self, Page, props};
use laravel::prelude::*;

use crate::models::Post;

// ❌ Every column of Post, including internal_note, goes to the browser
pub async fn show(post: Post) -> Page {
    inertia::render("Posts/Show", props! { post })
}

pub async fn show_json(post: Post) -> Json<Post> {
    Json(post)
}
```

Tested on laravel-rust 0.5.0: the Inertia props had `post.internal_note`, the first-visit HTML contained `"internal_note":"flagged by moderation"`, and so did the JSON.

## Correct

```rust
use laravel::inertia::{self, Page, props};
use laravel::prelude::*;
use serde::Serialize;

use crate::models::Post;

// ✅ A struct that lists what this page may show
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

pub async fn show(post: Post) -> Page {
    inertia::render("Posts/Show", props! { post => PostSummary::from(post) })
}

pub async fn show_json(post: Post) -> Json<PostSummary> {
    Json(post.into())
}
```

If a column must never leave the server on any page, mark it `#[serde(skip)]` on the model instead (or `#[serde(skip_serializing)]` when the model also derives `Deserialize`).

## Why

- **Allow-list, not deny-list**: A new column added to `Post` later stays private until someone adds it to the summary
- **Columns, not records**: These handlers assume the viewer may see `post`, checked by a policy on the route or in the handler (`access-authorize-records`). The summary limits what is sent, not who can open it
- **Provable**: `app.get(..).await.assert_inertia().missing("post.internal_note")` and `assert_json_missing_path("internal_note")` keep it that way
- **Severity**: Grade by what the column holds and who can open the page. A leaked `internal_note` on a public page is not the same as a leaked email list

Reference: `<docs>/models.md` (Serializing models) · `<docs>/responses.md` · `<docs>/inertia.md` · Internal: `audit-verdicts`, `access-authorize-records`
