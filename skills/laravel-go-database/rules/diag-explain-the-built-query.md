---
title: Read EXPLAIN (ANALYZE, BUFFERS) of the SQL the Code Builds, on Real Data Sizes
impact: HIGH
impactDescription: Prevents index decisions made from guesses, estimates or a development table with a few rows
tags: laravel-go, postgresql, explain, query-plans, diagnosing, indexes
---

## Read EXPLAIN (ANALYZE, BUFFERS) of the SQL the Code Builds, on Real Data Sizes

**Impact: HIGH (Prevents index decisions made from guesses, estimates or a development table with a few rows)**

## Why It Matters

- **Get the exact SQL from the query itself**: "To inspect the SQL and bound values a query will send to the database without running it, call `ToSQL`". Model queries have `ToSQL` too. Explain that SQL with those values, not a hand-written copy
- **`EXPLAIN` alone shows estimates; `ANALYZE` runs the query** and adds the real row counts and times, and `BUFFERS` how many blocks each node touched (`shared hit` found in PostgreSQL's shared buffers plus `read` brought into them, from the operating system's cache or the disk; a parent node's counts include its children's). Look for `Seq Scan` on a large table, `Rows Removed by Filter` far above the rows returned, and blocks touched (hit plus read) far above the rows returned at the same node (`index-composite-column-order`)
- **`ANALYZE` really runs the statement**, and the rollback undoes row changes, not every effect: a `select` that calls `nextval` (or a function that writes) still advances the sequence. Run plain `EXPLAIN` first; run `ANALYZE` on a copy of the data unless you know the statement has no such effects
- **Plans depend on table size**: on a table of 100 rows PostgreSQL read the whole table although an index fitted, so a development database says little about production. Explain on a copy with production-sized data, after `analyze`
- **Tested on go.laravel.com v0.2.0 on PostgreSQL 18**: `ToSQL` gave `select * from "posts" where "user_id" = $1` with `[42]`, and both functions ran `explain` on that SQL and its values. For `WhereRaw("attributes ?? 'color'")`, `ToSQL` gave `attributes ? 'color'`; the Incorrect function failed on it and the Correct one returned the plan. The Incorrect output had no `actual time`; the Correct one had `actual time` and `Buffers`. Explaining a `delete` with the Correct function left every row in place, but explaining `select nextval('posts_id_seq')` advanced the sequence by one. With an index on `user_id`, the same query ran as a `Seq Scan` on 100 posts and as a `Bitmap Index Scan` on `posts_user_id_index` on 200,000

## Incorrect

```go
package diagnose

import (
	"context"
	"strings"

	"go.laravel.com/db"
)

// ❌ Estimates only: no real row counts, times or buffers. And db.Select binds its SQL
// again, so a ? that ToSQL left as an operator (jsonb's ?) becomes a placeholder
func Explain(ctx context.Context, q *db.Query) (string, error) {
	sql, args, err := q.ToSQL(ctx)
	if err != nil {
		return "", err
	}

	lines, err := db.Select[string](ctx, "explain "+sql, args...)

	return strings.Join(lines, "\n"), err
}
```

## Correct

```go
package diagnose

import (
	"context"
	"errors"
	"strings"

	"go.laravel.com/db"
)

var errRollBack = errors.New("roll back the explained statement")

// ✅ Runs the query with ANALYZE and BUFFERS inside a transaction that always rolls back.
// sql is ToSQL output or SQL you wrote, never request input. It is already in PostgreSQL's
// form ($1, and ? only as an operator), so it goes through QueryContext as written
func Explain(ctx context.Context, sql string, args ...any) (string, error) {
	var plan []string
	err := db.Transaction(ctx, func(ctx context.Context) error {
		rows, err := db.From(ctx).QueryContext(ctx, "explain (analyze, buffers) "+sql, args...)
		if err != nil {
			return err
		}
		defer rows.Close()
		for rows.Next() {
			var line string
			if err := rows.Scan(&line); err != nil {
				return err
			}
			plan = append(plan, line)
		}
		if err := rows.Err(); err != nil {
			return err
		}

		return errRollBack
	})
	// Only the bare sentinel means success: a failed rollback comes back joined to it
	if err != errRollBack {
		return "", err
	}

	return strings.Join(plan, "\n"), nil
}
```

## Why

- **The plan is close to what production gets** only when the rest matches too: the same role, settings, data sizes and values, and the same server. The transaction runs on the primary even when the original read goes to a replica, and the `explain` prefix makes a separate statement with its own prepared-plan history
- **Pass it the SQL and values from `ToSQL`**, of a `db.Table` or a model query, or the SQL a query listener logged (`diag-log-slow-queries`) with values you choose. Run it from a console command or a test against a copy of production data, never with request input
- **Compare the error with the sentinel itself**: when a rollback fails, `db.Transaction` returns it joined to the function's error (`db/tx.go`), which `errors.Is(err, errRollBack)` would still accept
- **Then fix the cause**: an index (`index-foreign-key-columns`, `index-composite-column-order`), a range instead of a function on the column (`query-ranges-not-date-functions`), or less data (`query-exists-not-count`, `query-cursor-pagination-for-deep-pages`)

Reference: `<docs>/queries.md` (Debugging) · `<docs>/database.md` (Running a select query, Transactions, Using database/sql directly) · source `db/tx.go` · lab tests `TestDiagExplainTheBuiltQuery` · Internal: `diag-log-slow-queries`, `index-composite-column-order`, `index-foreign-key-columns`, `query-ranges-not-date-functions`, `query-exists-not-count`, `query-cursor-pagination-for-deep-pages`
