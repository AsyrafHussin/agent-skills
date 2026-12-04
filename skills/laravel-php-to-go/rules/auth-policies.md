---
title: Port Policies to Ability Functions, and Return Every Denial
impact: CRITICAL
impactDescription: Stops another user's record being changed because an authorization check was called but its result dropped
tags: laravel-go, laravel-php, porting, authorization, policies, gates
---

## Port Policies to Ability Functions, and Return Every Denial

**Impact: CRITICAL (Stops another user's record being changed because an authorization check was called but its result dropped)**

## In Laravel PHP

```php
class PostPolicy
{
    public function update(User $user, Post $post): bool
    {
        return $user->id === $post->user_id;
    }
}

// PostController: authorize() throws, so a denied user never reaches the update
public function update(UpdatePostRequest $request, Post $post): Post
{
    Gate::authorize('update', $post);

    $post->update($request->validated());

    return $post;
}
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `PostPolicy::update(User $user, Post $post): bool` | `func UpdatePost(post *models.Post) auth.Ability[models.User]` in a `policies` package |
| Policy registration or discovery | none: import `policies` and call the function |
| `Gate::define('view-admin', ...)` | an ability function that takes no record |
| `Response::deny('msg')`, `denyAsNotFound()`, `denyWithStatus(...)` | `auth.Deny(msg)`, `auth.DenyAsNotFound()`, `auth.DenyWithStatus(code)` |
| `?User $user` for guests | `auth.GuestAbility[models.User]`, which receives `nil` for a guest |
| `Gate::before` for administrators | a wrapper such as `orAdmin(ability)` around each ability |
| `Gate::authorize('update', $post)`, `$this->authorize(...)` | `if err := auth.Authorize(r, policies.UpdatePost(&post)); err != nil { return web.Fail(err) }` |
| `Gate::allows(...)`, `$user->can(...)` | `ok, err := auth.Can(r, policies.UpdatePost(&post))` |
| `Gate::forUser($user)->allows(...)` | `auth.Allows(r, &user, ...)`, `auth.AuthorizeFor(r, &user, ...)` |
| FormRequest `authorize()` | a form `Authorize` method returning `auth.Authorize(...)` |
| `@can('update', $post)` | `{{if can (updatePost .Post)}}`, with the policy added to `ViewFuncs` |

- **No exceptions**: `Gate::authorize` throws `AuthorizationException`. "`auth.Authorize` returns `nil` when the user may act and the denial otherwise", and nothing happens unless you return it. Called as a statement, it compiles, passes `go vet`, and enforces nothing
- **Nothing to register**: "There's nothing to register: you import the `policies` package wherever you check an ability." A policy class becomes a file of functions, one per ability
- **No `can:` route middleware**: there is no `can:update,post` middleware and no `authorizeResource()`. Check in the handler, or in the form's `Authorize`, as `http-form-requests` shows
- **No global `Gate::before`**: wrap each ability. "Because Laravel denies guests before an `auth.Ability` runs, `orAdmin` never receives a `nil` user." A `GuestAbility` needs its own wrapper that checks for `nil`
- **Public pages need a guest ability**: an `auth.Ability` denies guests before it runs, so a page that guests may see checks an `auth.GuestAbility` such as `ViewPost` below. It returns `auth.DenyAsNotFound()`, so a stranger gets a `404` for a draft, as a scoped PHP query would have
- **Tested on go.laravel.com v0.2.0**: another user's `PUT` to the Incorrect handler answered `200` and the title in the database became "Hijacked". The Correct handler answered `403` and the title stayed

## Incorrect

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
	"app/policies"
)

type UpdatePost struct {
	Title string `json:"title"`
}

func (f *UpdatePost) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Title, rule.Required, rule.Max(255)))
}

// Update answers PUT /posts/{post}.
// PHP: Gate::authorize('update', $post);
func Update(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	auth.Authorize(r, policies.UpdatePost(&post)) // the denial is dropped

	form, err := r.Validate[UpdatePost]()
	if err != nil {
		return web.Fail(err)
	}

	if err := model.Update(r, &post, db.Values{"title": form.Title}); err != nil {
		return web.Fail(err)
	}

	return web.JSON(post)
}
```

## Correct

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
	"app/policies"
)

type UpdatePost struct {
	Title string `json:"title"`
}

func (f *UpdatePost) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Title, rule.Required, rule.Max(255)))
}

// Update answers PUT /posts/{post}.
func Update(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Authorize(r, policies.UpdatePost(&post)); err != nil {
		return web.Fail(err)
	}

	form, err := r.Validate[UpdatePost]()
	if err != nil {
		return web.Fail(err)
	}

	if err := model.Update(r, &post, db.Values{"title": form.Title}); err != nil {
		return web.Fail(err)
	}

	return web.JSON(post)
}
```

The policy, in `policies/post.go`:

```go
package policies

import (
	"context"

	"go.laravel.com/auth"

	"app/models"
)

func UpdatePost(post *models.Post) auth.Ability[models.User] {
	return func(_ context.Context, user *models.User) error {
		return auth.Allow(user.ID == post.UserID)
	}
}

func DeletePost(post *models.Post) auth.Ability[models.User] {
	return func(_ context.Context, user *models.User) error {
		return auth.Allow(user.ID == post.UserID)
	}
}

// ViewPost lets anyone see a published post and only its author see a draft.
// Everyone else gets a 404, as if the draft did not exist.
func ViewPost(post *models.Post) auth.GuestAbility[models.User] {
	return func(_ context.Context, user *models.User) error {
		if post.Published || user != nil && user.ID == post.UserID {
			return nil
		}

		return auth.DenyAsNotFound()
	}
}
```

Reference: `<docs>/authorization.md` (Writing policies, Policy responses, Guests, Allowing administrators everything, Checking abilities, Authorizing a form, In views) · `<docs>/templates.md` (Users and abilities) · Internal: `http-form-requests`, `http-responses-errors`, `view-blade-to-templates`
