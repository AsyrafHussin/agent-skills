---
title: Log Structured Fields, Never Secrets
impact: MEDIUM
impactDescription: Makes logs searchable by ID, and keeps passwords, tokens and personal data out of logs and traces
tags: laravel-rust, rust, logging, tracing, observability, secrets
---

## Log Structured Fields, Never Secrets

**Impact: MEDIUM (Makes logs searchable by ID, and keeps passwords, tokens and personal data out of logs and traces)**

## Why It Matters

- **Fields, not formatting**: "pass its IDs as structured fields rather than interpolating them into the message string": `tracing::info!(post.id = post.id, "Post published")`. Other types need a prefix: `%` for `Display`, `?` for `Debug`; "Without a prefix, types like `Timestamp` won't compile"
- **Context is automatic**: "Each message automatically includes the context of the active request, command, or job", and the request ID is returned in `X-Request-Id`. Do not log it by hand
- **Never secrets**: "Don't put secrets in paths, cache keys, or your own log messages." `#[tracing::instrument]` "records every function argument" unless you pass `skip_all`, so a function taking a `User` or a password logs it. Context values appear on every line; add secrets with `add_hidden`. For an outgoing request to a URL with a secret in its path, such as a webhook, call `.redact_url()` so traces, logs and error messages keep only the scheme and host
- **Files and levels**: "Laravel doesn't write log files unless you enable the `daily` channel" (`LOG_CHANNEL=stderr,daily`). Use `LOG_FORMAT=json` in production. A `RUST_LOG` variable in the process environment overrides `LOG_LEVEL`

## Incorrect

```rust
use crate::models::User;

// ❌ The token in the message, and every argument recorded by instrument
#[tracing::instrument]
pub async fn connect_account(user: &User, api_token: &str) -> laravel::Result<()> {
    tracing::info!("connecting {} with token {}", user.email, api_token);

    Ok(())
}
```

## Correct

```rust
use crate::models::User;

// ✅ IDs as fields; arguments skipped; no secret in any message
#[tracing::instrument(skip_all, fields(user.id = user.id))]
pub async fn connect_account(user: &User, api_token: &str) -> laravel::Result<()> {
    tracing::info!(user.id = user.id, token.len = api_token.len(), "connecting account");

    Ok(())
}
```

## Why

- **Searchable logs**: filter by `user.id` or `post.id` across requests
- **No leaks** through logs, log shipping or tracing backends

Reference: `<docs>/logging.md` (Writing log messages, Channels, Adding context) · `<docs>/tracing.md` (Your own spans) · `<docs>/http-client.md` (Authentication) · Internal: `ops-cargo-features-and-drivers`
