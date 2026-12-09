---
title: Read Input Through Valid<T> and Query<T>, Never parse for Validated Structs
impact: HIGH
impactDescription: Prevents validation and authorization being skipped silently, and handlers that do not compile for argument order
tags: laravel-rust, rust, validation, input, extractors, valid, query
---

## Read Input Through Valid<T> and Query<T>, Never parse for Validated Structs

**Impact: HIGH (Prevents validation and authorization being skipped silently, and handlers that do not compile for argument order)**

## Why It Matters

- **The practice**: a request body goes through a `#[laravel::input]` struct with `#[validate(..)]` rules, taken as `Valid<T>`; a query string goes through `#[laravel::query]` and `Query<T>`
- **Who may submit is required**: "a handler that validates a type without `anyone`, `authenticated`, or an `authorize` function doesn't compile." Choose deliberately: `authenticated` is not authorization (`auth-authorize-records`)
- **Argument order**: "`Valid<T>` and `Request` both read the request's body, and a body can only be read once. So a handler may take only one of them, and it must be the handler's last argument." In the wrong place, the route fails to compile with "this function can't handle requests". Take `ValidRequest<T>` when you also need the request
- **`parse` skips the rules**: `request.parse::<T>()` only deserializes, for structs "When you don't need validation rules". On a struct with `#[validate]` rules and an `authorize` check, it compiles and runs **neither**. Use `request.validate::<T>()` when you need the request first
- **Not Axum's extractors**: Axum's `Form`, `Json` and `Query` "respond with plain text and skip your application's error handling, so the user never sees their errors"
- **Query errors are `400`**: a missing or invalid required query field returns `400 Bad Request`, not `422`
- **Tested on laravel-rust 0.3.0**: a 600-character body passed through `parse` despite `max_length(500)` (`200`); through `request.validate()` it got `422`

## Incorrect

```rust
use laravel::prelude::*;

#[laravel::input]
#[validate(authenticated)]
pub struct StoreComment {
    #[validate(required, max_length(500))]
    pub body: String,
}

// ❌ parse deserializes only: max_length never runs, and neither would an authorize check
pub async fn store(request: Request) -> laravel::Result<String> {
    let comment: StoreComment = request.parse()?;

    Ok(format!("saved {} characters", comment.body.len()))
}
```

## Correct

```rust
use laravel::prelude::*;

#[laravel::input]
#[validate(authenticated)]
pub struct StoreComment {
    #[validate(required, max_length(500))]
    pub body: String,
}

#[laravel::query]
pub struct CommentFilters {
    #[default = 1]
    #[validate(min_value(1))]
    pub page: u32,
}

// ✅ Valid<T> runs the rules and the who-may-submit check, and comes last
pub async fn store(Query(filters): Query<CommentFilters>, Valid(comment): Valid<StoreComment>) -> String {
    format!("saved {} characters from page {}", comment.body.len(), filters.page)
}

// ✅ When the handler needs the request first, validate through it
pub async fn store_with_request(request: Request) -> laravel::Result<String> {
    let comment: StoreComment = request.validate().await?;

    Ok(format!("saved {} characters", comment.body.len()))
}
```

## Why

- **Rules always run**: every body that reaches the handler passed validation and the access check
- **Users see their errors**: failed validation redirects back with errors and old input, or returns `422` JSON

Reference: `<docs>/validation.md` (Authorization and rules from the request, Validating in a handler) · `<docs>/handlers.md` (Handler arguments) · `<docs>/requests.md` (Input, Query string input) · Internal: `auth-authorize-records`, `http-partial-updates`
