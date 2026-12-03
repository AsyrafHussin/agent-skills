---
title: Wrap Errors With %w and Check Them With errors.Is and errors.As
impact: CRITICAL
impactDescription: Stops wrapped errors from being missed, which turns a 404 or a declined card into a 500
tags: go, php, laravel, errors, wrapping, errors-is, errors-as, getprevious
---

## Wrap Errors With %w and Check Them With errors.Is and errors.As

**Impact: CRITICAL (Stops wrapped errors from being missed, which turns a 404 or a declined card into a 500)**

## In PHP

```php
<?php

class ModelNotFound extends RuntimeException {}

function findUser(int $id): string
{
    throw new ModelNotFound("user $id not found");
}

function loadProfile(int $id): string
{
    try {
        return findUser($id);
    } catch (ModelNotFound $e) {
        // wrap with context and keep the cause as the previous exception
        throw new RuntimeException("load profile: {$e->getMessage()}", 0, $e);
    }
}

try {
    loadProfile(7);
} catch (RuntimeException $e) {
    $caught = $e;
}

// instanceof checks only the outer exception; the cause is one getPrevious() away
assert(!($caught instanceof ModelNotFound));
assert($caught->getPrevious() instanceof ModelNotFound);
assert($caught->getMessage() === 'load profile: user 7 not found');
```

## What Changes

- **`%w` is the `$previous` argument**: `fmt.Errorf("load profile: %w", err)` adds context and keeps `err` as the cause. The `fmt` docs: "If the format specifier includes a %w verb with an error operand, the returned error will implement an Unwrap method returning the operand."
- **`%v` keeps the text but drops the cause**: "The %w verb is otherwise a synonym for %v", so with `%v` the message looks the same while `errors.Is` can no longer find the cause
- **`==` checks only the outer error**: once a sentinel such as `ErrNotFound` is wrapped, `err == ErrNotFound` is false. `errors.Is(err, ErrNotFound)` checks the whole chain: "Is reports whether any error in err's tree matches target."
- **`instanceof` becomes `errors.AsType` (Go 1.26+) or `errors.As`**: `errors.AsType[*DeclinedError](err)` returns the first error in the chain of that type, with its fields. With `errors.As`, pass a pointer to a variable of the target type: `errors.As(err, &declined)`. Passing `declined` itself panics with `errors: target must be a non-nil pointer`, and `go vet` reports it: `second argument to errors.As must be a non-nil pointer to either a type that implements error, or to any interface type`
- **Several errors at once**: `errors.Join` keeps them all, like a list of validation failures. "The errors may be inspected with [Is] and [As]." and "Join returns nil if every value in errs is nil."
- **Sentinels and types**: declare `var ErrNotFound = errors.New("not found")` once at package level for a condition callers test with `errors.Is`; declare a struct type with an `Error()` method when callers need fields, like a custom exception class

| PHP | Go |
|---|---|
| `new RuntimeException('ctx', 0, $e)` | `fmt.Errorf("ctx: %w", err)` |
| `$e->getPrevious()` | `errors.Unwrap(err)` |
| `$e instanceof ModelNotFound`, anywhere in the chain | `errors.Is(err, ErrNotFound)` |
| `catch (PaymentDeclined $e) { $e->code }` | `d, ok := errors.AsType[*DeclinedError](err)` |
| A collected list of exceptions | `errors.Join(errs...)` |

- **Tested with Go 1.27**: the incorrect `Status(7)` returned `500` and `LoadProfile(7)` with `%v` gave `load profile: find user 7: not found` with `errors.Is(err, ErrNotFound)` false; `go vet` passed on the incorrect package; the correct `Status(7)` returned `404` and `Status(1)` returned `200`; two `errors.Unwrap` calls reached `ErrNotFound`; `DeclineCode` and `DeclineCodeAs` both returned `limit`; `Validate("", 200_000)` formatted as `name is required` and `charge 200000: card declined: limit` on two lines, `AsType` found the joined `*DeclinedError`, and `Validate` with no failures returned `nil`; `errors.As` with a non-pointer target panicked with the message above, and `go vet` reported it in a separate file

## Incorrect

```go
package incorrect

import (
	"errors"
	"fmt"
)

var ErrNotFound = errors.New("not found")

func FindUser(id int) (string, error) {
	if id != 1 {
		return "", fmt.Errorf("find user %d: %w", id, ErrNotFound)
	}
	return "Aisyah", nil
}

// ❌ == compares only the outer error: the wrapped ErrNotFound is missed and a 404 becomes a 500
func Status(id int) int {
	_, err := FindUser(id)
	if err == ErrNotFound {
		return 404
	}
	if err != nil {
		return 500
	}
	return 200
}

// ❌ %v copies the text but drops the cause, so errors.Is cannot find it any more
func LoadProfile(id int) error {
	_, err := FindUser(id)
	if err != nil {
		return fmt.Errorf("load profile: %v", err)
	}
	return nil
}
```

## Correct

```go
package correct

import (
	"errors"
	"fmt"
)

var ErrNotFound = errors.New("not found")

type DeclinedError struct {
	Code string
}

func (e *DeclinedError) Error() string {
	return "card declined: " + e.Code
}

func FindUser(id int) (string, error) {
	if id != 1 {
		return "", fmt.Errorf("find user %d: %w", id, ErrNotFound)
	}
	return "Aisyah", nil
}

// ✅ %w keeps the cause, like the $previous argument of an exception
func LoadProfile(id int) error {
	_, err := FindUser(id)
	if err != nil {
		return fmt.Errorf("load profile: %w", err)
	}
	return nil
}

// ✅ errors.Is walks the whole chain, like following getPrevious()
func Status(id int) int {
	err := LoadProfile(id)
	switch {
	case errors.Is(err, ErrNotFound):
		return 404
	case err != nil:
		return 500
	}
	return 200
}

func Charge(cents int) error {
	if cents > 100_000 {
		return fmt.Errorf("charge %d: %w", cents, &DeclinedError{Code: "limit"})
	}
	return nil
}

// ✅ errors.AsType (Go 1.26+) is instanceof plus the cast: it returns the typed error found in the chain
func DeclineCode(err error) (string, bool) {
	if declined, ok := errors.AsType[*DeclinedError](err); ok {
		return declined.Code, true
	}
	return "", false
}

// ✅ Before Go 1.26, errors.As takes a pointer to a variable of the target type
func DeclineCodeAs(err error) (string, bool) {
	var declined *DeclinedError
	if errors.As(err, &declined) {
		return declined.Code, true
	}
	return "", false
}

// ✅ errors.Join keeps every error, and errors.Is sees each of them
func Validate(name string, cents int) error {
	var errs []error
	if name == "" {
		errs = append(errs, errors.New("name is required"))
	}
	if err := Charge(cents); err != nil {
		errs = append(errs, err)
	}
	return errors.Join(errs...)
}
```

Reference: The Go Specification (Errors) · package `errors` · package `fmt` · Internal: `err-exceptions-to-errors`, `err-nil-interface-is-not-nil`
