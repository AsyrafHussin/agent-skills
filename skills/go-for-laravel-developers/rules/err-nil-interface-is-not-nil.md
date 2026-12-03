---
title: Return a Literal nil, Not a nil Pointer, as an error
impact: CRITICAL
impactDescription: Stops a successful call from looking like a failure that prints as <nil> and panics when read
tags: go, php, laravel, errors, nil, interfaces, typed-nil
---

## Return a Literal nil, Not a nil Pointer, as an error

**Impact: CRITICAL (Stops a successful call from looking like a failure that prints as <nil> and panics when read)**

## In PHP

```php
<?php

class ValidationError extends Exception {}

function validate(string $email): ?ValidationError
{
    $error = null;
    if (!str_contains($email, '@')) {
        $error = new ValidationError('email is invalid');
    }
    return $error;
}

// null is null, whatever the declared return type
assert(validate('aisyah@example.com') === null);
assert(validate('aisyah') instanceof ValidationError);
```

In PHP there is one `null`. A variable typed `?ValidationError` that holds `null` is `=== null`, whatever its declared type.

## What Changes

- **`error` is an interface, and an interface value holds a type and a value**: a nil `*ValidationError` returned as `error` is an interface holding the type `*ValidationError` and a nil pointer. That interface is not nil
- **The spec's rule**: "Two interface values are equal if they have identical dynamic types and equal dynamic values or if both have value nil." Only an interface that holds nothing compares equal to `nil`: "The value of an uninitialized variable of interface type is nil."
- **What callers see**: `err != nil` is true on success, so the handler reports a failure. `fmt.Sprintf("%v", err)` prints `<nil>`, which hides the cause in logs, and `err.Error()` panics with a nil pointer dereference when the method reads a field
- **The compiler and `go vet` accept it**: returning a `*ValidationError` variable where `error` is expected is a valid conversion
- **The fix**: return the literal `nil` on success and `&ValidationError{...}` on failure. When you build the error up in a variable, declare it as `error`, not as the concrete pointer type. When you collect several, keep a `[]error` and return `errors.Join(errs...)`, which returns a true `nil` when the slice is empty and keeps every failure (`err-wrapping-is-and-as`)
- **The same trap applies to any interface**: a nil `*Mailer` stored in a `Notifier` is a non-nil `Notifier`

| PHP | Go |
|---|---|
| `?ValidationError $e = null; return $e;` gives `null` | `var e *ValidationError; return e` gives a non-nil `error` |
| `$error === null` | `err == nil` only for an interface that holds nothing |

- **Tested with Go 1.27**: the incorrect `Validate("aisyah@example.com")` returned an `error` that was not `nil`, formatted as `<nil>` with `%v`, held a nil `*ValidationError`, and panicked on `Error()` with `runtime error: invalid memory address or nil pointer dereference`; `go vet` passed on the incorrect package; the correct `Validate` and `ValidateAll` returned `nil` for valid input and `email is invalid` or `name is invalid` otherwise, and `ValidateAll("", "aisyah")` returned both, `name is invalid` and `email is invalid` on two lines

## Incorrect

```go
package incorrect

import "strings"

type ValidationError struct {
	Field string
}

func (e *ValidationError) Error() string {
	return e.Field + " is invalid"
}

// ❌ verr is a nil *ValidationError; returned as error it is an interface holding (type *ValidationError, value nil), which is not nil
func Validate(email string) error {
	var verr *ValidationError
	if !strings.Contains(email, "@") {
		verr = &ValidationError{Field: "email"}
	}
	return verr
}
```

## Correct

```go
package correct

import (
	"errors"
	"strings"
)

type ValidationError struct {
	Field string
}

func (e *ValidationError) Error() string {
	return e.Field + " is invalid"
}

// ✅ Return the literal nil on success; never pass on a variable of a concrete error type
func Validate(email string) error {
	if !strings.Contains(email, "@") {
		return &ValidationError{Field: "email"}
	}
	return nil
}

// ✅ When errors are collected, keep them as []error and join them:
// errors.Join returns a true nil when there are none
func ValidateAll(name, email string) error {
	var errs []error
	if name == "" {
		errs = append(errs, &ValidationError{Field: "name"})
	}
	if !strings.Contains(email, "@") {
		errs = append(errs, &ValidationError{Field: "email"})
	}
	return errors.Join(errs...)
}
```

Reference: The Go Specification (Interface types, Comparison operators, Errors) · package `errors` · Internal: `types-nil-and-zero-values`, `err-wrapping-is-and-as`
