---
title: Load Every Relationship a Handler Reads with With
impact: HIGH
impactDescription: Prevents nil-pointer panics that return 500, and pages that silently show no related rows
tags: laravel-go, models, relationships, eager-loading, n-plus-one
---

## Load Every Relationship a Handler Reads with With

**Impact: HIGH (Prevents nil-pointer panics that return 500, and pages that silently show no related rows)**

## Why It Matters

- **Nothing loads a relationship for you**: "A relationship field isn't a database column, so a query leaves the field empty until you ask for the relationship", with `With`, `Load` or `LoadMissing`
- **Two ways it fails**: "Reading through a relationship that wasn't loaded, such as `post.User.Name` after a query without `With("user")`, panics with a nil pointer dereference. Ranging over a `has_many` relationship that wasn't loaded doesn't panic, but finds no models, so a page that forgets `With("comments")` shows no comments rather than failing"
- **A loaded relationship can still be nil**: "A nil `post.Editor` alone can't tell you whether the post has no editor or your query didn't load the relationship", so check a nullable `belongs_to` before reading through it. When the model embeds `model.Model`, `post.RelationLoaded("editor")` tells the two cases apart
- **Loading in a loop is the N+1 query**: one `model.Find` per row is one query per row; `With` loads each relationship for the whole list in one more query
- **Tested on go.laravel.com v0.4.0**: the Incorrect list returned `500` with the panic "invalid memory address or nil pointer dereference" from `post.User.Name`; a post loaded without `With("comments")` had a nil `Comments` slice although it had a comment; the Correct list returned the author's name and a count of 1. With `model.Model` embedded, a post with no editor had `RelationLoaded("editor")` false without `With("editor")` and true with it; after its `editor_id` was set, `model.LoadMissing` left `Editor` nil and `model.Load` loaded it

## Incorrect

```go
package posts

import (
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type PostRow struct {
	ID       int64  `json:"id"`
	Title    string `json:"title"`
	Author   string `json:"author"`
	Comments int    `json:"comments"`
}

// ❌ post.User is nil (panic, 500); and without that, post.Comments would be empty for every post
func Index(r *web.Request) *web.Response {
	posts, err := model.Query[models.Post]().WhereEq("published", true).OrderByDesc("id").Get(r)
	if err != nil {
		return web.Fail(err)
	}

	rows := make([]PostRow, 0, len(posts))
	for _, post := range posts {
		rows = append(rows, PostRow{ID: post.ID, Title: post.Title, Author: post.User.Name, Comments: len(post.Comments)})
	}

	return web.JSON(rows)
}
```

## Correct

```go
package posts

import (
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type PostRow struct {
	ID       int64  `json:"id"`
	Title    string `json:"title"`
	Author   string `json:"author"`
	Comments int    `json:"comments"`
}

// ✅ Both relationships are loaded for the whole list, in one query each
func Index(r *web.Request) *web.Response {
	posts, err := model.Query[models.Post]().With("user", "comments").WhereEq("published", true).OrderByDesc("id").Get(r)
	if err != nil {
		return web.Fail(err)
	}

	rows := make([]PostRow, 0, len(posts))
	for _, post := range posts {
		row := PostRow{ID: post.ID, Title: post.Title, Comments: len(post.Comments)}
		if post.User != nil {
			row.Author = post.User.Name
		}
		rows = append(rows, row)
	}

	return web.JSON(rows)
}
```

## Why

- **The list works with at most three queries** however many posts it shows
- **When only the number is needed, count instead of loading**: give the model a `CommentsCount *int` field tagged `model:"count"`, then `WithCount("comments")` fills it and leaves `Comments` nil ("Loading a count or an aggregate doesn't load the relationship")
- **For a model you already have**, use `model.LoadMissing`. With `model.Model` embedded, it also skips a relationship that was loaded and found nothing, even after the foreign key changes; use `model.Load` to read it again

Reference: `<docs>/model-relationships.md` (Eager loading, Counting related models, Loading into models you already have, Reading loaded relationships, Checking whether a relationship is loaded) · `<docs>/upgrade.md` (Embed `model.Model` to track loaded relationships)
