---
title: Load Every Relationship Up Front, Because Nothing Lazy-Loads
impact: CRITICAL
impactDescription: Prevents nil-pointer 500s and pages that silently show no related rows where PHP lazy-loaded them
tags: laravel-go, laravel-php, porting, relationships, eager-loading, lazy-loading
---

## Load Every Relationship Up Front, Because Nothing Lazy-Loads

**Impact: CRITICAL (Prevents nil-pointer 500s and pages that silently show no related rows where PHP lazy-loaded them)**

## In Laravel PHP

```php
class Post extends Model
{
    public function user(): BelongsTo
    {
        return $this->belongsTo(User::class);
    }

    public function comments(): HasMany
    {
        return $this->hasMany(Comment::class);
    }
}

Route::get('/posts/{post}', function (Post $post) {
    abort_unless($post->published, 404);

    return [
        'author' => $post->user->name,          // lazy-loads the user
        'comments' => $post->comments->count(), // lazy-loads the comments
    ];
});

Post::withCount('comments')->get(); // adds comments_count on the fly
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `hasOne`, `hasMany`, `belongsTo`, `belongsToMany` methods | fields tagged `model:"has_one"`, `has_many`, `belongs_to`, `belongs_to_many` (a pointer for one, a slice for many) |
| `hasMany(Post::class, 'author_email', 'email')` | `model:"has_many,foreign_key=author_email,local_key=email"` |
| `belongsToMany(Role::class, 'role_user')` | `model:"belongs_to_many,table=role_user"` |
| `latestOfMany()`, `hasManyThrough` | `model:"has_one,of_many=latest"`, `model:"has_many_through,through=..."` |
| `$post->user` (lazy) | `.With("user")` on the query, `model.Load`, or `model.LoadMissing` |
| `with('comments.user')`, `with(['posts' => fn ($q) => ...])` | `.With("comments.user")`, `.WithQuery("posts", fn)` |
| `withCount('comments')`, `withSum`, `withExists` | the same names, each filling a declared field such as `CommentsCount *int` tagged `model:"count"` |
| `has('posts')`, `whereHas('posts', fn)`, `doesntHave` | `.Has`, `.WhereHas`, `.DoesntHave` |
| `$user->posts()->where(...)->get()` | `model.Related[models.Post](&user, "posts").Where...Get(ctx)` |
| `$post->comments()->create([...])` | `model.CreateRelated(ctx, &post, "comments", &comment)` |
| `attach`, `detach`, `sync`, `toggle` | `model.Attach`, `model.Detach`, `model.Sync`, `model.Toggle` |
| `->pivot->level` | a join-row model |
| scoped bindings for `/users/{user}/posts/{post}` | `model.Related[models.Post](&user, "posts").FromRoute(r, "post")` |

- **No lazy loading**: "Reading a relationship field never runs a query behind the scenes." Every `$model->relation` in the PHP code must become a `With(...)` on the query that loaded the model, or a `model.Load` call
- **The two failure modes differ**: an unloaded `belongs_to` or `has_one` is a nil pointer, so reading through it panics and the request is a 500. "Ranging over a `has_many` relationship that wasn't loaded doesn't panic, but finds no models", so a page shows no comments rather than failing
- **Counts need a field**: PHP adds `comments_count` to any model; in Go `WithCount("comments")` panics unless the model declares `CommentsCount` tagged `model:"count"`
- **No equivalent**: lazy loading and `preventLazyLoading`, `$with` default eager loads, `$touches`, `chaperone()`, `withDefault()` (check the pointer for nil), and writes through `hasManyThrough`
- **Tested on go.laravel.com v0.1.0**: for a published post with one comment, the Incorrect handler returned 500; the Correct one returned `comments: 1` and the author's name. A post loaded with `model.Find` had `Comments == nil`. `WithCount("comments")` on a model with no count field panicked with ``model: Post's comments has no count field: add CommentsCount *int `json:"comments_count,omitzero" model:"count"` ``

## Incorrect

```go
package incorrect

import (
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

func Show(r *web.Request) *web.Response {
	post, err := model.Query[models.Post]().WhereEq("published", true).FromRoute(r, "post")
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]any{
		"comments": len(post.Comments), // ❌ never loaded: always 0
		"author":   post.User.Name,     // ❌ never loaded: a nil pointer panic, so a 500
	})
}
```

## Correct

```go
package correct

import (
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

func Show(r *web.Request) *web.Response {
	post, err := model.Query[models.Post]().
		With("user", "comments"). // ✅ load what PHP loaded lazily
		WhereEq("published", true).
		FromRoute(r, "post")
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]any{
		"comments": len(post.Comments),
		"author":   post.User.Name,
	})
}
```

`models.Post` declares `User *User` tagged `model:"belongs_to"` and `Comments []Comment` tagged `model:"has_many"`.

Reference: `<docs>/model-relationships.md` (Introduction, Declaring relationships, Eager loading, Counting related models, Reading loaded relationships) · `<docs>/models.md` (Nested models) · Internal: `data-queries-and-pagination`, `data-polymorphic-types`, `auth-policies`
