---
title: Keep Template Escaping On
impact: HIGH
impactDescription: Prevents cross-site scripting in server-rendered views
tags: laravel-rust, audit, xss, templates, minijinja, views
---

## Keep Template Escaping On

**Impact: HIGH (Prevents cross-site scripting in server-rendered views)**

## Why It Matters

- **Risk**: "Every value output with `{{ ... }}` is HTML-escaped automatically" in views under `resources/views/`. Two filters undo that:
  - `|safe`: "Only use `safe` on HTML you trust, since unescaped user input can inject scripts into your page"
  - `|tojson` in a double-quoted attribute: "Because `tojson` doesn't escape double quotes, user data could break out of the attribute"
- **Impact**: Script runs in another user's browser with their session: stored XSS when the value comes from the database
- **Where it applies**: Laravel for Rust views and templates (the root view `resources/views/app.html`, mail and other `.html` views). Inertia pages are React; for those, see `dangerouslySetInnerHTML` in the frontend review
- **From Rust code too**: `Html::raw(..)` sends HTML as written, whether a handler returns it or passes it to a view with `with_html`. The docs warn: "Never pass untrusted user input directly to `Html::raw` without escaping or sanitizing it first"
- **How to find it**: Grep `resources/views/` for `|safe` and `|tojson`, and `src/` for `Html::raw` and `with_html`. For each, trace the value back to user input

## Incorrect

```html
<!-- resources/views/profile.html -->
<!-- ❌ bio is user input -->
<p>{{ bio|safe }}</p>
<div data-bio="{{ bio|tojson }}"></div>
```

Tested on laravel-rust 0.1.4: a `bio` of `"><script>alert(1)</script>` rendered as a real `<script>` element through `|safe`. A `bio` of `x onmouseover=alert(1) y` rendered `<div data-bio=""x onmouseover=alert(1) y""></div>`, so `onmouseover` became an attribute of the element.

## Correct

```html
<!-- resources/views/profile.html -->
<!-- ✅ Escaped text; JSON inside single quotes -->
<p>{{ bio }}</p>
<div data-bio='{{ bio|tojson }}'></div>
```

The same inputs rendered as `&quot;&gt;&lt;script&gt;...` and stayed inside the attribute value. Inside `<script>`, use `|js` as the docs show.

## Why

- **Escaping is the default for a reason**: Only HTML your code built from trusted parts, or sanitized first, should skip it
- **Grade by source**: A `|safe` on a value only admins can set is lower than one any user can set, but say who can set it

Reference: `<docs>/templates.md` (Escaping, Passing data to scripts) · `<docs>/views.md` (Passing markup) · Internal: `data-serialize-models`
