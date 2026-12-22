---
title: Keep Private Files Off the Public Disk and Serve Them Through a Handler
impact: HIGH
impactDescription: Prevents invoices, exports and ID scans being downloadable by anyone who has or guesses the URL
tags: laravel-go, storage, filesystem, public-disk, downloads, authorization
---

## Keep Private Files Off the Public Disk and Serve Them Through a Handler

**Impact: HIGH (Prevents invoices, exports and ID scans being downloadable by anyone who has or guesses the URL)**

## Why It Matters

- **The `public` disk has no access control**: its files are open to "Anyone, from `/storage`". "The `public` disk stores files that anyone may download, like user avatars". No route, middleware or policy runs; a file at `invoices/42.pdf` is at `/storage/invoices/42.pdf` for anyone, and sequential IDs are easy to guess
- **The default disk is private unless you change it**: `local` is "`storage/app/private` (the default disk)", reached by "Your handlers and temporary URLs". `FILESYSTEM_DISK` picks the default, so check that it names a private disk (not `public`, nor a public bucket) wherever the code relies on it
- **Serve private files from a handler that authorizes**: "Because downloads pass through your handler, you can authorize every request. Use `web.DiskDownload` for private files such as invoices rather than exposing a public URL"
- **Local disks belong to one server**: "A local `storage/` directory belongs to one server, and many hosts erase it on every deploy", so with several servers or ephemeral hosts, use S3-compatible storage (`s3` disk) with the same private-by-default rule
- **Tested on go.laravel.com v0.5.0**: an invoice stored on the `public` disk was served to a guest at `/storage/invoices/<id>.pdf` with `200`; stored on the default disk, it was served to its owner through the handler below, `404` to another user, and not at `/storage` (`route:list` shows the public disk's mount as a regular `GET|HEAD|PUT /storage/{path...}` route; the default disk's mount, `/storage/private/local/{path...}`, answered `404` without a signed URL)

## Incorrect

```go
package invoices

import (
	"context"
	"fmt"

	"go.laravel.com/storage"
)

// ❌ Anyone can download /storage/invoices/<id>.pdf, no login needed
func Save(ctx context.Context, orderID int64, pdf []byte) error {
	return storage.Use("public").Put(ctx, fmt.Sprintf("invoices/%d.pdf", orderID), pdf)
}
```

## Correct

```go
package invoices

import (
	"context"
	"fmt"
	"net/http"

	"go.laravel.com/model"
	"go.laravel.com/storage"
	"go.laravel.com/web"

	"app/models"
)

// ✅ The default disk (FILESYSTEM_DISK) is a private one
func Save(ctx context.Context, orderID int64, pdf []byte) error {
	return storage.Put(ctx, fmt.Sprintf("invoices/%d.pdf", orderID), pdf)
}

// ✅ Only the order's owner gets the file; everyone else gets 404
func Download(r *web.Request) *web.Response {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return web.Fail(err)
	}
	if user := models.CurrentUser(r); user == nil || user.ID != order.UserID {
		return web.Abort(http.StatusNotFound)
	}

	return web.DiskDownload(storage.From(r), fmt.Sprintf("invoices/%d.pdf", order.ID), "Invoice.pdf")
}
```

## Why

- **Every download is authorized**, and a guessed URL leads nowhere
- **Use the `public` disk only for files meant for everyone**, such as avatars and product images

Reference: `<docs>/filesystem.md` (Configuration, The public disk, Downloading files, Temporary URLs) · `<docs>/deployment.md` (What goes on the server)
