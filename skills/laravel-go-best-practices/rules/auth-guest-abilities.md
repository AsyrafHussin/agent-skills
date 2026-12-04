---
title: Use auth.GuestAbility for Policies Guests Can Pass
impact: HIGH
impactDescription: Prevents public pages that return 403 to guests, and nil-pointer panics from reading a guest's user
tags: laravel-go, authorization, policies, guests, guestability, nil-pointer
---

## Use auth.GuestAbility for Policies Guests Can Pass

**Impact: HIGH (Prevents public pages that return 403 to guests, and nil-pointer panics from reading a guest's user)**

## Why It Matters

- **A plain ability never sees guests**: "By default, Laravel denies guests an `auth.Ability` without running it, so the ability always receives a user. To decide for guests yourself, return an `auth.GuestAbility` instead, which receives `nil` for a visitor who isn't logged in"
- **So a policy that opens published posts to everyone, written as an `auth.Ability`, never opens them to guests**: "A guest gets a `403` from `auth.Authorize` and `false` from `auth.Can`, unless the ability is a `GuestAbility`"
- **The other mistake panics**: on a route guests can reach, `models.CurrentUser(r)` is nil, so `models.CurrentUser(r).ID` in the handler (or `user.ID` in a `GuestAbility` that does not check for nil first) dereferences nil and answers `500`
- **Tested on go.laravel.com v0.2.0**: a guest got `403` on a published post with `auth.Ability`, and `200` with `auth.GuestAbility`; the same guest still got `403` on a draft; reading `models.CurrentUser(r).ID` for a guest returned `500` with a nil pointer panic

## Incorrect

```go
package publicposts

import (
	"context"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

// ❌ Guests are denied before this runs, so published posts are not public
func ViewPost(post *models.Post) auth.Ability[models.User] {
	return func(_ context.Context, user *models.User) error {
		return auth.Allow(post.Published || user.ID == post.UserID)
	}
}

type PostView struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}

func Show(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	return web.JSON(PostView{ID: post.ID, Title: post.Title})
}
```

## Correct

```go
package publicposts

import (
	"context"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

// ✅ Guests reach the ability as nil; published posts are open to everyone, drafts to their owner
func ViewPost(post *models.Post) auth.GuestAbility[models.User] {
	return func(_ context.Context, user *models.User) error {
		return auth.Allow(post.Published || user != nil && user.ID == post.UserID)
	}
}

type PostView struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}

func Show(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	return web.JSON(PostView{ID: post.ID, Title: post.Title})
}
```

## Why

- **The policy matches the page**: guests are handled in one place, on purpose
- **Every `user` in a `GuestAbility` is checked for nil before use**, and handlers on guest-reachable routes check `models.CurrentUser(r)` for nil too
- **Wrappers differ**: "An `auth.GuestAbility` needs a wrapper of its own that checks for `nil` first"

Reference: `<docs>/authorization.md` (Writing policies, Guests, Checking abilities) · Internal: `auth-scope-nested-routes`
