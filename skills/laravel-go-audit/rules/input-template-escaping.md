---
title: Report template.HTML, web.HTML and Other Escape Hatches Fed by User Text
impact: CRITICAL
impactDescription: Prevents stored and reflected XSS through markup the app marks as safe
tags: laravel-go, audit, xss, templates, views, escaping
---

## Report template.HTML, web.HTML and Other Escape Hatches Fed by User Text

**Impact: CRITICAL (Prevents stored and reflected XSS through markup the app marks as safe)**

## Why It Matters

- **Risk**: Views are `html/template` files, and "Every value is escaped for the place it appears, so user input that contains a `<script>` tag shows as text and never runs." Also, "A `javascript:` link that a user typed renders as `#ZgotmplZ`, which goes nowhere". "Mail views are `html/template` files in `resources/views`", so they escape the same way. The holes are the values code marks as safe: `template.HTML`, `template.URL`, `template.JS`, `template.HTMLAttr` and `template.CSS` are written as they are, and `web.HTML` sends its string with no template at all. The docs: "Never convert untrusted user input to `template.HTML` without escaping or sanitizing it first."
- **Impact**: The attacker's script runs in the victim's session on your domain: it can read the page, send requests as the victim and change their account
- **How to find it**: `grep -rnE 'template\.(HTML|URL|JS|JSStr|HTMLAttr|CSS|Srcset)\(|web\.HTML\(' --include=*.go .` and `grep -rn '"text/template"' --include=*.go .`. Trace each value to user text (post bodies, names, comments, query parameters) or to a Markdown renderer that passes raw HTML through. For Inertia pages, `grep -rn dangerouslySetInnerHTML resources/js` and trace the prop. Do not report plain `{{.Field}}` output in views or mail views
- **Tested on go.laravel.com v0.1.0**: the Incorrect page rendered the post body `line one\n<script>alert(1)</script>` as `line one<br><script>alert(1)</script>`, and the greeting returned `<p>Hello, <img src=x onerror=alert(1)></p>` for that `?name=`. The Correct page rendered `line one<br>&lt;script&gt;alert(1)&lt;/script&gt;`, and the greeting `<p>Hello, &lt;img src=x onerror=alert(1)&gt;</p>`. On both, the plain string title `<b>bold</b>` was escaped, and in a separate view `javascript:alert(1)` in an `href` rendered as `#ZgotmplZ`

## Incorrect

```go
package posts

import (
	"html/template"
	"strings"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type ShowPage struct {
	Title string
	Body  template.HTML
}

// ❌ template.HTML keeps the line breaks, and any <script> the author wrote
func Show(r *web.Request) *web.Response {
	post, err := model.Find[models.Post](r, r.PathValue("post"))
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	var body string
	if post.Body != nil {
		body = *post.Body
	}

	return web.View("posts.show", ShowPage{
		Title: post.Title,
		Body:  template.HTML(strings.ReplaceAll(body, "\n", "<br>")),
	})
}

// ❌ web.HTML sends the string as it is
func Greeting(r *web.Request) *web.Response {
	return web.HTML("<p>Hello, " + r.URL.Query().Get("name") + "</p>")
}
```

The view, `resources/views/posts/show.html`, is the same for both:

```html
<article>
    <h1>{{.Title}}</h1>
    <div class="body">{{.Body}}</div>
</article>
```

## Correct

```go
package posts

import (
	"html"
	"html/template"
	"strings"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type ShowPage struct {
	Title string
	Body  template.HTML
}

// ✅ The text is escaped first, so only the <br> tags added here are markup
func Show(r *web.Request) *web.Response {
	post, err := model.Find[models.Post](r, r.PathValue("post"))
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	var body string
	if post.Body != nil {
		body = *post.Body
	}

	return web.View("posts.show", ShowPage{
		Title: post.Title,
		Body:  template.HTML(strings.ReplaceAll(template.HTMLEscapeString(body), "\n", "<br>")),
	})
}

// ✅ The name is escaped before it joins the markup
func Greeting(r *web.Request) *web.Response {
	return web.HTML("<p>Hello, " + html.EscapeString(r.URL.Query().Get("name")) + "</p>")
}
```

## Why

- **Escape first, then add your own markup**: after `template.HTMLEscapeString`, the only tags in the value are the `<br>` tags the code added, so `template.HTML` is true
- **A string needs no help**: if the page does not need markup in the value, pass a `string` and let the view escape it
- **Markdown**: when the renderer can pass raw HTML through, run its output through an HTML sanitizer before `template.HTML`
- **Inertia**: props are sent as JSON. The docs' pagination component uses `dangerouslySetInnerHTML` only for the link labels Laravel builds; the same code on a user's text is the same hole

Reference: `<docs>/templates.md` (Escaping, Passing data to scripts) · `<docs>/views.md` (Passing markup) · `<docs>/mail.md` (Mail views) · Internal: `data-inertia-props`
