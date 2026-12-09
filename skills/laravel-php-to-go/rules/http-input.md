---
title: Read Input Through Typed Structs, With Body and Query String Apart
impact: HIGH
impactDescription: Stops JSON fields read as empty, query parameters that never reach validation, and invalid filters that fail silently
tags: laravel-go, laravel-php, porting, requests, input, query-string, validation
---

## Read Input Through Typed Structs, With Body and Query String Apart

**Impact: HIGH (Stops JSON fields read as empty, query parameters that never reach validation, and invalid filters that fail silently)**

## In Laravel PHP

```php
public function store(Request $request): JsonResponse
{
    $title = $request->input('title'); // query string or body, form or JSON

    abort_if(blank($title), 422, 'The title field is required.');

    return response()->json(['title' => $title], 201);
}

public function index(Request $request): array
{
    // ?page=abc and ?page=0 fall back to page 1
    return ['page' => max(1, $request->integer('page', 1))];
}
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `$request->input('title')`, `->string()`, `->integer()`, `->boolean()` | a typed field on a struct read with `r.Validate[T]()` or `r.Bind[T]()` |
| `$request->only([...])`, `->all()` | the struct lists the fields; `r.Bind[map[string]any]()` decodes an untyped body when you need one |
| `$request->query('page')` | `r.Query[T]()` or `r.QueryInto(&filters)` |
| `$request->getContent()` | `io.ReadAll(r.Body)` |
| `old('email')` in a controller | `r.Session().OldInput("email")` |
| `$request->cookie('theme')` | `r.CookieValue("theme")` |
| `$request->bearerToken()` | `r.BearerToken()` |
| `TrimStrings`, `ConvertEmptyStringsToNull` | `middleware.TrimStrings` and `middleware.ConvertEmptyStrings`, both global by default |

- **No merged input bag**: PHP's `input()` reads the query string and the body together. In Go, `r.Validate` and `r.Bind` read only the body (JSON, URL-encoded or multipart), "so your handler only sees what it asks for and query string parameters can't bleed into form or JSON bodies." `r.Query` and `r.QueryInto` read only the query string
- **`r.FormValue` is not `input()`**: it is the standard library method on the embedded `*http.Request`. It reads a form body but not a JSON body. The docs say to "prefer `r.Validate` and the input methods above to `r.FormValue` and to decoding `r.Body` yourself."
- **Query filters are lenient**: "`r.Query` and `r.QueryInto` are lenient for optional fields." A bad optional value such as `?page=abc` or `?page=0` (which fails `rule.Min(1)`) is dropped and the field keeps its starting value, so the Correct `Index` gives page `1` as the PHP `max(1, ...)` above does. They differ on `?page=3.5`: PHP's `integer()` casts it to `3`, while Go drops it and keeps `1`. If the PHP app instead ran `$request->validate(['page' => ['integer', 'min:1']])`, which rejects those values (a `422` for a JSON request, a redirect back for a browser), the lenient Go version changes that behaviour. To reject them, make the field required: a field required by `rule.Required` or by a conditional presence rule fails the request, and then with a `400`, not a `422`
- **Tested on go.laravel.com v0.3.0**: the `r.FormValue` handler answered `422` with the message "The title field is required." to the JSON body `{"title":"Hello"}` and `201` to the same field as a form body. The Correct `Store` answered `201` to both. A POST with `title` only in the query string and `{}` as the body answered `422`. `?page=abc`, `?page=0` and `?page=3.5` gave `{"page":1}`; `?page=3` gave `{"page":3}`. With `page` required by `rule.Required`, `?page=abc` and `?page=0` answered `400`

## Incorrect

```go
package posts

import (
	"strconv"

	"go.laravel.com/web"
)

// Store answers POST /posts.
// PHP: $title = $request->input('title');
func Store(r *web.Request) *web.Response {
	title := r.FormValue("title")
	if title == "" {
		return web.Invalid("title", "The title field is required.")
	}

	return web.Created(map[string]string{"title": title})
}

// Index answers GET /posts.
// PHP: $page = $request->integer('page', 1);
func Index(r *web.Request) *web.Response {
	page, err := strconv.Atoi(r.FormValue("page"))
	if err != nil {
		page = 1
	}

	return web.JSON(map[string]int{"page": page})
}
```

## Correct

```go
package posts

import (
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"
)

type StorePost struct {
	Title string `json:"title"`
}

func (f *StorePost) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Title, rule.Required, rule.Max(255)),
	)
}

// Store answers POST /posts. r.Validate reads JSON, form and multipart bodies.
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[StorePost]()
	if err != nil {
		return web.Fail(err)
	}

	return web.Created(map[string]string{"title": form.Title})
}

type PostFilters struct {
	Page int `json:"page"`
}

func (f *PostFilters) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Page, rule.Min(1)),
	)
}

// Index answers GET /posts. r.QueryInto reads only the query string.
func Index(r *web.Request) *web.Response {
	filters := PostFilters{Page: 1}
	if err := r.QueryInto(&filters); err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]int{"page": filters.Page})
}
```

Reference: `<docs>/requests.md` (Retrieving input, Query string input, The raw body and JSON, Old input, Cookies) · `<docs>/handlers.md` (Reading the request) · `<docs>/middleware.md` (Laravel's default middleware) · Internal: `http-form-requests`, `http-middleware-session`
