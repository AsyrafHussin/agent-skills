---
title: Use a Pointer for a Defaulted Column That Can Be Set to Its Zero Value
impact: HIGH
impactDescription: Prevents false, 0 and "" being silently replaced by the column's database default
tags: laravel-go, models, defaults, create, pointers
---

## Use a Pointer for a Defaulted Column That Can Be Set to Its Zero Value

**Impact: HIGH (Prevents false, 0 and "" being silently replaced by the column's database default)**

## Why It Matters

- **`db:",default"` treats the zero value as "not set"**: "When a tagged field holds its zero value, `model.Create` omits the column from the `INSERT` so the database default applies"
- **So a user's `false` becomes `true`**: on a column that defaults to `true`, a form that unticks "active" creates an active row. The same happens to `0` on a column that defaults to `1`, and `""` on a column that defaults to `'draft'`
- **The docs' fix is a pointer**: "use a pointer when you need to write a zero value to a defaulted column (for example, `Active *bool` when `active` defaults to `true`): `nil` uses the database default, while a pointer to `false` writes `false`"
- **Only on create**: `model.Save` writes every column, zero values included (`data-update-not-save`)
- **Tested on go.laravel.com v0.5.0** (PostgreSQL 18): creating a product with `Active: false` on a column that defaults to `true` stored `true`; with `Active *bool` pointing to `false` it stored `false`

## Incorrect

```go
package models

import (
	"context"
	"time"

	"go.laravel.com/model"
)

// The migration has table.Boolean("active").Default(true)
type Product struct {
	model.Model

	ID        int64     `json:"id"`
	Name      string    `json:"name"`
	Active    bool      `json:"active" db:",default"`
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}

// ❌ active=false is the zero value, so the INSERT leaves the column out and the row is active
func CreateProduct(ctx context.Context, name string, active bool) (Product, error) {
	product := Product{Name: name, Active: active}
	err := model.Create(ctx, &product)

	return product, err
}
```

## Correct

```go
package models

import (
	"context"
	"time"

	"go.laravel.com/model"
)

// The migration has table.Boolean("active").Default(true)
type Product struct {
	model.Model

	ID        int64     `json:"id"`
	Name      string    `json:"name"`
	Active    *bool     `json:"active" db:",default"`
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}

// ✅ A pointer to false writes false; nil still uses the database default
func CreateProduct(ctx context.Context, name string, active bool) (Product, error) {
	product := Product{Name: name, Active: &active}
	err := model.Create(ctx, &product)

	return product, err
}
```

`model.Create` outside a transaction can insert twice after a dropped connection; see `data-side-effects-after-commit` for rows that must exist once.

## Why

- **The stored value is the one the user chose**, including `false`, `0` and `""`
- **Keep `db:",default"` on a plain field only when its zero value never needs to be stored**, such as a status that starts as the default and later changes through `model.Update`

Reference: `<docs>/models.md` (Database defaults) · Internal: `data-update-not-save`
