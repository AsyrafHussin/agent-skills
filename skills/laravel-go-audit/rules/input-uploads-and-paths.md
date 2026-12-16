---
title: Store Uploads Under Generated Names and Read Files Only Through a Disk
impact: CRITICAL
impactDescription: Prevents overwriting other users' files, serving uploaded HTML outside the sandbox, and reading .env through ../ paths
tags: laravel-go, audit, uploads, path-traversal, storage, downloads
---

## Store Uploads Under Generated Names and Read Files Only Through a Disk

**Impact: CRITICAL (Prevents overwriting other users' files, serving uploaded HTML outside the sandbox, and reading .env through ../ paths)**

## Why It Matters

- **Risk**: The safe path is the default. `Store` gives the file "a unique, randomly generated name with the right extension", and storage disks refuse a path that starts with `/` or has a `..` segment (`fs.ErrInvalid`); a local disk is opened as an `os.Root`, "so no path, symbolic link included, reaches outside it." The holes are the calls that skip this:
  - `StoreAs` with the browser's name: "Never pass the upload's `Name` to `StoreAs`, since users control that value and could overwrite another user's file."
  - `web.File`, `web.Download`, `os.Open` or `os.ReadFile` with a path built from the request. These read the operating system's files, and for `web.File` "Relative paths resolve against the application base path", with no check for `..`
  - Disk paths handed to other code: `storage.Path` and `Disk.Path` (since v0.4.0) return a local file's real path, and "Laravel's own reads and writes refuse a symbolic link that leads outside the disk's root, but a program you hand the path to follows it". A path from a disk passed to `os.Open`, `process.Run` or a library is outside the disk's protection (docs, not tested)
  - Upload rules that check only `rule.File`, so any type is stored. Laravel reads the type from the bytes ("not by trusting the name the user gave it"), so `rule.Image` or `rule.Mimes` is a real check. How bad a stored HTML file is depends on how it is served: `web.DiskFile` and `web.DiskDownload`, which the `/storage` mounts also use, send `Content-Security-Policy: sandbox; default-src 'none'` and `X-Content-Type-Options: nosniff`, "so stored HTML cannot execute scripts on your origin". The disk sets that header before outer route middleware runs, and `WithHeader` replaces a header, so an app middleware that sets its own `Content-Security-Policy` (such as the nonce middleware in the Vite docs) replaces the sandbox. It becomes stored XSS when served another way (`web.File`, the web server reading the storage folder directly, a bucket URL), or when the app's own policy still allows the file's scripts
- **Impact**: A user replaces another user's document or downloads `.env` with the app key and database password (CRITICAL). An upload of any type is LOW while every path that serves it goes through a disk response and no middleware replaces its `Content-Security-Policy`; MEDIUM when a replacement policy still blocks the file's scripts (such as a nonce policy); HIGH when the file is served another way or the replacement allows its scripts
- **How to find it**: `grep -rnE 'StoreAs\(|web\.(File|Download)\(|os\.(Open|OpenFile|ReadFile|Create|WriteFile|Remove)\(|filepath\.Join\(|\.Path\(' --include=*.go .` and trace each name and path to `.Name`, `r.PathValue`, `r.Query`, `r.URL.Query()` or a form field. For each `*web.Upload` field, check its rules for `Image` or `Mimes` and `Max`. For private files on the `public` disk, see laravel-go-best-practices, `ops-private-files`
- **Tested on go.laravel.com v0.4.0**: against the Incorrect handlers, two users uploading `report.pdf` were both stored at `documents/report.pdf`, which then held the second user's file; an HTML file was stored, and served with `web.DiskFile` it carried the sandbox `Content-Security-Policy` and `nosniff` headers, but behind a route middleware that sets `Content-Security-Policy: frame-ancestors 'self'` only that policy was sent; and `?name=../../../../.env` returned `200` with the app's `.env`. Against the Correct handlers, each upload got a random `.pdf` name under `documents/<user id>/`, the HTML file got `422` "The document field must be a file of type: pdf.", the owner got `200` for their file, another user got `404` for the same name, and the `../` request got `404`

## Incorrect

```go
package documents

import (
	"go.laravel.com/storage"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"
)

type UploadForm struct {
	Document *web.Upload `json:"document"`
}

func (f *UploadForm) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Document, rule.Required, rule.File),
	)
}

// ❌ Any type, stored under the name the browser sent, in one folder for every user
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[UploadForm]()
	if err != nil {
		return web.Fail(err)
	}

	path, err := form.Document.StoreAs(r, storage.From(r), "documents", form.Document.Name)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"path": path})
}

// ❌ ?name= joins a local path, so ../ climbs out of the folder
func Show(r *web.Request) *web.Response {
	return web.Download("storage/app/private/documents/"+r.URL.Query().Get("name"), "")
}
```

## Correct

```go
package documents

import (
	"fmt"

	"go.laravel.com/storage"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type UploadForm struct {
	Document *web.Upload `json:"document"`
}

func (f *UploadForm) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Document, rule.Required, rule.Mimes("pdf"), rule.Max(10240)),
	)
}

// ✅ PDFs only, under a random name, in the signed-in user's folder
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[UploadForm]()
	if err != nil {
		return web.Fail(err)
	}
	user := r.User[models.User]()

	path, err := form.Document.Store(r, storage.Use("local"), fmt.Sprintf("documents/%d", user.ID))
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"path": path})
}

// ✅ Read through the disk, which refuses .., from the user's own folder
func Show(r *web.Request) *web.Response {
	user := r.User[models.User]()

	return web.DiskDownload(storage.Use("local"), fmt.Sprintf("documents/%d/%s", user.ID, r.URL.Query().Get("name")), "")
}
```

## Why

- **Laravel names the file, the user's ID names the folder**: no upload can replace another user's file, and a download can only read the signed-in user's folder
- **The `local` disk by name**: `storage.From` uses whatever `FILESYSTEM_DISK` names, which may be the `public` disk that anyone reads from `/storage`; naming `local` keeps the files private
- **`web.DiskDownload` reads through the disk**, which answers `404` for a `..` path instead of reading outside it
- **`Mimes("pdf")` checks the bytes**, so a renamed HTML file is refused
- **In a real app, save the returned path on a record** with its owner, and authorize by the record (`access-authorize-records`)

Reference: `<docs>/filesystem.md` (File uploads, Downloading files, File paths) · `<docs>/requests.md` (Retrieving uploaded files, Keeping uploaded files) · `<docs>/validation.md` (Files) · Internal: `access-authorize-records`, `laravel-go-best-practices`
