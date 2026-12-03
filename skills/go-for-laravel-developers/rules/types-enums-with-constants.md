---
title: Model PHP Enums as Typed Constants, and Test the Switches
impact: CRITICAL
impactDescription: Prevents missing switch cases, unset values that look like the first case and invalid values from input
tags: go, php, laravel, enums, iota, constants, switch
---

## Model PHP Enums as Typed Constants, and Test the Switches

**Impact: CRITICAL (Prevents missing switch cases, unset values that look like the first case and invalid values from input)**

## In PHP

```php
<?php
enum Status: string
{
    case Draft = 'draft';
    case Published = 'published';
    case Archived = 'archived';

    public function label(): string
    {
        return match ($this) {
            Status::Draft => 'Draft',
            Status::Published => 'Published',
            // Archived is missing: UnhandledMatchError when it is matched
        };
    }
}

assert(Status::from('archived') === Status::Archived);
assert(Status::tryFrom('deleted') === null);

try {
    Status::Archived->label();
    assert(false);
} catch (\UnhandledMatchError $e) {
    assert(str_contains($e->getMessage(), 'Unhandled match case'));
}
```

A PHP 8.1 enum holds only its cases, `from()` rejects other values, and a `match` with a missing case throws `UnhandledMatchError`.

## What Changes

| PHP | Go |
|---|---|
| `enum Status: string` | `type Status string` plus a `const` block |
| `enum Priority: int` | `type Priority int` with `iota` |
| `Status::cases()` | A package-level slice you keep in sync: `var Statuses = []Status{...}` |
| `Status::from($s)` / `tryFrom($s)` | A `ParseStatus(s) (Status, error)` function |
| `match` throws on a missing case | `switch` does nothing; add a `default` |

- **Go has no enum type**: a defined type and constants stand in for one. `iota` "represents successive untyped integer constants", starting at zero
- **The type does not limit the values**: `Status(99)` compiles and runs. Values from a request, a database or JSON must go through a parse function that rejects anything that is not a case
- **The zero value is a real value**: with `Draft Status = iota`, an unset `Status` is `Draft`. Start real cases at `iota + 1`, or use string values, so that the zero value (`0` or `""`) is not a case
- **`switch` is not checked for missing cases**: "If no case matches and there is a "default" case, its statements are executed"; with no `default`, nothing runs. Neither the compiler nor `go vet` reports the missing `Archived` below. Add a `default` that returns an error or panics, and a test that loops over every case
- **String values match Laravel**: `type Status string` with values like `"published"` stores and decodes the same text as a PHP backed enum's database column
- **Tested with Go 1.27**: the Incorrect `Label(Archived)` returns `""`, and `go vet` on that package prints nothing and succeeds; the zero `Status` equals `Draft`; `Status(99)` compiles and has no label; the Correct `ParseStatus("archived")` returns `Archived`, `ParseStatus("deleted")` returns `unknown status "deleted"`, `""` is rejected, every value in `Statuses` has a label, and `Status("deleted").Label()` panics with `unhandled status "deleted"`

## Incorrect

```go
package incorrect

type Status int

const (
	Draft Status = iota
	Published
	Archived
)

// ❌ PHP habit: trust the type to hold only real cases, and expect match to complain about a missing one
func Label(s Status) string {
	switch s {
	case Draft:
		return "Draft"
	case Published:
		return "Published"
	}
	return ""
}
```

## Correct

```go
package correct

import "fmt"

// ✅ String values match the database column, as a PHP backed enum does
type Status string

const (
	Draft     Status = "draft"
	Published Status = "published"
	Archived  Status = "archived"
)

var Statuses = []Status{Draft, Published, Archived}

// ParseStatus is Status::from(): input that is not a case is an error
func ParseStatus(s string) (Status, error) {
	for _, st := range Statuses {
		if string(st) == s {
			return st, nil
		}
	}
	return "", fmt.Errorf("unknown status %q", s)
}

func (s Status) Label() string {
	switch s {
	case Draft:
		return "Draft"
	case Published:
		return "Published"
	case Archived:
		return "Archived"
	default:
		panic(fmt.Sprintf("unhandled status %q", s)) // like PHP's UnhandledMatchError
	}
}
```

Reference: The Go Specification (Constant declarations, Iota, Expression switches) · Internal: `types-nil-and-zero-values`, `err-panic-and-recover`, `tool-tests`
