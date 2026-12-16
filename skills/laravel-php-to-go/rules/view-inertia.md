---
title: Port Inertia Props by Behaviour, Not by Name
impact: MEDIUM
impactDescription: Stops a prop meant for partial reloads being queried and sent on every first visit
tags: laravel-go, laravel-php, porting, inertia, props, partial-reloads
---

## Port Inertia Props by Behaviour, Not by Name

**Impact: MEDIUM (Stops a prop meant for partial reloads being queried and sent on every first visit)**

## In Laravel PHP

```php
public function show(Post $post): Response
{
    Gate::authorize('view', $post);

    return Inertia::render('Posts/Show', [
        'post' => $post,
        // Never on the first visit; only when a partial reload asks for it.
        'comments' => Inertia::lazy(fn () => $post->comments),
    ]);
}
```

## What Changes

| Laravel PHP (inertia-laravel) | Laravel for Go |
|---|---|
| `HandleInertiaRequests` middleware | `inertia.Middleware{Share: share}` in the `web` group, in `bootstrap/app.go` |
| `share()` | `func share(r *web.Request) (inertia.Props, error)` |
| `Inertia::share()` | `inertia.Share(r, key, value)` |
| `Inertia::render('Users/Show', [...])` | `inertia.Render("Users/Show", inertia.Props{...})` |
| `Route::inertia('/about', 'About')` | `route.Inertia("/about", "About")` |
| A closure prop `fn () => ...` | `inertia.Lazy(fn)`, or a plain `func(context.Context) (T, error)` |
| `Inertia::lazy(fn)`, `Inertia::optional(fn)` | `inertia.Optional(fn)` |
| `Inertia::defer(fn, 'group')` | `inertia.Defer(fn, "group")` |
| `Inertia::always`, `Inertia::merge`, `Inertia::deepMerge`, `Inertia::once`, `Inertia::scroll` | `inertia.Always`, `inertia.Merge`, `inertia.DeepMerge`, `inertia.Once`, `inertia.Scroll` |
| `'auth.user' => $request->user()` in `share()` | `"auth.user": models.CurrentUser(r)` |
| `->with('success', ...)` shared as a `flash` prop | `inertia.Flash(r, key, value)`, read from the page's own `flash` field (`usePage().flash`), not from `usePage().props.flash` |
| `Inertia::location($url)` | `inertia.Location(url)` |
| A `419` check in the exception handler that sends an expired Inertia form back | a `Render` function in `web.Errors` that matches `middleware.ErrCSRFTokenMismatch` with `errors.Is` (the status is `403`, not `419`) |
| `assertInertia(fn (Assert $page) => ...)` | `AssertInertia`, `AssertProp`, `AssertPropCount`, `AssertPropMissing`, `ReloadOnly` |

- **Same word, other meaning**: in inertia-laravel, `Inertia::lazy()` and `Inertia::optional()` leave the prop out of the first visit and send it only when a partial reload asks for it. Go's `inertia.Lazy` is the closure prop: "Evaluated only when the response includes the prop", and a first visit includes it. The Go name for the PHP behaviour is `inertia.Optional`: "Sent only when a partial reload explicitly requests it."
- **Shared props run before the handler**: "`Share` runs on every request before your handler." Wrap a shared value that the handler changes in `inertia.Lazy`, as a closure did in `share()`
- **Only behind `inertia.Middleware`**: new apps append it to the `web` group, so "Calling `inertia.Render` on a route outside the `web` group (for example, a route in `routes/api.go`) returns a server error." What it needs is the middleware, not the group
- **Flash moved**: `inertia.Flash` "delivers the value in the page's `flash` field rather than its props". If the PHP app shared session flash as a `flash` prop, change the frontend to read `usePage().flash`
- **An expired form is a `403`, not a `419`**: a failed CSRF check "receives a `403` `middleware.ErrCSRFTokenMismatch` error" with an `X-CSRF-Error: token-mismatch` header. Port PHP's `$response->getStatusCode() === 419` check to `errors.Is(err, middleware.ErrCSRFTokenMismatch)`, as the Expired pages section shows; a check on `403` alone would also send authorization denials back to the form. Frontend code that looked for `419` checks the header instead
- **Partial reloads run the handler too**: check access before building props, so a stranger's partial reload of `comments` on a draft gets the same `404` as the visit
- **Tested on go.laravel.com v0.4.0**: with one comment "Nice" on a published post, the `inertia.Lazy` page sent `comments` on the first visit (`comments.0.body` was "Nice"). The `inertia.Optional` page left `comments` out of the first visit, and a partial reload of `comments` returned it. For a draft, a guest got `404` on the visit, a guest and another user got `404` on a partial reload of `comments`, and the author got `200`. A cross-site `POST` without a token answered `403` with `X-CSRF-Error: token-mismatch`; with the guide's `renderError` as `Errors.Render`, the same `POST` as an Inertia visit answered `303` with `status` in the session, and a policy denial on an Inertia visit still answered `403`

## Incorrect

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/inertia"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
	"app/policies"
)

// Show answers GET /posts/{post}.
// PHP: 'comments' => Inertia::lazy(fn () => $post->comments) — sent only
// when a partial reload asks for it.
func Show(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Authorize(r, policies.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	comments := model.Query[models.Comment]().WhereEq("post_id", post.ID)

	return inertia.Render("Posts/Show", inertia.Props{
		"post":     post,
		"comments": inertia.Lazy(comments.Get),
	})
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
	"app/policies"
)

// Show answers GET /posts/{post}.
func Show(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Authorize(r, policies.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	comments := model.Query[models.Comment]().WhereEq("post_id", post.ID)

	return inertia.Render("Posts/Show", inertia.Props{
		"post":     post,
		"comments": inertia.Optional(comments.Get),
	})
}
```

Reference: `<docs>/inertia.md` (The Inertia middleware, Rendering pages, Deferred props, Load when visible, Lazy and other props, Shared data, Flash data, Redirects, Expired pages, Testing partial reloads) · `<docs>/csrf.md` (How Laravel protects your application) · Internal: `view-blade-to-templates`, `auth-policies`, `http-responses-errors`, `test-pest-to-go-test`
