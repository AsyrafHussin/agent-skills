---
title: Handle Empty Results and Returned Paginators Where PHP Gave null or Mutated in Place
impact: CRITICAL
impactDescription: Prevents whole pages turning into 404s or 500s when a query finds nothing, and page links that drop the active filters
tags: laravel-go, laravel-php, porting, queries, aggregates, pagination, scopes
---

## Handle Empty Results and Returned Paginators Where PHP Gave null or Mutated in Place

**Impact: CRITICAL (Prevents whole pages turning into 404s or 500s when a query finds nothing, and page links that drop the active filters)**

## In Laravel PHP

```php
public function dashboard(Request $request)
{
    $posts = $request->user()->posts();

    return [
        'latest' => $posts->clone()->latest()->first(), // null when the user has no posts
        'average' => $posts->clone()->avg('votes'),     // null when the user has no posts
    ];
}

public function index(Request $request)
{
    $posts = $request->user()->posts()
        ->when($request->filled('status'), fn ($q) => $q->where('status', $request->query('status')))
        ->orderBy('id')
        ->paginate(2);

    $posts->withQueryString(); // changes $posts in place

    return $posts;
}
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `Post::query()`, `Post::where(...)` | `model.Query[models.Post]()...` (an immutable builder) |
| `->get()` (a Collection) | `.Get(ctx)`, a `[]T` |
| `find($id)` returning `null` | `model.Find[T](ctx, id)` returning `*db.NotFoundError`; check `db.IsNotFound(err)` |
| `first()` returning `null`, `firstOrFail()` | `.First(ctx)`, which returns `*db.NotFoundError` |
| `avg`, `min`, `max` returning `null` | `.Avg[*float64]`, `.Min[*int64]`, `.Max[*int64]` |
| `sum`, `count`, `exists`, `pluck`, `value` | `.Sum[T]`, `.Count`, `.Exists`, `.Pluck[T]`, `.Value[T]` |
| `where(fn ($q) => ...)` | `.WhereGroup(func(q *model.Builder[T]) *model.Builder[T] {...})` |
| `when($cond, fn)` | `.When(cond, fn)`; for one clause, `WhereEqIf(cond, column, value)` or `WhereContainsIf` |
| local scope `scopePopular($q)` | a plain function applied with `.Scope(models.Popular)` |
| `latest()`, `oldest()` | `.Latest()`, `.Oldest()` (`created_at` by default, as in PHP; pass another column as `Latest("published_at")`) |
| `chunkById`, `lazyById`, `cursor` | `.ChunkByID`, `.LazyByID`, `.Cursor` |
| `DB::select`, `DB::table` | `db.Select[T]`, `db.Table("posts")` |
| `paginate(15)` | `.Paginate(r, r.Page(15))` |
| `->withQueryString()`, `->appends()`, `->withPath()` | the same methods, each returning a new paginator |
| `->through(fn)` | `.Map(fn)` |

- **No row is an error, not `null`**: "To retrieve the first model matching a query, call `First` (returning `*db.NotFoundError` when no row matches)". `web.Fail` turns it into a 404 for the whole page. Where PHP code went on with `null`, check `db.IsNotFound(err)` and use a nil pointer
- **Aggregates on no rows**: "Because SQL returns `NULL` for `Avg`, `Min`, and `Max` on an empty set, request a pointer type (`*float64` or `*int64`) when the query may match zero rows". `Sum` returns `0`
- **Paginator methods return a copy**: "`WithQueryString`, `Appends`, and `WithPath` each return a new paginator and leave the paginator you called them on unchanged". In PHP, `withQueryString()` changes the paginator, so the statement form works there; in Go its result must be returned
- **Builders do not change in place either**: "Model queries are immutable values: each clause returns a new builder without modifying the original", so a base query can be reused, as `posts` is below
- **Bad query input is dropped, not used**: for optional fields, "Laravel drops the bad parameter and keeps the field's zero value". `?status[]=published` does not fit the `string` field, so `Status` stays empty and the filter is off; in PHP `filled()` counts an array as filled, so the filter stayed on. The owner condition still applies. Add `rule.Required` in `Rules()` when such input must fail (a 400)
- **A misspelled column panics** when the query is built and lists the model's columns; PHP fails in SQL at run time
- **No equivalent**: Collections and their methods (use slices and the `slices` and `maps` packages), `firstOr`, `findOr`, dynamic `whereEmail(...)`, builder macros, and `Model::all()`
- **Tested on go.laravel.com v0.5.0**: for a user with no posts, the Incorrect dashboard returned 404 and the Correct one returned 200 with `latest` and `average` both `null`; `Avg[float64]` on no rows failed with `converting NULL to float64`, and `Avg[*float64]` returned `nil` with no error. With no `status`, both handlers counted all 4 of the user's posts, and so did the Correct handler for `?status[]=published`. With `?status=published`, 3 published rows and 2 per page, the Incorrect `next_page_url` was `http://example.com/port/i/list?page=2` and the Correct one `http://example.com/port/c/list?status=published&page=2`. With an older post whose ID was the larger one, `Latest()` returned the newer post and `Oldest()` the older one

## Incorrect

```go
package incorrect

import (
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

func Dashboard(r *web.Request) *web.Response {
	user := r.User[models.User]()
	posts := model.Query[models.Post]().WhereEq("user_id", user.ID)

	latest, err := posts.Latest().First(r)
	if err != nil {
		return web.Fail(err) // ❌ no posts yet: *db.NotFoundError, so the whole page is a 404
	}

	average, err := posts.Avg[float64](r, "votes") // ❌ NULL on no rows does not fit a float64
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]any{"latest": latest, "average": average})
}

type Filters struct {
	Status string `json:"status"`
}

func Index(r *web.Request) *web.Response {
	filters, err := r.Query[Filters]()
	if err != nil {
		return web.Fail(err)
	}

	user := r.User[models.User]()
	posts, err := model.Query[models.Post]().
		WhereEq("user_id", user.ID).
		When(filters.Status != "", func(q *model.Builder[models.Post]) *model.Builder[models.Post] {
			return q.WhereEq("status", filters.Status)
		}).
		OrderBy("id").
		Paginate(r, r.Page(2))
	if err != nil {
		return web.Fail(err)
	}

	posts.WithQueryString() // ❌ returns a new paginator; posts is unchanged

	return web.JSON(posts)
}
```

## Correct

```go
package correct

import (
	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

func Dashboard(r *web.Request) *web.Response {
	user := r.User[models.User]()
	posts := model.Query[models.Post]().WhereEq("user_id", user.ID)

	// ✅ A missing row is a nil post, as PHP's first() gave null
	var latest *models.Post
	post, err := posts.Latest().First(r)
	switch {
	case err == nil:
		latest = &post
	case !db.IsNotFound(err):
		return web.Fail(err)
	}

	average, err := posts.Avg[*float64](r, "votes") // ✅ nil when there are no rows
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]any{"latest": latest, "average": average})
}

type Filters struct {
	Status string `json:"status"`
}

func Index(r *web.Request) *web.Response {
	filters, err := r.Query[Filters]()
	if err != nil {
		return web.Fail(err)
	}

	user := r.User[models.User]()
	posts, err := model.Query[models.Post]().
		WhereEq("user_id", user.ID).
		When(filters.Status != "", func(q *model.Builder[models.Post]) *model.Builder[models.Post] {
			return q.WhereEq("status", filters.Status)
		}).
		OrderBy("id").
		Paginate(r, r.Page(2))
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(posts.WithQueryString()) // ✅ send the paginator it returns
}
```

The routes sit behind `auth.Authenticate{}`, so `r.User` is never nil here.

Reference: `<docs>/models.md` (Retrieving models, Filtering models, Aggregates, Scopes) · `<docs>/queries.md` (Conditional clauses) · `<docs>/pagination.md` (Paginator methods, Customizing pagination URLs) · `<docs>/requests.md` (Query string input) · Internal: `data-relationships`, `data-soft-deletes-and-scopes`, `http-input`
