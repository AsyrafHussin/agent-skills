---
title: Enforce Uniqueness With a Unique Index, Not Only a Validation Rule
impact: CRITICAL
impactDescription: Prevents duplicate accounts, subscriptions and slugs when two requests pass the same check at once
tags: laravel-go, postgresql, indexes, unique, validation, concurrency
---

## Enforce Uniqueness With a Unique Index, Not Only a Validation Rule

**Impact: CRITICAL (Prevents duplicate accounts, subscriptions and slugs when two requests pass the same check at once)**

## Why It Matters

- **`model.Unique` is a query, not a lock**: it "checks that no row of a model's table already has the submitted value". Two requests with the same email can both run that check before either inserts, and both pass
- **Only the database can refuse the second row**: "An index lets the database find rows without reading the whole table, and a unique index also refuses a second row with the same value". The docs give the same advice for `FirstOrCreate`: "Add a unique index on the lookup columns (`slug` or `email`) so concurrent requests can't insert duplicate rows"
- **Turn the violation into a validation error**: "When a write breaks a unique index (for example, a second account with the same email address), `db.IsUniqueViolation(err)` reports it". Without that check the losing request answers `500`
- **Keep `model.Unique` too**: it gives the usual error message in the common case; the index covers the race
- **Since v0.5.0 one request can also write twice**: when the connection drops while a query runs outside a transaction, Laravel runs it once more on a new connection, and "If the database commits a write before the connection drops, the retry can apply it twice. For example, to prevent duplicate orders, give each order a unique reference and enforce it with a unique index." With only the unique index the retried insert fails with the violation, so the request would answer `422` for the address it has just stored. Inside a transaction there is no retry, so the Correct handler inserts in `db.Transaction`: a drop answers `500`, and the user can submit again (measured below). A drop during the commit leaves the outcome unknown, so a transaction only stops Laravel's own retry. A write that must happen once (an order, a payment) needs a key that stays the same across attempts (a provider id, or a client idempotency key) with a unique index, written so a repeat is a no-op: `InsertOrIgnore`, or `model.FirstOrCreate` with the user in the lookup. Catching `db.IsUniqueViolation` as "already stored" works only outside a transaction (inside one, PostgreSQL aborts it), and the existing row is looked up scoped to the same user
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18**: with a query listener that held each request after its `model.Unique` query until both requests had run theirs, two concurrent requests to the Incorrect handler (a plain index on `email`) both answered `204` and left 2 rows with the same email. With the Correct migration and handler, one answered `204` and the other `422`, 1 row remained (the error came from PostgreSQL with constraint name `subscribers_email_unique`), and a later request with the same email answered `422` with the `email` error. Adding a unique index to the table that already held the 2 duplicates failed with `could not create unique index "subscribers_email_unique"` (SQLSTATE 23505). A 313-character address whose domain held 300 soft hyphens (`example.com` to DNS) passed `rule.Email` and was refused only by `rule.Max(255)`, with `422`. With a lab proxy that dropped the connection after PostgreSQL had run the insert, one request to the Incorrect handler answered `204` and left 2 rows; with the Correct migration and the handler inserting outside a transaction, the retried insert broke `subscribers_email_unique`, the request answered `422` (`That email address is already subscribed.`) and 1 row remained. With the Correct handler (the insert in `db.Transaction`), the same drop answered `500` and left no row, and submitting again answered `204` and stored 1 row; the race above still gave one `204` and one `422` in each of 5 rounds. A drop during the `commit` itself was not tested: the request then answers `500` whether or not the row was stored

## Incorrect

```go
package subscribers

import (
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type Subscribe struct {
	Email string `json:"email" transform:"lowercase"`
}

func (f *Subscribe) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Email, rule.Required, rule.Email, rule.Max(255), model.Unique[models.Subscriber]()))
}

// ❌ The subscribers table has only a plain index on email: two requests can both pass
// model.Unique and both insert
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Subscribe]()
	if err != nil {
		return web.Fail(err)
	}

	subscriber := models.Subscriber{Email: form.Email}
	if err := model.Create(r, &subscriber); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Correct

```go
package migrations

import (
	"context"

	"go.laravel.com/schema"
)

// ✅ The database refuses a second row with the same email
func createSubscribersTable(ctx context.Context) error {
	return schema.Create(ctx, "subscribers", func(table *schema.Blueprint) {
		table.ID()
		table.String("email").Unique()
		table.Timestamps()
	})
}
```

```go
package subscribers

import (
	"context"
	"errors"

	"github.com/jackc/pgx/v5/pgconn"

	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type Subscribe struct {
	Email string `json:"email" transform:"lowercase"`
}

func (f *Subscribe) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Email, rule.Required, rule.Email, rule.Max(255), model.Unique[models.Subscriber]()))
}

// ✅ model.Unique handles the common case; the unique index catches the race, and only a
// violation of that index becomes the email error. The insert runs in a transaction, so a
// dropped connection fails the request instead of running the insert a second time
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Subscribe]()
	if err != nil {
		return web.Fail(err)
	}

	subscriber := models.Subscriber{Email: form.Email}
	err = db.Transaction(r, func(ctx context.Context) error { return model.Create(ctx, &subscriber) })
	if db.IsUniqueViolation(err) && violated(err, "subscribers_email_unique") {
		return web.Invalid("email", "That email address is already subscribed.")
	}
	if err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

// violated reports whether err is PostgreSQL refusing a write because of the named constraint
func violated(err error, constraint string) bool {
	pgErr, ok := errors.AsType[*pgconn.PgError](err)

	return ok && pgErr.ConstraintName == constraint
}
```

## Why

- **Duplicates are impossible as the index compares them**, whichever code path writes the row (a handler, a job, an import). The index compares exact values, so every writer must normalize the same way (here `transform:"lowercase"`), or use a unique index on `lower(email)`
- **The user sees a validation error, not a `500`**, when they lose the race. `rule.Max(255)` matches the `String` column: `rule.Email` checks the domain as DNS spells it, which can be shorter than the text stored
- **The `422` tells the caller the address is already subscribed**: fine for an account sign-up, where users need to know. For a public newsletter form that must not reveal who subscribed, answer the same `204` for a duplicate (drop `model.Unique` and treat the violation as success), and throttle the route (`middleware.ThrottlePerMinute`), since the `api` group has no middleware by default
- **For case-insensitive values that are not normalized on write**, use a unique index on `lower(email)` (`index-expression-indexes`). Adding a unique index to a live table fails if duplicates already exist: find and merge them first

Reference: `<docs>/validation.md` (Database records) · `<docs>/schema.md` (Creating indexes) · `<docs>/database.md` (Handling errors) · `<docs>/models.md` (Finding or creating models) · lab tests `TestIndexUniqueUnderConcurrency`, `TestIndexUniqueLostConnection` · Internal: `index-expression-indexes`
