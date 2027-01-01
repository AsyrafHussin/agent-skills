---
title: Port Routes and Controllers, Scoping Nested Records Yourself
impact: HIGH
impactDescription: Stops a nested URL from showing another user's record, and route links that fail at runtime
tags: laravel-go, laravel-php, porting, routing, handlers, route-model-binding, urls
---

## Port Routes and Controllers, Scoping Nested Records Yourself

**Impact: HIGH (Stops a nested URL from showing another user's record, and route links that fail at runtime)**

## In Laravel PHP

```php
// routes/web.php
Route::resource('users.posts', UserPostController::class)->only(['show'])->scoped();
Route::get('/posts/{post}/link', [PostController::class, 'link']);

// UserPostController: the scoped binding answers 404 for another user's post
public function show(User $user, Post $post): Post
{
    Gate::authorize('view', $post); // drafts only for their author

    return $post;
}

// PostController
public function link(Post $post): array
{
    Gate::authorize('view', $post);

    return ['url' => route('users.posts.show', [$post->user_id, $post])];
}
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `routes/web.php`, `routes/api.php` | `func Web(route *routing.Router, cfg *config.Config)` and `API` in `routes/`; the `/api` prefix is added for you |
| Controller class with methods | a package under `handlers/` with `func(r *web.Request) *web.Response` functions |
| `Route::get/post/put/patch/delete` | `route.Get/Post/Put/Patch/Delete` |
| `->name('posts.show')` | `.Name("posts.show")` |
| `Route::resource('photos', ...)`, `->only([...])` | `route.Resource("photos", routing.Resource{Index: ..., Show: ...})`, set only the fields you need |
| `Route::resource('users.posts', ...)` | `route.Prefix("/users/{user}").Name("users.").Resource("posts", ...)` |
| `Route::prefix/middleware/name/group` | `route.Prefix/Middleware/Name/Group` |
| `->where('id', '[0-9]+')` | `.Where("id", routing.Number)` |
| `{path}` with `->where('path', '.*')` | `{path...}` |
| Implicit binding `Post $post` | `model.FromRoute[models.Post](r)`, which reads `{post}` from the type's name (404 when missing); pass the name for another one, as in `(r, "article")` |
| `->scoped()`, `scopeBindings()` | `model.Related[models.Post](&user).FromRoute(r)` |
| `route('users.posts.show', [$user, $post])` | `urls.Route(r, "users.posts.show", &user, &post)`, which returns `(string, error)`; models match parameters by type name, in either order |
| `route('users.posts.show', [$post->user_id, $post])` | `urls.Route(r, "users.posts.show", "user", post.UserID, "post", &post)`: on a route with several parameters, an ID needs its name |
| `redirect()->route('posts.show', $post)` | `web.RedirectRoute("posts.show", &post)` |
| `$request->route('post')` | `r.PathValue("post")` |
| `php artisan route:list` | `laravel route:list` |
| `Route::fallback(...)` in `routes/web.php` | `route.Fallback(...)`, which handles only `GET` and `HEAD` |
| a JSON `Route::fallback` in `routes/api.php` | none needed when the app registers API routes, as new apps do: unknown paths under `/api` get a JSON `404` |

- **Nothing is injected**: a handler gets only the request. Each record comes from a call such as `model.FromRoute`, and a handler that never calls it never sees a 404 for a missing ID
- **No equivalent of `->scoped()`**: a nested route does not tie the child to the parent. The docs say "In a nested route like `/users/{user}/posts/{post}`, find the post through its user, so one user's post never shows under another user's URL." `model.Related` does that, and returns a 404 for a post of another user. It needs the relationship on the parent: `Posts []Post` tagged `model:"has_many"` on `models.User`; without it the request panics into a `500`
- **On a route with several parameters, positional values work only for models**: `urls.Route` and `web.RedirectRoute` take `params ...any`, so PHP's positional list compiles. "Laravel matches each model to the parameter with its snake-case name", so models alone work in any order, and a route with one parameter takes its value alone. Anything else fails only when the request runs: "Use explicit names when you pass IDs, when the parameter names differ from the model names, or when two parameters take the same model type." An ID without its name gives `can't match int64 to a route parameter; name the parameters explicitly`, and pairs with a value missing give "give the parameters as names and values in pairs, or as one urls.Params"
- **Visibility is still yours**: scoping the post to the user in the URL does not hide a draft, since anyone can type the author's ID. Public reads check a guest-capable ability such as `policies.ViewPost` from `auth-policies`
- **Route order does not matter**: "When several routes match a path, Laravel chooses the most specific route, not the first one you registered." Drop the PHP habit of registering `/users/create` before `/users/{user}`. Two routes that are equally specific stop the app from starting
- **Fallbacks and API errors**: "A fallback handles `GET` and `HEAD` requests. Any other request to an unknown path, such as a form posted to a page that doesn't exist, gets a `404` without running the fallback or its middleware." When the app registers API routes, as new apps do, an API fallback that returns JSON is not needed: "Laravel already answers unknown paths under `/api` with a JSON `404`". A wrong method on an `/api` route gets a JSON `405`; an unmatched `OPTIONS` request gets `200` with an `Allow` header
- **Resource parameters and constraints now follow PHP**: since v0.6.0 resource parameters use the new singular rules, so `route.Resource("media", ...)` names its parameter `{medium}`, as PHP does (v0.5 named it `{media}`). And "When a value doesn't fit a route's `Where` constraint, Laravel now tries your other routes, public files, and fallback before it responds with a `404`", as a PHP `->where()` did
- **Route cache**: no route cache command is documented. Routes are Go code registered when the app starts
- **Tested on go.laravel.com v0.7.0**: with Bob's published post, Alice's URL through `model.FromRoute` alone answered `200` with Bob's `user_id`; through `model.Related` it answered `404`, and Bob's URL answered `200`. Bob's draft answered `404` to a guest and to Alice and `200` to Bob. With Bob's ID 2 and the post's ID 1, the Incorrect link answered `500` with `urls: route "users.posts.show": can't match int64 to a route parameter; name the parameters explicitly`; `urls.Route` with `&post, &bob` (models in reverse order) built the same path as the Correct link, `"user", post.UserID, &post` failed with the pairs message, and a route with one parameter built its URL from the post's ID alone; the Correct link returned `http://example.com/r1/good/users/2/posts/1`, and a request to that path answered `200` with the post. With a user type that has no relationship fields, `model.Related` answered `500` with `model: <type> has no relationship "posts": it has none, so tag a field such as model:"has_many"`. `model.FromRoute[models.User](r)` and `model.Related[models.Post](&user).FromRoute(r)`, with no names, answered `404` under another user's URL and `200` under the author's. A `route.Fallback` under `/v2` ran for `GET` and `HEAD` to an unknown path; a `POST` to an unknown path, inside `/v2` or not, answered `404` without running it. With no API fallback, `GET /api/missing` and `POST /api/missing` answered `404` with `application/json` and `{"message":"Not Found"}`, and `POST /api/version` (a `GET` route) answered `405` with `{"message":"Method Not Allowed"}` and `Allow: GET, HEAD`; `OPTIONS /api/version` answered `200` with `Allow: GET, HEAD`. `route.Resource("media", ...)` served `/media/7` with the parameter `medium`, and with `Where("id", routing.Number)` on `/items/{id}`, `/items/abc` reached the fallback

## Incorrect

The nested record is found by ID alone, and the link passes PHP's positional parameters:

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/urls"
	"go.laravel.com/web"

	"app/models"
	"app/policies"
)

// Show answers GET /users/{user}/posts/{post}.
// PHP: Route::resource('users.posts', UserPostController::class)->scoped();
func Show(r *web.Request) *web.Response {
	if _, err := model.FromRoute[models.User](r, "user"); err != nil {
		return web.Fail(err)
	}

	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Authorize(r, policies.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	return web.JSON(post)
}

// Link answers GET /posts/{post}/link.
// PHP: return ['url' => route('users.posts.show', [$post->user_id, $post])];
func Link(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Authorize(r, policies.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	link, err := urls.Route(r, "users.posts.show", post.UserID, &post)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"url": link})
}
```

## Correct

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/urls"
	"go.laravel.com/web"

	"app/models"
	"app/policies"
)

// Show answers GET /users/{user}/posts/{post}.
func Show(r *web.Request) *web.Response {
	user, err := model.FromRoute[models.User](r, "user")
	if err != nil {
		return web.Fail(err)
	}

	post, err := model.Related[models.Post](&user, "posts").FromRoute(r, "post")
	if err != nil {
		return web.Fail(err) // 404 when the post isn't this user's
	}

	if err := auth.Authorize(r, policies.ViewPost(&post)); err != nil {
		return web.Fail(err) // 404 for someone else's draft
	}

	return web.JSON(post)
}

// Link answers GET /posts/{post}/link with the post's URL under its author.
func Link(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Authorize(r, policies.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	link, err := urls.Route(r, "users.posts.show", "user", post.UserID, "post", &post)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"url": link})
}
```

In `routes/web.go`, register the nested resource with `route.Prefix("/users/{user}").Name("users.").Resource("posts", routing.Resource{Show: posts.Show})`, which names it `users.posts.show`; the `Show` handler above does the scoping. `policies.ViewPost` is in `auth-policies`.

Reference: `<docs>/routing.md` (Models in route parameters, Named routes, Resource routes, Nested resources, Fallback routes, Listing your routes) · `<docs>/models.md` (Nested models) · `<docs>/upgrade.md` (Some table names and route parameters have changed, Behavioral changes and optional cleanups) · Internal: `auth-policies`, `http-responses-errors`
