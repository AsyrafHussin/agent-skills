---
title: Keep the Morph Type Names the PHP App Stored
impact: CRITICAL
impactDescription: Prevents polymorphic relationships that find none of the existing rows, and new rows the PHP app cannot read
tags: laravel-go, laravel-php, porting, polymorphic, morph, relationships
---

## Keep the Morph Type Names the PHP App Stored

**Impact: CRITICAL (Prevents polymorphic relationships that find none of the existing rows, and new rows the PHP app cannot read)**

## In Laravel PHP

```php
// Migration: $table->morphs('notable');
class Note extends Model
{
    public function notable(): MorphTo
    {
        return $this->morphTo();
    }
}

class Post extends Model
{
    public function notes(): MorphMany
    {
        return $this->morphMany(Note::class, 'notable');
    }
}

// No Relation::enforceMorphMap(), so notable_type holds 'App\Models\Post'
$post->notes()->create(['body' => 'Checked']);
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `$table->morphs('notable')` | `table.Morphs("notable")` (also `UUIDMorphs`, `ULIDMorphs` and the `Nullable` forms) |
| `morphTo()` | an interface field tagged `model:"morph_to"`; each parent implements the interface's unexported method |
| `morphMany(Note::class, 'notable')`, `morphOne` | `model:"morph_many,name=notable"`, `model:"morph_one,name=..."` |
| `morphToMany`, `morphedByMany` | `model:"morph_to_many,name=..."`, `model:"morphed_by_many,name=..."` |
| class name in `notable_type` (no morph map) | the model's morph name: snake case of the Go type name, or what `MorphName()` returns |
| `Relation::enforceMorphMap(['post' => Post::class])` | nothing to add when the keys are the snake-case type names; `MorphName()` for any other key |
| the morph map's list of classes | `Morphs: []any{models.Post{}, ...}` in `bootstrap/app.go`, which `morph_to` reads need |
| `$note->notable` | a type switch on the loaded interface value |

- **The default names differ**: without a morph map, PHP stores the class name, such as `App\Models\Post`. In Go, "By default, a model's morph name is its type's name in snake case", so a Go `Post` reads and writes `post`
- **A mismatch is silent**: `morph_many` and `morph_one` "read only the rows whose type column holds the parent's morph name", so every row the PHP app wrote is skipped with no error, and rows Go writes carry a name the PHP app does not know
- **Keep the stored name**: "To keep a name that rows already hold (for example, after you rename `Clip` to `Video`), give the model a `MorphName` method". Return the exact string in the PHP app's `*_type` column. If the PHP app used `enforceMorphMap` with keys such as `post`, the Go default may already match; compare them with the data
- **`morph_to` needs the list**: "If a row's type column holds a name that no model in `Morphs` uses, reading that row fails with an error"
- **Tested on go.laravel.com v0.2.0**: with a `notes` row whose `notable_type` is `App\Models\Post`, the Incorrect `PostNotes` returned 0 notes and `model.MorphName` gave `"post"`; the Correct one returned the note, and `model.CreateRelated` wrote `notable_type = App\Models\Post`. A `morph_to` read of the PHP rows was not run

## Incorrect

```go
package incorrect

import (
	"context"
	"time"

	"go.laravel.com/model"
)

// Notable is a model that notes attach to.
type Notable interface{ notable() }

type Note struct {
	ID          int64     `json:"id"`
	Body        string    `json:"body"`
	NotableType string    `json:"notable_type"`
	NotableID   int64     `json:"notable_id"`
	CreatedAt   time.Time `json:"created_at"`
	UpdatedAt   time.Time `json:"updated_at"`

	Notable Notable `json:"notable,omitzero" model:"morph_to"`
}

type Post struct {
	ID          int64      `json:"id"`
	UserID      int64      `json:"user_id"`
	Title       string     `json:"title"`
	Body        *string    `json:"body"`
	Votes       int64      `json:"votes" db:",default"`
	Status      string     `json:"status" db:",default"`
	Published   bool       `json:"published" db:",default"`
	PublishedAt *time.Time `json:"published_at"`
	CreatedAt   time.Time  `json:"created_at"`
	UpdatedAt   time.Time  `json:"updated_at"`

	Notes []Note `json:"notes,omitzero" model:"morph_many,name=notable"`
}

func (*Post) notable() {}

// ❌ With no MorphName, the relationship reads rows whose notable_type is post,
// but the PHP app stored App\Models\Post
func PostNotes(ctx context.Context, post *Post) ([]Note, error) {
	return model.Related[Note](post, "notes").OrderBy("id").Get(ctx)
}
```

## Correct

```go
package correct

import (
	"context"
	"time"

	"go.laravel.com/model"
)

// Notable is a model that notes attach to.
type Notable interface{ notable() }

type Note struct {
	ID          int64     `json:"id"`
	Body        string    `json:"body"`
	NotableType string    `json:"notable_type"`
	NotableID   int64     `json:"notable_id"`
	CreatedAt   time.Time `json:"created_at"`
	UpdatedAt   time.Time `json:"updated_at"`

	Notable Notable `json:"notable,omitzero" model:"morph_to"`
}

type Post struct {
	ID          int64      `json:"id"`
	UserID      int64      `json:"user_id"`
	Title       string     `json:"title"`
	Body        *string    `json:"body"`
	Votes       int64      `json:"votes" db:",default"`
	Status      string     `json:"status" db:",default"`
	Published   bool       `json:"published" db:",default"`
	PublishedAt *time.Time `json:"published_at"`
	CreatedAt   time.Time  `json:"created_at"`
	UpdatedAt   time.Time  `json:"updated_at"`

	Notes []Note `json:"notes,omitzero" model:"morph_many,name=notable"`
}

func (*Post) notable() {}

// PostNotes reads a post's notes in ID order
func PostNotes(ctx context.Context, post *Post) ([]Note, error) {
	return model.Related[Note](post, "notes").OrderBy("id").Get(ctx)
}

// ✅ MorphName keeps the name that the PHP app stored, since it had no morph map
func (Post) MorphName() string { return `App\Models\Post` }
```

Reference: `<docs>/model-relationships.md` (Polymorphic relationships, Declaring polymorphic relationships, Writing polymorphic relationships, Many-to-many polymorphic relationships) · Internal: `data-relationships`, `data-migrations`
