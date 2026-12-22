---
title: Search Text With db::search and a Matching full_text Index
impact: HIGH
impactDescription: Prevents article search that scans every row, misses word forms, and cannot rank results
tags: laravel-rust, rust, postgresql, full-text-search, gin, search, websearch
---

## Search Text With db::search and a Matching full_text Index

**Impact: HIGH (Prevents article search that scans every row, misses word forms, and cannot rank results)**

## Why It Matters

- **`contains` on long text**: "A `like` condition gets slow on large text columns and can't rank its matches." `db::search(columns, terms)` "matches rows whose columns contain the search terms as words", and PostgreSQL "stems words, so "running" finds "run""
- **The index must match the search exactly**: "The columns need a full-text index on exactly the searched columns", created with `table.full_text([..])`. Both sides build the same expression, `to_tsvector('english', coalesce("title", '')) || to_tsvector('english', coalesce("body", ''))`. Search different columns, or another language than the index's (the schema docs say to chain `.language("simple")` on the index and pass the same language to `db::search`), and the search cannot use that index (in the test, the plan was a `Seq Scan`)
- **Build it online on a table with data**: `.online()` in a migration that takes `&Connection` (`data-indexes-and-migrations` in `laravel-rust-best-practices`; if a run fails, `schema-online-index-retries`). After a bulk load, a GIN index can hold new entries in a pending list; see `type-jsonb-with-gin` for what the tests measured and the options
- **Input from a search box**: use `.websearch()` ("Search engine syntax: quotes for a phrase, `or`, and `-` to exclude a word"); the terms are bound as a parameter
- **Ranking**: "Filtering by a search does not sort the results, so pass the same search to `order_by` if you want the most relevant matches first"
- **Model search**: on the `database` engine, a `#[search(full_text)]` field "runs a word-based full-text search ranked by relevance", and "A `full_text` field requires a full-text index on PostgreSQL, MySQL, and MariaDB". When a model mixes a bare `#[search]` field with a `full_text` one, 0.5.0 (like 0.3.0 and 0.4.0) on PostgreSQL sends the two as subqueries joined with `union` (`"articles"."id" in ((select .. "title"::text ilike $1) union (select .. @@ plainto_tsquery('english', $2)))`), so the full-text index can serve its branch; 0.2.x joined them with `or` in one condition (in the `laravel-rust-search` crate source). The `ilike` branch still reads every row unless a trigram index covers it (`index-trigram-for-contains`)
- **Tested on laravel-rust 0.5.0 on PostgreSQL 18** (100,000 articles, after `VACUUM ANALYZE`; asserted unless marked): `Article::body.contains("rust")` read the whole table (a `Seq Scan` that removed every row but one, observed). `db::search(["title", "body"], ..)` with the Correct migration's index ran as a `Bitmap Index Scan` on `articles_title_body_fulltext`; with an index created with `.language("simple")` and a search without `.language("simple")`, it used no bitmap index scan (a `Seq Scan`, observed). A search for `running` found the one article whose body said `run`. With `#[search] title` and `#[search(full_text)] body` on `Article` and a full-text index on `body` only, `Article::search("running")` found the same article; its plan used a `Bitmap Index Scan` on that index for the `body` branch (asserted) and a `Seq Scan` for the `title` branch (observed), while the same two conditions joined with `or` in one query used no index (a `Seq Scan`, asserted)

## Incorrect

```rust
use crate::models::Article;

// ❌ ilike '%term%' over every body: no index, no word matching, no ranking
pub async fn search(term: &str) -> laravel::Result<Vec<Article>> {
    Article::query()
        .filter(Article::body.contains(term))
        .order_by(Article::id.desc())
        .limit(20)
        .get()
        .await
}
```

## Correct

```rust
use laravel::db::Connection;

// ✅ A full-text index on exactly the columns the search reads; built online
pub async fn migrate(connection: &Connection) -> laravel::Result<()> {
    connection
        .schema()
        .alter("articles", |table| {
            table.full_text(["title", "body"]).online();
        })
        .await
}
```

```rust
use laravel::db;

use crate::models::Article;

// ✅ Words, stemmed, ranked by relevance, with the user's terms bound
pub async fn search(term: &str) -> laravel::Result<Vec<Article>> {
    let search = db::search(["title", "body"], term).websearch();

    Article::query().filter(search.clone()).order_by(search).limit(20).get().await
}
```

## Why

- **Search can use the index** (the planner still chooses per query) and returns the best matches first
- **Readers find word forms** ("running" finds "run") without wildcards

Reference: `<docs>/queries.md` (Full-text search) · `<docs>/schema.md` (Creating indexes) · `<docs>/search.md` (Database) · Internal: `index-trigram-for-contains`
