---
title: Load Every Relationship a Handler Reads with With
impact: HIGH
impactDescription: Prevents nil-pointer panics that return 500, and pages that silently show no related rows
tags: laravel-go, models, relationships, eager-loading, n-plus-one
---

## Load Every Relationship a Handler Reads with With

**Impact: HIGH (Prevents nil-pointer panics that return 500, and pages that silently show no related rows)**

## Why It Matters

- **Nothing loads a relationship for you**: a relationship is a plain struct field that only `With`, `Load` or `LoadMissing` fills. "A nil pointer or a nil slice means that the relationship wasn't loaded"
- **Two ways it fails**: "Reading through a relationship that wasn't loaded, such as `post.User.Name` after a query without `With("user")`, panics with a nil pointer dereference. Ranging over a `has_many` relationship that wasn't loaded doesn't panic, but finds no models, so a page that forgets `With("comments")` shows no comments rather than failing"
- **A loaded relationship can still be nil**: "A loaded `belongs_to` or `has_one` relationship with no related model stays nil", so check a nullable `belongs_to` before reading through it
- **Loading in a loop is the N+1 query**: one `model.Find` per row is one query per row; `With` loads each relationship for the whole list in one more query
- **Tested on go.laravel.com v0.1.0**: the Incorrect list returned `500` with the panic "invalid memory address or nil pointer dereference" from `post.User.Name`; a post loaded without `With("comments")` had a nil `Comments` slice although it had a comment; the Correct list returned the author's name and a count of 1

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
- **When only the number is needed, count instead of loading**: give the model a `CommentsCount *int` field tagged `model:"count"`, then `WithCount("comments")` fills it and leaves `Comments` nil ("A count or an aggregate fills only its own field")
- **For a model you already have**, use `model.LoadMissing`

Reference: `<docs>/model-relationships.md` (Eager loading, Counting related models, Loading into models you already have, Reading loaded relationships)
