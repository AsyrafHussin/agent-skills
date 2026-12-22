---
title: Make the HTTP Client Fake Strict, Specific First, and Assert the Requests
impact: HIGH
impactDescription: Prevents tests that pass with a wrong URL because every unmatched request gets an empty 200
tags: laravel-rust, testing, http-client, fakes, external-apis
---

## Make the HTTP Client Fake Strict, Specific First, and Assert the Requests

**Impact: HIGH (Prevents tests that pass with a wrong URL because every unmatched request gets an empty 200)**

## Why It Matters

- **Unmatched requests succeed**: with `client::fake()`, "every request receives an empty `200` response", and "Unmatched requests receive an empty `200` by default". A misspelled URL or host still "works"
- **Strict mode**: `.prevent_stray_requests()` makes any request no pattern matches return an error (the app may still catch it, so assert the response too). That request is not recorded, so `assert_sent_count` does not count it: a handler that catches the error and then calls the right URL still passes. To record every unexpected request, register a final `"*"` pattern that answers with a failure, such as `.with("*", 500)`
- **Patterns are not anchored at the start of the URL**: the fake puts a `*` in front of every pattern, so `"api.example.com/*"` also matches `wrong-api.example.com`, and even a full-URL pattern matches `https://wrong.example/https://api.example.com/rates/usd`. Register the full URL, and assert the exact URL sent: that assertion, not the pattern, rejects a wrong host
- **Order**: patterns match "in registration order", so a catch-all registered first answers everything; register specific patterns first
- **Assert what was sent**: `http.assert_sent(|request| ..)` and `http.assert_sent_count(n)`. Faked requests "still execute client hooks and retry logic, without sleeping between retries", so retries count
- **Sequences**: `client::sequence().push(503).push(json!(..))` for a failure then a success; an exhausted sequence fails unless `when_empty` sets a fallback
- **Processes too**: `process::fake()` answers every unmatched command with success and empty output, the same trap; add `.prevent_stray_processes()`
- **The fake's limits**: "Third-party SDKs that create their own internal HTTP client bypass this fake"; test them behind a swapped service (`fake-bind-before-use`)
- **Tested on laravel-rust 0.5.0**: a bare `client::fake()` answered an unfaked URL with `200` and an empty body; a catch-all registered before a specific pattern won; `"api.example.com/*"` matched `https://wrong-api.example.com/rates`; with `prevent_stray_requests`, the stray request made the handler fail with `500`, and a stray request followed by the right one left `assert_sent_count(1)` passing; with a final `.with("*", 500)` instead, the same two requests counted 2

## Incorrect

```rust
use laravel::http::client;
use laravel::testing::prelude::*;

// ❌ Any URL gets an empty 200, and nothing checks what was sent: with a typo in the API host this
// passes if the handler accepts an empty body, and fails for the wrong reason (a decode error) if not
#[laravel::test]
async fn the_rate_is_fetched(app: Application) {
    let _http = client::fake();

    app.get("/rates/usd").await.assert_ok();
}
```

## Correct

```rust
use laravel::http::client;
use laravel::testing::prelude::*;

// ✅ Any other URL gets a recorded 500, the exact rate comes back, and only the exact URL and method were sent
#[laravel::test]
async fn the_rate_is_fetched(app: Application) {
    let http = client::fake()
        .with("https://api.example.com/rates/usd", json!({ "rate": 1.08 }))
        .with("*", 500);

    app.get("/rates/usd").await.assert_ok().assert_exact_json(json!({ "rate": 1.08 }));

    http.assert_sent(|request| request.method() == "GET" && request.url() == "https://api.example.com/rates/usd");
    http.assert_sent_count(1);
}
```

## Why

- **Wrong URLs show up** instead of passing on an empty 200: the final `"*"` answers any other URL with a recorded `500`, so the count catches an extra request even when the handler recovers, and the exact URL assertion catches one a pattern still matched
- **A wrong value fails**: `assert_exact_json` rejects `11.08` where `assert_see("1.08")` would accept it
- **The test documents the integration**: which endpoint, how many calls

Reference: `<docs>/http-client.md` (Testing, Stray requests, Response sequences) · Internal: `fake-bind-before-use`
