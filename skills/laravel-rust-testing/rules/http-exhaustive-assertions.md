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
- **Text split by tags**: `assert_see` matches the raw body, so `assert_see("Order shipped")` fails on `Order <strong>shipped</strong>`. `assert_see_text` (new in 0.4.0) checks the body's text "ignoring tags, decoding character references, and collapsing whitespace"; since tags are removed first, use `assert_dont_see_html` to assert that markup is absent
- **Name the component**: `.component("Posts/Show")` checks the component name, and when `resources/js/pages` exists it also checks that the page file exists there; `assert_ok()` and a bare `assert_inertia()` pass when it is missing
- **A typo in a negative assertion passes** (`missing("user.passwrd")`): prefer exhaustive matchers to lists of `missing`
- **Tested on laravel-rust 0.5.0**: `.has("user").missing("user.password")` passed while the page sent `user.email` and `user.is_admin`; `scope("user", ..)` without `etc()` failed with ``unexpected props in Inertia prop `user` ``. `assert_inertia()` passed on a `403` page; `assert_see("Order shipped today")` failed on `Order <strong>shipped</strong>\n  today` and `assert_see_text` passed

## Incorrect

```rust
use app::models::User;
use laravel::testing::prelude::*;

// ❌ Passes while the page sends the user's email and is_admin, and with no status assertion it
// also passes on an Inertia error page that sends a "user" prop without "user.password"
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

// ✅ Status first; then every prop of "user" is named with its value, so any extra field fails the test
#[laravel::test]
async fn the_profile_sends_only_public_fields(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    app.get(format!("/profiles/{}", user.id))
        .await
        .assert_ok()
        .assert_inertia()
        .component("Profiles/Show")
        .scope("user", |props| props.equals("id", user.id).equals("name", user.name.as_str()));

    Ok(())
}
```

## Why

- **A new column cannot leak silently**: the test lists every field of `user` and its value, so an extra field, or an `id` that is an object, fails. Props outside `user` are not covered; assert them too when the page must not send anything else
- **Error pages fail** tests written for success

Reference: `<docs>/testing.md` (Available assertions, Fluent JSON assertions) · `<docs>/inertia.md` (Testing pages, Scoping assertions) · Internal: `http-validation-assertions`
