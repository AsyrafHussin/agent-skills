---
title: Sum, Count and Group in the Database, Not in Go
impact: HIGH
impactDescription: Prevents reports that load every row into memory to add them up
tags: laravel-go, postgresql, queries, aggregates, group-by, memory
---

## Sum, Count and Group in the Database, Not in Go

**Impact: HIGH (Prevents reports that load every row into memory to add them up)**

## Why It Matters

- **Loading rows to add them up moves the whole table into the app**: `Get` "returns a slice of rows", so a revenue report over every paid order holds every paid order in memory at once, and sends each one over the connection
- **The query builder aggregates in SQL**: "`Count` and `CountDistinct` return an `int`. `Sum`, `Avg`, `Min`, and `Max` return the column's aggregate as the type in brackets", and `GroupBy` with `SelectRaw` returns one row per group
- **Keep money exact**: "Sum a `decimal` column, such as an order's total, into a `numeric.Decimal`, which keeps every digit that a `float64` would round"
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18** (100,000 paid orders across 1,000 users): the Incorrect report read 100,000 rows into Go; the Correct report read 1,000 rows, one per user, and every user's total was equal (`numeric.Decimal.Equal`) in both. `OrderBySumDesc("orders", "total").Limit(3)` on a user model sent one query (a `left join` on the grouped sums, `order by coalesce(..) desc limit 3`) and returned the three users with the largest totals; a `model:"sum=orders.total"` field of type `*numeric.Decimal` panicked with `it's a *numeric.Decimal`

## Incorrect

```go
package reports

import (
	"context"

	"go.laravel.com/model"
	"go.laravel.com/numeric"

	"app/models"
)

// ❌ Every paid order is loaded to be added up in Go
func RevenueByUser(ctx context.Context) (map[int64]numeric.Decimal, error) {
	orders, err := model.Query[models.Order]().WhereEq("status", "paid").Get(ctx)
	if err != nil {
		return nil, err
	}

	totals := map[int64]numeric.Decimal{}
	for _, order := range orders {
		totals[order.UserID] = totals[order.UserID].Add(order.Total)
	}

	return totals, nil
}
```

## Correct

```go
package reports

import (
	"context"

	"go.laravel.com/db"
	"go.laravel.com/numeric"
)

// ✅ One row per user comes back, with the sum computed by the database
func RevenueByUser(ctx context.Context) (map[int64]numeric.Decimal, error) {
	type userRevenue struct {
		UserID  int64
		Revenue numeric.Decimal
	}

	rows, err := db.Table("orders").
		Select("user_id").
		SelectRaw("sum(total) as revenue").
		WhereEq("status", "paid").
		GroupBy("user_id").
		Get[userRevenue](ctx)
	if err != nil {
		return nil, err
	}

	totals := make(map[int64]numeric.Decimal, len(rows))
	for _, row := range rows {
		totals[row.UserID] = row.Revenue
	}

	return totals, nil
}
```

## Why

- **Memory and transfer stay proportional to the answer** (one row per user), not to the table
- **`sum()` of a group with only NULLs is NULL**: `orders.total` is `NOT NULL` here; for a nullable column write `coalesce(sum(total), 0)` in `SelectRaw`, as the builder's `Sum` does itself (it sent `select coalesce(sum("total"), 0)` in the lab)
- **Single numbers use the aggregate methods directly**: `db.Table("orders").WhereEq("status", "paid").Sum[numeric.Decimal](ctx, "total")`. For `Avg`, `Min` and `Max` on rows that may not exist, read a pointer (laravel-go-best-practices `data-nullable-columns-and-aggregates`)
- **Filter groups with `Having`**, repeating the expression: "Repeat the aggregate expression in `Having` rather than referencing its alias, because PostgreSQL doesn't allow column aliases in `having` clauses"
- **To rank models by a related column's total**, such as authors by their posts' votes, use `OrderBySumDesc` (new in v0.6.0): "To sort by one of these values, pass the relationship and the column to `OrderBySum`, `OrderByAvg`, `OrderByMin`, or `OrderByMax`, or add `Desc` to the name to put the largest values first". It sorts without loading the sums. To also show them, `WithSum` needs a `sum=` field that is "A pointer to an integer or float (or value type)", so read exact money totals with the Correct query instead

Reference: `<docs>/queries.md` (Aggregates, Select statements, Ordering, grouping, limit, and offset) · `<docs>/database.md` (Dates, times, and decimals) · `<docs>/model-relationships.md` (Sums, extremes, averages, and existence) · lab tests `TestQueryAggregateInTheDatabase` · Internal: `diag-explain-the-built-query`
