---
title: Limit Similarity Search to the User's Rows Before Ranking
impact: CRITICAL
impactDescription: Prevents one user's documents from answering another user's questions
tags: laravel-go, ai, rag, embeddings, pgvector, authorization
---

## Limit Similarity Search to the User's Rows Before Ranking

**Impact: CRITICAL (Prevents one user's documents from answering another user's questions)**

## Why It Matters

- **The built-in tool searches the whole table**: `ai.SimilaritySearch[T](table, column)` ranks every row, and "Use `.Query(...)` to restrict which records the agent may read". Its callback receives only the `*db.Query`, with no context (`ai/tool_similarity.go`), so a package-level agent cannot add the signed-in user there
- **The closest match may be someone else's**: a question about my blood test results ranks another user's medical note first
- **Whole rows go to the model**: "the tool returns matching records to the agent with the vector column stripped from JSON". Every other column (`user_id`, private fields) is sent
- **`ai.SimilaritySearchUsing` gets `ctx`**: read the user from it, filter by `user_id` in the same query as the vector condition, and select only the columns the model needs. Passing the question as a string embeds it with the query hint and the cache
- **Tested on go.laravel.com v0.5.0 with pgvector** (`TestRagScopeSearchToTheUser`): Alice asked a question whose closest note was Bob's; the Incorrect tool sent Bob's whole row (with `user_id`, without the vector) to the model. The Correct tool returned none of Bob's notes, returned Alice's note with only `title` and `body`, and embedded the question with the query purpose

## Incorrect

```go
package notesbot

import (
	"go.laravel.com/ai"

	"app/models"
)

// ❌ Searches every user's notes, and returns whole rows (user_id included) to the model
var NotesBot = ai.Agent("notes").
	Instructions("Answer the user's questions from their notes.").
	Tools(
		ai.SimilaritySearch[models.Note]("notes", "embedding").
			MinSimilarity(0.5).
			Limit(5).
			Description("Search the user's notes."),
	)
```

## Correct

```go
package notesbot

import (
	"context"
	"errors"

	"go.laravel.com/ai"
	"go.laravel.com/db"

	"app/models"
)

type NoteHit struct {
	Title string `json:"title"`
	Body  string `json:"body"`
}

// ✅ The callback gets ctx, so the query is limited to the signed-in user before ranking,
// and only the columns the model needs are selected
var SearchNotes = ai.SimilaritySearchUsing("search_notes", "Search the user's notes.",
	func(ctx context.Context, query string) ([]NoteHit, error) {
		user := models.CurrentUser(ctx)
		if user == nil {
			return nil, errors.New("sign in required")
		}
		return db.Table("notes").
			Select("title", "body").
			WhereEq("user_id", user.ID).
			WhereVectorSimilarTo("embedding", query, 0.5).
			Limit(5).
			Get[NoteHit](ctx)
	},
)

var NotesBot = ai.Agent("notes").
	Instructions("Answer the user's questions from their notes.").
	Tools(SearchNotes)
```

Building the agent per request (`func NotesBotFor(userID int64) ai.Definition[string]`, with `.Query(func(q *db.Query) *db.Query { return q.WhereEq("user_id", userID) })`) also works; the callback above keeps one shared agent.

## Why

- **Filter, then rank**: the `user_id` condition and the similarity threshold run in one query, so no other user's row is ever a candidate
- **Fewer columns, fewer leaks**: the model sees what it needs to answer

Reference: `<docs>/ai.md` (Similarity search tool, Querying embeddings) · Internal: `tools-scope-ids-to-the-user`, `rag-dimensions-match-the-column`
