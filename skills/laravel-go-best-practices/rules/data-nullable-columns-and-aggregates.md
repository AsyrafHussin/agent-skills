---
title: Read Nullable Columns and Avg, Min and Max into Pointers
impact: HIGH
impactDescription: Prevents one NULL row failing a whole list, and averages that fail when nothing matches
tags: laravel-go, models, nullable, pointers, aggregates, avg
---

## Read Nullable Columns and Avg, Min and Max into Pointers

**Impact: HIGH (Prevents one NULL row failing a whole list, and averages that fail when nothing matches)**

## Why It Matters

- **One NULL fails the whole read**: "A `NULL` in a field that isn't a pointer returns an error". The read stops at the bad row and `Get` returns the error, so a list page that fails with it answers `500` because one row has an empty column. "When a column is `.Nullable()`, read it into a pointer to its type, such as `*string` or `*time.Time`"
- **Empty aggregates are NULL too**: "`Sum` returns `0` when no rows match. Because SQL returns `NULL` for `Avg`, `Min`, and `Max` on an empty set, request a pointer type (`*float64` or `*int64`) when the query may match zero rows". A new user's dashboard that averages their votes fails until they have a post
- **Tests often miss it**: factories usually fill every column, so the NULL appears first in production data
- **Tested on go.laravel.com v0.4.0**: a `Get` of posts into a struct with `Body string` failed with "converting NULL to string is unsupported" when one post had no body; `Avg[float64]` over no rows failed with "converting NULL to float64 is unsupported", and `Avg[*float64]` returned nil

## Incorrect

```go
package stats

import (
	"context"

	"go.laravel.com/model"
)

// posts.body is Nullable()
type Post struct {
	model.Model

	ID     int64  `json:"id"`
	UserID int64  `json:"user_id"`
	Title  string `json:"title"`
	Body   string `json:"body"`
	Votes  int64  `json:"votes"`
}

// ❌ One post without a body makes the whole query fail
func Posts(ctx context.Context, userID int64) ([]Post, error) {
	return model.Query[Post]().WhereEq("user_id", userID).OrderBy("id").Get(ctx)
}

// ❌ A user with no posts gets an error instead of "no average yet"
func AverageVotes(ctx context.Context, userID int64) (float64, error) {
	return model.Query[Post]().WhereEq("user_id", userID).Avg[float64](ctx, "votes")
}
```

## Correct

```go
package stats

import (
	"context"

	"go.laravel.com/model"
)

// posts.body is Nullable()
type Post struct {
	model.Model

	ID     int64   `json:"id"`
	UserID int64   `json:"user_id"`
	Title  string  `json:"title"`
	Body   *string `json:"body"`
	Votes  int64   `json:"votes"`
}

// ✅ A missing body is nil
func Posts(ctx context.Context, userID int64) ([]Post, error) {
	return model.Query[Post]().WhereEq("user_id", userID).OrderBy("id").Get(ctx)
}

// ✅ nil means "no posts yet"
func AverageVotes(ctx context.Context, userID int64) (*float64, error) {
	return model.Query[Post]().WhereEq("user_id", userID).Avg[*float64](ctx, "votes")
}
```

## Why

- **The struct matches the schema**: every `.Nullable()` column, and every `Avg`, `Min` and `Max` that can match nothing, is a pointer (or a type that scans NULL, such as `sql.NullString`), and the code decides what nil means
- **Review rule**: compare each model field with its migration; a `.Nullable()` column needs a pointer field or a type that scans NULL

Reference: `<docs>/database.md` (Mapping rows to structs) · `<docs>/schema.md` (Column types) · `<docs>/models.md` (Aggregates)
