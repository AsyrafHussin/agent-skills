---
title: Return Redirects, JSON and Errors the Laravel for Rust Way
impact: MEDIUM
impactDescription: Avoids error messages that never reach the user, flashes Inertia cannot see, and aborts that do not stop the handler
tags: laravel-rust, laravel-php, porting, responses, redirects, errors, abort
---

## Return Redirects, JSON and Errors the Laravel for Rust Way

**Impact: MEDIUM (Avoids error messages that never reach the user, flashes Inertia cannot see, and aborts that do not stop the handler)**

## In Laravel PHP

```php
public function store(StorePostRequest $request)
{
    $post = Post::create($request->validated());

    return response()->json($post, 201);
}

public function show(int $id)
{
    $user = User::findOrFail($id);
    abort_if($user->banned, 404);

    return redirect()->back()->with('status', 'Saved!');
}
```

## What Changes

| Laravel PHP | Laravel for Rust |
|---|---|
| `response()->json($post, 201)` | `Created(post)` (from `laravel::http`); `Json(value)` for `200` |
| `response()->noContent()` | `NoContent` |
| `redirect()->back()->with('status', '..')` | `Redirect::back().with("status", "..")` (web routes only) |
| `redirect()->route('cart.show')->withErrors($errors)` | `redirect!(cart::show).with_errors(errors)` |
| `redirect()->intended('/dashboard')` | `Redirect::intended(dashboard::show, ())`: the fallback is a handler, not a path |
| `abort(404)`, `abort_if($cond, 403)` | `laravel::abort!(404)` (returns), `laravel::abort_if(cond, 403)?` |
| `Model::findOrFail` | `Post::find_or_fail(id)` or `Post::find(id).await?.or_abort(404)?` |
| A custom exception with a status | A `thiserror` type with `#[derive(Status)] #[status(409)]` |

- **`abort!` returns; `abort()` does not**: "The `abort` and `abort_with` functions build an `Error` without returning it"
- **500 messages are hidden**: an `Error::msg("..")` shows "Server Error" in production. To show a message to the client, use `laravel::abort_with(503, "..")`
- **Inertia does not see `with()`**: "An Inertia page can read a value from `Redirect::with` only if you pass it as a prop". Use `inertia::flash("toast", ..)` for Inertia pages

## Incorrect

```rust
use laravel::prelude::*;

use crate::models::User;

// ❌ abort() builds an error and drops it: a banned user is still returned
pub async fn show(Params(id): Params<i64>) -> laravel::Result<Json<User>> {
    let user = User::find_or_fail(id).await?;

    if user.banned {
        let _ = laravel::abort(404);
    }

    Ok(Json(user))
}
```

Tested on laravel-rust 0.1.4: the banned user's page returned `200`; with the version below it returned `404`.

## Correct

```rust
use laravel::prelude::*;
use serde::Serialize;

use crate::models::User;

// ✅ abort! returns from the handler, like PHP's abort()
pub async fn show(Params(id): Params<i64>) -> laravel::Result<Json<PublicUser>> {
    let user = User::find_or_fail(id).await?;

    if user.banned {
        laravel::abort!(404);
    }

    Ok(Json(PublicUser { id: user.id, name: user.name }))
}

// ✅ Only the fields this endpoint shows; Json(user) would send every column without #[serde(skip)], email included
#[derive(Serialize)]
pub struct PublicUser {
    pub id: i64,
    pub name: String,
}
```

## Why

- **The macro is the PHP behaviour**: `abort!` stops the handler and renders the error page or JSON, as `abort()` does in PHP
- **Errors carry their own status**: a `#[derive(Status)]` error returned with `?` becomes the right response without a central handler

Reference: `<docs>/responses.md` · `<docs>/errors.md` · `<docs>/inertia.md` (Flash data) · Internal: `view-inertia`
