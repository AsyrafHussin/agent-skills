---
title: Filter JSONB by Containment on the Whole Column So the GIN Index Is Used
impact: HIGH
impactDescription: Prevents JSON filters that read the whole table while a GIN index sits unused
tags: laravel-go, postgresql, indexes, jsonb, gin
---

## Filter JSONB by Containment on the Whole Column So the GIN Index Is Used

**Impact: HIGH (Prevents JSON filters that read the whole table while a GIN index sits unused)**

## Why It Matters

- **Use `JSONB` and a GIN index for documents you filter by**: "Only PostgreSQL distinguishes `JSONB`", and "To choose an index algorithm, such as `gin` for a PostgreSQL `JSONB` column, call `.Algorithm`". A `JSON` column cannot take that index
- **A GIN index on the column serves containment of the whole document**: `WhereJSONContains("attributes", map[string]string{"color": color})` writes `(("attributes"::jsonb) @> $1 and ("attributes"::jsonb) is not null)` on v0.7.0, which the index can serve. Earlier releases wrapped the operator in `coalesce`, which hid it from the index (the v0.7.0 CHANGELOG: "`WhereJSONContains` can use a GIN index on PostgreSQL")
- **A path in the column name is not served by that index**: `WhereEq("attributes->color", ..)` writes `"attributes"->>'color' = $1`, and `WhereJSONContains("attributes->color", ..)` writes `@>` on `("attributes"::jsonb->'color')`. Both compare a value taken out of the document, not the indexed column, so both read every row
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18** (200,000 products, 2,000 red, a GIN index on `attributes`): the Incorrect query (`WhereEq` on the path) ran as a `Seq Scan`, and so did `WhereJSONContains("attributes->color", "red")`. The Correct query ran as a `Bitmap Index Scan` on `products_attributes_index`. Both returned the same 2,000 rows. Creating a GIN index on a `json` column failed with `data type json has no default operator class for access method "gin"`, and `WhereJSONContains` on a `json` column ran as a `Seq Scan`

## Incorrect

```go
package catalog

import (
	"context"

	"go.laravel.com/db"
)

type Product struct {
	ID   int64
	Name string
}

// ❌ "attributes"->>'color' = $1: the GIN index on attributes is not used
func ByColor(ctx context.Context, color string) ([]Product, error) {
	return db.Table("products").
		Select("id", "name").
		WhereEq("attributes->color", color).
		Get[Product](ctx)
}
```

## Correct

```go
package migrations

import (
	"context"

	"go.laravel.com/schema"
)

// ✅ JSONB, with a GIN index on the whole document, for a table nothing writes to yet.
// On a busy table, split it: a migration that adds only the column, then the index built
// concurrently ("using gin (attributes)") and checked as index-online-without-transaction shows
func addProductAttributes(ctx context.Context) error {
	return schema.Alter(ctx, "products", func(table *schema.Blueprint) {
		table.JSONB("attributes").Default("{}")
		table.Index("attributes").Algorithm("gin")
	})
}
```

```go
package catalog

import (
	"context"

	"go.laravel.com/db"
)

type Product struct {
	ID   int64
	Name string
}

// ✅ Containment of the whole document: ("attributes"::jsonb) @> $1, with the filter bound
func ByColor(ctx context.Context, color string) ([]Product, error) {
	return db.Table("products").
		Select("id", "name").
		WhereJSONContains("attributes", map[string]string{"color": color}).
		Get[Product](ctx)
}
```

## Why

- **Containment queries can use the index**: the bitmap scan finds candidate rows and rechecks them
- **The filter value is never SQL**: it is encoded as JSON and bound, so request input stays safe
- **Filter on the column, not a path**: put the path into the filter document instead (`{"color": ..}`, `{"tags": ["sale"]}`). Keep path comparisons for small tables. Re-check the plan (`diag-explain-the-built-query`) after upgrading the framework, since the SQL it writes may change

Reference: `<docs>/schema.md` (Column types, Creating indexes) · `<docs>/queries.md` (JSON columns) · `CHANGELOG.md` (v0.7.0, Added) · lab tests `TestIndexJSONBContainment` · Internal: `diag-explain-the-built-query`, `index-online-without-transaction`
