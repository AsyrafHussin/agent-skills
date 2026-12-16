---
title: Query JSONB With @> So the GIN Index Is Used
impact: HIGH
impactDescription: Prevents JSON filters that read the whole table while a GIN index sits unused
tags: laravel-go, postgresql, indexes, jsonb, gin
---

## Query JSONB With @> So the GIN Index Is Used

**Impact: HIGH (Prevents JSON filters that read the whole table while a GIN index sits unused)**

## Why It Matters

- **Use `JSONB` and a GIN index for documents you filter by**: "Only PostgreSQL distinguishes `JSONB`", and "To choose an index algorithm, such as `gin` for a PostgreSQL `JSONB` column, call `.Algorithm`". A `JSON` column cannot take that index
- **`WhereJSONContains` does not use the GIN index on PostgreSQL 18**: on v0.4.0 it writes `coalesce(("attributes"::jsonb) @> $1, false)`, and the `coalesce` around the operator hides it from the index. `WhereEq("attributes->color", ..)` writes `"attributes"->>'color' = $1`, which a GIN index on the column does not serve either
- **`WhereRaw` with the bare `@>` operator does**: `WhereRaw("attributes @> ?", db.NewJSON(filter))` keeps the value a bound parameter: the docs say to "Wrap values with `db.NewJSON`, bind them in queries as you would a string or a number"
- **Tested on go.laravel.com v0.4.0 on PostgreSQL 18** (200,000 products, 2,000 red): with a GIN index on `attributes`, the Incorrect query ran as a `Seq Scan`, and so did `WhereEq("attributes->color", "red")`; the Correct query ran as a `Bitmap Index Scan` on `products_attributes_index`. Both returned the same 2,000 rows. Creating a GIN index on a `json` column failed with `data type json has no default operator class for access method "gin"`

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

// ❌ coalesce(("attributes"::jsonb) @> $1, false): the GIN index is not used
func ByColor(ctx context.Context, color string) ([]Product, error) {
	return db.Table("products").
		Select("id", "name").
		WhereJSONContains("attributes", map[string]string{"color": color}).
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

// ✅ The bare @> operator, with the document bound as a parameter
func ByColor(ctx context.Context, color string) ([]Product, error) {
	return db.Table("products").
		Select("id", "name").
		WhereRaw("attributes @> ?", db.NewJSON(map[string]string{"color": color})).
		Get[Product](ctx)
}
```

## Why

- **Containment queries can use the index**: the bitmap scan finds candidate rows and rechecks them
- **The filter value is never SQL**: it is encoded as JSON and bound, so request input stays safe
- **Keep `WhereJSONContains` for small tables or other databases**; it is portable, but on PostgreSQL 18 it ran as a `Seq Scan` with the GIN index present. Re-check the plan (`diag-explain-the-built-query`) after upgrading the framework, since the SQL it writes may change

Reference: `<docs>/schema.md` (Column types, Creating indexes) · `<docs>/queries.md` (JSON columns, Raw expressions) · `<docs>/database.md` (JSON columns and types of your own) · lab tests `TestIndexJSONBContainment` · Internal: `diag-explain-the-built-query`, `index-online-without-transaction`
