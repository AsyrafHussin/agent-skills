---
title: Run Tools in Parallel Only When They Only Read
impact: HIGH
impactDescription: Prevents lost writes and out-of-order side effects when one step asks for several tool calls
tags: laravel-go, ai, tools, concurrency, tool-concurrency
---

## Run Tools in Parallel Only When They Only Read

**Impact: HIGH (Prevents lost writes and out-of-order side effects when one step asks for several tool calls)**

## Why It Matters

- **`ToolConcurrency(n)` applies to every tool on the agent**: one step can ask for two calls of the same writing tool, and with `n > 1` both run at once, in no set order
- **The default is one call at a time**: "By default, Laravel executes tool calls sequentially (`ToolConcurrency(1)`), which keeps database transactions and ordered side effects predictable. When an agent exposes independent read-only tools and you want parallel execution within a step, set `.ToolConcurrency(n)`"
- **Read, change, write loses data**: two calls that each load a note and save it with a line added both read the old body; the second save drops the first line
- **Make the write itself safe too**: one `UPDATE` that changes the row in the database (`body || ?`) holds up even when two requests run the tool at the same moment, which the agent's setting cannot prevent. Atomic is not exactly-once: if the connection drops after the commit, Laravel reruns the statement outside a transaction and the line is added twice (`laravel-go-best-practices`, `data-side-effects-after-commit`)
- **Tested on go.laravel.com v0.5.0** (`TestToolsConcurrencyForReadsOnly`): with `ToolConcurrency(4)` both `append_to_note` calls of one step were in flight at the same time; with the default they ran one after the other, in the order the model asked, and the note ended `milk\neggs\nbread`

## Incorrect

```go
package notebook

import (
	"context"
	"errors"

	"go.laravel.com/ai"
	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

type AppendInput struct {
	NoteID int64  `json:"note_id" ai:"min=1"`
	Text   string `json:"text" ai:"min_len=1,max_len=500"`
}

// Reads the note, then writes it back with the text added
var AppendToNote = ai.Function("append_to_note", "Add a line to one of the user's notes.",
	func(ctx context.Context, in AppendInput) (string, error) {
		user := models.CurrentUser(ctx)
		if user == nil {
			return "", errors.New("sign in required")
		}
		note, err := model.Query[models.Note]().
			WhereEq("id", in.NoteID).
			WhereEq("user_id", user.ID).
			First(ctx)
		if err != nil {
			return "", errors.New("note not found")
		}
		if err := model.Update(ctx, &note, db.Values{"body": note.Body + "\n" + in.Text}); err != nil {
			return "", errors.New("the note could not be saved")
		}

		return "Added.", nil
	},
)

// ❌ Two append_to_note calls in one step run at the same time and both read the old body
var Notebook = ai.Agent("notebook").
	Instructions("Help the user keep their notes up to date.").
	Tools(AppendToNote).
	ToolConcurrency(4)
```

## Correct

```go
package notebook

import (
	"context"
	"errors"

	"go.laravel.com/ai"
	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

type AppendInput struct {
	NoteID int64  `json:"note_id" ai:"min=1"`
	Text   string `json:"text" ai:"min_len=1,max_len=500"`
}

// One UPDATE adds the text in the database, so no write is lost to another one
var AppendToNote = ai.Function("append_to_note", "Add a line to one of the user's notes.",
	func(ctx context.Context, in AppendInput) (string, error) {
		user := models.CurrentUser(ctx)
		if user == nil {
			return "", errors.New("sign in required")
		}
		updated, err := model.Query[models.Note]().
			WhereEq("id", in.NoteID).
			WhereEq("user_id", user.ID).
			Update(ctx, db.Values{"body": db.Raw("body || ?", "\n"+in.Text)})
		if err != nil {
			return "", errors.New("the note could not be saved")
		}
		if updated == 0 {
			return "", errors.New("note not found")
		}

		return "Added.", nil
	},
)

// ✅ The default runs one tool call at a time, in the order the model asked
var Notebook = ai.Agent("notebook").
	Instructions("Help the user keep their notes up to date.").
	Tools(AppendToNote)
```

The query `Update` skips model hooks and events, which this table does not use (see `laravel-go-best-practices`, `data-bulk-writes-skip-hooks`).

## Why

- **Parallel calls save seconds, lost writes cost data**: keep `ToolConcurrency(n)` for agents whose tools all read (searches, lookups)
- **Order matters to the model**: it asked for the calls in an order, and sequential runs keep it

Reference: `<docs>/ai.md` (Concurrency and errors) · Internal: `tools-approve-side-effects`
