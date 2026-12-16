---
title: Know Which Writes Skip Hooks and Events
impact: HIGH
impactDescription: Prevents bulk writes that bypass the checks and side effects a model's hooks and listeners enforce
tags: laravel-go, models, hooks, events, bulk-update, upsert
---

## Know Which Writes Skip Hooks and Events

**Impact: HIGH (Prevents bulk writes that bypass the checks and side effects a model's hooks and listeners enforce)**

## Why It Matters

- **Hooks run only on model writes**: "Hooks and events run only for writes that operate on model instances. Bulk query writes, `model.Upsert`, and `model.InsertMany` modify rows directly in SQL without hydrating models, so they skip both"
- **So a rule kept in a hook is not a rule for every write**: an `Updating` hook that refuses changes to a locked product, or a listener on `Updated` that clears a cache, does not run for `model.Query[T]().Where(..).Update(..)`. Query deletes are the same: "Like query updates, query deletes skip hooks and events"
- **Model writes run them**: `model.Update`, `model.Save`, `model.Increment` and `model.Decrement` run `Updating` and `Updated`; `model.Destroy` "loads and deletes the matching rows in one transaction" and runs each model's `Deleting` hook and `Deleted` event
- **Tested on go.laravel.com v0.4.0** (PostgreSQL 18): a query `Update` renamed a locked product whose `Updating` hook refuses the change; `model.Update` on the same product returned the hook's error. With no test transaction, while another transaction held the product from the same `LockForUpdate().FindMany` read for 1.5 seconds, the Correct `RenameProducts` waited 1.5 seconds and finished only after that transaction committed; the same read without the lock returned in about 6 milliseconds. MySQL and MariaDB rest on the docs

## Incorrect

```go
package models

import (
	"context"
	"errors"
	"time"

	"go.laravel.com/db"
	"go.laravel.com/model"
)

var ErrLocked = errors.New("the product is locked")

type Product struct {
	model.Model

	ID        int64     `json:"id"`
	Name      string    `json:"name"`
	Locked    bool      `json:"locked" db:",default"`
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}

func (p *Product) Updating(ctx context.Context, values db.Values) error {
	if p.Locked {
		return ErrLocked
	}
	return nil
}

// ❌ One UPDATE statement: the Updating hook never runs, so locked products are renamed too
func RenameProducts(ctx context.Context, ids []int64, name string) error {
	_, err := model.Query[Product]().WhereIn("id", ids).Update(ctx, db.Values{"name": name})

	return err
}
```

## Correct

```go
package models

import (
	"context"
	"errors"
	"time"

	"go.laravel.com/db"
	"go.laravel.com/model"
)

var ErrLocked = errors.New("the product is locked")

type Product struct {
	model.Model

	ID        int64     `json:"id"`
	Name      string    `json:"name"`
	Locked    bool      `json:"locked" db:",default"`
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}

func (p *Product) Updating(ctx context.Context, values db.Values) error {
	if p.Locked {
		return ErrLocked
	}
	return nil
}

// ✅ Each product is read under the transaction's lock (row locks on MySQL, MariaDB and
// PostgreSQL; SQLite allows one writer at a time) and updated as a model, so its hook runs on
// the current row; the transaction undoes every rename when one product refuses
func RenameProducts(ctx context.Context, ids []int64, name string) error {
	return db.Transaction(ctx, func(ctx context.Context) error {
		products, err := model.Query[Product]().LockForUpdate().FindMany(ctx, ids)
		if err != nil {
			return err
		}
		for i := range products {
			if err := model.Update(ctx, &products[i], db.Values{"name": name}); err != nil {
				return err
			}
		}

		return nil
	})
}
```

## Why

- **The model's own rules hold for every write that goes through it**
- **A bulk write is still right when no hook or listener must run**, such as a nightly cleanup. Then put the condition in the query itself (`WhereEq("locked", false)`), because nothing else checks it

Reference: `<docs>/models.md` (Hooks, Events, Which writes run hooks and events, Updating many rows, Deleting models)
