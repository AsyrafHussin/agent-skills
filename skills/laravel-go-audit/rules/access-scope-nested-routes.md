---
title: On Nested Routes, Check That the Child Was Found Through the Authorized Parent
impact: CRITICAL
impactDescription: Finds routes where authorizing the parent in the URL lets a user act on any child record
tags: laravel-go, audit, authorization, nested-routes, related, fromroute
---

## On Nested Routes, Check That the Child Was Found Through the Authorized Parent

**Impact: CRITICAL (Finds routes where authorizing the parent in the URL lets a user act on any child record)**

## Why It Matters

- **Risk**: On `/posts/{post}/comments/{comment}` a handler often authorizes the post (the user owns it) and then finds the comment with `model.FromRoute[models.Comment](r, "comment")`, which looks the comment up by its ID alone. The user puts their own post in the URL and any other post's comment ID after it. The docs' rule: "In a nested route like `/users/{user}/posts/{post}`, find the post through its user, so one user's post never shows under another user's URL"
- **Impact**: A user deletes or edits records under other users' parents: comments, invoice lines, team members
- **How to find it**:
  - `laravel route:list --json`: routes whose `uri` has two or more parameters. `jq -r '.[] | select(.uri | test("[{].*[{]")) | "\(.methods|join("|")) \(.uri) \(.handler)"'`
  - In each handler, every parameter after the first must be found through the one before it: `model.Related[models.Comment](&post, "comments").FromRoute(r, "comment")`, or a query with the parent's key (`WhereEq("post_id", post.ID)`). Two `model.FromRoute` calls in one handler is a candidate, not yet a finding: report it only when nothing compares the child with the parent (such as `comment.PostID != post.ID`) and a test shows the cross-parent request succeeds. `grep -rn 'FromRoute\[' handlers/ routes/` lists them by file. Since v0.4.0 the parameter name may be left out (`model.FromRoute[models.Comment](r)` reads `{comment}`), but the lookup is the same: by the child's own key, not through the parent
- **Tested on go.laravel.com v0.5.0**: with the Incorrect handler, Alice sent `DELETE /posts/{her post}/comments/{a comment on Bob's post}` and got `204`, and the comment was deleted. With the Correct handler the same request returned `404` and the comment stayed; through Bob's post in the URL it returned `403`; a comment on her own post returned `204` and was deleted

## Incorrect

```go
package comments

import (
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

// ❌ The post is authorized, but the comment is found by its own ID: any comment on any post
func Destroy(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.UpdatePost(&post)); err != nil {
		return web.Fail(err)
	}
	comment, err := model.FromRoute[models.Comment](r, "comment")
	if err != nil {
		return web.Fail(err)
	}
	if err := model.Delete(r, &comment); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

func Routes(route *routing.Router) {
	route.Middleware(auth.Authenticate{}).Delete("/posts/{post}/comments/{comment}", Destroy)
}
```

## Correct

```go
package comments

import (
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

// ✅ The comment is found through the authorized post: a comment on another post is a 404
func Destroy(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.UpdatePost(&post)); err != nil {
		return web.Fail(err)
	}
	comment, err := model.Related[models.Comment](&post, "comments").FromRoute(r, "comment")
	if err != nil {
		return web.Fail(err)
	}
	if err := model.Delete(r, &comment); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

func Routes(route *routing.Router) {
	route.Middleware(auth.Authenticate{}).Delete("/posts/{post}/comments/{comment}", Destroy)
}
```

`models.Post` needs the relationship field `Comments []Comment` with the tag `model:"has_many"`.

## Why

- **Authorizing the parent covers only the records found through it**: once the child comes from the parent's relationship, the parent's policy is the child's policy
- **The `404` does not say whether the comment exists elsewhere**, which is the answer to prefer across users

Reference: `<docs>/routing.md` (Models in route parameters, Nested resources) · `<docs>/models.md` (Nested models) · Internal: `access-authorize-records`, `audit-prove-with-tests`
