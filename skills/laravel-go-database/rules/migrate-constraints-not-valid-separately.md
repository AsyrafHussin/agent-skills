---
title: Add Check Constraints NOT VALID, and Validate Them in a Separate Migration
impact: HIGH
impactDescription: Prevents a constraint migration that blocks every write to a large table while it checks each row
tags: laravel-go, postgresql, migrations, check-constraints, not-valid, deploy
---

## Add Check Constraints NOT VALID, and Validate Them in a Separate Migration

**Impact: HIGH (Prevents a constraint migration that blocks every write to a large table while it checks each row)**

## Why It Matters

- **A new `CHECK` constraint checks every existing row under the table's strongest lock** (foreign keys take other locks, not tested here): "A check constraint is a condition every row must meet, such as a product price that's never negative. The database refuses any insert or update that breaks the condition". `table.Check` adds it in one step, so on a large table writes wait while PostgreSQL reads all of it
- **PostgreSQL can split this in two**: `add constraint .. not valid` only records the constraint (new and changed rows are checked from then on), and `validate constraint` checks the old rows later with a lock that ordinary reads and writes do not conflict with. `table.Check(name, condition)` has no option for `not valid`, so write both with `db.Exec`
- **The two steps must commit separately**: "Laravel runs each migration and its entry in the `migrations` table in a single transaction", so in one migration the lock taken by the first step is held through the second step's scan, and nothing is gained. Two migrations give two transactions
- **Tested on go.laravel.com v0.2.0 on PostgreSQL 18** (1,000,000 posts; the Incorrect check alone took about 35 ms in one run, longer on bigger tables): each migration's transaction was kept open 500 ms after its statements, as a longer migration would be, and an insert started 100 ms in. During the Incorrect migration, and during one migration that ran both Correct steps, the insert waited until the commit (at least 300 ms in every run; about 430 to 480 ms observed). During the Correct validation migration it finished in under 50 ms (about 1 ms observed). After the first Correct migration, an insert with `votes = -1` failed with a check violation (`db.FailureOf` returned `db.CheckViolation`); with an old row that broke the rule, `validate constraint` failed with `check constraint "posts_votes_check" of relation "posts" is violated by some row` (SQLSTATE 23514) and the constraint stayed not validated

## Incorrect

```go
package migrations

import (
	"context"

	"go.laravel.com/schema"
)

// ❌ Checks all existing posts while every write to posts waits
func addPostsVotesCheck(ctx context.Context) error {
	return schema.Alter(ctx, "posts", func(table *schema.Blueprint) {
		table.Check("posts_votes_check", "votes >= 0")
	})
}
```

## Correct

```go
package migrations

import (
	"context"

	"go.laravel.com/db"
)

// ✅ First migration: new and changed rows are checked from now on; old rows are not read.
// It still needs the strong lock for a moment, so it gives up after one second of waiting
func addPostsVotesCheck(ctx context.Context) error {
	if _, err := db.Exec(ctx, "set local lock_timeout = '1s'"); err != nil {
		return err
	}
	_, err := db.Exec(ctx, "alter table posts add constraint posts_votes_check check (votes >= 0) not valid")

	return err
}
```

```go
package migrations

import (
	"context"

	"go.laravel.com/db"
)

// ✅ A later migration, in its own transaction: checks the old rows while writes continue
func validatePostsVotesCheck(ctx context.Context) error {
	_, err := db.Exec(ctx, "alter table posts validate constraint posts_votes_check")

	return err
}
```

## Why

- **Writes wait only for the short first step**; the long scan runs without blocking them. The first step still needs the strong lock and can queue behind an open transaction like any schema change
- **Bad old rows surface as a failed validation**, not a failed deploy of the whole schema change: fix the rows and run `migrate` again
- **The first step sets a lock timeout** (`migrate-set-lock-timeout`), since it still needs the strong lock for a moment. To drop the constraint later, `table.DropCheck("posts_votes_check")`

Reference: `<docs>/schema.md` (Check constraints, Changing large tables) · `<docs>/migrations.md` (Migration structure) · `<docs>/database.md` (Handling errors) · lab tests `TestMigrateConstraintsNotValidSeparately` · Internal: `migrate-set-lock-timeout`, `migrate-avoid-table-rewrites`
