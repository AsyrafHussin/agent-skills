---
title: Never Trust the Client's File Name, Type or Path
impact: HIGH
impactDescription: Prevents uploads from choosing their own path, overwriting other files or posing as another type
tags: laravel-rust, audit, uploads, files, filesystem, validation
---

## Never Trust the Client's File Name, Type or Path

**Impact: HIGH (Prevents uploads from choosing their own path, overwriting other files or posing as another type)**

## Why It Matters

- **Risk**: `client_name`, `client_extension` and `client_content_type` return what the browser claimed. The docs warn: "never use the client name as a path", and "Never pass `client_name` to `store_as`, since users control that value and could overwrite another user's file." A guessable name on the `public` disk also makes every upload reachable by URL
- **Serving files by path**: `File::new` and `File::download` read a path on disk. The docs warn: "Never build a `File` path directly from untrusted user input ... A path containing `..` or a leading `/` could allow a user to read arbitrary files on disk." Use a typed ID, look the path up in the database, or serve through a filesystem disk
- **Impact**: Overwritten files, files served as a type they are not, uploads reachable by guessing names, and any file on the server read through a download route
- **How to find it**: Grep for `client_name`, `client_extension`, `client_content_type`, `store_as`, `File::new` and `File::download`. Check each `UploadedFile` field for `image`, `extensions(..)` and `max_kilobytes(..)` rules, and which disk it lands on

## Incorrect

```rust
use laravel::http::UploadedFile;
use laravel::prelude::*;

#[laravel::input]
#[validate(authenticated)]
pub struct UploadAvatar {
    #[validate(required)]
    pub avatar: UploadedFile,
}

// ❌ Any type, any size up to the form limit (16 MB by default), stored under the name the browser sent
pub async fn upload(Valid(form): Valid<UploadAvatar>) -> laravel::Result<String> {
    let name = form.avatar.client_name().to_owned();
    let path = form.avatar.store_as("avatars", &name).disk("public").await?;

    Ok(path)
}
```

## Correct

```rust
use laravel::http::UploadedFile;
use laravel::prelude::*;

#[laravel::input]
#[validate(authenticated)]
pub struct UploadAvatar {
    #[validate(required, image, max_kilobytes(2048))]
    pub avatar: UploadedFile,
}

// ✅ Type checked from the file's bytes, size capped, random name
pub async fn upload(Valid(form): Valid<UploadAvatar>) -> laravel::Result<String> {
    let path = form.avatar.store("avatars").disk("public").await?;

    Ok(path)
}
```

`store` gives the file "a unique, randomly generated name". The `image` and `mimes` rules "check the file's contents, not the name the user gave it", and `image` rejects SVG because an SVG can carry scripts. Text formats such as CSV have no signature: check them with `extensions("csv")`, which only looks at the end of the name.

## Why

- **No client-chosen paths**: The random name cannot collide with or replace another file
- **Real type checks**: Rules read the file's bytes, not its name
- **Private by default**: Files that are not meant to be public belong on a private disk, served through a handler that authorizes the download

Reference: `<docs>/requests.md` (Files) · `<docs>/validation.md` (Files) · `<docs>/filesystem.md` · `<docs>/responses.md` (Files) · Internal: `access-authorize-records`
