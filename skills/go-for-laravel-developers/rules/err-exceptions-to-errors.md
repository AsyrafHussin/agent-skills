---
title: Replace throw and try/catch With Returned Errors
impact: CRITICAL
impactDescription: Stops failures from being dropped without a trace, since Go compiles code that ignores an error
tags: go, php, laravel, errors, exceptions, try-catch, defer
---

## Replace throw and try/catch With Returned Errors

**Impact: CRITICAL (Stops failures from being dropped without a trace, since Go compiles code that ignores an error)**

## In PHP

```php
<?php

function parseQuantity(string $input): int
{
    if (!ctype_digit($input) || (int) $input === 0) {
        throw new InvalidArgumentException("invalid quantity: $input");
    }
    return (int) $input;
}

$cart = [];
$closed = false;
try {
    foreach (['2', 'abc', '5'] as $input) {
        $cart[] = parseQuantity($input); // the throw skips the rest of the loop
    }
} catch (InvalidArgumentException $e) {
    $message = $e->getMessage();
} finally {
    $closed = true; // runs on success and on failure
}

assert($cart === [2]);
assert($message === 'invalid quantity: abc');
assert($closed === true);

// The cast alone never fails: a bad input quietly becomes 0
assert((int) 'abc' === 0);
```

A `throw` cannot be ignored: it skips the rest of the code until a `catch` handles it, or the request fails with a 500. Forgetting a `try` is safe by default.

## What Changes

- **Go has no exceptions**: a function that can fail returns an `error` as its last result. The spec defines `error` as an interface with one method, `Error() string`, and says "It is the conventional interface for representing an error condition, with the nil value representing no error."
- **Ignoring is the default, not the exception**: nothing travels up by itself. `n, _ := strconv.Atoi(s)` throws the error away and keeps `0`, and a call such as `c.Add(input)` on its own line drops its error. Both compile, and `go vet` reports neither
- **`go vet` only catches discarded results of functions with no side effects**: a statement such as `errors.New("not returned")` gives `result of errors.New call not used`, but a dropped error from `save()`, `os.Remove(...)` or `strconv.Atoi(...)` gives nothing
- **`catch` becomes `if err != nil`** straight after the call. Handle the error there or return it, adding context with `fmt.Errorf("...: %w", err)` (`err-wrapping-is-and-as`)
- **Stopping at the first failure is explicit**: `return err` inside the loop does what an uncaught exception did in PHP
- **`finally` becomes `defer`**: the deferred call runs "to the moment the surrounding function returns, either because the surrounding function executed a return statement, reached the end of its function body, or because the corresponding goroutine is panicking"
- **Writing `_` for an error is a decision**: keep it for errors you have checked cannot happen, and say why in a comment

| PHP | Go |
|---|---|
| `throw new InvalidArgumentException(...)` | `return 0, fmt.Errorf(...)` or `errors.New(...)` |
| `try { ... } catch (E $e) { ... }` | `x, err := f(); if err != nil { ... }` |
| An exception that nobody catches | `return err` up to the handler |
| `finally { ... }` | `defer ...` |
| `@` or an empty `catch` | `_` (avoid it) |

- **Tested with Go 1.27**: the incorrect `ParseQuantity("abc")` returned `0`; the incorrect `AddAll` on `"2", "abc", "5"` kept `[2 5]` and reported nothing; `go vet` passed on the incorrect package; a file with dropped errors from `strconv.Atoi`, `save()` and `os.Remove` plus an unused `errors.New` made `go vet` print one line, `result of errors.New call not used`; the correct `Checkout` returned `invalid quantity "abc": strconv.Atoi: parsing "abc": invalid syntax`, `errors.Is(err, strconv.ErrSyntax)` was true, the items were `[2]`, and the deferred call ran; `ParseQuantity("0")` returned `invalid quantity "0": must be positive`

## Incorrect

```go
package incorrect

import "strconv"

// ❌ The error from Atoi is thrown away: "abc" becomes a quantity of 0
func ParseQuantity(input string) int {
	n, _ := strconv.Atoi(input)
	return n
}

type Cart struct {
	Items []int
}

func (c *Cart) Add(input string) error {
	n, err := strconv.Atoi(input)
	if err != nil {
		return err
	}
	c.Items = append(c.Items, n)
	return nil
}

// ❌ Add's error is dropped: nothing stops the loop and the caller never hears of it
func (c *Cart) AddAll(inputs []string) {
	for _, input := range inputs {
		c.Add(input)
	}
}
```

## Correct

```go
package correct

import (
	"fmt"
	"strconv"
)

// ✅ The error is part of the signature and wraps the cause
func ParseQuantity(input string) (int, error) {
	n, err := strconv.Atoi(input)
	if err != nil {
		return 0, fmt.Errorf("invalid quantity %q: %w", input, err)
	}
	if n <= 0 {
		return 0, fmt.Errorf("invalid quantity %q: must be positive", input)
	}
	return n, nil
}

type Cart struct {
	Items []int
}

// ✅ Every error is checked; the first one stops the loop and goes back to the caller
func (c *Cart) AddAll(inputs []string) error {
	for _, input := range inputs {
		n, err := ParseQuantity(input)
		if err != nil {
			return err
		}
		c.Items = append(c.Items, n)
	}
	return nil
}

// ✅ finally becomes defer: it runs when the function returns, error or not
func Checkout(c *Cart, inputs []string, closed *bool) error {
	defer func() { *closed = true }()
	return c.AddAll(inputs)
}
```

Reference: The Go Specification (Errors, Defer statements) · package `errors` · package `strconv` · Internal: `err-wrapping-is-and-as`, `err-panic-and-recover`, `tool-vet-fmt-lint`
