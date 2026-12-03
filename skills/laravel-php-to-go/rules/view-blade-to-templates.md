---
title: Port Blade Views to Go Templates, With Fallbacks for Null and Typed Data
impact: MEDIUM
impactDescription: Stops pages that print <nil> for a null column, and pages that fail with a 500 on a misspelled field Blade would have rendered as empty
tags: laravel-go, laravel-php, porting, views, blade, templates, escaping
---

## Port Blade Views to Go Templates, With Fallbacks for Null and Typed Data

**Impact: MEDIUM (Stops pages that print <nil> for a null column, and pages that fail with a 500 on a misspelled field Blade would have rendered as empty)**

## In Laravel PHP

```php
// PostController
public function show(Request $request, Post $post): View
{
    Gate::authorize('view', $post);

    return view('posts.show', ['post' => $post, 'website' => $request->query('website')]);
}

// resources/views/posts/show.blade.php: body is a nullable column
// <article>
//     <h1>{{ $post->title }}</h1>
//     <p class="body">{{ $post->body }}</p>
//     <a class="site" href="{{ $website }}">Website</a>
// </article>
```

## What Changes

| Blade | Go `html/template` view |
|---|---|
| `resources/views/posts/show.blade.php`, `view('posts.show', [...])` | `resources/views/posts/show.html`, `web.View("posts.show", data)` |
| `{{ $post->title }}` | `{{.Post.Title}}` |
| `{!! $html !!}` | pass a `template.HTML` from the handler |
| `{{ $bio ?? 'None' }}` | `{{.Bio \| default "None"}}` is a fallback for any empty value (`""`, `0`, `false`, nil). For a fallback on nil only, test the pointer: `{{if .Bio}}{{.Bio}}{{else}}None{{end}}` on a `*string` |
| `@if`, `@foreach`, `@forelse` | `{{if}}`, `{{range}}`, `{{range}}...{{else}}` |
| `@extends`, `@section`, `@yield` | `{{template "layout" .}}`, `{{define "content"}}`, `{{block}}` |
| `@include('posts.card', [...])` | `{{template "posts.card" (dict "Post" . "Compact" true)}}` |
| `<x-card>` components | views called with `dict` and `render` |
| `@csrf`, `@method('PUT')` | `{{csrfField}}`, `{{methodField "PUT"}}` |
| `@error('title')`, `old('title', $book->title)` | `{{with error "title"}}`, `{{old "title" .Book.Title}}` |
| `@auth`, `@guest`, `auth()->user()` | `{{if auth}}`, `{{if guest}}`, `{{with user}}` |
| `@can('update', $post)` | `{{if can (updatePost .Post)}}` |
| `session('status')` | `{{with session "status"}}` |
| `@vite(...)`, `route(...)` | `{{vite ...}}`, `{{route ...}}` |
| `{{-- comment --}}` | `{{/* comment */}}` |
| `View::share` | `return next(view.Share(r, key, value))` in middleware (it returns a copy of the request), read with `{{shared "key"}}` |

- **Views call only what they are given**: Blade compiles to PHP, so any PHP expression works in it. A Go view reads exported fields and calls the functions in its function map; add your own, such as policy functions, to `ViewFuncs`
- **A missing field is a 500**: Blade renders a misspelled model attribute as empty, unless `Model::preventAccessingMissingAttributes()` is on. "A view fails to render when it reads a field that its data doesn't have, such as a misspelled `{{.Titel}}`." Pass a struct per page, so the compiler checks what handlers send; with a `map[string]any`, "a misspelled key then renders nothing rather than failing"
- **Null is not empty**: Blade prints nothing for `null`. In Go, "A nil pointer that you display on its own renders as `<nil>`, so give a nullable column a fallback with `default`"
- **Escaping knows the context**: "A `javascript:` link that a user typed renders as `#ZgotmplZ`, which goes nowhere". Blade's `{{ }}` escapes HTML only; nothing to port, but do not rebuild Blade's behaviour with `template.HTML`
- **Tested on go.laravel.com v0.1.0**: with `body` NULL, the Incorrect view rendered `<p class="body">&lt;nil&gt;</p>`, and `?website=javascript:alert(1)` rendered `href="#ZgotmplZ"`. `{{.Post.Titel}}` answered `500` with an error containing `executing "port.typo" at <.Post.Titel>: can't evaluate field Titel`. The Correct view rendered `<p class="body">No body yet.</p>`, and answered `404` for a draft to a guest and `200` to its author

## Incorrect

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
	"app/policies"
)

// Show answers GET /posts/{post}.
// Blade: <p>{{ $post->body }}</p>, where body is a nullable column.
func Show(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Authorize(r, policies.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	return web.View("port.bad", map[string]any{"Post": post, "Website": r.URL.Query().Get("website")})
}

// Typo answers GET /posts/{post}/typo.
// Blade: {{ $post->titel }} renders nothing for a missing attribute.
func Typo(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Authorize(r, policies.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	return web.View("port.typo", map[string]any{"Post": post})
}
```

`resources/views/port/bad.html`:

```html
<article>
    <h1>{{.Post.Title}}</h1>
    <p class="body">{{.Post.Body}}</p>
    <a class="site" href="{{.Website}}">Website</a>
</article>
```

`resources/views/port/typo.html`:

```html
<h1>{{.Post.Titel}}</h1>
```

## Correct

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
	"app/policies"
)

type ShowPage struct {
	Post    models.Post
	Website string
}

// Show answers GET /posts/{post}.
func Show(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Authorize(r, policies.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	return web.View("port.good", ShowPage{Post: post, Website: r.URL.Query().Get("website")})
}
```

`resources/views/port/good.html`:

```html
<article>
    <h1>{{.Post.Title}}</h1>
    <p class="body">{{.Post.Body | default "No body yet."}}</p>
    <a class="site" href="{{.Website}}">Website</a>
</article>
```

Reference: `<docs>/views.md` (Creating and rendering views, Passing data to views, Sharing data with all views, Passing markup) · `<docs>/templates.md` (Escaping, Missing data, Layouts, Including views, Components, Forms and CSRF, Validation errors and old input, Users and abilities, Session data, Comments) · Internal: `view-inertia`, `auth-policies`
