---
title: Port save() to model.Update or model.Create, Not model.Save
impact: CRITICAL
impactDescription: Prevents lost updates from writing every column of a stale copy, and inserts that never happen
tags: laravel-go, laravel-php, porting, save, update, create, upsert
---

## Port save() to model.Update or model.Create, Not model.Save

**Impact: CRITICAL (Prevents lost updates from writing every column of a stale copy, and inserts that never happen)**

## In Laravel PHP

```php
// UPDATE posts SET title = ?, updated_at = ? (only the dirty columns)
$post->title = $title;
$post->save();

// INSERT: save() on a new model creates it
$post = new Post(['user_id' => $user->id, 'title' => $title]);
$post->save();

$post->increment('votes');

$tag = Tag::firstOrCreate(['name' => $name]);
Flight::upsert($rows, uniqueBy: ['departure', 'destination'], update: ['price']);
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `Post::create([...])`, `new Post(...)` then `save()` | `model.Create(ctx, &post)` |
| `$post->update([...])` | `model.Update(ctx, &post, db.Values{...})` |
| set attributes, then `$post->save()` | `model.Update` with the changed columns |
| `$post->increment('votes')`, `decrement` | `model.Increment(ctx, &post, "votes", 1)`, `model.Decrement` |
| `Post::where(...)->update([...])` | `model.Query[T]()...Update(ctx, db.Values{...})` (no hooks or events, as in PHP) |
| `firstOrCreate`, `updateOrCreate`, `wasRecentlyCreated` | `model.FirstOrCreate[T]`, `model.UpdateOrCreate[T]`, which also return a `created bool` |
| `Post::insert($rows)`, `upsert` | `model.InsertMany`, `model.Upsert` (no hooks, events or IDs) |
| `$post->delete()`, `Post::destroy($ids)` | `model.Delete`, `model.Destroy[T](ctx, ids...)` |
| `$post->refresh()`, `fresh()`, `replicate()` | `model.Refresh`, `model.Fresh`, `model.Replicate` then `model.Create` |
| `saveQuietly()`, `withoutEvents()` | `event.Muted(ctx)` (hooks still run) |

- **`save()` writes the dirty columns; `model.Save` writes all of them**: "`model.Save` writes every column except `id` and `created_at`, refreshes `updated_at`, and reloads the stored row". A copy loaded before another request's change writes the old values back. "`model.Update` writes only the columns you specify along with `updated_at`"
- **`save()` inserts a new model; `model.Save` does not**: "`Save` only updates existing rows and returns an error if the model has a zero ID; use `model.Create` for new records"
- **Counters change in SQL**: "To atomically adjust a numeric counter (such as a post's vote count) without lost updates under concurrency, use `model.Increment` or `model.Decrement`"
- **`model.Update` skips unchanged values**: it compares each value with the struct, not the row, and skips the query, the `Updating` hook and the `Updated` event when nothing changed
- **No equivalent**: dirty tracking (`isDirty`, `getOriginal`, `wasChanged`), `push()`, `touch()`, `saveOrFail()`. The `model.Updated` event carries `e.Changes` instead (`data-observers-to-hooks`)
- **Tested on go.laravel.com v0.1.0**: two copies of a post were loaded, the second got `model.Increment(.., "votes", 5)`, then the first was renamed. With `model.Save` the row ended with `votes: 0`; with `model.Update` it kept `votes: 5`. `model.Save` on a new post returned `model: Save writes a Post that exists, but this one's ID is zero: insert it with model.Create` and the table stayed empty; `model.Create` inserted it

## Incorrect

```go
package incorrect

import (
	"context"

	"go.laravel.com/model"

	"app/models"
)

func Rename(ctx context.Context, post *models.Post, title string) error {
	post.Title = title

	return model.Save(ctx, post) // ❌ writes every column from this copy, an old votes value included
}

func Publish(ctx context.Context, userID int64, title string) (models.Post, error) {
	post := models.Post{UserID: userID, Title: title}

	return post, model.Save(ctx, &post) // ❌ Save never inserts: an error for a zero ID
}
```

## Correct

```go
package correct

import (
	"context"

	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

func Rename(ctx context.Context, post *models.Post, title string) error {
	return model.Update(ctx, post, db.Values{"title": title}) // ✅ writes title and updated_at only
}

func Publish(ctx context.Context, userID int64, title string) (models.Post, error) {
	post := models.Post{UserID: userID, Title: title}

	return post, model.Create(ctx, &post) // ✅ inserts and fills the ID, timestamps and defaults
}
```

Reference: `<docs>/models.md` (Creating models, Updating models, Saving every column, Incrementing a column, Finding or creating models, Which writes run hooks and events) · Internal: `data-fillable-and-defaults`, `data-observers-to-hooks`, `data-transactions`
