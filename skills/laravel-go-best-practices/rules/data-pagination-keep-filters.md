---
title: Order Paginated Queries and Keep the Filters in the Page Links
impact: MEDIUM
impactDescription: Prevents "next page" links that drop the search or filter, and pages whose order changes from one request to the next
tags: laravel-go, pagination, paginate, appends, withquerystring, orderby
---

## Order Paginated Queries and Keep the Filters in the Page Links

**Impact: MEDIUM (Prevents "next page" links that drop the search or filter, and pages whose order changes from one request to the next)**

## Why It Matters

- **Page links keep only `page`**: "By default, pagination URLs start from the current request's URL and add only the `page` parameter ... The request's other query parameters are left out, so navigating to page 2 drops an active search or sort order". Here page 2 then runs with an empty `status`, a different query from page 1
- **The fix returns a new paginator**: "`WithQueryString`, `Appends`, and `WithPath` each return a new paginator and leave the paginator you called them on unchanged, so return or pass on the paginator they give back". Calling `posts.Appends(..)` on its own line does nothing
- **`Appends` keeps only what you name**; "`WithQueryString` keeps every parameter in the request, including ones your handler never reads"
- **Order the query**: "Always order the query, so each row lands on the same page from one request to the next". End the order with a unique column (`id`) so rows that share a value cannot swap pages
- **Send rows, not models**: `Map` "Returns a new paginator with each item on the current page replaced by what `fn` returns" (`http-responses-send-only-needed`)
- **Tested on go.laravel.com v0.1.0**: with `?status=published`, the `next_page_url` had no `status` parameter after a discarded `Appends` call, and kept `status=published` with the paginator `Appends` returned; the response held only `id` and `title` for each post

## Incorrect

```go
package posts

import (
	"net/url"

	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type Filters struct {
	Status string `json:"status"`
}

// ❌ The result of Appends is thrown away, so page 2 runs with an empty status; no order, so rows can move
func Index(r *web.Request) *web.Response {
	var f Filters
	if err := r.QueryInto(&f); err != nil {
		return web.Fail(err)
	}

	posts, err := model.Query[models.Post]().WhereEq("published", true).WhereEq("status", f.Status).Paginate(r, r.Page(15))
	if err != nil {
		return web.Fail(err)
	}
	posts.Appends(url.Values{"status": {f.Status}})

	return web.JSON(posts.Map(func(p models.Post) PostRow { return PostRow{ID: p.ID, Title: p.Title} }))
}

type PostRow struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}
```

## Correct

```go
package posts

import (
	"net/url"

	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type Filters struct {
	Status string `json:"status"`
}

// ✅ Ordered with a unique tie-breaker, and the returned paginator carries the filter
func Index(r *web.Request) *web.Response {
	var f Filters
	if err := r.QueryInto(&f); err != nil {
		return web.Fail(err)
	}

	posts, err := model.Query[models.Post]().WhereEq("published", true).WhereEq("status", f.Status).OrderByDesc("created_at").OrderByDesc("id").Paginate(r, r.Page(15))
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(posts.
		Appends(url.Values{"status": {f.Status}}).
		Map(func(p models.Post) PostRow { return PostRow{ID: p.ID, Title: p.Title} }))
}

type PostRow struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}
```

## Why

- **Page 2 is page 2 of the same list**, and only published posts are listed
- **The order is the same on every request** while the rows do not change, however many share a `created_at`; rows added or removed between requests can still shift across page boundaries (cursor pagination avoids that for feeds)

Reference: `<docs>/pagination.md` (Paginating query results, Paginator methods, Customizing pagination URLs) · Internal: `http-responses-send-only-needed`, `data-sort-allowlist`
