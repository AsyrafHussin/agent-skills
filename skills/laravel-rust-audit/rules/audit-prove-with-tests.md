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

Three details for 0.1.4:

- `acting_as` is a method on the test request, not on `Application`. Write `app.put(..).acting_as(&user)`; `app.acting_as(&user).put(..)` does not compile
- Test requests send `Sec-Fetch-Site: same-origin`, which `PreventRequestForgery` lets through. To prove a CSRF finding, send the request as another site would, with `.header("sec-fetch-site", "cross-site")`
- Cargo runs only test files directly in `tests/` (or `tests/<name>/main.rs`); a file in `tests/security/` never runs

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

    app.assert_database_missing("posts", json!({ "id": post.id, "title": "hijacked" })).await;

    Ok(())
}
```

## Why

- **Repeatable**: Anyone can run `cargo test another_user_cannot_update_a_post` and see the result
- **Permanent**: The same test guards the fix from regressions

Reference: `<docs>/testing.md` · `<docs>/authentication.md` (Testing) · Internal: `audit-verdicts`, `access-authorize-records`
