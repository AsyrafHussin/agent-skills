---
title: Back contains and starts_with With a Trigram Index on PostgreSQL
impact: HIGH
impactDescription: Prevents every search-box keystroke from scanning the whole table
tags: laravel-rust, rust, postgresql, indexes, pg-trgm, ilike, search
---

## Back contains and starts_with With a Trigram Index on PostgreSQL

**Impact: HIGH (Prevents every search-box keystroke from scanning the whole table)**

## Why It Matters

- **What the builder sends**: on PostgreSQL, `contains`, `starts_with`, `ends_with` and `like` compile to `"posts"."title"::text ilike $1` ("`like` | `like`, or `ilike` on PostgreSQL"). In the tests, a B-tree index on `title` served neither `contains("abc12")` nor `starts_with("Post 123")`
- **A trigram index can**: `pg_trgm` provides GIN (`gin_trgm_ops`) and GiST (`gist_trgm_ops`) operator classes; the GIN one, tested here, served both `ilike '%term%'` and `ilike 'term%'` in the tests. Install the extension (`CREATE EXTENSION pg_trgm`) in an earlier migration and create the index with SQL (the schema builder's `algorithm("gin")` has no operator class option)
- **On a table that already holds data, build online**: a plain `CREATE INDEX` blocks writes to the table until it finishes, so build in a migration that takes `&AnyConnection` (`data-indexes-and-migrations` in `laravel-rust-best-practices`). If a run fails partway, it can leave an invalid index; `schema-online-index-retries` shows how to clear it and rerun. The example assumes `pg_trgm` is already installed in a schema on the search path
- **Short terms still scan**: trigrams are three-character fragments, and a two-letter search was still planned as a `Seq Scan` with the index in place (observed), so the example requires at least three characters before it filters. That is a product choice, not a guarantee: three characters of punctuation may still give no usable trigram, so check the plans for the terms your users type
- **Whole words, ranked**: for article bodies, full-text search fits better (`query-full-text-search`). Trigrams fit names, titles, codes and email addresses, where users type part of a word
- **Tested on laravel-rust 0.2.0 on PostgreSQL 18** (200,000 posts, after `VACUUM ANALYZE`; asserted unless marked): with a B-tree index on `title`, both `Post::title.contains("abc12")` and `Post::title.starts_with("Post 123")` ran as a `Seq Scan` (parallel, observed). After the Correct migration both ran as a `Bitmap Index Scan` on `posts_title_trgm_index`, and `search_titles("abc12")` returned the same post ids as before the index. `contains("ab")` (two letters) was still planned as a `Seq Scan` (observed)

## Incorrect

```rust
use laravel::db::AnyTransaction;

// ❌ A B-tree index: in the tests, `contains` and `starts_with` (ilike on PostgreSQL) did not use it
pub async fn migrate(tx: &mut AnyTransaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .alter("posts", |table| {
            table.index("title");
        })
        .await
}
```

## Correct

```rust
use laravel::db::AnyConnection;

// ✅ A trigram index for ilike '%term%' and 'term%'; built online.
// Needs pg_trgm installed (by an earlier migration) in a schema on the search path.
pub async fn migrate(connection: &AnyConnection) -> laravel::Result<()> {
    connection
        .query("CREATE INDEX CONCURRENTLY posts_title_trgm_index ON posts USING gin (title gin_trgm_ops)")
        .statement()
        .await?;

    Ok(())
}
```

```rust
use crate::models::Post;

// ✅ The search: at least three characters, a bounded result, a stable order
pub async fn search_titles(term: &str) -> laravel::Result<Vec<Post>> {
    if term.chars().count() < 3 {
        return Ok(Vec::new());
    }

    Post::query()
        .filter(Post::title.contains(term))
        .order_by(Post::id.desc())
        .limit(20)
        .get()
        .await
}
```

## Why

- **Search can stay an index lookup** as the table grows, with the same builder call; the planner still chooses per query, so check the plans (`diag-explain-built-queries`)
- **`contains` keeps escaping user input** (`%` and `_` match literally), so nothing changes in the handler

Reference: `<docs>/queries.md` (Comparing columns and values, Full-text search) · `<docs>/migrations.md` (Supporting several databases) · Internal: `query-full-text-search`, `index-expression-lower`
