---
title: Assert Validation the Way the Client Gets It, Never With assert_valid Alone
impact: HIGH
impactDescription: Prevents validation tests that pass on a 500, and form tests that assert the JSON behaviour
tags: laravel-rust, testing, validation, forms, json, assert-valid
---

## Assert Validation the Way the Client Gets It, Never With assert_valid Alone

**Impact: HIGH (Prevents validation tests that pass on a 500, and form tests that assert the JSON behaviour)**

## Why It Matters

- **Two behaviours**: a web or Inertia form gets "a redirect back" with the errors and old input; "A request that expects JSON, or a route in the `api` group, gets a `422 Unprocessable Content`". Send `.form(..)` with `.from(page)` for the first, `.json(..)` for the second, and assert accordingly
- **`from` sets where "back" is**: `assert_redirect_back_with_errors` needs it, and fails loudly without it. Old input is flashed, except password fields, which "are never flashed"
- **`assert_valid` alone proves nothing**: it checks that there are no validation errors, and a `500`, or a `404` from a route that does not exist, has none. Pair it with the success status, or assert the change in the database
- **Check that nothing was saved** after invalid input
- **Tested on laravel-rust 0.1.4**: `assert_valid(&["title", "body"])` and `assert_valid(&[])` both passed on a `500` response

## Incorrect

```rust
use app::models::User;
use laravel::testing::prelude::*;

// ❌ Passes even if the handler crashes: a 500 has no validation errors
#[laravel::test]
async fn a_valid_post_is_accepted(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    app.post("/posts")
        .acting_as(&user)
        .form([("title", "Hello"), ("body", "World")])
        .await
        .assert_valid(&["title", "body"]);

    Ok(())
}
```

## Correct

```rust
use app::models::User;
use laravel::testing::prelude::*;

// ✅ Success asserted by status and data
#[laravel::test]
async fn a_valid_post_is_saved(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    app.post("/posts").acting_as(&user).form([("title", "Hello"), ("body", "World")]).await.assert_redirect_to("/posts");
    app.assert_database_has("posts", json!({ "user_id": user.id, "title": "Hello", "body": "World" })).await;

    Ok(())
}

// ✅ A form: redirect back with errors and old input; a JSON client: 422; nothing saved either way
#[laravel::test]
async fn a_post_needs_a_title(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    app.post("/posts")
        .acting_as(&user)
        .from("/posts/create")
        .form([("title", ""), ("body", "World")])
        .await
        .assert_redirect_back_with_errors(&["title"])
        .assert_session_has_input("body", "World");
    app.assert_database_count("posts", 0).await;

    app.post("/posts")
        .acting_as(&user)
        .json(json!({ "title": "", "body": "World" }))
        .await
        .assert_unprocessable()
        .assert_invalid_messages(&[("title", "required")]);

    app.assert_database_count("posts", 0).await;

    Ok(())
}
```

## Why

- **Each test checks what users get**: the form redirect, or the API's `422`
- **Success means success**, not "no validation errors"

Reference: `<docs>/validation.md` (Validation errors, Testing validation) · `<docs>/testing.md` (Sending forms and JSON, Redirect assertions) · Internal: `http-error-assertions`, `db-assertions-awaited-and-specific`
