---
title: Rewrite Blade Views as MiniJinja Templates
impact: MEDIUM
impactDescription: Avoids Blade syntax that renders as plain text, forms without a CSRF token, and views that fail on a missing variable
tags: laravel-rust, laravel-php, porting, blade, templates, views, minijinja
---

## Rewrite Blade Views as MiniJinja Templates

**Impact: MEDIUM (Avoids Blade syntax that renders as plain text, forms without a CSRF token, and views that fail on a missing variable)**

## In Laravel PHP

```php
{{-- resources/views/profile.blade.php --}}
@extends('layouts.app')

@section('content')
    <form method="POST" action="/profile">
        @csrf
        <input name="name" value="{{ old('name', $user->name) }}">
        @error('name') <p>{{ $message }}</p> @enderror
    </form>

    @can('delete', $user) <button>Delete</button> @endcan
@endsection
```

## What Changes

- **No Blade**: views are `.html` files in `resources/views/` rendered by MiniJinja, a Jinja dialect. `view("profile", data! { user })` from a handler
- **Syntax**: `{% extends "layouts.app" %}` and `{% block content %}`, `{% if %}`, `{% for %}` with `loop.index`, `{% macro %}` and `{% import %}` for components. Variables have no `$`; properties use `.` (`user.name`)
- **Helpers**: `{{ csrf_field() }}` for `@csrf`, `old(..)`, `error(..)`, `session(..)`, `route("posts::show", post)`
- **A bad token is a `403`, not PHP's `419`**: when a request must carry the token (one that fails the `Sec-Fetch-Site` check) and the token is missing or wrong, "the middleware rejects the request with a `403` response carrying an `X-CSRF-Error: token-mismatch` header". Frontend code ported from PHP that checks for status `419` (an Inertia `httpException` listener, a `fetch` handler) must check that header instead, or an expired form looks like an authorization denial. Laravel for Rust before 0.3 also answered `419`; the upgrade guide shows the `TokenMismatch` error to match in `src/app.rs`. Tested on laravel-rust 0.4.0: a form post marked cross-site, without a token, got `403` with that header
- **Escaping**: `{{ .. }}` escapes; `|safe` does not. There is no `{!! !!}`
- **Missing variables fail**: "Referencing or looping over a variable that wasn't passed to the view fails with an error rather than rendering an empty string." Use `is defined`
- **No `@can`**: evaluate abilities in the handler and pass booleans (`auth-policies`)
- **Route names in templates are strings**: "renaming a handler or module breaks any template that names it"
- **Deployed beside the binary**: views are read from disk at runtime

Most Inertia apps only have the root view `resources/views/app.html` and mail views; the pages are React.

## Incorrect

```html
<!-- resources/views/profile.html -->
<!-- ❌ Blade directives are not MiniJinja: @csrf is printed as text, and no token is sent -->
<form method="POST" action="/profile">
    @csrf
    <input name="name" value="{{ name }}">
</form>
```

Tested on laravel-rust 0.4.0: the page contained the text `@csrf` and no `_token` input; the version below rendered `<input type="hidden" name="_token" ..>`.

## Correct

```html
<!-- resources/views/profile.html -->
<!-- ✅ MiniJinja helpers -->
<form method="POST" action="/profile">
    {{ csrf_field() }}
    <input name="name" value="{{ old("name", name) }}">
    {% if error("name") %}<p>{{ error("name") }}</p>{% endif %}
</form>
```

## Why

- **The form posts with a token**: `csrf_field()` renders the hidden `_token` input that requests without a same-origin `Sec-Fetch-Site` need
- **Templates fail loudly**: a variable missing from `data! {}` is an error in development, instead of an empty string in production

Reference: `<docs>/views.md` · `<docs>/templates.md` · `<docs>/csrf.md` · Internal: `view-inertia`, `auth-policies`
