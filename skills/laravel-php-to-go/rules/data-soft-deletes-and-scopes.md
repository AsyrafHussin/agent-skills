---
title: Write Soft Deletes and Global Scopes as Explicit Scopes
impact: CRITICAL
impactDescription: Prevents real deletes of rows the PHP app only trashed, and trashed or out-of-scope rows reappearing in queries and route bindings
tags: laravel-go, laravel-php, porting, soft-deletes, global-scopes, scopes
---

## Write Soft Deletes and Global Scopes as Explicit Scopes

**Impact: CRITICAL (Prevents real deletes of rows the PHP app only trashed, and trashed or out-of-scope rows reappearing in queries and route bindings)**

## In Laravel PHP

```php
// Migration: $table->softDeletes();
class Document extends Model
{
    use SoftDeletes;
}

Route::middleware('auth')->group(function () {
    Route::get('/documents/{document}', function (Request $request, Document $document) {
        abort_unless($document->user_id === $request->user()->id, 404);

        return $document; // a trashed document is a 404 here
    });

    Route::delete('/documents/{document}', function (Request $request, Document $document) {
        abort_unless($document->user_id === $request->user()->id, 404);

        $document->delete(); // sets deleted_at

        return response()->noContent();
    });
});
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `$table->softDeletes()`, `dropSoftDeletes()` | `table.SoftDeletes()`, `DropSoftDeletes()` (the column only) |
| `use SoftDeletes` | a `DeletedAt *time.Time` field and a scope you write |
| `$document->delete()` | `model.Update(ctx, &document, db.Values{"deleted_at": date.Now(ctx)})` |
| the automatic `whereNull('deleted_at')` | `.Scope(WithoutTrashed)` on every query, route lookups included |
| `withTrashed()`, `onlyTrashed()` | leave the scope off; `.WhereNotNull("deleted_at")` |
| `restore()` | `model.Update(ctx, &document, db.Values{"deleted_at": nil})` |
| `forceDelete()` | `model.Delete` |
| a relationship that hides trashed rows | a filtered relationship: `model:"has_many,scope=WithoutTrashed"` with a method on the related model |
| `addGlobalScope`, `#[ScopedBy]`, `booted()` | no global scopes: a scope function applied where it is needed |
| `Prunable` (calls `pruning()`, then deletes each model) | a scheduled command that walks the matching rows with `LazyByID`, runs the cleanup and `model.Delete` for each one, so `Deleting` hooks and `Deleted` events run |
| `MassPrunable` (deletes in batches, 1,000 by default or the limit `prunable()` sets, until none are left, no model events) | a scheduled command that repeats: `Pluck[int64]` up to the batch size of matching IDs with `Limit`, then `Delete` on a query with the same pruning conditions inside `WhereGroup` (so an `OrWhere` among them cannot widen the delete) plus `WhereIn("id", ids)`, so a row that stopped qualifying is kept, until no IDs come back. A delete query with `Limit` returns an error in Go, and query deletes skip hooks and events |

- **`SoftDeletes` has no Go counterpart**: the docs list `SoftDeletes()` only as a column ("A nullable `deleted_at` timestamp"), and the `model` package has no soft-delete handling. A port compiles, because the column is still there, but `model.Delete` removes the row and every query and `model.FromRoute` still returns trashed rows
- **Scopes are plain functions you apply**: "Scopes let you encapsulate reusable query constraints as plain functions alongside your model and apply them with `Scope`". Nothing applies them for you, so a global scope becomes a call on every query that needs it
- **Route lookups take the scope too**: `model.FromRoute` loads by key only. To keep PHP's 404 for a trashed row, look it up through a query, which returns `404` "for records that don't match the query"
- **Events change too**: setting `deleted_at` with `model.Update` runs the `Updating` hook and the `Updated` event, not `Deleting` or `Deleted` (`data-observers-to-hooks`)
- **No equivalent**: `restoring`, `restored`, `trashed` and `forceDeleting` events, `withoutGlobalScope(...)`, and factory `trashed()`
- **Tested on go.laravel.com v0.7.0**: the owner's `DELETE` on the Incorrect route returned 204 and the row was gone; on the Correct route it returned 204 and the row stayed with `deleted_at` set, and another user's `DELETE` returned 404. Afterwards a `GET` for the trashed document returned 200 with `title: B` on the Incorrect route and 404 on the Correct one. For the `MassPrunable` port, `Delete` on a query with `Limit` returned an error that begins "db: an update or delete can't have joins, groups, an order, or a limit" and suggests a `WhereIn("id", subquery)`; the `Pluck[int64]` and `Delete` loop with a batch size of 2 removed the 4 matching rows in 2 batches and kept the other

## Incorrect

```go
package incorrect

import (
	"time"

	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

// The migration still calls table.SoftDeletes(), so the column is there
type Document struct {
	ID        int64      `json:"id"`
	UserID    int64      `json:"user_id"`
	Title     string     `json:"title"`
	CreatedAt time.Time  `json:"created_at"`
	UpdatedAt time.Time  `json:"updated_at"`
	DeletedAt *time.Time `json:"deleted_at"`
}

func Show(r *web.Request) *web.Response {
	user := r.User[models.User]()
	document, err := model.Query[Document]().WhereEq("user_id", user.ID).FromRoute(r, "document")
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(document) // ❌ a trashed document is still found
}

func Destroy(r *web.Request) *web.Response {
	user := r.User[models.User]()
	document, err := model.Query[Document]().WhereEq("user_id", user.ID).FromRoute(r, "document")
	if err != nil {
		return web.Fail(err)
	}

	if err := model.Delete(r, &document); err != nil { // ❌ DELETE FROM documents: the row is gone
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Correct

```go
package correct

import (
	"time"

	"go.laravel.com/date"
	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type Document struct {
	ID        int64      `json:"id"`
	UserID    int64      `json:"user_id"`
	Title     string     `json:"title"`
	CreatedAt time.Time  `json:"created_at"`
	UpdatedAt time.Time  `json:"updated_at"`
	DeletedAt *time.Time `json:"deleted_at"`
}

// ✅ WithoutTrashed replaces the SoftDeletes global scope; apply it to every query
func WithoutTrashed(q *model.Builder[Document]) *model.Builder[Document] {
	return q.WhereNull("deleted_at")
}

func Show(r *web.Request) *web.Response {
	user := r.User[models.User]()
	document, err := model.Query[Document]().Scope(WithoutTrashed).WhereEq("user_id", user.ID).FromRoute(r, "document")
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(document)
}

func Destroy(r *web.Request) *web.Response {
	user := r.User[models.User]()
	document, err := model.Query[Document]().Scope(WithoutTrashed).WhereEq("user_id", user.ID).FromRoute(r, "document")
	if err != nil {
		return web.Fail(err)
	}

	// ✅ Set deleted_at, as PHP's delete() did
	if err := model.Update(r, &document, db.Values{"deleted_at": date.Now(r)}); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

Both routes sit behind `auth.Authenticate{}`, and the `user_id` condition keeps each user to their own documents.

Reference: `<docs>/models.md` (Scopes, Customizing the key, Updating models, Deleting models) · `<docs>/schema.md` (Column types) · `<docs>/model-relationships.md` (Filtered relationships) · Internal: `data-queries-and-pagination`, `data-observers-to-hooks`, `async-events-and-scheduling`
