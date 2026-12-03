---
title: Closures Share Variables; They Do Not Copy Them Like use()
impact: CRITICAL
impactDescription: Avoids callbacks that all see the last value of a reused variable
tags: go, php, laravel, closures, loops, loopvar, go-mod
---

## Closures Share Variables; They Do Not Copy Them Like use()

**Impact: CRITICAL (Avoids callbacks that all see the last value of a reused variable)**

## In PHP

```php
<?php
$greeters = [];
foreach (['ana', 'ben'] as $n) {
    $name = strtoupper($n);
    $greeters[] = function () use ($name) { // copies $name now
        return "Hello, $name";
    };
}
assert($greeters[0]() === 'Hello, ANA');

$x = 1;
$byValue = fn () => $x;                     // arrow functions copy too
$byRef = function () use (&$x) { return $x; };
$x = 2;
assert($byValue() === 1 && $byRef() === 2);
```

`use ($name)` and `fn () =>` copy the value when the closure is created; only `use (&$x)` shares the variable.

## What Changes

- **Every Go closure is like `use (&$x)`**: "Function literals are closures: they may refer to variables declared in a surrounding function. Those variables are then shared between the surrounding function and the function literal". A later change to the variable is what the closure sees
- **A variable declared outside a loop is one variable**: in the Incorrect code, every closure reads the same `name`, so after the loop they all return the last value. Declare the variable inside the loop body (`name := ...`), or pass the value as an argument to the function
- **Loop variables are per iteration since Go 1.22**: "Each iteration has its own separate declared variable (or variables) [Go 1.22]." This covers `for i := ...` and `for _, v := range ...` variables, not variables declared before the loop
- **The `go` line in go.mod decides**: the language version, not the installed toolchain, turns this on. The same loop prints `333` in a module with `go 1.21` and `012` with `go 1.22`, both built by Go 1.27. A file's `//go:build go1.N` line also sets the language version for that file: in a `go 1.22` module, a file starting with `//go:build go1.21` prints `333`. Check the `go` line before trusting old code or old advice that copies loop variables (`v := v`)
- **Goroutines are closures too**: `go func() { ... }()` in a loop has the same rules, plus the data race rules (`conc-goroutines-wait-and-errors`)
- **Tested with Go 1.27**: the Incorrect `Greeters([]string{"ana", "ben"})` returns two closures that both give `"Hello, BEN"`; the Correct ones give `"Hello, ANA"` and `"Hello, BEN"`; `go run` of the same three-closure loop prints `333` with `go 1.21` in go.mod, `012` with `go 1.22`, and `333` with `go 1.22` plus `//go:build go1.21` in the file

## Incorrect

```go
package incorrect

import "strings"

// ❌ PHP habit: function () use ($name) copies $name when the closure is made
func Greeters(names []string) []func() string {
	var greeters []func() string
	var name string
	for _, n := range names {
		name = strings.ToUpper(n)
		greeters = append(greeters, func() string { return "Hello, " + name })
	}
	return greeters
}
```

## Correct

```go
package correct

import "strings"

// ✅ Declare the variable inside the loop body: each closure gets its own
func Greeters(names []string) []func() string {
	var greeters []func() string
	for _, n := range names {
		name := strings.ToUpper(n)
		greeters = append(greeters, func() string { return "Hello, " + name })
	}
	return greeters
}
```

Reference: The Go Specification (Function literals, For statements with for clause, Language versions) · Internal: `conc-goroutines-wait-and-errors`, `mod-composer-to-go-modules`
