---
title: Insert Many Rows With InsertMany or Upsert, Not One Create per Row
impact: HIGH
impactDescription: Prevents imports that send one statement and one round trip per row
tags: laravel-go, postgresql, queries, bulk-insert, upsert, imports
---

## Insert Many Rows With InsertMany or Upsert, Not One Create per Row

**Impact: HIGH (Prevents imports that send one statement and one round trip per row)**

## Why It Matters

- **`model.Create` in a loop runs one `insert` per row**, each a round trip to the database, plus the model's hooks
- **`model.InsertMany` writes many rows per statement**: "For bulk imports or seeders inserting thousands of rows, use `model.InsertMany` instead. It executes multi-row `INSERT` statements without reading generated keys back, and skips hooks and events". Its source comment (`model/write.go`) adds that it sets unset timestamps to the current time and keeps each statement to at most 30,000 bound parameters
- **A raw multi-row insert must stay within the parameter limit itself**: "Each column of each row is a parameter, and PostgreSQL and MySQL allow 65,535 parameters in one query", so split the rows into chunks of at most 65,535 ÷ (columns per row) rows; the docs' example uses `slices.Chunk(rows, 1000)`, which fits rows of up to 65 columns
- **When existing rows should be updated, use `Upsert`**, which "inserts rows that don't exist yet and updates matching rows that already do"; "The identifying columns must have a unique index". Unlike `InsertMany`, `model.Upsert` (still on v0.7.0) sends all the rows it gets in one statement, so split them yourself, sized by the columns each row binds. Two rows with the same key in one statement fail (`ON CONFLICT DO UPDATE command cannot affect row a second time`), so normalize and deduplicate first. With no update columns, `Upsert` rewrites every column except the key, `id` and `created_at`, so a rerun refreshes `updated_at`; when existing rows must stay untouched, insert with `db.Table(..).InsertOrIgnore` instead ("`InsertOrIgnore` may also hide errors other than duplicates", such as a string MySQL shortens, so keep `Insert` where invalid data must fail)
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18**: importing 5,000 subscribers, the Incorrect loop sent 5,000 `insert` statements and the Correct import 1; 30,000 took 2. Running the Correct import twice left 5,000 rows, and `Taylor@Example.com ` with `taylor@example.com` gave one row. One `model.Upsert` call whose rows held the same email twice failed with `ON CONFLICT DO UPDATE command cannot affect row a second time`. One `model.Upsert` call with 30,000 subscribers (3 columns each) failed with `extended protocol limited to 65535 parameters`, and so did one `db.Table("subscribers").Insert` of 20,000 rows with 4 columns; `model.InsertMany` with 30,000 subscribers sent 3 statements and set `created_at` on every row

## Incorrect

```go
package imports

import (
	"context"

	"go.laravel.com/model"

	"app/models"
)

// ❌ One insert statement, and one round trip, per email
func Subscribers(ctx context.Context, emails []string) error {
	for _, email := range emails {
		subscriber := models.Subscriber{Email: email}
		if err := model.Create(ctx, &subscriber); err != nil {
			return err
		}
	}

	return nil
}
```

## Correct

```go
package imports

import (
	"context"
	"slices"
	"strings"

	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

// boundColumns is what each subscriber binds: email, created_at and updated_at
const boundColumns = 3

// ✅ Emails are normalized and deduplicated first (one statement cannot update the same row
// twice), then upserted in batches of at most 65,535 bound parameters, in one transaction
func Subscribers(ctx context.Context, emails []string) error {
	seen := make(map[string]bool, len(emails))
	subscribers := make([]models.Subscriber, 0, len(emails))
	for _, email := range emails {
		email = strings.ToLower(strings.TrimSpace(email))
		if email == "" || seen[email] {
			continue
		}
		seen[email] = true
		subscribers = append(subscribers, models.Subscriber{Email: email})
	}

	return db.Transaction(ctx, func(ctx context.Context) error {
		for batch := range slices.Chunk(subscribers, 65535/boundColumns) {
			if _, err := model.Upsert(ctx, batch, []string{"email"}); err != nil {
				return err
			}
		}

		return nil
	})
}
```

## Why

- **The import costs one statement per 21,845 rows instead of one per row**, and either all of it commits or none of it
- **Hooks and events do not run** for `InsertMany` and `Upsert` (laravel-go-best-practices `data-bulk-writes-skip-hooks`): when they must, keep `model.CreateMany`, which runs them in one transaction
- **Use `model.InsertMany` when every row is new** and a duplicate should fail the import
- **On MySQL and MariaDB (from the docs, not tested here)**: since v0.6.0, "If a row passed to `Upsert` conflicts with an existing row on a unique index other than the columns you named, the upsert now fails with a unique violation. Earlier versions updated the other row"

Reference: `<docs>/models.md` (Creating many models, Upserts, Which writes run hooks and events) · `<docs>/queries.md` (Inserts, Upserts) · `<docs>/database.md` (Inserting many rows) · `<docs>/upgrade.md` (v0.6.0) · source `model/write.go` · lab tests `TestQueryBulkInsertsInOneStatement` · Internal: `index-unique-under-concurrency`
