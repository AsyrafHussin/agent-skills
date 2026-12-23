---
title: Set the Embedding Dimensions in .env to Match the Vector Column
impact: HIGH
impactDescription: Prevents every insert and search failing in production while the test suite passes
tags: laravel-go, ai, embeddings, pgvector, migrations, configuration
---

## Set the Embedding Dimensions in .env to Match the Vector Column

**Impact: HIGH (Prevents every insert and search failing in production while the test suite passes)**

## Why It Matters

- **The column fixes the size**: "The column's dimensions must match the vectors your model returns." PostgreSQL rejects a vector of another size
- **The default provider's size is not 1536**: "Gemini (`gemini-embedding-2`) and Laravel Cloud (`amazon/nova-2-multimodal-embeddings`) default to 3,072 dimensions, and Laravel Cloud accepts `256`, `384`, `1024`, or `3072` dimensions." Laravel Cloud is the default embeddings provider, and an HNSW index (`.Index()`) holds at most 2,000 dimensions
- **`db.Embed` and string searches use the configured size**: they embed with the provider's default dimensions (`ai/embeddings.go`, `EmbedTexts` gets `0`), so set `LARAVEL_CLOUD_EMBEDDING_DIMENSIONS` (or `OPENAI_EMBEDDING_DIMENSIONS`, `GEMINI_EMBEDDING_DIMENSIONS`) to the column's size
- **The fake hides the mismatch**: with no dimensions configured, `aitest.FakeEmbeddings` returns 1536 (`aitest/fakes.go`), the size of the Incorrect column
- **Changing the model or size means re-embedding**: vectors from different models are not comparable. "Embeddings also reject `ai.Failover(...)` because vectors from different embedding models live in incompatible vector spaces."
- **Tested on go.laravel.com v0.5.0 with pgvector** (`TestRagDimensionsMatchTheColumn`): with no dimensions set, an insert with `db.Embed` into `vector(1536)` passed under the fake; with 3,072-dimension vectors it failed with `expected 1536 dimensions, not 3072`. With `LARAVEL_CLOUD_EMBEDDING_DIMENSIONS=1024` and `vector(1024)`, the insert and a similarity search worked, and the fake recorded 1024 dimensions with the document and query purposes

## Incorrect

```go
package migrations

import (
	"context"

	"go.laravel.com/schema"
)

// ❌ 1536 copied from an OpenAI example, while the app embeds with the default
// laravel-cloud provider and sets no LARAVEL_CLOUD_EMBEDDING_DIMENSIONS
func CreateArticlesTable(ctx context.Context) error {
	if err := schema.EnsureVectorExtension(ctx); err != nil {
		return err
	}

	return schema.Create(ctx, "articles", func(table *schema.Blueprint) {
		table.ID()
		table.String("title")
		table.Text("body")
		table.Vector("embedding", 1536).Index()
		table.Timestamps()
	})
}
```

## Correct

```env
AI_EMBEDDINGS_PROVIDER=laravel-cloud
LARAVEL_CLOUD_EMBEDDING_DIMENSIONS=1024
```

```go
package migrations

import (
	"context"

	"go.laravel.com/schema"
)

// ✅ The column matches LARAVEL_CLOUD_EMBEDDING_DIMENSIONS=1024 in .env,
// one of the sizes Laravel Cloud accepts and under the 2,000 an HNSW index allows
func CreateArticlesTable(ctx context.Context) error {
	if err := schema.EnsureVectorExtension(ctx); err != nil {
		return err
	}

	return schema.Create(ctx, "articles", func(table *schema.Blueprint) {
		table.ID()
		table.String("title")
		table.Text("body")
		table.Vector("embedding", 1024).Index()
		table.Timestamps()
	})
}
```

The docs' migration example imports `go.laravel.com/db/schema`; on 0.5.0 the package is `go.laravel.com/schema`, as above.

## Why

- **One number in two places, written down together**: the migration and `.env` agree, and tests run with the same setting
- **Document and query hints come for free**: `db.Embed` uses the document hint and string searches the query hint, which Gemini and Amazon Nova use

Reference: `<docs>/ai.md` (Querying embeddings, Testing embeddings) · Internal: `rag-scope-search-to-the-user`
