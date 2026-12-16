---
title: Store Queried JSON as jsonb, and Index It With GIN
impact: MEDIUM
impactDescription: Prevents JSON filters that scan every row, and GIN migrations that fail on json columns
tags: laravel-rust, rust, postgresql, jsonb, gin, json-contains, indexes
---

## Store Queried JSON as jsonb, and Index It With GIN

**Impact: MEDIUM (Prevents JSON filters that scan every row, and GIN migrations that fail on json columns)**

## Why It Matters

- **Two column types**: "`json`, `jsonb` | A JSON document. Only PostgreSQL distinguishes `jsonb`". A GIN index can be built on a `jsonb` column, not on a `json` one
- **GIN for containment**: "To choose a specific index algorithm, such as `gin` for a PostgreSQL `jsonb` column, chain `.algorithm(..)`". The index serves the containment operator on the bare column, `attributes @> '{"color": "red"}'`
- **`json_contains` does not reach the index in 0.4.0 (as in 0.2.x and 0.3.x)**: on PostgreSQL it compiles to `coalesce(("attributes")::jsonb @> $1, false)`, and with that wrapper around it the planner did not use the index. Write the containment with `db::raw!`, which binds the value (`{filter}::jsonb`), and check the plan (`diag-explain-built-queries`) after upgrading, in case a later release changes the generated SQL
- **A new table can take the index in its create migration**, as below; adding it to a table that already holds data is an online build (`.online()` in a migration that takes `&Connection`)
- **Pending entries after a bulk load**: a GIN index can keep newly inserted entries in a pending list that `ANALYZE` does not clear. In the test, after inserting 100,000 products and running `ANALYZE`, the index reported pending pages (`pgstatginindex`; 467 observed); `VACUUM` emptied the list. After 50,000 more rows the index had pending pages again, which `SELECT gin_clean_pending_list('products_attributes_index')` emptied, while a second GIN index on the column created `WITH (fastupdate = off)` had none. The plans below were measured after `VACUUM ANALYZE`. When a workload queries a GIN-indexed table right after a bulk load, `VACUUM` or `gin_clean_pending_list` is an option to run after the load
- **Path comparisons are not covered either**: `col("attributes->color").eq("red")` compiles to `"attributes"->>'color' = $1`, an expression the index on the whole column does not cover
- **Tested on laravel-rust 0.4.0 on PostgreSQL 18** (100,000 products, 50 of them red, after `VACUUM ANALYZE`): the Incorrect migration failed with `data type json has no default operator class for access method "gin"`. With the Correct migration, the Incorrect query (`json_contains`) did not use the GIN index and removed 99,950 rows by filter (asserted; it walked the primary key, observed), and a `->>` path comparison did not use it either (asserted; 99,950 removed, observed); the Correct query, `attributes @> $1::jsonb`, was a `Bitmap Index Scan` on `products_attributes_index` and returned the same 50 products

## Incorrect

```rust
use laravel::db::Transaction;

// ❌ A json column: the GIN index cannot be created, so the migration fails
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .create("products", |table| {
            table.id();
            table.string("name");
            table.json("attributes");
            table.timestamps();

            table.index("attributes").algorithm("gin");
        })
        .await
}
```

```rust
use laravel::db::col;
use serde_json::json;

use crate::models::Product;

// ❌ Compiles to coalesce(("attributes")::jsonb @> $1, false): a GIN index on attributes is not used
pub async fn red_products() -> laravel::Result<Vec<Product>> {
    Product::query()
        .filter(col("attributes").json_contains(json!({ "color": "red" })))
        .order_by(Product::id)
        .limit(50)
        .get()
        .await
}
```

## Correct

```rust
use laravel::db::Transaction;

// ✅ jsonb with a GIN index
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .create("products", |table| {
            table.id();
            table.string("name");
            table.jsonb("attributes");
            table.timestamps();

            table.index("attributes").algorithm("gin");
        })
        .await
}
```

```rust
use laravel::db;
use serde_json::json;

use crate::models::Product;

// ✅ The bare operator on the column, which the GIN index serves; the filter is a bound value
pub async fn red_products() -> laravel::Result<Vec<Product>> {
    let filter = json!({ "color": "red" });

    Product::query()
        .filter(db::raw!("attributes @> {filter}::jsonb"))
        .order_by(Product::id)
        .limit(50)
        .get()
        .await
}
```

## Why

- **Containment filters can use one index for any key**, without one index per key; the planner still chooses per query, so check the plan
- **The migration runs**: `json` columns have no GIN operator class

Reference: `<docs>/schema.md` (Column types, Creating indexes) · `<docs>/queries.md` (JSON columns) · Internal: `diag-explain-built-queries`
