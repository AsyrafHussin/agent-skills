---
title: Read Input Through Typed Extractors, With the Body Last
impact: HIGH
impactDescription: Avoids handlers that do not compile, untyped input, and query strings that return 400 instead of a redirect
tags: laravel-rust, laravel-php, porting, requests, extractors, query-string
---

## Read Input Through Typed Extractors, With the Body Last

**Impact: HIGH (Avoids handlers that do not compile, untyped input, and query strings that return 400 instead of a redirect)**

## In Laravel PHP

```php
public function index(Request $request)
{
    $search = $request->query('search');
    $page = (int) $request->query('page', 1);
}

public function store(Request $request, StorePostRequest $form)
{
    $ip = $request->ip();
    $title = $request->input('title');
}
```

## What Changes

- **No input bag**: There is no `$request->input()`, `all()` or `only()`. "Define a struct for the fields your handler expects"
- **Body and query string are separate**: `Valid<T>` and `request.parse()` read only the body; `Query<T>` (with `#[laravel::query]`) and `request.query()` read only the query string
- **The body extractor goes last**: "`Valid<T>` and `Request` both read the request's body ... a handler may take only one of them, and it must be the handler's last argument". Use `ValidRequest<T>` when you need both. A handler in the wrong order fails to compile with "this function can't handle requests"
- **Bad query strings**: fields with `Option<T>` or `#[default]` fall back quietly. A required query field that is missing or invalid returns `400 Bad Request` ("a browser receives an HTML error page rather than a redirect")
- **Not Axum's extractors**: Axum's `Form`, `Json` and `Query` skip Laravel's validation errors (see `laravel-rust-audit`, rule `input-laravel-extractors`)

## Incorrect

```rust
use laravel::prelude::*;

#[laravel::query]
pub struct PostFilters {
    pub search: String,
    pub page: u32,
}

// ❌ Every query field required: /posts with no query string returns 400
pub async fn index(Query(filters): Query<PostFilters>) -> String {
    format!("{} {}", filters.search, filters.page)
}
```

Tested on laravel-rust 0.1.4: `GET /posts` with no query string returned `400 Bad Request`.

## Correct

```rust
use laravel::prelude::*;
use laravel::validation::ValidRequest;

#[laravel::query]
pub struct PostFilters {
    #[default]
    pub search: String,
    #[default = 1]
    #[validate(min_value(1))]
    pub page: u32,
}

// ✅ Lenient filters, like $request->query('page', 1)
pub async fn index(Query(filters): Query<PostFilters>) -> String {
    format!("{} {}", filters.search, filters.page)
}

#[laravel::input]
#[validate(authenticated)]
pub struct StorePost {
    #[validate(required, max_length(255))]
    pub title: String,
}

// ✅ Needs the request too: ValidRequest, as the last argument
pub async fn store(input: ValidRequest<StorePost>) -> String {
    let (form, request) = input.into_parts();

    format!("{} from {}", form.title, request.ip())
}
```

## Why

- **Typed input**: The struct is the documentation of what the endpoint accepts, and the compiler checks every use
- **Close to the PHP defaults**: `#[default]` fields behave like `$request->query('page', 1)` when the parameter is missing. A bad `?page=abc` falls back to the default here, while PHP's `(int)` cast gives `0`

Reference: `<docs>/handlers.md` · `<docs>/requests.md` · `<docs>/validation.md` · Internal: `http-form-requests`
