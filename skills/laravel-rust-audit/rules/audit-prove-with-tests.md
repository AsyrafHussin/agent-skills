---
title: Prove Findings With a Laravel Test, Then Fix at the Decision Point
impact: HIGH
impactDescription: Turns a suspected bug into a reproducible test that becomes its regression test
tags: laravel-rust, audit, testing, proof, remediation
---

## Prove Findings With a Laravel Test, Then Fix at the Decision Point

**Impact: HIGH (Turns a suspected bug into a reproducible test that becomes its regression test)**

## Why It Matters

- **Risk**: A finding argued from source alone can be wrong: a policy on the input struct, `scope_bindings` on the route group or a middleware you missed may already stop it
- **Impact**: False findings waste the owner's time; unproven real ones get dismissed
- **Proof is cheap**: `#[laravel::test]` gives each test an isolated application and, with `refresh_database()` in `src/testing.rs`, an isolated database that rolls back

## Rules

1. **Prove on the test database only.** Use factories and fakes (`queue::fake()`, `mail::fake()`, `client::fake()`). Never run proofs against production, staging data or paid APIs.
2. **Assert the secure behaviour.** Write the test for what *should* happen (`assert_forbidden()`, `assert_not_found()`), so it fails today and passes after the fix. If it fails for another reason, such as a 500, find that reason first.
3. **Try to disprove it first.** Look for `#[validate(authorize(..))]` on the input struct, `user.authorize(..)` in the handler, `scope_bindings` on the route or its group, and middleware added in `src/app.rs`.
4. **Fix at the decision point.** Put the check in the policy, the input struct or the route, not in the React page.
5. **Keep the test** as the regression test.

Details for 0.7.0:

- `acting_as` is a method on the test request, not on `Application`. Write `app.put(..).acting_as(&user)`; `app.acting_as(&user).put(..)` does not compile
- Test requests send `Sec-Fetch-Site: same-origin`, which `PreventRequestForgery` lets through. To prove a CSRF finding, send the request as another site would, with `.header("sec-fetch-site", "cross-site")`
- A route behind `RequirePassword` redirects a test user to the confirmation page. Chain `.password_confirmed()` after `acting_as` to test the route itself, and test the redirect without it. For an API route that checks token scopes, `.with_scopes(["orders:read"])` after `acting_as` stands for a token with those scopes; without it the user has every scope (0.6.0 and later)
- Cargo discovers test targets only directly in `tests/` (and `tests/<name>/main.rs`). A file such as `tests/security/ownership.rs` runs only when a discovered target declares it as a module or `Cargo.toml` lists it as a `[[test]]` target; otherwise it never runs

## Incorrect

```markdown
Checked in the browser on staging with two real customer accounts: customer B can open
customer A's post. Fixed by hiding the Edit button.
```

The proof used real accounts and cannot be repeated. Hiding the button leaves `PUT /posts/{post}` open.

## Correct

```rust
// tests/post_ownership.rs — fails before the fix, passes after
use app::models::{Post, User};
use laravel::testing::prelude::*;

#[laravel::test]
async fn another_user_cannot_update_a_post(app: Application) -> laravel::Result<()> {
    let owner = User::factory().create().await?;
    let other = User::factory().create().await?;
    let post = Post::factory().for_(Post::user, &owner).create().await?;

    app.put(format!("/posts/{}", post.id))
        .acting_as(&other)
        .form([("title", "hijacked"), ("body", "x")])
        .await
        .assert_forbidden();

    // The row is still there, unchanged
    app.assert_database_has("posts", json!({ "id": post.id, "title": post.title, "body": post.body }))
        .await;

    // The same user can update a post of their own, so the 403 is the ownership check,
    // not a broken route or another gate (such as RequireVerifiedEmail) refusing this user
    let own = Post::factory().for_(Post::user, &other).create().await?;
    app.put(format!("/posts/{}", own.id))
        .acting_as(&other)
        .form([("title", "renamed"), ("body", "x")])
        .await
        .assert_redirect();

    app.assert_database_has("posts", json!({ "id": own.id, "title": "renamed" })).await;

    Ok(())
}
```

## Why

- **Repeatable**: Anyone can run `cargo test another_user_cannot_update_a_post` and see the result
- **Permanent**: The same test guards the fix from regressions
- **Cannot pass by accident**: Checking the original values catches a denied request that still wrote or deleted the row, and the same user's update of their own post catches a route, or another gate such as `RequireVerifiedEmail`, that would refuse that user anyway

Reference: `<docs>/testing.md` · `<docs>/authentication.md` (Testing) · Internal: `audit-verdicts`, `access-authorize-records`
