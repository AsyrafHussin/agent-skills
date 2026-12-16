---
title: Keep Handlers to the Seven Actions, and Make Other Operations Their Own Resource
impact: HIGH
impactDescription: Avoids handlers that resource! never routes, and modules that grow into controllers with a dozen verbs
tags: laravel-rust, rust, routing, handlers, resource, sub-resources
---

## Keep Handlers to the Seven Actions, and Make Other Operations Their Own Resource

**Impact: HIGH (Avoids handlers that resource! never routes, and modules that grow into controllers with a dozen verbs)**

## Why It Matters

- **The practice**: one module per resource under `src/http/handlers/`, using only the action names `index`, `create`, `store`, `show`, `edit`, `update` and `destroy`. An operation that is not one of them, such as publishing a post, becomes a resource of its own (`published_posts::store` and `published_posts::destroy`)
- **What goes wrong**: `resource!(posts)` routes only functions with an action's name: "Each public function in `photos` that has an action's name gets that action's route". A `pub async fn publish` in `posts.rs` compiles, and no route reaches it. Nothing warns
- **Folders are not parents**: `resource!(admin::users)` treats `admin` as a parent resource and routes `/admin/{admin}/users`. Import the module and add the prefix with a group instead
- **Typed links**: link and redirect with `route!` and `redirect!` and the handler function, not a string URL: "renaming or removing a handler produces a compile-time error instead of a broken link". `route!` can still fail at runtime (a `500`) when the handler has no route, for example one excluded from `resource!`

## Incorrect

```rust
// src/http/handlers/posts.rs
use laravel::model::update;
use laravel::prelude::*;

use crate::models::{Post, PostPolicy, User};

pub async fn show(post: Post) -> laravel::Result<Json<String>> {
    if post.published_at.is_none() {
        laravel::abort!(404);
    }

    Ok(Json(post.title))
}

// ❌ A custom verb next to the actions: resource!(posts) never routes it,
// and a string URL breaks silently when the route changes
pub async fn publish(Authenticated(user): Authenticated<User>, mut post: Post) -> laravel::Result<Redirect> {
    user.authorize(PostPolicy::update, &post).await?;

    update!(post { published_at: laravel::now() }).await?;

    Ok(Redirect::to(format!("/posts/{}", post.id)))
}
```

## Correct

```rust
// src/http/handlers/published_posts.rs: publishing is a resource with the standard action names
use laravel::model::update;
use laravel::prelude::*;

use crate::http::handlers::posts;
use crate::models::{Post, PostPolicy, User};

pub async fn store(Authenticated(user): Authenticated<User>, mut post: Post) -> laravel::Result<Redirect> {
    user.authorize(PostPolicy::update, &post).await?;

    update!(post { published_at: laravel::now() }).await?;

    Ok(redirect!(posts::show, &post))
}
```

```rust
// src/routes/web.rs: posts.rs defines show, so resource!(posts) routes the redirect target;
// the sub-resource gets an explicit route next to it (an unpublish action would be
// published_posts::destroy on route.delete)
use laravel::prelude::*;
use laravel::routing::resource;

use crate::http::handlers::{posts, published_posts};

pub fn routes(route: &mut Router) {
    resource!(posts);
    route.post("/posts/{post}/publish", published_posts::store);
}
```

For a folder of handlers that is not a resource, such as admin pages: `route.prefix("/admin").group(|route| { resource!(users); });` after `use crate::http::handlers::admin::users;`.

## Why

- **Every handler is reachable**: the module's functions match the routes `resource!` creates, or have a route of their own
- **Small, predictable modules**: each operation has a home, instead of `posts.rs` collecting `publish`, `archive` and `export`

Reference: `<docs>/routing.md` (Resource routes, Nest a resource in its parent's module, Prefixes) · `<docs>/urls.md` (URLs for routes) · `<docs>/handlers.md` · Internal: `auth-authorize-records`
