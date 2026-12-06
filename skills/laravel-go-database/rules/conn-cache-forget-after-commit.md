---
title: Forget Cached Query Results After the Commit, Not Inside the Transaction
impact: MEDIUM
impactDescription: Narrows the window in which a write leaves the old value cached for the key's whole lifetime
tags: laravel-go, postgresql, cache, invalidation, transactions, after-commit
---

## Forget Cached Query Results After the Commit, Not Inside the Transaction

**Impact: MEDIUM (Narrows the window in which a write leaves the old value cached for the key's whole lifetime)**

## Why It Matters

- **`cache.Remember` caches what a query returns**: "it returns the cached value if there is one, or calls your function and stores what the function returns for the given duration". A write must forget the key, or readers see the old value until it expires
- **Inside a transaction, a cache outside the database forgets at once, before the commit** (tested with `memory`; `redis` is not in the transaction either): another request that reads in between misses the cache, queries the database (which still shows the old, committed row) and caches the old value again. Only the `database` store on the same database joins the transaction: "Writes to the database cache store join it too, when the cache lives on the same database"
- **Hold the forget until the commit**: "`db.AfterCommit` registers that work from anywhere inside a transaction", and "Inside a savepoint, the function waits until the outermost transaction commits". If the transaction rolls back, the key is not forgotten
- **Concurrent misses each run the query**: "If several requests miss the cache at the same time, each of them calls the function. When the work should only run once at a time, coordinate it with an atomic lock", or use `cache.Flexible` to serve the old value while one refresh runs (with the `ctx` it gives, see laravel-go-best-practices `run-background-not-go-func`)
- **Tested on go.laravel.com v0.2.0 on PostgreSQL 18** (`CACHE_STORE=memory`): `Rename` ran inside a caller's transaction, and another request (outside it) read the title before that transaction committed. With the Incorrect `Rename`, the cache still held the old title after the commit; with the Correct one, the next read after the commit returned the new title.

## Incorrect

```go
package posts

import (
	"context"
	"fmt"
	"time"

	"go.laravel.com/cache"
	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

// Title and Rename trust their caller: the handler has already found the post through the
// user's scope (or a policy allowed it), and the cached title is visible to every such reader.
// Call Title outside any transaction, so it never caches a title that is not committed
func Title(ctx context.Context, id int64) (string, error) {
	return cache.Remember(ctx, fmt.Sprintf("posts:%d:title", id), time.Hour, func(ctx context.Context) (string, error) {
		return model.Query[models.Post]().WhereEq("id", id).Value[string](ctx, "title")
	})
}

// ❌ The key is forgotten before the commit; a read in between caches the old title again
func Rename(ctx context.Context, id int64, title string) error {
	return db.Transaction(ctx, func(ctx context.Context) error {
		_, err := model.Query[models.Post]().WhereEq("id", id).Update(ctx, db.Values{"title": title})
		if err != nil {
			return err
		}

		return cache.Forget(ctx, fmt.Sprintf("posts:%d:title", id))
	})
}
```

## Correct

```go
package posts

import (
	"context"
	"fmt"
	"time"

	"go.laravel.com/cache"
	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

// Title and Rename trust their caller: the handler has already found the post through the
// user's scope (or a policy allowed it), and the cached title is visible to every such reader.
// Call Title outside any transaction, so it never caches a title that is not committed
func Title(ctx context.Context, id int64) (string, error) {
	return cache.Remember(ctx, fmt.Sprintf("posts:%d:title", id), time.Hour, func(ctx context.Context) (string, error) {
		return model.Query[models.Post]().WhereEq("id", id).Value[string](ctx, "title")
	})
}

// ✅ The key is forgotten once the new title is committed (or never, on a rollback)
func Rename(ctx context.Context, id int64, title string) error {
	return db.Transaction(ctx, func(ctx context.Context) error {
		_, err := model.Query[models.Post]().WhereEq("id", id).Update(ctx, db.Values{"title": title})
		if err != nil {
			return err
		}

		return db.AfterCommit(ctx, func(ctx context.Context) error {
			return cache.Forget(ctx, fmt.Sprintf("posts:%d:title", id))
		})
	})
}
```

## Why

- **The window shrinks, it does not close**: `Remember` runs the function and then stores its result, so a reader that loaded the old row just before the commit can still store it just after the forget. Against that race, put a version in the key that the write bumps, or coordinate fills and forgets with a lock; a short lifetime bounds how long it lasts. A separate cause is a fill that reads a lagging replica, which can store old data at any time; fill from the primary (`db.Writer(ctx)`) to rule that out
- **Never fill a shared cache from inside a write transaction**: a fill there could store a title that is then rolled back, so call `Title` only outside transactions
- **A forget after the commit can be missed**: a failed one is reported, not returned ("`Transaction` reports the error as a `*db.AfterCommitError` and returns `nil`"), and "Held functions live in memory, so they are lost if the process stops before they run". Keep cache lifetimes short enough that a missed forget heals itself
- **Use a shared store** (`database` or `redis`) so every server forgets the same key (laravel-go-best-practices `ops-shared-cache-store`). This rule builds on laravel-go-best-practices `data-side-effects-after-commit`, which holds mail and other side effects for the commit the same way

Reference: `<docs>/cache.md` (Retrieve and store, Stale while revalidate, Removing items) · `<docs>/database.md` (Transactions, Work after the commit) · lab tests `TestConnCacheForgetAfterCommit` · Internal: `lock-same-order-and-retry`
