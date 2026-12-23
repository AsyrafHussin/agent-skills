---
title: Pin Embedding Dimensions to the Column, and Re-embed When the Model Changes
impact: HIGH
impactDescription: Prevents failed writes and failed searches after a provider change, and silent nonsense results after a model change
tags: laravel-rust, rust, ai, embeddings, pgvector, dimensions, rag
---

## Pin Embedding Dimensions to the Column, and Re-embed When the Model Changes

**Impact: HIGH (Prevents failed writes and failed searches after a provider change, and silent nonsense results after a model change)**

## Why It Matters

- **The column has a fixed size**: "The column's dimensions must match the vectors your model returns." Without `.dimensions(..)`, the size is whatever the configured provider returns by default, so changing `AI_EMBEDDINGS_PROVIDER` or `OPENAI_EMBEDDING_DIMENSIONS` breaks every write and every search on the column
- **String searches embed with the defaults too**: "When you pass a string to `similar_to` or `cosine_distance`, Laravel generates and caches the query embedding for you", with no `.dimensions(..)`. Embed the query yourself with the same size and pass the `Embedding` ("You may also pass an `Embedding`, `EmbeddingResponse`, `db::Vector`, or `&[f32]`")
- **Say which side is which**: "call `for_document` on the article and `for_query` on the search term. Models like Gemini and Amazon Nova use this hint to distinguish indexed content from search queries"
- **A new model means new vectors**: vectors from two models are not comparable even at the same size, so a model change needs every row re-embedded (in a queued job with `chunk_by_id`) before searches use the new model. The cache key includes "the provider, model, dimensions, purpose, provider options, and input content", so cached vectors from the old model are not reused
- **Converting for a model field**: in 0.5.0 `create!` and `update!` need a `Vector`, so write `Vector::from(response.embedding)`. The docs' examples that pass the `Embedding` itself (`create!` in "Generating embeddings", `update!` in "Batching and streaming") do not compile, and `create!(Photo { .. embedding: response.embedding })` in "Multimodal embeddings" has the same mistake
- **Tested on laravel-rust 0.5.0** (PostgreSQL 18, pgvector 1.0.0, faked embeddings): with `AI_EMBEDDINGS_PROVIDER=openai` and `OPENAI_EMBEDDING_DIMENSIONS=768` against a `vector(1536)` column, the Incorrect write failed with `expected 1536 dimensions, not 768` and the Incorrect string search with `different vector dimensions 1536 and 768`; the Correct functions stored and found the document, and the fake recorded 1536-dimension requests with the document and query purposes

## Incorrect

```rust
use laravel::ai;
use laravel::db::Vector;
use laravel::model::update;

use crate::models::{Document, User};

pub async fn index_document(document: &mut Document) -> laravel::Result<()> {
    // ❌ The provider's default size, which may not be the column's
    let response = ai::embed(document.content.as_str()).await?;

    update!(document { embedding: Vector::from(response.embedding) }).await?;

    Ok(())
}

pub async fn search(user: &User, question: &str) -> laravel::Result<Vec<String>> {
    // ❌ The query is embedded with the defaults as well
    Document::query()
        .filter(Document::user_id.eq(user.id))
        .similar_to(Document::embedding, question, 0.5)
        .limit(5)
        .pluck(Document::title)
        .await
}
```

## Correct

```rust
use laravel::ai;
use laravel::db::Vector;
use laravel::model::update;

use crate::models::{Document, User};

/// The size in the migration: `table.vector("embedding", 1536)`.
pub const EMBEDDING_DIMENSIONS: u32 = 1536;

pub async fn index_document(document: &mut Document) -> laravel::Result<()> {
    // ✅ Always the column's size, marked as indexed content
    let response = ai::embed(document.content.as_str())
        .dimensions(EMBEDDING_DIMENSIONS)
        .for_document()
        .await?;

    update!(document { embedding: Vector::from(response.embedding) }).await?;

    Ok(())
}

pub async fn search(user: &User, question: &str) -> laravel::Result<Vec<String>> {
    // ✅ The query vector has the same size, marked as a search query
    let query = ai::embed(question)
        .dimensions(EMBEDDING_DIMENSIONS)
        .for_query()
        .await?;

    Document::query()
        .filter(Document::user_id.eq(user.id))
        .similar_to(Document::embedding, query, 0.5)
        .limit(5)
        .pluck(Document::title)
        .await
}
```

Turn on embedding caching (`AI_EMBEDDINGS_CACHE=true`, or `.cache()` per call) so repeated queries and unchanged paragraphs are not billed again.

## Why

- **The vector size is decided in one place**, next to the migration
- **Indexing and searching agree**: same size, same model, and the right hint on each side

Reference: `<docs>/ai.md` (Generating embeddings, Document and query hints, Querying embeddings, Caching embeddings) · `<docs>/schema.md` (Vector columns) · Internal: `rag-scope-search-to-user`
