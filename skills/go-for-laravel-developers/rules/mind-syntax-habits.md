---
title: Drop PHP Syntax Habits That Compile Differently in Go
impact: CRITICAL
impactDescription: Avoids values lost to := shadowing, and explains truthiness and default-argument compile errors
tags: go, php, laravel, syntax, shadowing, truthiness, default-arguments
---

## Drop PHP Syntax Habits That Compile Differently in Go

**Impact: CRITICAL (Avoids values lost to := shadowing, and explains truthiness and default-argument compile errors)**

## In PHP

```php
<?php
function port(string $input): int
{
    $port = 8080;
    if ($input) {                // truthiness: '' and '0' are false
        $port = (int) $input;    // no block scope: this is the same $port
    }
    return $port;
}

function greet(string $name, string $greeting = 'Hello'): string // default argument
{
    return "$greeting, $name";
}

assert(port('9000') === 9000);
assert(port('0') === 8080);
assert(greet('ana') === 'Hello, ana');
```

## What Changes

| PHP | Go |
|---|---|
| `if ($name)` | `if name != ""`, `if len(items) > 0`, `if user != nil` |
| `$x = ...` anywhere in the function | `x := ...` declares, `x = ...` assigns |
| Variables live for the whole function | Each `{ }` block is a new scope |
| `function f($a, $b = 'x')` | No default arguments: an options struct, a second function, or a variadic `...` parameter |
| `$a ?: $b`, `$a ?? $b`, `$c ? $a : $b` | No ternary or null-coalescing operator: an `if` statement |

- **No truthiness**: `if` statements run "according to the value of a boolean expression". `if name {` for a string does not compile: `non-boolean condition in if statement`. Write the comparison you mean, which also avoids PHP's `'0'` being false
- **`:=` inside a block makes a new variable**: "An identifier declared in a block may be redeclared in an inner block." In the Incorrect code, `port, err := ...` inside the `if` declares a second `port` that disappears at the closing brace, so the function returns the default. It compiles because the inner `port` is used in `port < 1`, and `go vet` does not report it
- **`:=` reuses a variable only in the same block**: "a short variable declaration may redeclare variables provided they were originally declared earlier in the same block". Outside that case, use `=` to assign, or return early so there is only one variable
- **No default arguments**: calling `greet("ana")` with a two-parameter `greet` stops with `not enough arguments in call to greet`. Make the zero value of an options field mean "the default", as `Greet` does below
- **Tested with Go 1.27**: the Incorrect `Port("9000")` returns `8080` with no error; the Correct one returns `9000`, `8080` for `""`, and an error for `"abc"` and `"0"`; `Greet("ana", GreetOptions{})` returns `"Hello, ana"`; `go build` on test files reports `non-boolean condition in if statement` and `not enough arguments in call to greet`

## Incorrect

```go
package incorrect

import (
	"fmt"
	"strconv"
)

// ❌ PHP habit: set a default, then overwrite it inside the if
func Port(input string) (int, error) {
	port := 8080
	if input != "" {
		port, err := strconv.Atoi(input) // := declares a new port that lives only in this block
		if err != nil || port < 1 {
			return 0, fmt.Errorf("bad port %q", input)
		}
	}
	return port, nil
}
```

## Correct

```go
package correct

import (
	"fmt"
	"strconv"
)

// ✅ Return early for the default; one port variable, compared explicitly
func Port(input string) (int, error) {
	if input == "" {
		return 8080, nil
	}
	port, err := strconv.Atoi(input)
	if err != nil || port < 1 {
		return 0, fmt.Errorf("bad port %q", input)
	}
	return port, nil
}

// PHP's function greet(string $name, string $greeting = 'Hello'):
// Go has no default arguments, so the zero value of an options field means "use the default".
type GreetOptions struct {
	Greeting string
}

func Greet(name string, opts GreetOptions) string {
	if opts.Greeting == "" {
		opts.Greeting = "Hello"
	}
	return opts.Greeting + ", " + name
}
```

Reference: The Go Specification (If statements, Declarations and scope, Short variable declarations, Calls) · Internal: `mind-compiler-and-vet`, `types-nil-and-zero-values`
