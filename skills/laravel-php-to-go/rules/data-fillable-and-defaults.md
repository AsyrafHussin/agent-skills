---
title: Replace $fillable With Form Structs, and Write false to Defaulted Columns Through Pointers
impact: CRITICAL
impactDescription: Prevents clients setting columns that $fillable kept out, and an explicit false or 0 being stored as the column default
tags: laravel-go, laravel-php, porting, mass-assignment, fillable, defaults
---

## Replace $fillable With Form Structs, and Write false to Defaulted Columns Through Pointers

**Impact: CRITICAL (Prevents clients setting columns that $fillable kept out, and an explicit false or 0 being stored as the column default)**

## In Laravel PHP

```php
// Migration: $table->boolean('locked')->default(false); $table->boolean('active')->default(true);
class Product extends Model
{
    protected $fillable = ['name', 'active'];
}

class StoreProductRequest extends FormRequest
{
    public function authorize(): bool
    {
        return $this->user()->is_admin;
    }

    public function rules(): array
    {
        return ['name' => ['required', 'max:255'], 'active' => ['boolean']];
    }
}

public function store(StoreProductRequest $request)
{
    // {"name": "Old lamp", "active": false, "locked": true} stores active = false, locked = false
    return Product::create($request->all());
}
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `$fillable`, `$guarded` | a form struct holding only the fields a client may send, copied into the model |
| `Model::create($request->validated())` | `r.Validate[StoreProduct]()`, then `model.Create` with a model built from the form |
| a column default in the migration | the same default, plus `db:",default"` on the field |
| `$attributes = ['status' => 'draft']` | a database default, or a `Creating` hook that sets the field |
| writing `false`, `0` or `''` to a defaulted column | a pointer field: `nil` uses the default, a pointer to `false` writes `false` |
| `$request->only([...])` into `update()` | `validation.Sometimes[T]` fields passed in `db.Values` (`http-form-requests`) |

- **There is no mass-assignment guard**: `r.Bind` and `r.Validate` fill the exported fields they can reach by their `json` name, so a column field with a normal `json` tag, such as `is_admin` or `locked`, comes from the client. Fields tagged `json:"-"` are skipped, and a shallower field hides an embedded one with the same name. "Never validate request input directly into a model struct, as that would allow clients to populate sensitive columns such as `votes` or `is_admin`". The form struct is your `$fillable`
- **`db:",default"` cannot tell false from missing**: with the tag, `model.Create` leaves a zero field out of the `INSERT`, so the database default is stored. "Because Go cannot distinguish an explicit zero value from an omitted field, use a pointer when you need to write a zero value to a defaulted column". A PHP `create(['active' => false])` ported to a plain `bool` with the tag stores `true`
- **Without the tag, the zero value is written**: a `status` column with default `'draft'` gets `""`. Tag every column that has a default and that the code may leave unset
- **No equivalent**: `$fillable`, `$guarded`, `MassAssignmentException`, `$attributes`, `fill()`, `forceFill()`, `unguard()`
- **Tested on go.laravel.com v0.3.0**: posting `{"name":"Old lamp","active":false,"locked":true}` as an admin to the Incorrect handler stored `active: true, locked: true`. The Correct handler stored `active: false, locked: false`, stored `active: true` when the body left `active` out, and returned 403 for a user who is not an admin

## Incorrect

```go
package incorrect

import (
	"context"
	"time"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type Product struct {
	ID        int64     `json:"id"`
	Name      string    `json:"name"`
	Stock     int64     `json:"stock" db:",default"`
	Locked    bool      `json:"locked" db:",default"`
	Active    bool      `json:"active" db:",default"` // ❌ false is the zero value, so the default (true) is written
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}

// ManageProducts lets admins change the catalogue.
func ManageProducts(_ context.Context, user *models.User) error {
	return auth.Allow(user.IsAdmin)
}

func Store(r *web.Request) *web.Response {
	if err := auth.Authorize(r, ManageProducts); err != nil {
		return web.Fail(err)
	}

	// ❌ No $fillable in Go: binding into the model takes every field the client sends, locked included
	product, err := r.Bind[Product]()
	if err != nil {
		return web.Fail(err)
	}

	if err := model.Create(r, &product); err != nil {
		return web.Fail(err)
	}

	return web.JSON(product)
}
```

## Correct

```go
package correct

import (
	"context"
	"time"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type Product struct {
	ID        int64     `json:"id"`
	Name      string    `json:"name"`
	Stock     int64     `json:"stock" db:",default"`
	Locked    bool      `json:"locked" db:",default"`
	Active    *bool     `json:"active" db:",default"` // ✅ nil uses the default, a pointer to false writes false
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}

// ✅ The form struct plays the part of $fillable: only these fields come from the client
type StoreProduct struct {
	Name   string `json:"name"`
	Active *bool  `json:"active"`
}

func (f *StoreProduct) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Name, rule.Required, rule.Max(255)))
}

// ManageProducts lets admins change the catalogue.
func ManageProducts(_ context.Context, user *models.User) error {
	return auth.Allow(user.IsAdmin)
}

func Store(r *web.Request) *web.Response {
	if err := auth.Authorize(r, ManageProducts); err != nil {
		return web.Fail(err)
	}

	form, err := r.Validate[StoreProduct]()
	if err != nil {
		return web.Fail(err)
	}

	product := Product{Name: form.Name, Active: form.Active}
	if err := model.Create(r, &product); err != nil {
		return web.Fail(err)
	}

	return web.JSON(product)
}
```

Reference: `<docs>/models.md` (Database defaults, Taking values from a form, Updating only the fields a request sends) · Internal: `data-models`, `data-writes`, `http-form-requests`
