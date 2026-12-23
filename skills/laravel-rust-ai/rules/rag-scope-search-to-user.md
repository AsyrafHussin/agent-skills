---
title: Filter Similarity Searches to the User Before Ranking
impact: CRITICAL
impactDescription: Prevents one user's documents from answering another user's question
tags: laravel-rust, rust, ai, rag, embeddings, pgvector, similarity-search, multi-tenant
---

## Filter Similarity Searches to the User Before Ranking

**Impact: CRITICAL (Prevents one user's documents from answering another user's question)**

## Why It Matters

- **`similar_to` ranks the whole table**: it filters by distance and orders by it, nothing else (source: `laravel-rust-database-0.5.0/src/db/builder.rs:728-732`). In a table shared by users, the closest match to a question is often someone else's document, and it goes into the prompt as context
- **Scope the query, not the answer**: add `.filter(Document::user_id.eq(user.id))` to the query; asking the model to ignore other users' text does not work, because the text is already in its context
- **The built-in tool needs the same scope**: `tools::similarity_search` takes `query` "to restrict which records the agent may read"; capture the user's ID in that closure, or use `similarity_search_using` with your own scoped query (see `tools-return-only-needed-fields` for which fields it returns)
- **Tested on laravel-rust 0.5.0** (PostgreSQL 18, pgvector 1.0.0, faked embeddings): when another user owned the only matching document, the Incorrect handler put that document's content in the prompt; the Correct handler's prompt held no context from it, and the owner's own document was used when they asked

## Incorrect

```rust
use laravel::ai;
use laravel::prelude::*;

use crate::models::{Document, User};

#[laravel::input]
#[validate(authenticated)]
pub struct Question {
    #[validate(required, max_length(500))]
    pub question: String,
}

pub async fn ask(Authenticated(_user): Authenticated<User>, Valid(input): Valid<Question>) -> laravel::Result<String> {
    // ❌ The closest documents of every user
    let context = Document::query()
        .similar_to(Document::embedding, input.question.as_str(), 0.5)
        .limit(3)
        .pluck(Document::content)
        .await?
        .join("\n\n");

    let response = ai::agent("Answer using only the context. Say so if it does not contain the answer.")
        .prompt(format!("Context:\n{context}\n\nQuestion: {}", input.question))
        .await?;

    Ok(response.output)
}
```

## Correct

```rust
use laravel::ai;
use laravel::prelude::*;

use crate::models::{Document, User};

#[laravel::input]
#[validate(authenticated)]
pub struct Question {
    #[validate(required, max_length(500))]
    pub question: String,
}

pub async fn ask(Authenticated(user): Authenticated<User>, Valid(input): Valid<Question>) -> laravel::Result<String> {
    // ✅ Only the user's documents are ranked
    let context = Document::query()
        .filter(Document::user_id.eq(user.id))
        .similar_to(Document::embedding, input.question.as_str(), 0.5)
        .limit(3)
        .pluck(Document::content)
        .await?
        .join("\n\n");

    let response = ai::agent("Answer using only the context. Say so if it does not contain the answer.")
        .prompt(format!("Context:\n{context}\n\nQuestion: {}", input.question))
        .await?;

    Ok(response.output)
}
```

For an agent, scope the built-in tool in `fn tools(&self)`: `let user_id = self.user_id;` then `tools::similarity_search(Document::embedding).query(move |q| q.filter(Document::user_id.eq(user_id)))`. Retrieved documents are untrusted text in the prompt: an agent that reads them should not hold tools that act without approval (see `tools-approve-side-effects`).

## Why

- **Ranking happens inside the user's rows**: another user's document cannot be the best match
- **The scope is code, not an instruction to the model**

Reference: `<docs>/ai.md` (Querying embeddings, Similarity search tool) · Internal: `tools-return-only-needed-fields`, `rag-dimensions-and-reembedding`
