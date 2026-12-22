---
title: Index the Expression the Query Compares, Such as lower(email)
impact: HIGH
impactDescription: Prevents case-insensitive lookups that read the whole table past a unique index, and wildcard matches on login emails
tags: laravel-go, postgresql, indexes, expression-index, case-insensitive, email
---

## Index the Expression the Query Compares, Such as lower(email)

**Impact: HIGH (Prevents case-insensitive lookups that read the whole table past a unique index, and wildcard matches on login emails)**

## Why It Matters

- **An index serves the column as stored, not a function of it**: a query on `lower(email)` cannot use the index on `email`. The docs say the same of date functions: "These clauses wrap the column in a function, so the database can't use an index on it"
- **`WhereLike` with case ignored is `ilike` on PostgreSQL**: "The `like` operator ignores case on MySQL and SQLite, but not on PostgreSQL", so `WhereLike(.., false)` on a model query writes `"users"."email"::text ilike $1`, which a plain B-tree index does not serve. It is also a pattern match: `%` and `_` in the input are wildcards, so it is not an equality check
- **The schema builder's index methods take column names** (`Index(columns ...string)`): write an expression index with `db.Exec` in a migration, as the docs do for SQL one database needs: "Laravel sends the SQL you pass to `db.Exec` exactly as you wrote it". A unique expression index also stops a second account that differs only in case
- **The query must use the same expression as the index** (PostgreSQL matches the expression, not its spelling): `WhereRaw("lower(email) = lower(?)", email)` matches an index on `lower(email)`
- **Tested on go.laravel.com v0.5.0 on PostgreSQL 18** (100,000 users): the Incorrect lookup ran as a `Seq Scan` although `users_email_unique` existed, and the input `user4%`, which is no user's email, returned the user `user4@example.com`. After the Correct migration the lookup ran as an `Index Scan` on `users_email_lower_unique`, `user4%` found no user, `USER42@EXAMPLE.COM` found user 42, and inserting `User42@example.com` failed with `db.IsUniqueViolation` (with only `users_email_unique` it was accepted). `WhereContains("email", "user4%")` matched no user and `WhereContains("email", "R42@EXAMPLE")` matched one, as a `Seq Scan`

## Incorrect

```go
package accounts

import (
	"context"

	"go.laravel.com/model"

	"app/models"
)

// ❌ ilike cannot use the email index, and % or _ in the input match other emails
func FindByEmail(ctx context.Context, email string) (models.User, error) {
	return model.Query[models.User]().WhereLike("email", email, false).First(ctx)
}
```

## Correct

```go
package migrations

import (
	"context"

	"go.laravel.com/db"
)

// ✅ A unique index on lower(email): case-insensitive lookups use it, and an
// address that differs only in case is refused
func indexUsersLowerEmail(ctx context.Context) error {
	_, err := db.Exec(ctx, "create unique index users_email_lower_unique on users (lower(email))")

	return err
}
```

```go
package accounts

import (
	"context"

	"go.laravel.com/model"

	"app/models"
)

// ✅ The condition repeats the indexed expression, and the input is a bound value, not a pattern
func FindByEmail(ctx context.Context, email string) (models.User, error) {
	return model.Query[models.User]().WhereRaw("lower(email) = lower(?)", email).First(ctx)
}
```

## Why

- **The lookup can use the index** instead of reading every user
- **Case-insensitive uniqueness is enforced by the database**, including writes that skip validation
- **`WhereContains` (new in v0.4.0) is no lookup either**: it treats `%` and `_` literally, but it still finds the text anywhere in the column (`lower("users"."email") like lower($1) escape $2` with `%` around the input), and it read every user in the test. Keep it for search boxes
- **When every write lowercases the address** (for example `transform:"lowercase"` on the form field, as in laravel-go-best-practices `auth-login-email-and-throttle`), a plain `WhereEq("email", ..)` and the unique index on `email` are enough; the expression index is for data you cannot normalize. On a live table, build it with `create unique index concurrently` from a console command, as `index-online-without-transaction` shows

Reference: `<docs>/queries.md` (Comparing columns and values, Dates, Raw expressions) · `<docs>/migrations.md` (Supporting several databases) · lab tests `TestIndexExpressionIndexes` · Internal: `index-online-without-transaction`, `index-unique-under-concurrency`
