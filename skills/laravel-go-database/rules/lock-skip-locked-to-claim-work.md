---
title: Claim Rows for Workers With SkipLocked
impact: HIGH
impactDescription: Prevents two workers processing the same row, and workers that queue behind each other's locks
tags: laravel-go, postgresql, concurrency, skip-locked, workers, locking
---

## Claim Rows for Workers With SkipLocked

**Impact: HIGH (Prevents two workers processing the same row, and workers that queue behind each other's locks)**

## Why It Matters

- **Reading the next pending row and then marking it is a race**: two workers (queued jobs, scheduled commands, several servers) read the same oldest row before either marks it, and both process it
- **`LockForUpdate` alone makes workers wait in line**: the second worker blocks on the first one's lock until it commits, then moves on to the next row
- **`SkipLocked` gives each worker a different row at once**: "Call `SkipLocked` to omit rows locked by other transactions, which is useful when multiple workers claim jobs from a shared table". It also locks what it reads: "Both methods lock the rows for update when the query has no lock of its own"
- **Queued jobs need no claim code of their own**: on v0.7.0 the `database` queue driver claims each job with `FOR UPDATE SKIP LOCKED` "so competing workers claim distinct rows" (a comment in the source file `queue/database.go`). Write a claim like the Correct one for rows the app owns and lists itself, such as an `exports` table
- **Claim in a short transaction, work after it**: mark the row (`started_at`) and commit, then do the slow work outside the transaction, so the lock is held only for the claim
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18** (5 pending exports, a lab hook pausing each claim's `model.Update` until both workers had read): the Incorrect `Claim` gave both workers export 1. The Correct `Claim` gave them exports 1 and 2. With `LockForUpdate` and no `SkipLocked`, and a 200 ms pause inside each claim, the two claims took about 400 ms together (the second waited for the first) against about 200 ms with `SkipLocked`. With `NoWait` instead, the second claim failed at once with `could not obtain lock on row in relation "exports"` and `db.FailureOf` returned `db.LockTimeout`

## Incorrect

```go
package exports

import (
	"context"

	"go.laravel.com/date"
	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

// ❌ Two workers can read the same pending export before either marks it
func Claim(ctx context.Context) (models.Export, error) {
	export, err := model.Query[models.Export]().WhereNull("started_at").OrderBy("id").First(ctx)
	if err != nil {
		return models.Export{}, err
	}

	err = model.Update(ctx, &export, db.Values{"started_at": date.Now(ctx)})

	return export, err
}
```

## Correct

```go
package exports

import (
	"context"

	"go.laravel.com/date"
	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

// ✅ Each worker locks a pending export no other worker holds, marks it and commits.
// Call it outside any other transaction: inside one, TransactionValue is a savepoint and
// nothing commits until the caller's transaction does. db.IsNotFound(err) means nothing to claim
func Claim(ctx context.Context) (models.Export, error) {
	return db.TransactionValue(ctx, func(ctx context.Context) (models.Export, error) {
		export, err := model.Query[models.Export]().
			WhereNull("started_at").
			OrderBy("id").
			SkipLocked().
			First(ctx)
		if err != nil {
			return models.Export{}, err
		}

		err = model.Update(ctx, &export, db.Values{"started_at": date.Now(ctx)})

		return export, err
	})
}
```

## Why

- **Each row is claimed once**, and workers do not wait for each other's row locks. `SkipLocked` skips rows locked by other transactions; it does not skip other kinds of waits
- **The claim is committed before the work starts** (when `Claim` runs outside other transactions), so a slow export holds no lock. A worker that dies after claiming leaves `started_at` set. Reclaiming by `started_at` alone can hand an export to a second worker while the first is still running, so record which worker owns the claim and until when, and make the work safe to repeat
- **Use `NoWait` when the caller should give up instead of waiting** for a specific row: "`NoWait` to fail immediately when a row is locked. For that error, `db.FailureOf` returns `db.LockTimeout`"

Reference: `<docs>/queries.md` (Pessimistic locking, Skipping or failing on locked rows) · `<docs>/database.md` (Transactions, Handling errors) · source `queue/database.go` · lab tests `TestLockSkipLockedToClaimWork` · Internal: `lock-check-and-write-in-one-statement`, `lock-same-order-and-retry`
