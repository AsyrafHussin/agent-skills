---
title: Find a Nested Route's Child Through Its Parent, Then Authorize It
impact: CRITICAL
impactDescription: Prevents /users/{user}/posts/{post} from serving another user's post with 200
tags: laravel-go, authorization, nested-routes, fromroute, related, policies
---

## Find a Nested Route's Child Through Its Parent, Then Authorize It

**Impact: CRITICAL (Prevents /users/{user}/posts/{post} from serving another user's post with 200)**

## Why It Matters

- **`model.FromRoute` reads one parameter**: `model.FromRoute[models.Post](r, "post")` finds the post by its ID alone. The `{user}` in the same URL is not checked, so `/users/1/posts/<user 2's post>` returns user 2's post. Registering the routes under a prefix (`route.Prefix("/users/{user}")`) does not scope anything either
- **The docs' fix**: "In a nested route like `/users/{user}/posts/{post}`, find the post through its user, so one user's post never shows under another user's URL". "For nested routes such as `/users/{user}/posts/{post}`, resolve the child through the parent's relationship. A request for another user's post returns `404`". "This works across `belongs_to_many` relationships too (for example, `/teams/{team}/members/{user}`), matching only members of that team"
- **Scoping is not authorization**: it proves the post belongs to the user in the URL, not that the current visitor may see it. Check the policy too
- **Tested on go.laravel.com v0.5.0**: `/users/{alice}/posts/{bob's post}` returned `200` with Bob's post through `model.FromRoute[models.Post]`, and `404` through `model.Related[models.Post](&user, "posts").FromRoute`; Bob's own URL still returned `200`, and Bob's draft returned `403` to Alice through the policy

## Incorrect

```go
package userposts

import (
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type PostView struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}

// ❌ The {user} is loaded but never used to find the post: any post shows under any user
func Show(r *web.Request) *web.Response {
	if _, err := model.FromRoute[models.User](r, "user"); err != nil {
		return web.Fail(err)
	}
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(PostView{ID: post.ID, Title: post.Title})
}
```

## Correct

```go
package userposts

import (
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type PostView struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}

// ✅ The post is found through its user (404 otherwise), then the policy decides who may see it
func Show(r *web.Request) *web.Response {
	user, err := model.FromRoute[models.User](r, "user")
	if err != nil {
		return web.Fail(err)
	}
	post, err := model.Related[models.Post](&user, "posts").FromRoute(r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	return web.JSON(PostView{ID: post.ID, Title: post.Title})
}
```

`models.User` needs the relationship field `Posts []Post` with the tag `model:"has_many"`, and `models.ViewPost` is the app's copy of the `ViewPost` policy from `auth-guest-abilities`.

## Why

- **A URL can only reach the records under its parent**, and the policy still decides who sees them
- **Review rule**: every handler on a route with two or more model parameters finds the later ones through the earlier ones

Reference: `<docs>/routing.md` (Models in route parameters, Nested resources) · `<docs>/models.md` (Finding a model from a route, Nested models) · Internal: `auth-guest-abilities`, `data-group-or-conditions`
