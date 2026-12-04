---
title: Use Laravel's Valid and Query, Not Axum's Form, Json or Query
impact: MEDIUM
impactDescription: Keeps validation errors on the form and in JSON instead of a plain-text error page
tags: laravel-rust, audit, validation, axum, extractors, input
---

## Use Laravel's Valid and Query, Not Axum's Form, Json or Query

**Impact: MEDIUM (Keeps validation errors on the form and in JSON instead of a plain-text error page)**

## Why It Matters

- **Risk**: `laravel` re-exports `axum`, and a handler may take any Axum extractor. The docs warn that Axum's `Query` and `Form` "respond with plain text and skip your application's error handling". The same struct also skips `#[validate(..)]` rules and the required authorization declaration, because only `#[laravel::input]` structs have them
- **Impact**: Users see a raw error instead of field errors; JSON clients get text instead of a structured `422`; the input is never validated beyond its Rust type
- **How to find it**: Grep for `axum::extract`, `laravel::axum`, `Form<`, `Json<` in handler arguments, and `Query<` that is not Laravel's (check the `use` lines)

## Incorrect

```rust
use laravel::axum::extract::Form;
use serde::Deserialize;

#[derive(Deserialize)]
pub struct NewComment {
    pub body: String,
}

// ❌ No validation rules, no authorization, plain-text errors
pub async fn store_comment(Form(input): Form<NewComment>) -> String {
    input.body
}
```

Tested on laravel-rust 0.2.0: posting a form without `body` returned `422` with the plain-text body ``Failed to deserialize form body: missing field `body` ``. Axum's `Json` did the same for a JSON body: `422`, `text/plain`.

## Correct

```rust
use laravel::prelude::*;

// ✅ Laravel input: rules, authorization and proper error responses
#[laravel::input]
#[validate(authenticated)]
pub struct NewComment {
    #[validate(required, max_length(2000))]
    pub body: String,
}

pub async fn store_comment(Valid(input): Valid<NewComment>) -> String {
    input.body
}
```

The same request from a signed-in user now redirects back with an error on `body`, and a JSON client gets a structured `422` with the error on `body`.

## Why

- **One error format**: Forms get errors after the redirect, JSON clients get structured errors, as the rest of the app does
- **Rules and authorization**: `#[laravel::input]` brings `#[validate(..)]` and requires a declaration of who may submit
- **Severity**: Usually Low or Hardening on its own. Raise it when the skipped rules mattered, such as a missing `max_length` on a field written to the database or a missing `authorize`

Reference: `<docs>/handlers.md` · `<docs>/validation.md` · `<docs>/requests.md` · Internal: `access-authorize-records`
