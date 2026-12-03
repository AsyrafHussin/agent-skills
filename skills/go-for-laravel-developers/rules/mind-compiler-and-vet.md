---
title: Treat Compiler and go vet Errors as Bug Reports, Not Noise
impact: CRITICAL
impactDescription: Stops errors from being silenced with _ and bad input from quietly becoming zero
tags: go, php, laravel, compiler, vet, unused, errors
---

## Treat Compiler and go vet Errors as Bug Reports, Not Noise

**Impact: CRITICAL (Stops errors from being silenced with _ and bad input from quietly becoming zero)**

## In PHP

```php
<?php
use App\Models\NeverUsed; // an unused import is fine

function quantity(string $input): int
{
    $unused = 'fine too';
    return (int) $input; // bad input quietly becomes 0
}

assert(quantity('abc') === 0);
assert(sprintf('%d items', 'abc') === '0 items'); // a wrong argument type is not an error
```

PHP runs this without a word. Unused variables and imports are allowed, `(int) 'abc'` is `0`, and `sprintf` turns a string into `0` for `%d`. PHPStan would flag some of it, but only if you run it.

## What Changes

- **Unused variables do not compile**: the spec allows it ("A compiler may make it illegal to declare a variable inside a function body if the variable is never used"), and the Go compiler does. `go build` stops with `declared and not used: total`
- **Unused imports do not compile**: "It is illegal for a package to import itself, directly or indirectly, or to directly import a package without referring to any of its exported identifiers." The error is `"os" imported and not used`. Remove the import, or use a blank import (`import _ "path"`) when you need only its side effects
- **The error usually points at a real bug**: an unused `err` means an error nobody checks. Do not silence it with `_ = err` or `n, _ :=`; handle it or return it (`err-exceptions-to-errors`)
- **`go vet` is the PHPStan you always run**: "Vet examines Go source code and reports suspicious constructs, such as Printf calls whose arguments do not align with the format string." For `fmt.Sprintf("%d items", "abc")` it reports `fmt.Sprintf format %d has arg "abc" of wrong type string`; run without vet, the program prints `%!d(string=abc) items`, where PHP printed `0 items`
- **Vet is a heuristic, not a proof**: its doc says it "does not check every possible problem and depends on unreliable heuristics". `go vet` reports nothing for the Incorrect code below
- **Tested with Go 1.27**: a test runs `go build` on a file with an unused variable and import and finds `"os" imported and not used` and `declared and not used: total`; `go vet` on the `Sprintf` file reports the wrong-type message and `go run` prints `%!d(string=abc) items`; the Incorrect `Quantity` returns `0` for `"abc"`, `"12abc"` and `""`; the Correct one returns the error `strconv.Atoi: parsing "abc": invalid syntax`

## Incorrect

```go
package incorrect

import "strconv"

// ❌ PHP habit: silence the compiler the way an unused variable is ignored in PHP
func Quantity(input string) int {
	n, err := strconv.Atoi(input)
	_ = err // only here to stop "declared and not used"
	return n
}
```

## Correct

```go
package correct

import "strconv"

// ✅ The compiler asked about err: answer it by returning it
func Quantity(input string) (int, error) {
	n, err := strconv.Atoi(input)
	if err != nil {
		return 0, err
	}
	return n, nil
}
```

Reference: The Go Specification (Variable declarations, Import declarations) · package `cmd/vet` · package `strconv` · Internal: `tool-vet-fmt-lint`, `err-exceptions-to-errors`, `types-numbers-and-conversions`
