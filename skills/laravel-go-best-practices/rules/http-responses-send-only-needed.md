---
title: Send Response Structs, Not Models, in Props and JSON
impact: HIGH
impactDescription: Prevents every column of a model, and of its loaded relationships, reaching the browser
tags: laravel-go, inertia, props, json, serialization, data-exposure
---

## Send Response Structs, Not Models, in Props and JSON

**Impact: HIGH (Prevents every column of a model, and of its loaded relationships, reaching the browser)**

## Why It Matters

- **A model is sent as its JSON**: "Models serialize directly to JSON when returned from `web.JSON` or passed as Inertia props using standard `json` struct tags". Every field without `json:"-"` is sent, and so is every relationship you loaded with `With`
- **Props are public**: "Every prop is sent to the browser and visible to anyone inspecting the page. Send only what the page needs, and leave a struct's private fields out of its JSON with `json:"-"`"
- **`json:"-"` is a blocklist**: a column added next month (an admin flag, a Stripe ID, a 2FA secret) is sent by every page that passes the model until someone remembers to tag it. A response struct is an allow-list: a new column is not sent until a page asks for it
- **Relationships multiply it**: `"post": post` loaded `With("user")` sends the author's email and flags to every visitor of the post
- **Tested on go.laravel.com v0.1.0**: a post page that passed the post loaded `With("user")` sent `post.user.email` and `post.user.is_admin` to a guest; with a response struct only the author's name was sent

## Incorrect

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/inertia"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

// ❌ Every post column, and the author's email and is_admin, go to every visitor
func Show(r *web.Request) *web.Response {
	post, err := model.Query[models.Post]().With("user").FromRoute(r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	return inertia.Render("Posts/Show", inertia.Props{"post": post})
}
```

## Correct

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/inertia"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type PostPage struct {
	ID     int64   `json:"id"`
	Title  string  `json:"title"`
	Body   *string `json:"body"`
	Author string  `json:"author"`
}

// ✅ The page gets the four fields it shows, whatever columns the tables gain later
func Show(r *web.Request) *web.Response {
	post, err := model.Query[models.Post]().With("user").FromRoute(r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	page := PostPage{ID: post.ID, Title: post.Title, Body: post.Body}
	if post.User != nil {
		page.Author = post.User.Name
	}

	return inertia.Render("Posts/Show", inertia.Props{"post": page})
}
```

## Why

- **The page contract is explicit**: the struct lists what the browser may see, and a review of the struct is a review of what leaks
- **Keep `json:"-"` on secret fields as well**, for the places that still send a model
- **Paginators**: `Map` turns a paginator of models into a paginator of response structs (`data-pagination-keep-filters`)
- **Shared props** follow the same rule (`http-inertia-shared-props`)

Reference: `<docs>/inertia.md` (Props, Shared data) · `<docs>/models.md` (Serializing models) · `<docs>/model-relationships.md` (Serializing relationships) · Internal: `http-inertia-shared-props`, `data-pagination-keep-filters`
