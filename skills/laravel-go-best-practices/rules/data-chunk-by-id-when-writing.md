---
title: Use ChunkByID When the Loop Changes the Rows It Pages Through
impact: HIGH
impactDescription: Prevents batch jobs that silently skip rows
tags: laravel-go, models, chunk, chunkbyid, batch, jobs, commands
---

## Use ChunkByID When the Loop Changes the Rows It Pages Through

**Impact: HIGH (Prevents batch jobs that silently skip rows)**

## Why It Matters

- **`Chunk` pages with `OFFSET`**: "`Chunk` pages using the query's own `OrderBy` and `OFFSET`, which is useful for read-only passes in a custom order; avoid it when mutating or deleting rows that affect the query's filter or order"
- **What goes wrong**: a loop over drafts that publishes each one removes those rows from the filter, so the next page's `OFFSET` skips past rows that moved up. The job finishes without an error and leaves part of the work undone
- **`ChunkByID` pages by key**: it "walks the table in pages ordered by primary key, so you can safely update or delete rows while iterating"
- **Never `Get` a whole large table** in a job or command: chunk it, so memory stays bounded
- **Tested on go.laravel.com v0.1.0**: publishing 250 drafts in chunks of 100 with `Chunk` left 100 drafts unpublished; `ChunkByID` then published all of those 100

## Incorrect

```go
package jobs

import (
	"context"

	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

type PublishDrafts struct{}

// ❌ Each page removes rows from the filter, so OFFSET skips some of the rest
func (PublishDrafts) Handle(ctx context.Context) error {
	drafts := model.Query[models.Post]().WhereEq("status", "draft").OrderBy("id")
	for posts, err := range drafts.Chunk(ctx, 100) {
		if err != nil {
			return err
		}
		for i := range posts {
			if err := model.Update(ctx, &posts[i], db.Values{"status": "published", "published": true}); err != nil {
				return err
			}
		}
	}

	return nil
}
```

## Correct

```go
package jobs

import (
	"context"

	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

type PublishDrafts struct{}

// ✅ Pages continue after the last ID seen, so changed rows cannot shift the next page; the write
// repeats the draft condition, so a post withdrawn since its page was read is left alone
func (PublishDrafts) Handle(ctx context.Context) error {
	drafts := model.Query[models.Post]().WhereEq("status", "draft")
	for posts, err := range drafts.ChunkByID(ctx, 100) {
		if err != nil {
			return err
		}
		ids := make([]int64, 0, len(posts))
		for _, post := range posts {
			ids = append(ids, post.ID)
		}
		if _, err := model.Query[models.Post]().WhereIn("id", ids).WhereEq("status", "draft").
			Update(ctx, db.Values{"status": "published", "published": true}); err != nil {
			return err
		}
	}

	return nil
}
```

## Why

- **Every row that still matches when its page is read is processed once**; rows that become drafts behind the scan are picked up by the next run
- **The write repeats the condition**: a row withdrawn between the read and the write is not published. The query `Update` skips model hooks and events (`data-bulk-writes-skip-hooks`); when they must run, update each model inside a transaction that locks the page instead
- **When the whole table can change at once**, one query with no loop is simpler still: `model.Query[models.Post]().WhereEq("status", "draft").Update(ctx, db.Values{"status": "published", "published": true})`

Reference: `<docs>/models.md` (Chunking and streaming) · `<docs>/queries.md` (Chunking and streaming) · Internal: `data-bulk-writes-skip-hooks`
