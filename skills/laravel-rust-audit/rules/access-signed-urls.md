---
title: Read Signed Values From the URL, and Gate Workflow Resume Links
impact: HIGH
impactDescription: Stops a valid signed link from being reused to act on someone else's record
tags: laravel-rust, audit, signed-urls, workflows, resume, email-links
---

## Read Signed Values From the URL, and Gate Workflow Resume Links

**Impact: HIGH (Stops a valid signed link from being reused to act on someone else's record)**

## Why It Matters

- **The signature covers the URL only**: The docs warn: "The signature covers the URL, not the request body. Read signed values from route parameters, or from the query string ... never from `Valid<T>` or `request.parse()`." Parameters listed in `ValidateSignature::ignore(..)` or `APP_SIGNED_URL_IGNORE` are not covered either: "anyone can modify them, so never trust their values"
- **Resume links act before your handler**: By default, `workflow::resume_url(..)` links are served by the framework's own `/_workflow/resume` route, which has no middleware. With `.respond(handler, ..)`, the link goes to your route instead, but "Extracting `Resume<T>` verifies the signature, resumes the workflow before your handler runs", so a check inside the handler comes too late. "Because the signature only proves that Laravel generated the URL and not who opened it, anyone with the link can trigger it, including automated email link scanners"
- **Impact**: One user's valid link changes another user's record; an approval link in an email is clicked by a scanner or a forwarded recipient
- **How to find it**: Grep for `ValidateSignature`, `has_valid_signature`, `signed_route`, `temporary_signed_route`, `resume_url`, `webhook_url` and `Resume<`. For each signed route, list every value the handler trusts and where it comes from. For each resume link, check who may act on it: a link served by `/_workflow/resume` can be used by anyone holding it

## Incorrect

```rust
use laravel::prelude::*;

use crate::models::User;

#[laravel::input]
#[validate(anyone)]
pub struct Unsubscribe {
    pub user_id: i64,
}

// ❌ Route: POST /unsubscribe with ValidateSignature. The user ID comes from the body
pub async fn unsubscribe(Valid(form): Valid<Unsubscribe>) -> laravel::Result<String> {
    let user = User::find_or_fail(form.user_id).await?;

    Ok(format!("unsubscribed {}", user.id))
}
```

Tested on laravel-rust 0.1.4: with a valid signed link, a `POST` with another user's `user_id` in the body returned `200`, and the handler loaded that other user.

## Correct

```rust
use crate::models::User;

// ✅ Route: GET /unsubscribe/{user} with ValidateSignature. The user is part of the signed URL
pub async fn unsubscribe(user: User) -> String {
    format!("unsubscribed {}", user.id)
}
```

Tested on laravel-rust 0.1.4: changing `{user}` in a signed link to another user's ID returned `403`. For a sensitive workflow approval, do not send a bare resume link. Send a link to a confirmation page behind `Authenticate`; its form submit checks that the signed-in user is the approver (a policy) and only then calls `workflow::resume`. A `.respond(..)` route behind `Authenticate` stops strangers and scanners, but any signed-in user holding the link still resumes the run.

## Why

- **Only signed data is trusted**: Everything the handler acts on is inside the signature
- **The right person approves**: The confirmation page authorizes the approver before anything resumes; scanners only open the page

Reference: `<docs>/urls.md` (Signed URLs) · `<docs>/workflows.md` (Resume URLs) · Internal: `access-authorize-records`, `background-workflow-replay`
