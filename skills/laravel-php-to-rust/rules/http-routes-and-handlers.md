---
title: Turn Controllers Into Handler Modules, and Link Routes by Handler
impact: HIGH
impactDescription: Avoids searching for route names, controller classes and apiResource, which do not exist
tags: laravel-rust, laravel-php, porting, routing, controllers, resources
---

## Turn Controllers Into Handler Modules, and Link Routes by Handler

**Impact: HIGH (Avoids searching for route names, controller classes and apiResource, which do not exist)**

## In Laravel PHP

```php
// routes/web.php
Route::middleware('auth')->group(function () {
    Route::resource('posts', PostController::class);
});

// app/Http/Controllers/PostController.php
class PostController extends Controller
{
    public function show(Post $post): Response
    {
        Gate::authorize('view', $post);

        return Inertia::render('Posts/Show', ['post' => $post]);
    }
}

// Anywhere
return redirect()->route('posts.show', $post);
```

## What Changes

- **Route files are functions**: `pub fn routes(route: &mut Router)` in `src/routes/web.rs` and `src/routes/api.rs`, registered in `src/app.rs`. The `api` file gets the `/api` prefix, no session and no CSRF. An SPA that called the API with Sanctum's session cookies calls `middleware.stateful_api()` (0.6.0), which gives `api` requests that carry the session cookie the session and the CSRF check (`auth-api-tokens`)
- **No controller classes**: A controller becomes a module of async functions in `src/http/handlers/`, declared with `pub mod posts;`. `__invoke` controllers are just one function
- **No route names**: "You link to a route by its handler". Use `route!(posts::show, &post)?` and `redirect!(posts::show, &post)`, which the compiler checks
- **`resource!` replaces both `Route::resource` and `apiResource`**: "A module without `create` or `edit` (for example, an API module) gets only the other routes". A folder path is read as a parent resource: `resource!(admin::users)` routes `/admin/{admin}/users`
- **Matching is by specificity, not order**: "A fixed segment (`create`) beats a parameter (`{user}`) ... even if you registered `/users/{user}` first"
- **Redirect and view routes need no handler**: `Route::redirect('settings', '/settings/profile')` is `route.redirect("/settings", "/settings/profile")`; also `permanent_redirect`, `view` and `inertia`
- **Route model binding works by parameter name**: `{post}` binds `post: Post`; `{post:slug}` binds by `slug`
- **Fallbacks and unknown API URIs**: `Route::fallback(..)` is `route.fallback(..)`, and like PHP's it answers only `GET` and `HEAD`; any other method to an unknown URI "gets a `404` without running the fallback or its middleware". When the app has API routes, as new apps do, "Laravel already answers unknown URIs under `/api` with a JSON `404`". Tested on laravel-rust 0.7.0: a cross-site `POST` to a missing page got `404` (not the CSRF `403`), and `GET /api/missing` with `Accept: text/html` got `{"message":"Not Found"}`

## Incorrect

```rust
// ❌ A transliterated controller method: the route takes a raw ID, so there is no model binding (no 404 for a missing post) and no resource routes
use laravel::prelude::*;

pub fn routes(route: &mut Router) {
    route.get("/posts/{post}", post_controller_show);
}

pub async fn post_controller_show(Params(id): Params<i64>) -> String {
    format!("post {id}")
}
```

## Correct

```rust
// src/http/handlers/posts.rs: the old PostController, as functions named after the actions
use laravel::inertia::{self, Page, props};
use laravel::prelude::*;

use crate::models::{Post, PostPolicy, User};

// Gate::authorize('view', $post): signing in is not permission to read this post
pub async fn show(Authenticated(user): Authenticated<User>, post: Post) -> laravel::Result<Page> {
    user.authorize(PostPolicy::view, &post).await?;

    Ok(inertia::render("Posts/Show", props! { post }))
}

pub async fn destroy(Authenticated(user): Authenticated<User>, post: Post) -> laravel::Result<Redirect> {
    user.authorize(PostPolicy::delete, &post).await?;

    post.delete().await?;

    Ok(Redirect::to("/"))
}
```

```rust
// src/routes/web.rs
use laravel::auth::Authenticate;
use laravel::prelude::*;
use laravel::routing::resource;

use crate::http::handlers::posts;

pub fn routes(route: &mut Router) {
    route.middleware(Authenticate).group(|route| {
        resource!(posts);
    });
}
```

`resource!` registers a route for each action the module defines, here `GET /posts/{post}` and `DELETE /posts/{post}`. To link to the post, use `route!(posts::show, &post)?`.

## Why

- **Checked links**: Renaming a handler breaks every `route!` that names it at compile time, instead of a broken `route('...')` string at runtime
- **The model arrives bound**: `post: Post` returns a `404` for a missing ID before the handler runs, as implicit binding does in PHP
- **Templates are the exception**: route names inside `.html` templates are strings, so "renaming a handler or module breaks any template that names it"

Reference: `<docs>/routing.md` · `<docs>/handlers.md` · `<docs>/urls.md` · `<docs>/models.md` (Route model binding) · Internal: `http-handler-arguments`, `auth-policies`
