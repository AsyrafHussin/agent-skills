# Go for Laravel Developers

Write Go for Laravel and PHP developers, review Go for PHP habits, and explain Go in PHP terms. 29 rules across 9 categories.

**Version:** 1.0.0 (December 2026)

**Targets:** Go 1.27 (standard library only) and PHP 8.3+; every Go block is a file of a test lab, every PHP block runs with assertions on PHP 8.4, and each rule records what its tests asserted

## Overview

A PHP developer's habits compile in Go and do something else. For example, each of these compiles:

- Sorting or appending to a slice a function received changes the caller's data, where a PHP array would have been copied
- Writing to a map declared with `var m map[string]int` panics with `assignment to entry in nil map`
- `strconv.Atoi("12abc")` returns an error where `(int) "12abc"` gives `12`, and an `int32` multiplication wraps to a negative number
- A nil `*ValidationError` returned as `error` is not `nil`, so `if err != nil` is true
- `err == ErrNotFound` is false once the error is wrapped with `%w`
- A package-level map written by handlers ends the server with `fatal error: concurrent map writes`
- A panic that its own goroutine does not recover ends the whole program, not one request
- `slices.SortFunc` is not guaranteed to keep equal elements in order (it reordered them in the tests); Laravel's `sortBy` keeps them

This skill is about the language. For the framework in Laravel for Go use `laravel-php-to-go`, `laravel-go-best-practices`, `laravel-go-testing` and `laravel-go-audit`. For Rust use `rust-for-laravel-developers`.

## Rules

| Rule | Category | What changes from PHP |
|---|---|---|
| `mind-compiler-and-vet` | Mindset | Unused variables and imports do not compile; `go vet` catches format mistakes PHP would print |
| `mind-long-running-process` | Mindset | Package-level state is shared by every request; a variable written by handlers races |
| `mind-syntax-habits` | Mindset | No truthiness, `:=` shadowing, no default arguments |
| `val-structs-copy-and-pointers` | Values and Pointers | Assignment and value receivers copy the struct |
| `val-slices-share-backing-arrays` | Values and Pointers | Sorting or appending to a slice can change the caller's data |
| `val-closures-and-loop-variables` | Values and Pointers | Closures share variables; the `go` line in `go.mod` decides loop-variable behaviour |
| `types-nil-and-zero-values` | Types | Writing to a nil map panics; `""` and missing look the same without a pointer |
| `types-php-arrays-to-slices-maps-structs` | Types | Structs for records; JSON numbers in `map[string]any` are `float64` |
| `types-maps-are-unordered` | Types | Sort the keys before output that needs an order |
| `types-strings-bytes-runes` | Types | `len` counts bytes; index and slice by rune for text |
| `types-numbers-and-conversions` | Types | Integer division truncates, overflow wraps, `strconv.Atoi` rejects what `(int)` accepts |
| `types-enums-with-constants` | Types | Typed constants; `go vet` does not report a missing `switch` case |
| `err-exceptions-to-errors` | Errors | Check every returned error; ignored errors compile |
| `err-wrapping-is-and-as` | Errors | `==` fails after wrapping; use `errors.Is` and `errors.As` |
| `err-panic-and-recover` | Errors | A panic not recovered in its own goroutine ends the whole program |
| `err-nil-interface-is-not-nil` | Errors | A nil `*MyError` returned as `error` is not `nil` |
| `iface-implicit-small-interfaces` | Interfaces and Generics | Accept small interfaces, return structs |
| `iface-embedding-not-inheritance` | Interfaces and Generics | An embedded type's method never calls the outer type's "override" |
| `iface-generics` | Interfaces and Generics | Type parameters instead of `any` and type assertions |
| `iface-magic-methods-to-interfaces` | Interfaces and Generics | `String()`, `MarshalJSON`, tags; unexported fields are skipped by `encoding/json` |
| `coll-collection-to-loops-and-slices` | Collections | Loops and `slices`; `slices.DeleteFunc` changes the caller's slice |
| `coll-sort-group-unique` | Collections | `slices.SortFunc` is not guaranteed stable; groups come back unordered |
| `conc-goroutines-wait-and-errors` | Concurrency | Wait with `sync.WaitGroup` and collect errors |
| `conc-shared-state-and-races` | Concurrency | Concurrent map writes are fatal; run tests with `-race` |
| `conc-context-cancellation` | Concurrency | Take `ctx` first and stop when it is done |
| `mod-composer-to-go-modules` | Modules and Packages | `go.mod` and `go.sum`; v2+ modules need `/v2` in the import path |
| `mod-namespaces-to-packages` | Modules and Packages | Directories are packages; capital letters export; `internal/` and import cycles are build errors |
| `tool-vet-fmt-lint` | Tooling | `go vet` and `gofmt -l` (which exits 0); third-party linters are optional |
| `tool-tests` | Tooling | Table tests with `t.Run`; `t.Cleanup` for parallel subtests; `-count=1` skips the cache |

## Installation

```bash
npx skills add AsyrafHussin/agent-skills --skill go-for-laravel-developers
```

## References

- [The Go Programming Language Specification](https://go.dev/ref/spec)
- [The Go Memory Model](https://go.dev/ref/mem)
- [Go standard library](https://pkg.go.dev/std)
- [Laravel for Go](https://laravel.com/go)

## License

MIT
