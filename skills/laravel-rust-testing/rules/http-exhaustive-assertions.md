---
title: Assert the Status First, and Use Exhaustive Matchers for Props and JSON
impact: HIGH
impactDescription: Catches leaked fields and error pages that pass assertions written for the success case
tags: laravel-rust, testing, assertions, inertia, json, props
---

## Assert the Status First, and Use Exhaustive Matchers for Props and JSON

**Impact: HIGH (Catches leaked fields and error pages that pass assertions written for the success case)**

## Why It Matters

- **`assert_inertia` does not check the status**: an Inertia error page (a `403`, for example) is still an Inertia page, so `.assert_inertia().missing("post")` passes on it. Start with `assert_ok()` (or the status you expect)
- **`missing` checks one key, not the rest**: `.has("user").missing("user.password")` passes while `user.email` and `user.is_admin` are sent. A scoped matcher is exhaustive: "A scoped closure fails if any prop inside the scoped object goes unasserted"; `assert_json_matches` "fails if any key in the response is left unchecked unless you explicitly opt out with `etc()`"
- **`assert_json` is lenient**: it "ignores any extra keys ... as well as extra trailing items in arrays"
- **Negative text checks need a body**: `assert_dont_see` passes on a redirect's empty body. Pair it with the status and an `assert_see` of what must be there
- **Name the component**: `.component("Posts/Show")` also checks that the page file exists in `resources/js/pages`; `assert_ok()` and a bare `assert_inertia()` pass when it is missing
- **A typo in a negative assertion passes** (`missing("user.passwrd")`): prefer exhaustive matchers to lists of `missing`
- **Tested on laravel-rust 0.1.4**: `.has("user").missing("user.password")` passed while the page sent `user.email` and `user.is_admin`; `scope("user", ..)` without `etc()` failed with "unexpected props in Inertia prop `user`". `assert_inertia()` passed on a `403` page

## Incorrect

```rust
use app::models::User;
use laravel::testing::prelude::*;

// ❌ Passes while the page sends every column of the user, and would pass on a 403 page too
#[laravel::test]
async fn the_profile_hides_the_password(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    app.get(format!("/profiles/{}", user.id))
        .await
        .assert_inertia()
        .has("user")
        .missing("user.password");

    Ok(())
}
```

## Correct

```rust
use app::models::User;
use laravel::testing::prelude::*;

// ✅ Status first; then every prop of "user" is named, so any extra field fails the test
#[laravel::test]
async fn the_profile_sends_only_public_fields(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    app.get(format!("/profiles/{}", user.id))
        .await
        .assert_ok()
        .assert_inertia()
        .component("Profiles/Show")
        .scope("user", |props| props.equals("name", user.name.as_str()).has("id"));

    Ok(())
}
```

## Why

- **A new column cannot leak silently**: the test lists what may be sent
- **Error pages fail** tests written for success

Reference: `<docs>/testing.md` (Response assertions, JSON assertions) · `<docs>/inertia.md` (Testing pages, Scoping assertions) · Internal: `http-validation-assertions`
