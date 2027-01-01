---
title: Filter Dates With Ranges, Not WhereDate, WhereYear or WhereToday
impact: HIGH
impactDescription: Prevents date filters that read the whole table even though the column is indexed
tags: laravel-go, postgresql, queries, dates, indexes, sargable
---

## Filter Dates With Ranges, Not WhereDate, WhereYear or WhereToday

**Impact: HIGH (Prevents date filters that read the whole table even though the column is indexed)**

## Why It Matters

- **The date helpers wrap the column in a function**: "These clauses wrap the column in a function, so the database can't use an index on it. On a large table, compare the column with a range instead, like `WhereBetween("created_at", start, end)`". On PostgreSQL a model query's `WhereDate("created_at", "=", ..)` writes `("posts"."created_at")::date = $1`
- **A half-open range can use a plain index**: `WhereGe("created_at", start)` with `WhereLt("created_at", end)`, where `end` is the next midnight, includes the whole UTC day, however many fractional seconds a time has, and nothing from the next day (an inclusive `WhereBetween` to `23:59:59` misses the last second's microseconds)
- **The example works in UTC days**, as the date helpers do ("read Laravel's clock in UTC"). A user's local day is a different range, and around clock changes it may not be a single range at all; check the zone's transitions before reusing this for local days
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18** (200,000 posts, index on `created_at`, 274 posts on the day): `WhereDate` ran as a `Seq Scan` (parallel, two processes) that removed about 199,700 rows by filter; the Correct range ran as an `Index Scan` on `posts_created_at_index` and returned the same 274 rows. `WhereToday("created_at")` also wrote a cast to `date`, and `WhereYear` wrote `extract(year from "posts"."created_at")`. A post at `23:59:59.5` was missed by `WhereBetween("created_at", start, start + 23:59:59)` and found by the Correct range

## Incorrect

```go
package reports

import (
	"context"

	"go.laravel.com/date"
	"go.laravel.com/model"

	"app/models"
)

// ❌ ("posts"."created_at")::date = $1: every row is read and cast
func PostsOn(ctx context.Context, day date.Date) ([]models.Post, error) {
	return model.Query[models.Post]().WhereDate("created_at", "=", day.String()).Get(ctx)
}
```

## Correct

```go
package reports

import (
	"context"
	"time"

	"go.laravel.com/date"
	"go.laravel.com/model"

	"app/models"
)

// ✅ created_at >= midnight UTC and < the next midnight UTC: an index on created_at can
// find the day's rows
func PostsOn(ctx context.Context, day date.Date) ([]models.Post, error) {
	return model.Query[models.Post]().
		WhereGe("created_at", day.In(time.UTC)).
		WhereLt("created_at", day.AddDays(1).In(time.UTC)).
		Get(ctx)
}
```

## Why

- **A plain index on the column becomes usable**, so the planner can read just the day's rows however large the table grows
- **The same applies to months and years**: replace `WhereMonth`/`WhereYear` with the first instant of the period and the first instant of the next
- **`WherePast` and `WhereFuture` compare the column itself** (`"published_at" < $1`, with the time bound), with no function around it

Reference: `<docs>/queries.md` (Dates) · `<docs>/time.md` (Calendar dates) · lab tests `TestQueryRangesNotDateFunctions` · Internal: `index-composite-column-order`, `diag-explain-the-built-query`
