---
title: Use go vet and gofmt Where You Used PHPStan and Pint
impact: MEDIUM
impactDescription: Catches format-string bugs, copied locks and lost cancel functions before they run, and ends style debates
tags: go, php, laravel, go-vet, gofmt, phpstan, pint, linting, ci
---

## Use go vet and gofmt Where You Used PHPStan and Pint

**Impact: MEDIUM (Catches format-string bugs, copied locks and lost cancel functions before they run, and ends style debates)**

## In PHP

```php
<?php
// PHP runs this with no warning: a non-numeric string formatted with %d becomes 0
$label = sprintf('%d items', 'twelve');
assert($label === '0 items');

// A wrong argument count is caught only when the line runs
try {
    sprintf('%d items in %s', 12);
    assert(false);
} catch (ArgumentCountError $e) {
    assert(str_contains($e->getMessage(), 'arguments are required'));
}
```

PHP itself checks little before a line runs; a Laravel project adds static analysis (PHPStan or Larastan) and a formatter (Pint) as Composer dev packages, each with its own config.

## What Changes

- **The compiler is the first check**: type errors, unknown names, unused imports and unused local variables stop `go build` (see `mind-compiler-and-vet`)
- **`go vet` is built in**: it "examines Go source code and reports suspicious constructs, such as Printf calls whose arguments do not align with the format string." Run `go vet ./...` in CI. Useful checks for PHP habits: `printf` (format verbs vs argument types), `copylocks` (a `sync.Mutex` copied by value), `lostcancel` (a discarded `context` cancel function), `unusedresult`, `httpresponse`. It warns but does not prove: it "depends on unreliable heuristics, so it should be used as guidance only"
- **`go test` runs part of vet**: "Only a high-confidence subset of the default go vet checks are used." That subset includes `printf` but not `copylocks` or `lostcancel`, so run `go vet` as well
- **`gofmt` has no config**: one format for every Go project ("It uses tabs for indentation and blanks for alignment."). `gofmt -l` lists files that differ, `gofmt -w` rewrites them, and `go fmt ./...` "runs the command 'gofmt -l -w' on the packages named by the import paths". `gofmt -l` exits 0 even when it lists files, so CI checks that its output is empty: `test -z "$(gofmt -l .)"`
- **Third-party linters are optional**: tools such as staticcheck add more checks on top of vet. They are separate installs, not part of Go
- **Wrong format verbs do not throw**: at run time `fmt.Sprintf("%d items", "twelve")` returns `%!d(string=twelve) items`, a string with the error in it, not an exception. Only vet catches it early

| PHP | Go |
|---|---|
| `php -l` (syntax) | `go build ./...` (syntax and types) |
| PHPStan / Larastan | `go vet ./...`, plus an optional third-party linter |
| Pint (configurable) | `gofmt` / `go fmt ./...` (not configurable) |
| `composer require --dev phpstan/phpstan` | Nothing to install: vet and gofmt ship with Go |

- **Tested with Go 1.27**: the incorrect file compiles and `Label("twelve")` returned `%!d(string=twelve) items`; `go vet` on it failed with `Items passes lock by value: lab/tool_vet_fmt_lint/testdata/vetbad.Cart contains sync.Mutex` and `fmt.Sprintf format %d has arg count of wrong type string`; `go vet` on the correct package passed and `Label(12)` returned `12 items`; `gofmt -l` listed an unformatted file with exit status 0, and after `gofmt -w` the file read `func Total(a, b int) int { return a + b }` and was no longer listed

## Incorrect

```go
package vetbad

import (
	"fmt"
	"sync"
)

type Cart struct {
	mu    sync.Mutex
	items int
}

// ❌ Compiles, but go vet reports both functions

// c is passed by value, so the Mutex inside it is copied
func Items(c Cart) int {
	c.mu.Lock()
	defer c.mu.Unlock()
	return c.items
}

// count is a string (from a form, PHP style) but the verb is %d
func Label(count string) string {
	return fmt.Sprintf("%d items", count)
}
```

## Correct

```go
package correct

import (
	"fmt"
	"sync"
)

type Cart struct {
	mu    sync.Mutex
	items int
}

// ✅ A pointer: every caller locks the same Mutex
func Items(c *Cart) int {
	c.mu.Lock()
	defer c.mu.Unlock()
	return c.items
}

// ✅ The verb matches the type
func Label(count int) string {
	return fmt.Sprintf("%d items", count)
}
```

Reference: package `cmd/vet` · package `cmd/gofmt` · package `cmd/go` (go fmt, go test) · package `fmt` · Internal: `mind-compiler-and-vet`, `conc-shared-state-and-races`, `conc-context-cancellation`, `tool-tests`
