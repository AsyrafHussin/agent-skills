---
title: Fake Storage Before Anything Uses the Disk, and Pin Feature Flags With feature::fake
impact: MEDIUM
impactDescription: Prevents test uploads landing in real storage, fakes that error because a disk was already used, and flaky flag-dependent tests
tags: laravel-rust, testing, storage, uploads, feature-flags, cache
---

## Fake Storage Before Anything Uses the Disk, and Pin Feature Flags With feature::fake

**Impact: MEDIUM (Prevents test uploads landing in real storage, fakes that error because a disk was already used, and flaky flag-dependent tests)**

## Why It Matters

- **Storage**: "Call `storage::fake` at the start of a test". It returns a `Result`: `let disk = storage::fake("public")?;`. Called after anything has resolved any disk (not only the one being faked), it errors with `install storage fakes before resolving disks`. Without it, uploads go to the project's real `storage/` and stay there. "Each test's fake is isolated to its own application"
- **Assertions**: `disk.assert_exists(path).await` and `disk.assert_missing(path).await`
- **Fake uploads**: "Because `Attachment::fake` fills the file with zero bytes, validation rules that inspect file contents (`image` or `mimes`, for example) will reject it." For images, `Attachment::fake_image(name, width, height)` "generates a valid PNG"
- **Feature flags**: tests use the memory store; `feature::fake(features::new_api, true)` pins a flag "for the remainder of the test", for every scope. It takes the flag and its value and returns nothing, so there is no handle to bind. When the test is about which users or teams get the flag, use `fake_using` (varies by scope) or the real resolver instead. Prefer either to fixing lotteries
- **Cache**: "Each test runs with an isolated application and starts with an empty cache", in memory; it follows `app.travel`, so travelling can expire keys a test uses as probes
- **Tested on laravel-rust 0.3.0**: a handler that wrote to the default disk, run without a storage fake, created a real file in `storage/app/private`; `storage::fake` after that request returned the error above

## Incorrect

```rust
use app::models::User;
use laravel::http::client::Attachment;
use laravel::storage;
use laravel::testing::prelude::*;

// ❌ The request resolves the disk first: the late fake errors, and the upload went to real storage
#[laravel::test]
async fn avatars_are_stored(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    app.post("/avatar")
        .acting_as(&user)
        .attach("avatar", Attachment::fake_image("me.png", 64, 64))
        .await
        .assert_redirect_to("/profile");

    let disk = storage::fake("public")?;
    disk.assert_exists(&format!("avatars/{}.png", user.id)).await;

    Ok(())
}
```

## Correct

```rust
use app::models::User;
use laravel::http::client::Attachment;
use laravel::storage;
use laravel::testing::prelude::*;

// ✅ The fake comes first, the request uploads a real image, and the path uses the created user's ID
#[laravel::test]
async fn avatars_are_stored(app: Application) -> laravel::Result<()> {
    let disk = storage::fake("public")?;
    let user = User::factory().create().await?;

    app.post("/avatar")
        .acting_as(&user)
        .attach("avatar", Attachment::fake_image("me.png", 64, 64))
        .await
        .assert_redirect_to("/profile");

    disk.assert_exists(&format!("avatars/{}.png", user.id)).await;

    Ok(())
}
```

## Why

- **No files left behind** in the project
- **Flags and storage are deterministic** for every run

Reference: `<docs>/filesystem.md` (Testing) · `<docs>/feature-flags.md` (Testing) · `<docs>/cache.md` (Testing) · `<docs>/testing.md` (Uploading files) · Internal: `fake-bind-before-use`, `time-travel`
