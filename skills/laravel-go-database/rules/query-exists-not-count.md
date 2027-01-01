---
title: Use Exists, Not Count, to Ask Whether Any Row Matches
impact: MEDIUM
impactDescription: Prevents yes-or-no checks that count every matching row
tags: laravel-go, postgresql, queries, exists, count
---

## Use Exists, Not Count, to Ask Whether Any Row Matches

**Impact: MEDIUM (Prevents yes-or-no checks that count every matching row)**

## Why It Matters

- **`Count` must find every matching row**: to return 170,000 it reads 170,000 rows, even when the code only compares the result with 0
- **`Exists` can stop at the first match**: the query builder lists it as "Whether any row matches", and model queries have the same method
- **The same goes for a yes-or-no badge**: a badge that shows whether a user has unread notifications needs `Exists`; a badge that shows how many needs `Count`, ideally on an index (`index-composite-column-order`)
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18** (200,000 posts, 170,000 drafts, no index on `status`): the Incorrect `Count` query's scan (parallel, two processes of 85,000) returned 170,000 rows to the aggregate; the Correct `Exists` query's scan stopped after 1 row. Both answered `true`. The Incorrect SQL was `select count(*) from "posts" where "posts"."status" = $1`

## Incorrect

```go
package posts

import (
	"context"

	"go.laravel.com/model"

	"app/models"
)

// ❌ Counts every draft just to compare with 0
func HasDrafts(ctx context.Context) (bool, error) {
	n, err := model.Query[models.Post]().WhereEq("status", "draft").Count(ctx)

	return n > 0, err
}
```

## Correct

```go
package posts

import (
	"context"

	"go.laravel.com/model"

	"app/models"
)

// ✅ Stops at the first draft
func HasDrafts(ctx context.Context) (bool, error) {
	return model.Query[models.Post]().WhereEq("status", "draft").Exists(ctx)
}
```

## Why

- **`Exists` can stop at the first qualifying row**; when no row matches it still reads whatever its plan must check, so an index on the condition still matters
- **A model query's `Exists` writes `select 1 from "posts" where .. limit 1`** on PostgreSQL

Reference: `<docs>/queries.md` (Retrieving rows, Aggregates) · `<docs>/models.md` (Aggregates) · lab tests `TestQueryExistsNotCount` · Internal: `index-composite-column-order`, `diag-explain-the-built-query`
