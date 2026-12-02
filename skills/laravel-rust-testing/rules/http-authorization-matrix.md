---
title: Test Every Protected Action as a Guest, Another User and the Owner, and Check the Row
impact: CRITICAL
impactDescription: Catches routes where any user can change another user's records, which happy-path tests never see
tags: laravel-rust, testing, authorization, policies, idor, security
---

## Test Every Protected Action as a Guest, Another User and the Owner, and Check the Row

**Impact: CRITICAL (Catches routes where any user can change another user's records, which happy-path tests never see)**

## Why It Matters

- **The matrix**: for each route that changes or shows a record (and for each role or tenant boundary that decides access), "send requests as different users with `acting_as`, and check each response": a guest (redirect to login, or `401` for JSON or without a login page), another user (`403`, or `404` when the policy hides records), and the owner (success)
- **Check the data too**: a status alone does not prove nothing changed. After each denied request, assert the row still has its old values (`assert_database_has` with the old columns; `assert_model_exists` only checks the row is there). For protected reads, assert the response does not disclose the record
- **Policies are functions**: "a unit test may also call it directly ... `PostPolicy::update(&user, &post)`. `before` runs in a direct call too"
- **What happy-path tests miss**: an update input marked `#[validate(authenticated)]` lets any logged-in user edit any post; only the "another user" case catches it
- **Tested on laravel-rust 0.1.4**: another user's delete returned `403` and the post still existed; the owner's delete redirected and the post was gone

## Incorrect

```rust
use app::models::Post;
use laravel::testing::prelude::*;

// ❌ Only the owner: an endpoint that lets anyone delete any post still passes
#[laravel::test]
async fn owners_can_delete_posts(app: Application) -> laravel::Result<()> {
    let post = Post::factory().create().await?;
    let owner = app::models::User::find_or_fail(post.user_id).await?;

    app.delete(format!("/posts/{}", post.id)).acting_as(&owner).await.assert_redirect();

    Ok(())
}
```

## Correct

```rust
use app::models::{Post, PostPolicy, User};
use laravel::testing::prelude::*;

// ✅ Guest, another user and owner, with the row checked after each denial
#[laravel::test]
async fn only_owners_can_delete_posts(app: Application) -> laravel::Result<()> {
    let owner = User::factory().create().await?;
    let other = User::factory().create().await?;
    let post = Post::factory().for_(Post::user, &owner).create().await?;
    let url = format!("/posts/{}", post.id);

    app.delete(&url).header("accept", "application/json").await.assert_unauthorized();
    app.assert_database_has("posts", json!({ "id": post.id, "title": post.title, "user_id": owner.id })).await;

    app.delete(&url).acting_as(&other).await.assert_forbidden();
    app.assert_database_has("posts", json!({ "id": post.id, "title": post.title, "user_id": owner.id })).await;

    app.delete(&url).acting_as(&owner).await.assert_redirect();
    app.assert_model_missing(&post).await;

    Ok(())
}

// ✅ The policy on its own
#[laravel::test]
async fn the_delete_policy_checks_ownership(_app: Application) -> laravel::Result<()> {
    let owner = User::factory().create().await?;
    let other = User::factory().create().await?;
    let post = Post::factory().for_(Post::user, &owner).create().await?;

    assert!(PostPolicy::delete(&owner, &post));
    assert!(!PostPolicy::delete(&other, &post));

    Ok(())
}
```

## Why

- **Authorization bugs fail a test** instead of reaching production
- **Data, not just status**, proves the denial

Reference: `<docs>/authorization.md` (Testing authorization) · `<docs>/authentication.md` (Redirecting guests) · Internal: `http-real-login-vs-acting-as`, `db-assertions-awaited-and-specific`
