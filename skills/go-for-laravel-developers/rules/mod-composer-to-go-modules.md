---
title: Map Composer to Go Modules, Including v2+ Import Paths
impact: MEDIUM
impactDescription: Avoids broken upgrades to v2+ dependencies, hand-edited go.mod files and missing setup steps Composer scripts used to run
tags: go, php, laravel, composer, go-modules, go-mod, go-sum, semver, dependencies
---

## Map Composer to Go Modules, Including v2+ Import Paths

**Impact: MEDIUM (Avoids broken upgrades to v2+ dependencies, hand-edited go.mod files and missing setup steps Composer scripts used to run)**

## In PHP

```php
<?php
// composer.json: packages by name with a version constraint, PSR-4 autoloading, and scripts Composer runs for you
$composer = json_decode(<<<'JSON'
{
    "require": {
        "php": "^8.4",
        "acme/money": "^2.0"
    },
    "autoload": {
        "psr-4": {"App\\": "app/"}
    },
    "scripts": {
        "post-autoload-dump": ["@php artisan package:discover --ansi"]
    }
}
JSON, true, flags: JSON_THROW_ON_ERROR);

// "^2.0" allows any 2.x release; one version of acme/money is installed into vendor/
assert($composer['require']['acme/money'] === '^2.0');
assert($composer['autoload']['psr-4']['App\\'] === 'app/');
assert(isset($composer['scripts']['post-autoload-dump']));
```

Composer resolves the constraints, writes the exact versions to `composer.lock`, installs into `vendor/`, and runs scripts such as `post-autoload-dump`.

## What Changes

| Composer | Go |
|---|---|
| `composer.json` | `go.mod` (module path, `go` version, `require` lines) |
| `"acme/money": "^2.0"` (a range) | `require example.com/money/v2 v2.0.0` (one exact minimum version) |
| `composer.lock` | `go.sum`: checksums, not a list of versions |
| `composer require acme/money` | `go get example.com/money/v2` |
| `composer remove acme/money` | `go get example.com/money/v2@none`, or delete the imports and run `go mod tidy` |
| `composer install` | Nothing extra: `go build` and `go test` fetch what `go.mod` lists into the module cache |
| `vendor/` (always) | The shared module cache; `vendor/` only if you run `go mod vendor` |
| `scripts` (`post-install-cmd`, `post-autoload-dump`) | None. Run `go generate` yourself |
| `dump-autoload` | None: the import path is the directory |

- **Major version 2 and up is part of the import path**: `example.com/money/v2` is a different module from `example.com/money`. Its `go.mod` says `module example.com/money/v2`, and your code imports `"example.com/money/v2"` (the package name is still `money`). Requiring `example.com/money v2.0.0` fails: `go.mod:5: require example.com/money: version "v2.0.0" invalid: should be v0 or v1, not v2`
- **Two major versions can live in one build**: Composer installs one version of each package; Go can import v1 and v2 side by side (with an import alias), so you can move code over one package at a time
- **Let the go command edit `go.mod`**: `go get` "updates go.mod to require those versions, and downloads source code into the module cache". `go mod tidy` "adds any missing modules necessary to build the current module's packages and dependencies, and it removes unused modules". Commit both `go.mod` and `go.sum`
- **`go.sum` guards against changed downloads**: the go command "computes a cryptographic hash and compares it with a known value to verify the file hasn't changed since it was first downloaded". Known hashes are kept in `go.sum`
- **No install hooks**: "Go generate is never run automatically by go build, go test, and so on. It must be run explicitly." Anything Laravel does in `post-autoload-dump` (package discovery) has no Go equivalent: you wire packages up in code
- **Vendoring is optional**: `go mod vendor` "resets the main module's vendor directory to include all packages needed to build and test all the main module's packages". Most projects do not commit a `vendor/`
- **Tested with Go 1.27**: offline (`GOPROXY=off`) with local modules through `replace`: a `go.mod` requiring `example.com/money v2.0.0` failed with the error above; requiring `example.com/money/v2 v2.0.0` and importing `"example.com/money/v2"` printed `12.50 USD`; a module requiring both `example.com/money v1.4.0` and `example.com/money/v2 v2.0.0` printed `$12.50` then `12.50 USD`

## Incorrect

```text
module example.com/shop

go 1.27

require example.com/money v2.0.0

replace example.com/money => ../money_v2
```

❌ A v2 module required without `/v2`: `go build` stops with `should be v0 or v1, not v2`. (The `replace` line points at a local copy so the lab runs offline; a real project leaves it out.)

## Correct

```text
module example.com/shop

go 1.27

require example.com/money/v2 v2.0.0

replace example.com/money/v2 => ../money_v2
```

```go
package main

import (
	"fmt"

	"example.com/money/v2" // the package name is still money
)

func main() {
	fmt.Println(money.Format(1250, "USD"))
}
```

✅ The module path and the import both end in `/v2`. `money.Format(cents int64, currency string)` is the v2 API of the local module in the lab.

Reference: package `cmd/go` (go get, go mod tidy, go mod vendor, go generate, Module authentication using go.sum) · Internal: `mod-namespaces-to-packages`, `tool-vet-fmt-lint`, `laravel-php-to-go`
