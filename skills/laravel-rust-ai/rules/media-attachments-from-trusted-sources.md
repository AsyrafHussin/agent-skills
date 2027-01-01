---
title: Never Build Attachment Paths or URLs from Request Input
impact: HIGH
impactDescription: Prevents the app from reading its own .env or any server file and sending it to the AI provider
tags: laravel-rust, rust, ai, attachments, path-traversal, uploads, ssrf, media, storage
---

## Never Build Attachment Paths or URLs from Request Input

**Impact: HIGH (Prevents the app from reading its own .env or any server file and sending it to the AI provider)**

## Why It Matters

- **`from_path` reads the server's disk**: it attaches "a local path relative to your application's base path", and the file is read "when the prompt runs". In 0.7.0 the path is joined to the base path with no check, so `../` climbs out and an absolute path replaces it (source: `laravel-rust-ai-0.7.0/src/ai/message.rs:452-460`). A user-supplied path sends `.env`, keys or any readable file to the provider, and the model can quote it back
- **Attach the upload itself**: "To attach an uploaded file from a multipart form submission, pass `&input.receipt` directly to `.attach(...)`", and validate it first (`image`, `mimes(..)`, `max_kilobytes(..)`). For stored files, take the path from a record the user owns, never from the request
- **URLs are fetched by the provider, not by Laravel**: `Attachment::from_url` sends the URL to the provider, which downloads it (source: `providers/openai.rs:1033`, `providers/gemini.rs:760-764`); Laravel Cloud refuses remote URLs (source: `providers/laravel_cloud.rs:283-290`; for embeddings the docs say "pass attachments from bytes, a local path, or a storage disk rather than a remote URL"). A user-supplied URL is still content you did not check
- **Only images go by URL on OpenAI-compatible providers**: since 0.7.0, "A file that isn't an image can't be attached by URL, so `Attachment::from_url` now returns an error for one. Attach the file's contents instead." The run fails before any request (source: `laravel-rust-ai-0.7.0/src/ai/providers/openai_compatible.rs:873-879`)
- **A stored conversation reads the file again on later turns**: since 0.7.0, "Laravel stores a reference to each file and reads it again on later turns, so keep the files for as long as the conversation may continue." The path is read as it is then, so a file written over at that path is what the next turn sends. Store each file under a new name, and delete the file when the user deletes it: "If a file has been deleted, Laravel tells the model that the attachment is no longer available and continues the conversation."
- **Messages from the client count too**: an attachment inside a deserialized `Message` can be a `path` or `storage` source, which the SDK reads the same way (see `conv-approvals-by-authorized-reviewer`). Never build `Message` values from request input
- **Generated media on the `public` disk is public**: `.store(..)` writes to the default disk; chain `.disk("public")` only for files anyone with the URL may see
- **Tested on laravel-rust 0.7.0**: with a gateway key configured and the HTTP client faked, posting `{"path": ".env"}` to the Incorrect handler sent a request to the provider whose body held the lab's `.env` file, base64-encoded; the Correct handler rejected the same request with `422`, and a PDF upload reached the faked agent as one attachment. On an OpenAI-compatible provider, `from_url` with a PDF failed with `only images can be attached by URL` and sent nothing, while a PNG URL was sent. In a stored conversation the message row held the path, not the bytes; after the file was written over, the next turn sent the new contents, and after it was deleted, the next turn told the model the attachment `is no longer available`

## Incorrect

```rust
use laravel::ai::{self, Attachment};
use laravel::prelude::*;

use crate::models::User;

#[laravel::input]
#[validate(authenticated)]
pub struct SummarizeFile {
    #[validate(required)]
    pub path: String,
}

pub async fn summarize(Authenticated(_user): Authenticated<User>, Valid(input): Valid<SummarizeFile>) -> laravel::Result<String> {
    // ❌ ".env" or "/etc/passwd": the server reads the file and sends it to the provider
    let response = ai::prompt("Summarize this file.")
        .attach(Attachment::from_path(&input.path))
        .await?;

    Ok(response.output)
}
```

## Correct

```rust
use laravel::ai;
use laravel::http::UploadedFile;
use laravel::prelude::*;

use crate::models::User;

#[laravel::input]
#[validate(authenticated)]
pub struct SummarizeFile {
    // ✅ The user's own file, checked by its contents
    #[validate(required, mimes("pdf"), max_kilobytes(10240))]
    pub file: UploadedFile,
}

pub async fn summarize(Authenticated(_user): Authenticated<User>, Valid(input): Valid<SummarizeFile>) -> laravel::Result<String> {
    let response = ai::prompt("Summarize this file.").attach(&input.file).await?;

    Ok(response.output)
}
```

## Why

- **Only the bytes the user sent leave the server**
- **The file is checked before it costs anything**: type and size are validated before the provider call

Reference: `<docs>/ai.md` (Attachments, Storing conversations, Multimodal embeddings, Generating and editing images, Storing images) · `<docs>/upgrade.md` (v0.7.0) · `<docs>/validation.md` (Files) · Internal: `cost-user-api-keys`
