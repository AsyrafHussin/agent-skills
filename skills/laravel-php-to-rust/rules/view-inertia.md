---
title: Port Inertia Controllers, and Mind the Prop Helpers That Changed Meaning
impact: MEDIUM
impactDescription: Avoids props that load on every visit, shared data that leaks columns, and flash messages pages never see
tags: laravel-rust, laravel-php, porting, inertia, react, props
---

## Port Inertia Controllers, and Mind the Prop Helpers That Changed Meaning

**Impact: MEDIUM (Avoids props that load on every visit, shared data that leaks columns, and flash messages pages never see)**

## In Laravel PHP

```php
return Inertia::render('Users/Show', [
    'user' => $user,
    'stats' => Inertia::optional(fn () => $this->expensiveStats($user)),
    'posts' => Inertia::defer(fn () => $user->posts),
]);
// Apps on Inertia Laravel 1.x or 2.x wrote Inertia::lazy(..) for optional

// HandleInertiaRequests::share
return ['auth' => ['user' => $request->user()]];

return back()->with('toast', 'Saved!');
```

## What Changes

- **Render**: `inertia::render("Users/Show", props! { user, posts => .. })` from `laravel::inertia`. React pages in `resources/js/pages/` usually move over unchanged
- **`inertia::lazy` is not PHP's `Inertia::lazy`**: in Inertia Laravel 1.x and 2.x, a `lazy` prop was sent only on a partial reload that asked for it; 2.x deprecated it for `optional`, and 3.x (used by Laravel 13 starters) has only `optional`. Here `inertia::lazy` is "Evaluated only when the prop is included in the response", so it is sent on a full visit. Port both PHP `lazy` and `optional` to `inertia::optional(..)`
- **Deferred props**: `inertia::defer(async move || ..)`. "Because prop callbacks run after your handler returns, they can't borrow local variables from the handler"
- **Shared data**: `impl inertia::Middleware for HandleInertiaRequests { async fn share(&self, request: &Request) -> laravel::Result<Props> }`. A whole `User` model there sends every field not marked `#[serde(skip)]`, such as `email`, on every page; share the fields the pages use (see `laravel-rust-audit`, rule `data-serialize-models`). The same goes for page props
- **Flash**: "An Inertia page can read a value from `Redirect::with` only if you pass it as a prop." Use `inertia::flash("toast", "Saved!")?`, read with `usePage().flash`
- **Web routes only**: `inertia::render` outside the `web` group returns a server error. Prop keys are not camelCased
- **Tests**: `assert_inertia().component("settings/profile")` "also verifies that a matching page file exists in `resources/js/pages`", so it fails until the React page is ported. Flash is not a prop: assert it with `.flash("toast.message", ..)`, not `.equals("flash..")`
- **SSR**: `INERTIA_SSR=true`, `npm run build:ssr`, then `node bootstrap/ssr/app.js`

## Incorrect

```rust
use laravel::inertia::{self, Page, props};

use crate::models::User;

// ❌ An older app's Inertia::lazy ported by name: stats is computed and sent on every full visit
pub async fn show(user: User) -> Page {
    let user_id = user.id;

    inertia::render("Users/Show", props! {
        user,
        stats => inertia::lazy(async move || format!("stats for {user_id}")),
    })
}
```

Tested on laravel-rust 0.3.0: on a full visit the page props included `stats`; with the version below they did not.

## Correct

```rust
use laravel::inertia::{self, Page, props};
use serde::Serialize;

use crate::models::{Post, User};

// ✅ optional: sent only when a partial reload asks for it; posts stay deferred.
// Props carry only the fields the page shows, and the query applies the scopes PHP applied for you
pub async fn show(user: User) -> Page {
    let user_id = user.id;

    inertia::render("Users/Show", props! {
        user => UserCard { id: user.id, name: user.name },
        stats => inertia::optional(async move || format!("stats for {user_id}")),
        posts => inertia::defer(async move || {
            let posts = Post::query()
                .filter(Post::user_id.eq(user_id) & Post::published_at.is_not_null() & Post::deleted_at.is_null())
                .get()
                .await;

            posts.map(|posts| posts.into_iter().map(|post| PostTitle { id: post.id, title: post.title }).collect::<Vec<_>>())
        }),
    })
}

#[derive(Serialize)]
pub struct UserCard {
    pub id: i64,
    pub name: String,
}

#[derive(Serialize)]
pub struct PostTitle {
    pub id: i64,
    pub title: String,
}
```

## Why

- **Same loading behaviour as the PHP page**: expensive props stay off the first visit
- **Owned values in callbacks**: `async move` with a copied `user_id` is the Rust form of capturing `$user` in a PHP closure

Reference: `<docs>/inertia.md` (Lazy and other props, Deferred props, Shared data, Flash data) · Internal: `data-models`, `http-responses-errors`
