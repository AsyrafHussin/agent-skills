---
title: Build File Paths from the Base Path, Not the Working Directory
impact: MEDIUM
impactDescription: Prevents file reads that fail under go test or under a process manager started in another directory
tags: laravel-go, configuration, base-path, storage-path, deployment, testing
---

## Build File Paths from the Base Path, Not the Working Directory

**Impact: MEDIUM (Prevents file reads that fail under go test or under a process manager started in another directory)**

## Why It Matters

- **Relative paths follow the working directory**: `os.ReadFile("storage/app/..")` resolves against wherever the process was started. `go test` runs each package in its own directory (`tests/feature`, for example), and a process manager may start the binary anywhere
- **Laravel resolves its own paths against the base path**: "To build a path to a file in one of them, use the `App` section's `StoragePath` and `PublicPath` methods, which join their arguments onto the directory". "While you develop, the base path is the directory that holds your `go.mod` file, whichever directory you run `laravel` or `go test` from. A deployed binary has no `go.mod` file beside it, so its base path is the directory you start it from"
- **`APP_BASE_PATH` does not move `.env`**: "If a process manager starts your binary from somewhere else, set `APP_BASE_PATH` to the directory that holds `public` and `storage`". But "Laravel still reads `.env` from the directory that holds `go.mod`, or from the directory you start a deployed binary in, rather than from the base path", so started elsewhere, the other settings must come from the process environment too
- **Tested on go.laravel.com v0.1.0**: under `go test`, reading a file with a path relative to the working directory failed with "no such file or directory", while the same file read through `config.From(ctx).App.StoragePath(..)` returned its contents

## Incorrect

```go
package reports

import (
	"context"
	"os"
	"path/filepath"
)

// ❌ Relative to the working directory: fails under go test and when started elsewhere
func Latest(ctx context.Context) ([]byte, error) {
	return os.ReadFile(filepath.Join("storage", "app", "reports", "latest.csv"))
}
```

## Correct

```go
package reports

import (
	"context"
	"os"

	"go.laravel.com/config"
)

// ✅ Relative to the application's base path, wherever the process runs
func Latest(ctx context.Context) ([]byte, error) {
	return os.ReadFile(config.From(ctx).App.StoragePath("app", "reports", "latest.csv"))
}
```

## Why

- **The same code works locally, in tests and in production**
- **For files your app stores, prefer the `storage` package** (`storage.Get`, `storage.Put`), which uses the disk's configured root and also works with S3 (`ops-private-files`)

Reference: `<docs>/configuration.md` (The base path) · `<docs>/deployment.md` (What goes on the server) · Internal: `ops-private-files`
