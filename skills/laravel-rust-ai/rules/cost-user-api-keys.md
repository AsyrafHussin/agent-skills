---
title: Pass User API Keys per Run, Never Through Queue Payloads or Logs
impact: HIGH
impactDescription: Prevents customers' provider keys from sitting in plain text in the jobs table, Redis or logs
tags: laravel-rust, rust, ai, api-keys, multi-tenant, queues, secrets, failover
---

## Pass User API Keys per Run, Never Through Queue Payloads or Logs

**Impact: HIGH (Prevents customers' provider keys from sitting in plain text in the jobs table, Redis or logs)**

## Why It Matters

- **Runtime providers are the safe path**: "you may pass a built-in provider configuration directly to `provider` on any prompt or agent", and "Laravel constructs these providers for that single run and never caches them in the application registry, so one tenant's credentials cannot leak to another request." Do not register a user's key with `ai.add_provider` or write it into config or environment variables
- **A job's fields are its payload**: "Because queued jobs are serialized until a worker executes them, a job should carry plain data". A key on the job struct is stored in plain text in the jobs table (or Redis, or SQS) until a worker runs it, and a job that fails for good keeps its payload in `failed_jobs`. Pass the user's ID and load the key in `handle`
- **Store the key encrypted**: an `Encrypted<String>` column "derefs to `String` (and `&str`)", must be `#[serde(skip)]`, and "redacts its `Debug` output as `Encrypted([redacted])`", so it stays out of responses and `{:?}` logs
- **Fail over by tier, not by model ID**: "Instead of hard-coding a model ID on an agent that runs across failover providers, pass a model tier such as `Model::Cheapest`, `Model::Balanced`, or `Model::Smartest`"; chain `.fallback(..)` after a runtime provider
- **Tested on laravel-rust 0.5.0**: dispatching the Incorrect job on the database queue stored the key in `jobs.payload`; the Correct job's payload held only the IDs, the `openai_key` column held ciphertext, and when the job ran, the request to OpenAI carried the user's key in its `Authorization` header

## Incorrect

```rust
use laravel::ai;
use laravel::config::ai::OpenAi;
use laravel::model::update;
use laravel::queue::{Queueable, job};

use crate::models::Document;

#[derive(Queueable)]
pub struct SummarizeDocument {
    pub document_id: u64,
    // ❌ Stored in plain text in the queue until a worker runs the job
    pub api_key: String,
}

#[job]
impl SummarizeDocument {
    async fn handle(self) -> laravel::Result<()> {
        let mut document = Document::find_or_fail(self.document_id).await?;

        let response = ai::prompt(format!("Summarize this document:\n\n{}", document.content))
            .provider(OpenAi::with_api_key(&self.api_key))
            .await?;

        update!(document { summary: Some(response.output) }).await?;

        Ok(())
    }
}
```

## Correct

```rust
use laravel::ai::{self, Model};
use laravel::config::ai::OpenAi;
use laravel::model::update;
use laravel::queue::{Queueable, job};

use crate::models::{Document, User};

// ✅ Only IDs in the payload
#[derive(Queueable)]
pub struct SummarizeDocument {
    pub user_id: u64,
    pub document_id: u64,
}

#[job]
impl SummarizeDocument {
    async fn handle(self) -> laravel::Result<()> {
        let user = User::find_or_fail(self.user_id).await?;

        // The user removed their key since the job was queued: nothing to do
        let Some(api_key) = &user.openai_key else {
            return Ok(());
        };

        let mut document = Document::query()
            .filter(Document::id.eq(self.document_id) & Document::user_id.eq(user.id))
            .first_or_fail()
            .await?;

        // ✅ The key is read from an encrypted column when the job runs, for this run only
        let response = ai::prompt(format!("Summarize this document:\n\n{}", document.content))
            .provider(OpenAi::with_api_key(api_key.as_str()))
            .model(Model::Cheapest)
            .await?;

        update!(document { summary: Some(response.output) }).await?;

        Ok(())
    }
}
```

The `User` model declares the key as `#[serde(skip)] pub openai_key: Option<Encrypted<String>>` on a `text` column.

## Why

- **The key exists in plain text only in memory, for one run**
- **Queues, logs and failed jobs hold IDs, not secrets**

Reference: `<docs>/ai.md` (Runtime providers and user keys, Providers and failover) · `<docs>/encryption.md` (Encrypting model columns) · `<docs>/queues.md` (Creating jobs) · Internal: `media-attachments-from-trusted-sources`
