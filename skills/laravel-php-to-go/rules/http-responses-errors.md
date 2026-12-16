---
title: Return Every Abort, and Keep the JSON Shape API Clients Read
impact: HIGH
impactDescription: Stops a 403 check that lets the request carry on, and API responses that change shape or expose columns
tags: laravel-go, laravel-php, porting, responses, errors, abort, api-resources
---

## Return Every Abort, and Keep the JSON Shape API Clients Read

**Impact: HIGH (Stops a 403 check that lets the request carry on, and API responses that change shape or expose columns)**

## In Laravel PHP

```php
public function destroy(Request $request, Post $post): Response
{
    abort_if($post->user_id !== $request->user()->id, 403);

    $post->delete();

    return response()->noContent();
}

public function show(Post $post): PostResource
{
    Gate::authorize('view', $post);

    return new PostResource($post); // {"data": {"id": 1, "title": "..."}}
}
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `return 'text'` | `web.Text(...)` |
| `response()->json($data)`, returning an array or a model | `web.JSON(v)` |
| `response()->json($x, 201)`, `response()->noContent()` | `web.Created(v)`, `web.NoContent()` |
| `->header()`, a status code | `.WithHeader(key, value)`, `.WithStatus(code)` |
| `view('about', [...])` | `web.View("about", data)` |
| `redirect('/x')`, `back()`, `to_route()` | `web.Redirect`, `web.Back`, `web.RedirectRoute` |
| `->with()`, `->withErrors()`, `->withInput()` | `.With(...)`, `.WithErrors(...)`, `.WithInput()` |
| `redirect()->intended()` | `auth.RedirectIntended(path)`, `auth.RedirectIntendedRoute(name)` |
| `abort(403)`, `abort(409, 'msg')` | `return web.Abort(http.StatusForbidden)`, `return web.Abortf(http.StatusConflict, "...")` |
| `abort` in a service class | `return web.Errorf(status, ...)`; the handler passes it to `web.Fail` |
| Exception with a `render()` method | an error type with `Respond(r *web.Request) *web.Response` |
| `report($e)` and carry on | `r.Report(err)` |
| `->withExceptions(...)` in `bootstrap/app.php` | `Errors: web.Errors{...}` in `bootstrap/app.go` |
| `ValidationException::withMessages([...])` | `web.Invalid(field, message)` |
| `resources/views/errors/404.blade.php` | `resources/views/errors/404.html` |
| `Route::fallback(...)` | `route.Fallback(...)`, for `GET` and `HEAD` only; `/api` needs none when the app registers API routes, as new apps do |
| `JsonResource` | a struct with `json` tags passed to `web.JSON` |

- **No exceptions**: `abort()` throws, so nothing after it runs. In Go, "`web.Abort` and `web.Abortf` return a response, so only a handler or a middleware can return them." A bare `web.Abort(...)` statement builds the response and drops it, and the handler carries on. It compiles and `go vet` passes. The same goes for a `web.Fail(err)` without `return`
- **Code below the handler returns an error**: "Code below the handler returns an `error` instead." Use `web.Errorf` there, as a service class used `abort`
- **No resource wrapping**: by default, `JsonResource` wraps the outermost record in `data`, unless the PHP app called `JsonResource::withoutWrapping()`. `web.JSON(post)` sends the model's fields at the top level, every one without `json:"-"`, including columns such as `user_id`. To keep existing API clients working, build the shape the PHP app actually sent as a struct: with `data` as below, or without it if wrapping was turned off
- **Unknown paths**: "A fallback handles `GET` and `HEAD` requests." Any other method to a path with no route gets a `404` without running the fallback or the `web` middleware. When the app registers API routes, as new apps do, "You don't need to write an API fallback yourself: Laravel already answers unknown paths under `/api` with a JSON `404`." A route that exists but not for the request's method answers `405`; an unmatched `OPTIONS` request gets `200` with an `Allow` header (`http-routes-and-handlers`)
- **Tested on go.laravel.com v0.4.0**: another user's `DELETE` on the Incorrect handler answered `204` and the post was deleted; the Correct handler answered `403` and the post stayed. `web.JSON(post)` had `id` and `user_id` at the top level and no `data`; the Correct `Show` had `data.id` and no `data.user_id`, and answered `404` for a draft to a guest and to another user, and `200` to its author. A cross-site `POST` to an unknown web path answered `404` without an `X-CSRF-Error` header; `GET /api/no-such-thing` answered `404` with a JSON body (with and without `Accept: application/json`), and a `POST` to a `GET`-only `/api` route answered `405` with `{"message":"Method Not Allowed"}`

## Incorrect

```go
package posts

import (
	"net/http"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
	"app/policies"
)

// Destroy answers DELETE /posts/{post}.
// PHP: abort_if($post->user_id !== $request->user()->id, 403);
func Destroy(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if post.UserID != models.CurrentUser(r).ID {
		web.Abort(http.StatusForbidden) // builds a response and throws it away
	}

	if err := model.Delete(r, &post); err != nil {
		web.Fail(err)
	}

	return web.NoContent()
}

// Show answers GET /posts/{post}.
// PHP: return new PostResource($post);
func Show(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Authorize(r, policies.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	return web.JSON(post)
}
```

## Correct

```go
package posts

import (
	"net/http"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
	"app/policies"
)

// Destroy answers DELETE /posts/{post}.
func Destroy(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if post.UserID != models.CurrentUser(r).ID {
		return web.Abort(http.StatusForbidden)
	}

	if err := model.Delete(r, &post); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

// PostResource is what PostResource::toArray() returned.
type PostResource struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}

// Show answers GET /posts/{post} with the shape that API clients of the PHP
// app already read: the resource wrapped in "data".
func Show(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Authorize(r, policies.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]PostResource{
		"data": {ID: post.ID, Title: post.Title},
	})
}
```

`Destroy` sits behind `auth.Authenticate{}` in `routes/web.go`, so `models.CurrentUser(r)` is never nil there; `Show` is public.

Reference: `<docs>/errors.md` (HTTP errors, Errors that build their own response, Reporting and carrying on, Customizing the error handler, Error pages) · `<docs>/routing.md` (Fallback routes) · `<docs>/responses.md` (Text and JSON, Created and no content, Redirects, Redirecting with flashed session data, Redirecting to the intended page) · Internal: `auth-policies`, `http-routes-and-handlers`
