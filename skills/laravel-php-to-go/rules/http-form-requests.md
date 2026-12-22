---
title: Port Form Requests to Input Structs, Authorizing Before the Input Exists
impact: HIGH
impactDescription: Stops an Authorize method that reads empty fields, and input that is never validated
tags: laravel-go, laravel-php, porting, validation, form-requests, authorization
---

## Port Form Requests to Input Structs, Authorizing Before the Input Exists

**Impact: HIGH (Stops an Authorize method that reads empty fields, and input that is never validated)**

## In Laravel PHP

```php
class UpdatePostRequest extends FormRequest
{
    public function authorize(): bool
    {
        return $this->user()->can('update', Post::findOrFail($this->input('post_id')));
    }

    public function rules(): array
    {
        return [
            'post_id' => ['required', 'integer'],
            'title' => ['required', 'string', 'max:255'],
        ];
    }
}

// PostController: the request is validated before update() runs
public function update(UpdatePostRequest $request): Post
{
    $post = Post::findOrFail($request->validated('post_id'));
    $post->update(['title' => $request->validated('title')]);

    return $post;
}
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `class StorePost extends FormRequest` | a struct with `json` tags and a `Rules` method |
| Type-hinting the request (validates on injection) | `form, err := r.Validate[StorePost]()`, then `return web.Fail(err)` |
| `rules(): array` | `func (f *StorePost) Rules() validation.Rules` with `validation.For(f, rule.Field(&f.Title, ...))` |
| `rules()` that reads the user or the route | `func (f *StorePost) Rules(r *web.Request) (validation.Rules, error)` |
| a rule that needs a record the handler loaded | rules passed inline: `r.ValidateInto(&form, rule.Field(&form.Name, ...))` |
| `authorize(): bool` | `func (StorePost) Authorize(r *web.Request) error`, returning `auth.Authorize(r, ...)`, `auth.Authenticated(r)` or `auth.Allow(bool)` |
| `$request->validated()` | the returned struct; copy each field into the model yourself |
| `prepareForValidation()` lowercasing | a `transform:"lowercase"` tag |
| `nullable` | a pointer field |
| `bail` | `rule.Bail` |
| `$errorBag` | `r.ValidateIn[StorePost]("bag")`, or `r.ValidateIntoBag("bag", &form, ...)` |
| `HandlePrecognitiveRequests` (Laravel Precognition) | `.Precognitive()` on the route or group; the handler returns `web.Fail(err)` when `r.Validate` fails |
| `after()` hooks | return `web.Invalid(field, message)` from the handler after validating |

- **Validation is a call**: nothing runs because of a type in a handler's signature. A handler that never calls `r.Validate` validates nothing, and `r.Bind` decodes the body without rules and without `Authorize`
- **`Authorize` runs first**: "`Validate` calls `Authorize` first, before it binds the input, and calls `Rules` once the input is bound." In PHP, `authorize()` can read `$this->input(...)`; in Go every field is still its zero value inside `Authorize`. Take the record from the route with `model.FromRoute`, or authorize in the handler after `r.Validate`
- **The struct is the allow-list**: every `json`-tagged field is filled from the body, whether it has a rule or not. Leave out the fields a client must not set, and copy the allowed ones into the model by name
- **Precognition stops at the error check**: "Even when those fields pass, `r.Validate` returns a non-nil sentinel error during a live check so your handler stops before saving anything to the database." A handler that ignores the error, or writes before `r.Validate`, runs its side effects on every live check
- **Tested on go.laravel.com v0.5.0**: the post's owner sent the post's ID as `post_id` with a new title to the Incorrect handler and got `404` with the message "db: no row in posts matched the query"; the title stayed "Original". With the Correct form the owner got `200` and the new title, and another user got `403`. A handler that loaded a post and passed `rule.Field(&form.Title, rule.Required, rule.Max(255), rule.NotIn(post.Title))` to `r.ValidateInto` answered `422` on `title` for the post's own title and `200` for a new one. On a route with `.Precognitive()`, a live check of `title` answered `204` with `Precognition-Success: true`, an empty title answered `422`, and neither ran the code after `r.Validate`; a normal submission did

## Incorrect

`Authorize` reads a field that is bound only after it returns:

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

// UpdatePost ports a FormRequest whose authorize() reads the input:
//
//	public function authorize(): bool
//	{
//	    return $this->user()->can('update', Post::findOrFail($this->input('post_id')));
//	}
type UpdatePost struct {
	PostID int64  `json:"post_id"`
	Title  string `json:"title"`
}

func (f *UpdatePost) Authorize(r *web.Request) error {
	post, err := model.Find[models.Post](r, f.PostID) // f.PostID is still 0 here
	if err != nil {
		return err
	}

	return auth.Authorize(r, policies.UpdatePost(&post))
}

func (f *UpdatePost) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.PostID, rule.Required),
		rule.Field(&f.Title, rule.Required, rule.Max(255)),
	)
}

// Update answers PUT /posts.
func Update(r *web.Request) *web.Response {
	form, err := r.Validate[UpdatePost]()
	if err != nil {
		return web.Fail(err)
	}

	post, err := model.Find[models.Post](r, form.PostID)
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

The post comes from the route, which `Authorize` can read; as with PHP's `$post->update()`, the write then goes by primary key:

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

// UpdatePost reads the record from the route, which Authorize can see,
// because Authorize runs before the body is bound.
type UpdatePost struct {
	Title string `json:"title"`
}

func (UpdatePost) Authorize(r *web.Request) error {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return err
	}

	return auth.Authorize(r, policies.UpdatePost(&post))
}

func (f *UpdatePost) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Title, rule.Required, rule.Max(255)),
	)
}

// Update answers PUT /posts/{post}.
func Update(r *web.Request) *web.Response {
	form, err := r.Validate[UpdatePost]()
	if err != nil {
		return web.Fail(err)
	}

	post, err := model.FromRoute[models.Post](r, "post")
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

Reference: `<docs>/validation.md` (Handling the request, Live validation with Precognition, Authorization and rules from the request, Authorizing the request, Authorizing with a policy, Adding rules from the request, Adding rules in the handler, Transforming input fields) · `<docs>/authorization.md` (Authorizing a form) · Internal: `http-input`, `auth-policies`, `data-fillable-and-defaults`
