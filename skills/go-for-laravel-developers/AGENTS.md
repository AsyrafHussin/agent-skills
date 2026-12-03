# Go for Laravel Developers - Complete Guide

**Version:** 1.0.0
**Go:** 1.27 (tested 1.27.3)
**PHP:** 8.3+ (tested 8.4)
**Organization:** AsyrafHussin
**Date:** December 2026

## Overview

Write Go for Laravel and PHP developers, review Go for PHP habits, and explain Go errors in PHP terms. Contains 29 rules across 9 categories. Each rule shows the PHP behaviour (run with assertions on PHP 8.4), what changes in Go with quotes from the Go specification, memory model and standard library docs, the Go a PHP habit produces, and the idiomatic version. Every Go block compiles with Go 1.27 as a file of a test lab, and each "Tested" note records what a test asserted.

This skill is about the language. For the framework in Laravel for Go use `laravel-php-to-go`, `laravel-go-best-practices`, `laravel-go-testing` and `laravel-go-audit`.

## Categories

This guide is organized into 9 categories:

1. **Mindset** (CRITICAL) — Compiler and go vet errors, a long-running process, syntax habits
2. **Values and Pointers** (CRITICAL) — Structs copy, slices share, closures share
3. **Types** (CRITICAL) — Zero values and nil, arrays, maps, strings, numbers, enums
4. **Errors** (CRITICAL) — Returned errors, wrapping, panic, the typed-nil error
5. **Interfaces and Generics** (HIGH) — Small interfaces, embedding, generics, magic methods
6. **Collections** (HIGH) — Loops, slices and maps; sort, group, unique
7. **Concurrency** (HIGH) — Goroutines, races, context
8. **Modules and Packages** (MEDIUM) — Go modules, packages
9. **Tooling** (MEDIUM) — go vet, gofmt, go test

## When to Apply

- Writing Go for a PHP or Laravel developer, in Laravel for Go or any other Go project: follow the rules so the code does not repeat the PHP habits they describe
- Reviewing Go for PHP habits: ignored errors, `strconv.Atoi` results dropped, `len()` on user text, maps iterated into output, slices returned after `append` or sorted in place, package-level maps written by handlers, goroutines nobody waits for, typed nil errors. Name the rule for each finding
- Explaining a compiler, `go vet` or runtime error (unused variable, non-boolean condition, assignment to entry in nil map, concurrent map writes, a data race) to someone who knows PHP

## How to Use It

- **Writing**: before writing code that PHP handles differently (null checks, arrays, strings, numbers, errors, collections, concurrency), read the relevant rules in the Quick Map below and follow their Correct examples
- **Reviewing**: run `go vet ./...`, `gofmt -l .` and `go test -race ./...`, then read the code for the habits in the Quick Map; a match is a place to read, not a finding
- **Explaining**: find the PHP habit in the Quick Map and answer from its rule. When the compiler or `go vet` rejects code, start with `mind-compiler-and-vet`: the error often marks a bug PHP would only have shown at runtime

Each rule shows the PHP behaviour (run on PHP 8.4), what changes in Go with quotes from the official docs, Go written with the PHP habit and what it does, and the idiomatic version.

## Quick Map

| PHP | Go | Rule |
|---|---|---|
| Errors at runtime, PHPStan | Compile errors and `go vet` | `mind-compiler-and-vet` |
| Fresh state per request (PHP-FPM) | A long-running process; package variables are shared | `mind-long-running-process` |
| `if ($x)`, default arguments | `bool` conditions only; options structs | `mind-syntax-habits` |
| `$b = $a` copies arrays, shares objects | Structs copy; pointers share | `val-structs-copy-and-pointers` |
| Arrays copied on write | Slices share a backing array; `append` may or may not copy | `val-slices-share-backing-arrays` |
| `use ($x)` copies the value | Closures share the variable; one per iteration since Go 1.22 | `val-closures-and-loop-variables` |
| `null`, `??`, `isset` | Zero values, `nil`, the `ok` idiom, pointers for "missing" | `types-nil-and-zero-values` |
| Associative and list arrays | Structs, maps and slices | `types-php-arrays-to-slices-maps-structs` |
| Arrays keep insertion order | Map iteration order is not specified | `types-maps-are-unordered` |
| `strlen`, `substr`, `mb_*` | Bytes; `utf8.RuneCountInString`, ranging runes | `types-strings-bytes-runes` |
| `(int) "abc"` is `0`, int overflow becomes float | `strconv.Atoi` errors; integers wrap; conversions cut | `types-numbers-and-conversions` |
| PHP 8.1 enums, `match` | Typed constants with `iota`; `switch` is not exhaustive | `types-enums-with-constants` |
| `throw`, `try`/`catch` | Returned `error` values, checked at each call | `err-exceptions-to-errors` |
| `instanceof`, `getPrevious()` | `%w`, `errors.Is`, `errors.As` | `err-wrapping-is-and-as` |
| Uncaught exception ends one request | `panic` ends the program unless recovered in the same goroutine | `err-panic-and-recover` |
| `return null` for "no error" | A nil pointer in an `error` is not `nil` | `err-nil-interface-is-not-nil` |
| `implements`, large interfaces | Implicit, small interfaces declared where used | `iface-implicit-small-interfaces` |
| `extends`, overriding methods | Embedding; no virtual dispatch | `iface-embedding-not-inheritance` |
| `@template` docblocks, `mixed` | Type parameters and constraints | `iface-generics` |
| `__toString`, `JsonSerializable`, `__get` | `fmt.Stringer`, `json.Marshaler`, struct tags; no magic | `iface-magic-methods-to-interfaces` |
| `collect()->map()->filter()` | Loops, `slices` and `maps` | `coll-collection-to-loops-and-slices` |
| `sortBy`, `groupBy`, `unique` | `slices.SortStableFunc`, maps of slices, sort then `slices.Compact` | `coll-sort-group-unique` |
| One request at a time per process | Goroutines that must be waited for, errors collected | `conc-goroutines-wait-and-errors` |
| No shared memory between requests | Mutexes, atomics, channels; `-race` | `conc-shared-state-and-races` |
| `set_time_limit`, request timeouts | `context.Context` cancellation and deadlines | `conc-context-cancellation` |
| Composer, `composer.json`, `composer.lock` | Go modules, `go.mod`, `go.sum`, `/v2` import paths | `mod-composer-to-go-modules` |
| Namespaces, PSR-4, `private` | Packages are directories; capital letters export; `internal/` | `mod-namespaces-to-packages` |
| PHPStan, Pint | `go vet`, `gofmt` | `tool-vet-fmt-lint` |
| PHPUnit, Pest | `go test`, table tests, `t.Run`, `t.Cleanup`, `-race` | `tool-tests` |

### References

- [The Go Programming Language Specification](https://go.dev/ref/spec)
- [The Go Memory Model](https://go.dev/ref/mem)
- [Go standard library](https://pkg.go.dev/std)
- [Laravel for Go](https://laravel.com/go)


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

---

## Remember the Server Never Restarts Between Requests

**Impact: CRITICAL (Prevents one user's data leaking into another user's response, and data races on package variables)**

## In PHP

```php
<?php
// Each run of this script is a new PHP process, as each PHP-FPM request is
$request = 'static $seen = []; $seen[] = "ana"; echo count($seen);';

$first = shell_exec(escapeshellarg(PHP_BINARY) . ' -r ' . escapeshellarg($request));
$second = shell_exec(escapeshellarg(PHP_BINARY) . ' -r ' . escapeshellarg($request));

assert($first === '1' && $second === '1'); // statics and globals start over every request
```

Under PHP-FPM, each request runs a fresh copy of your script, so statics and globals start over. Laravel Octane is the exception PHP developers learn about the hard way.

## What Changes

- **A Go web server is one long-running process**: `http.Server` "accepts incoming connections on the Listener l, creating a new service goroutine for each". Every request runs in the same process, often at the same time, until the process restarts. A package-level `var` is shared by all of them
- **Package variables are not per request**: a value written by one request is still there for the next, and another request running at the same moment can overwrite it before you read it back. Pass request data as arguments, keep it in a struct made for the request, or put it in the request's `context.Context` (`conc-context-cancellation`)
- **Shared writes are data races**: "Programs that modify data being simultaneously accessed by multiple goroutines must serialize such access." State that really is shared (a cache, a counter) needs a `sync.Mutex` or `sync/atomic` (`conc-shared-state-and-races`). Run tests with `go test -race` to find the ones you missed
- **Memory is kept until the process ends**: a package-level map or slice that only grows is a memory leak, as a static array is under Octane
- **Tested with Go 1.27**: after one request with `X-User: ana`, the Incorrect package variable still holds `"ana"`; 16 concurrent requests under `go test -race` make the race detector print `WARNING: DATA RACE` and fail the test with `race detected during execution of test` (the lab allows up to 5 tries, since the detector sees only accesses that overlap); the Correct handler passes the same test under `-race` with no report in 3 runs. The PHP file runs two child PHP processes and both start with an empty static

## Incorrect

```go
package incorrect

import (
	"fmt"
	"net/http"
)

// ❌ PHP habit: a global for "the current user", as if each request got a fresh copy
var currentUser string

func Hello(w http.ResponseWriter, r *http.Request) {
	currentUser = r.Header.Get("X-User")
	writeGreeting(w)
}

func writeGreeting(w http.ResponseWriter) {
	fmt.Fprintf(w, "Hello, %s", currentUser)
}
```

## Correct

```go
package correct

import (
	"fmt"
	"net/http"
)

// ✅ Request data travels as arguments; nothing about one request lives in a package variable
func Hello(w http.ResponseWriter, r *http.Request) {
	writeGreeting(w, r.Header.Get("X-User"))
}

func writeGreeting(w http.ResponseWriter, user string) {
	fmt.Fprintf(w, "Hello, %s", user)
}
```

Reference: The Go Memory Model (Advice) · package `net/http` · package `sync` · Internal: `conc-shared-state-and-races`, `conc-context-cancellation`, `laravel-go-best-practices`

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

---

## Structs Copy on Assignment; Use Pointers to Share

**Impact: CRITICAL (Avoids methods and loops that change a copy while the caller's value stays the same)**

## In PHP

```php
<?php
class Cart
{
    public array $items = [];

    public function add(string $item): void
    {
        $this->items[] = $item; // $this is the caller's object
    }
}

$cart = new Cart();
$cart->add('book');
assert($cart->items === ['book']);

$other = $cart;          // objects: both variables point to one object
$other->add('pen');
assert(count($cart->items) === 2);

$a = ['name' => 'ana'];  // arrays: assignment copies
$b = $a;
$b['name'] = 'ben';
assert($a['name'] === 'ana');
```

PHP objects are handles: assigning or passing one shares the object, and `$this` is always the caller's object. PHP arrays are the opposite: they are copied.

## What Changes

- **A Go struct behaves like a PHP array, not a PHP object**: "Values of predeclared types (see below for the interfaces any and error), arrays, and structs are self-contained: Each such value contains a complete copy of all its data". `b := a` copies every field; changing `b` leaves `a` alone
- **Arguments and receivers are copies too**: when a function is called, "new storage is allocated for the function's variables, which includes its parameters and results". A method with a value receiver (`func (c Cart) Add`) changes its own copy, and the change is lost when it returns
- **A pointer receiver changes the caller's value**: `func (c *Cart) Add`. You can still call it as `cart.Add(...)` on a variable, because "t.Mp is equivalent to (&t).Mp". Use pointer receivers for methods that change the struct, and keep all of a type's methods on the same kind of receiver
- **`for _, u := range users` copies each element**: the loop variable is a copy of `users[i]`. Change `users[i].Active` through the index, or hold a slice of pointers (`[]*User`)
- **Copies share what they point to**: a struct copy still points to the same slice backing array, map and pointed-to values (`val-slices-share-backing-arrays`)
- **Tested with Go 1.27**: with the Incorrect value receiver, `c.Add("book")` leaves `c.Items` empty, and `ActivateAll` leaves both users inactive; `b := a` then `b.Name = "ben"` leaves `a.Name` as `"ana"`, while a change through `p := &a` changes `a`; the Correct versions keep both items and activate both users. A test runs `go vet` on the Incorrect package, and it prints nothing and succeeds

## Incorrect

```go
package incorrect

type Cart struct {
	Items []string
}

// ❌ PHP habit: $this is the object, so changing it sticks
func (c Cart) Add(item string) {
	c.Items = append(c.Items, item) // changes a copy of the cart
}

type User struct {
	Name   string
	Active bool
}

// ❌ PHP habit: foreach over objects changes the objects
func ActivateAll(users []User) {
	for _, u := range users {
		u.Active = true // u is a copy of the element
	}
}
```

## Correct

```go
package correct

type Cart struct {
	Items []string
}

// ✅ A pointer receiver changes the caller's cart
func (c *Cart) Add(item string) {
	c.Items = append(c.Items, item)
}

type User struct {
	Name   string
	Active bool
}

// ✅ Change the element through its index
func ActivateAll(users []User) {
	for i := range users {
		users[i].Active = true
	}
}
```

Reference: The Go Specification (Representation of values, Calls, Method sets, For statements with range clause) · Internal: `val-slices-share-backing-arrays`, `iface-embedding-not-inheritance`

---

## Slices Share a Backing Array; PHP Arrays Do Not

**Impact: CRITICAL (Prevents sorting or appending in a function from changing the caller's data)**

## In PHP

```php
<?php
function sorted(array $scores): array
{
    sort($scores); // sorts the function's copy
    return $scores;
}

function withTag(array $tags, string $tag): array
{
    $tags[] = $tag;
    return $tags;
}

$scores = [30, 10, 20];
assert(sorted($scores) === [10, 20, 30]);
assert($scores === [30, 10, 20]); // the caller's array is unchanged

$base = ['go'];
$a = withTag($base, 'php');
$b = withTag($base, 'rust');
assert($a === ['go', 'php'] && $b === ['go', 'rust']);
```

PHP arrays are copied on assignment and when passed to a function (copy on write), so a function can sort or add to its array without touching the caller's.

## What Changes

- **A slice is a small header that points to an array**: "A slice value contains the slice length, capacity, and a reference to its underlying array." Assigning or passing a slice copies the header, not the elements: "the assignment copies the reference but does not make a copy of the referenced data (such as the underlying array of a slice)"
- **Changing an element changes it for everyone**: "changing an element of a slice will change that element in the underlying array for all slices that share the array". `slices.Sort` on a passed-in slice reorders the caller's slice
- **`append` may or may not copy**: "If the capacity of s is not large enough to fit the additional values, append allocates a new, sufficiently large underlying array". "Otherwise, append re-uses the underlying array." So two `append` calls on the same slice with spare capacity write to the same place, and the second overwrites the first
- **Always use the result of `append`**: write `s = append(s, x)`; the old `s` may still point to the old array
- **Copy when the caller's slice must not change**: `slices.Clone` "returns a copy of the slice"; `slices.Clip` "removes unused capacity from the slice", so the next `append` must allocate. `copy(dst, src)` and `append([]T(nil), s...)` also copy
- **Maps are shared the same way**: "A map or channel value is a reference to the implementation-specific data structure of the map or channel." Use `maps.Clone` for a copy
- **Tested with Go 1.27**: the Incorrect `Sorted([]int{30, 10, 20})` leaves the caller's slice as `[10 20 30]`; with `base` of length 1 and capacity 4, `a := WithTag(base, "php")` then `b := WithTag(base, "rust")` makes `a[1]` `"rust"`; with capacity 1 the two results stay separate; the Correct versions leave `[30 10 20]` and give `a[1] == "php"`

## Incorrect

```go
package incorrect

import "slices"

// ❌ PHP habit: $sorted = $scores; sort($sorted); leaves $scores alone
func Sorted(scores []int) []int {
	sorted := scores
	slices.Sort(sorted)
	return sorted
}

// ❌ PHP habit: $tags[] = $tag inside a function only changes the function's copy
func WithTag(tags []string, tag string) []string {
	return append(tags, tag)
}
```

## Correct

```go
package correct

import "slices"

// ✅ Copy first when the caller's slice must not change
func Sorted(scores []int) []int {
	sorted := slices.Clone(scores)
	slices.Sort(sorted)
	return sorted
}

// ✅ Clip removes spare capacity, so append always allocates a new array
func WithTag(tags []string, tag string) []string {
	return append(slices.Clip(tags), tag)
}
```

Reference: The Go Specification (Representation of values, Assignment statements, Appending to and copying slices) · package `slices` · package `maps` · Internal: `val-structs-copy-and-pointers`, `coll-collection-to-loops-and-slices`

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

---

## Replace null with Zero Values, nil and the ok Idiom

**Impact: CRITICAL (Prevents nil map panics, and a field that was not sent being mistaken for an empty one)**

## In PHP

```php
<?php
$counts = null;
$counts['go'] = 1;                    // writing to null makes an array
assert($counts === ['go' => 1]);

$missing = json_decode('{}', true);
$empty = json_decode('{"bio":""}', true);
assert(!array_key_exists('bio', $missing)); // "not sent"
assert($empty['bio'] === '');               // "cleared"
assert(($missing['bio'] ?? null) === null);
```

## What Changes

- **Every variable starts at its zero value, never null**: it is set to `false`, `0` or `""` for booleans, numbers and strings, and "nil for pointers, functions, interfaces, slices, channels, and maps". A `string` can never be `nil`, so `""` must stand for both "empty" and "not set"
- **A nil map can be read, not written**: "A nil map is equivalent to an empty map except that no elements may be added." Reading a missing key gives the zero value, but "Assigning to an element of a nil map causes a run-time panic." PHP made an array for you; Go needs `make(map[K]V)` or a map literal first
- **A nil slice is fine**: `append`, `len` and `range` work on it. But `encoding/json` encodes a nil slice as `null` (`types-php-arrays-to-slices-maps-structs`)
- **Missing or zero? Use the comma-ok form**: `v, ok := m[k]` is `array_key_exists`; "The value of ok is true if the key x is present in the map, and false otherwise."
- **"Not sent" versus "empty" needs a pointer**: decoding `{}` and `{"bio":""}` into a `string` field gives the same struct. With `*string`, `nil` means the field was absent and a pointer to `""` means it was sent empty. JSON `null` also gives `nil`, so a pointer cannot tell `null` from absent
- **Make the zero value useful**: a type whose zero value works (as `TagCounter` below, or `sync.Mutex`) needs no constructor; otherwise provide a `New...` function and use it everywhere
- **Tested with Go 1.27**: the Incorrect `var c TagCounter; c.Add("go")` panics with `assignment to entry in nil map`; `{}` and `{"bio":""}` decode to equal `ProfileUpdate` values; `append` to a nil slice and reading a nil map work; the Correct `TagCounter` counts `go` twice with `ok` true and returns `0, false` for `php`; the Correct `ProfileUpdate` gives a nil `Bio` for `{}` and `{"bio":null}` and a pointer to `""` for `{"bio":""}`

## Incorrect

```go
package incorrect

// ❌ PHP habit: $this->counts[$tag]++ works on an unset array
type TagCounter struct {
	counts map[string]int
}

func (c *TagCounter) Add(tag string) {
	c.counts[tag]++
}

// ❌ PHP habit: null means "not sent"; here a missing bio and an empty bio are both ""
type ProfileUpdate struct {
	Bio string `json:"bio"`
}
```

## Correct

```go
package correct

// ✅ Make the map before writing (a nil map can be read, not written)
type TagCounter struct {
	counts map[string]int
}

func (c *TagCounter) Add(tag string) {
	if c.counts == nil {
		c.counts = map[string]int{}
	}
	c.counts[tag]++
}

// Count uses the comma-ok form, like array_key_exists
func (c *TagCounter) Count(tag string) (int, bool) {
	n, ok := c.counts[tag]
	return n, ok
}

// ✅ A pointer field: nil means "not sent", a pointer to "" means "cleared"
type ProfileUpdate struct {
	Bio *string `json:"bio"`
}
```

Reference: The Go Specification (The zero value, Map types, Index expressions) · package `encoding/json` · Internal: `err-nil-interface-is-not-nil`, `types-php-arrays-to-slices-maps-structs`

---

## Split PHP Arrays into Slices, Maps and Structs

**Impact: CRITICAL (Avoids map[string]any records, type assertion panics and JSON numbers read as the wrong type)**

## In PHP

```php
<?php
$roles = ['admin', 'editor'];                 // a list
$prices = ['apple' => 120, 'pear' => 90];     // a lookup table
$user = json_decode('{"name":"Ana","age":30}', true); // a record

assert(array_is_list($roles) && !array_is_list($prices));
assert($user['age'] === 30);                  // JSON 30 decodes as an int
assert(json_encode(['roles' => []]) === '{"roles":[]}');
```

One PHP array type serves as a list, a lookup table and a record, and `json_decode(..., true)` keeps integers as `int`.

## What Changes

| PHP array used as | Go type |
|---|---|
| A list: `['admin', 'editor']` | A slice: `[]string{"admin", "editor"}` |
| A lookup table: `['apple' => 120]` | A map: `map[string]int{"apple": 120}` |
| A record: `['name' => 'Ana', 'age' => 30]` | A struct: `User{Name: "Ana", Age: 30}` |
| A list of records | A slice of structs: `[]User` |

- **Records are structs**: fields are checked by the compiler, typos do not compile, and `encoding/json` fills them by the `json:"..."` tags
- **`map[string]any` gives up the type checks**: each read needs a type assertion, and a wrong one panics. To decode into an interface value, `encoding/json` stores "float64, for JSON numbers", so `user["age"].(int)` panics with `interface conversion: interface {} is float64, not int`
- **A struct reports wrong input as an error**: `{"age":"30"}` into `Age int` returns `json: cannot unmarshal string into Go struct field User.age of type int`
- **A nil slice encodes as `null`**: `Roles []string` left nil gives `"roles":null`, where PHP gives `[]`. Set `Roles: []string{}` when the client expects an array
- **Maps are unordered and lists are slices**: do not use a map with keys `0, 1, 2` as a list (`types-maps-are-unordered`)
- **Tested with Go 1.27**: decoding `{"age":30}` into `map[string]any` stores a `float64`; the Incorrect `Age` panics with the message above; the Correct `Age` returns `30`, and the string error above for `"30"`; `User{Name: "Ana", Age: 30, Roles: []string{"admin"}}` encodes as `{"name":"Ana","age":30,"roles":["admin"]}`; a nil `Roles` encodes as `null` and an empty one as `[]`

## Incorrect

```go
package incorrect

import "encoding/json"

// ❌ PHP habit: json_decode($body, true) and read keys from the array
func Age(body []byte) (int, error) {
	var user map[string]any
	if err := json.Unmarshal(body, &user); err != nil {
		return 0, err
	}
	return user["age"].(int), nil
}
```

## Correct

```go
package correct

import "encoding/json"

// ✅ A record is a struct; a list is a slice; only a lookup table is a map
type User struct {
	Name  string   `json:"name"`
	Age   int      `json:"age"`
	Roles []string `json:"roles"`
}

func Age(body []byte) (int, error) {
	var user User
	if err := json.Unmarshal(body, &user); err != nil {
		return 0, err
	}
	return user.Age, nil
}
```

Reference: The Go Specification (Slice types, Map types) · package `encoding/json` · Internal: `types-maps-are-unordered`, `types-nil-and-zero-values`, `coll-collection-to-loops-and-slices`

---

## Map Iteration Order Is Not Insertion Order

**Impact: CRITICAL (Prevents output, signatures, cache keys and tests that change from one run to the next)**

## In PHP

```php
<?php
$params = ['sort' => 'name', 'page' => '2', 'filter' => 'active'];

$parts = [];
foreach ($params as $k => $v) {
    $parts[] = "$k=$v";
}
assert(implode('&', $parts) === 'sort=name&page=2&filter=active'); // insertion order, every time
assert(http_build_query($params) === 'sort=name&page=2&filter=active');
```

PHP arrays are ordered: `foreach` returns keys in the order they were added, every time.

## What Changes

- **Go maps have no order**: "The iteration order over maps is not specified and is not guaranteed to be the same from one iteration to the next." In practice it changes between runs and between loops in the same run, so code that depends on it fails some of the time
- **`maps.Keys` and `maps.All` are unordered too**: "The iteration order is not specified and is not guaranteed to be the same from one call to the next."
- **Sort the keys when order matters**: `slices.Sorted(maps.Keys(m))` "collects values from seq into a new slice, sorts the slice, and returns it"
- **Keep a slice when insertion order matters**: a `[]Param` (or a slice of keys next to the map) keeps the order PHP gave you for free
- **`encoding/json` sorts map keys**: when a map is encoded, the "map keys are sorted and used as JSON object keys". Struct fields keep their declared order
- **Tested with Go 1.27**: the Incorrect `QueryString` over an 8-key map returns more than one distinct string in 100 calls; the Correct one returns `filter=active&page=2&sort=name` all 100 times; `OrderedQueryString` keeps `sort=name&page=2`; `json.Marshal(map[string]int{"b": 1, "a": 2})` gives `{"a":2,"b":1}`

## Incorrect

```go
package incorrect

import "strings"

// ❌ PHP habit: foreach over an array gives keys in the order they were added
func QueryString(params map[string]string) string {
	var parts []string
	for k, v := range params {
		parts = append(parts, k+"="+v)
	}
	return strings.Join(parts, "&")
}
```

## Correct

```go
package correct

import (
	"maps"
	"slices"
	"strings"
)

// ✅ Sort the keys when the output must be stable
func QueryString(params map[string]string) string {
	var parts []string
	for _, k := range slices.Sorted(maps.Keys(params)) {
		parts = append(parts, k+"="+params[k])
	}
	return strings.Join(parts, "&")
}

// ✅ When insertion order matters, keep a slice: PHP arrays did this for you
type Param struct {
	Key, Value string
}

func OrderedQueryString(params []Param) string {
	var parts []string
	for _, p := range params {
		parts = append(parts, p.Key+"="+p.Value)
	}
	return strings.Join(parts, "&")
}
```

Reference: The Go Specification (For statements with range clause) · package `maps` · package `slices` · package `encoding/json` · Internal: `coll-sort-group-unique`, `types-php-arrays-to-slices-maps-structs`

---

## Strings Are UTF-8 Bytes; Count and Cut Runes for Text

**Impact: CRITICAL (Prevents excerpts and limits that cut a character in half and produce invalid UTF-8)**

## In PHP

```php
<?php
$s = 'café au lait';

assert(strlen('é') === 2 && mb_strlen('é') === 1);
assert(substr($s, 0, 4) === "caf\xC3");   // substr cuts bytes
assert(mb_substr($s, 0, 4) === 'café');
assert(strtoupper('café') === 'CAFé');    // ASCII letters only
assert(mb_strtoupper('café') === 'CAFÉ');
assert(mb_strtoupper('straße') === 'STRASSE'); // full case mapping: ß becomes SS
assert(substr('café', 0, 10) === 'café' && mb_substr('café', 0, 10) === 'café'); // past the end: clamped
```

PHP developers know to reach for `mb_` functions. Go has no `mb_` prefix, so the byte-based operations look like the only ones.

## What Changes

| PHP | Go |
|---|---|
| `strlen($s)` | `len(s)` (bytes) |
| `mb_strlen($s)` | `utf8.RuneCountInString(s)` |
| `substr($s, 0, $n)` | `s[:n]` (bytes; panics when `n` is past the end, where `substr` stops at the end) |
| `mb_substr($s, 0, $n)` | `string([]rune(s)[:n])`, after checking `n <= len(runes)` |
| `$s[$i]` (a one-byte string) | `s[i]` (a `byte`, a number) |
| `mb_strtoupper($s)` | `strings.ToUpper(s)` (simple case mapping: `ß` stays `ß`) |
| `mb_strtolower($a) === mb_strtolower($b)` | `strings.EqualFold(a, b)` |

- **A string is bytes**: "A string value is a (possibly empty) sequence of bytes." `len` counts bytes, so `len("é")` is `2`, and "s[i] is the i'th byte of a string"
- **`range` walks runes, not bytes**: it "iterates over the Unicode code points in the string starting at byte index 0". The index is a byte offset, so for `"café"` the indexes are `0, 1, 2, 3` and the last rune `é` starts at byte 3 and ends at byte 4
- **Cut text as runes**: "Converting a value of a string type to a slice of runes type yields a slice containing the individual Unicode code points of the string." Slice the `[]rune` and convert back
- **Check the length before slicing**: `s[:10]` on a 5-byte string panics with `runtime error: slice bounds out of range [:10] with length 5`. A `[]rune` is worse: "The capacity of the resulting slice is implementation-specific and may be larger than the slice length", so with `r := []rune(s)` for `s := "café"`, `r[:10]` may return `café` plus six NUL runes instead of panicking, or may panic, depending on how the compiler allocated `r`. Compare with `len`, as `Excerpt` does
- **The `strings` package is Unicode-aware**: `strings.ToUpper` "returns s with all Unicode letters mapped to their upper case", as `mb_strtoupper` does for most text, while PHP's `strtoupper` changes only ASCII letters. Go maps one rune to one rune, so `strings.ToUpper("straße")` is `STRAßE`, where PHP 8.4's `mb_strtoupper` gives `STRASSE`; `strings.EqualFold("straße", "STRASSE")` is false
- **A rune is not always a visible character**: `"cafe\u0301"` (an `e` plus a combining accent) is 5 runes in Go and 5 for `mb_strlen`. Counting what the user sees needs grapheme segmentation, which the standard library does not provide
- **Tested with Go 1.27**: the Incorrect `Excerpt("café au lait", 4)` returns `"caf\xc3..."`, and `utf8.ValidString` reports it invalid; the Correct one returns `"café..."` and leaves `"café"` alone; `len("café")` is `5`, `utf8.RuneCountInString` is `4`, `s[3]` is `0xc3`; `range` yields 4 runes with the last at index 3; `strings.ToUpper("café")` is `"CAFÉ"`; `strings.EqualFold("CAFÉ", "café")` is true; `"cafe\u0301"` is 5 runes; `s[:10]` on `"café"` panics with the message above; for `r := []rune(s)`, `r[:10]` gives `café` plus six NUL runes when `cap(r)` is at least 10 and panics otherwise, and slicing past `cap(r)` panics; `strings.ToUpper("straße")` is `STRAßE` and `EqualFold` with `STRASSE` is false. The PHP file asserts `mb_strtoupper('straße')` is `STRASSE` and that `substr` and `mb_substr` stop at the end

## Incorrect

```go
package incorrect

// ❌ PHP habit: strlen and substr, on text that is not ASCII
func Excerpt(s string, n int) string {
	if len(s) <= n {
		return s
	}
	return s[:n] + "..."
}
```

## Correct

```go
package correct

// ✅ Count and cut runes (code points), like mb_strlen and mb_substr
func Excerpt(s string, n int) string {
	runes := []rune(s)
	if len(runes) <= n {
		return s
	}
	return string(runes[:n]) + "..."
}
```

Reference: The Go Specification (String types, For statements with range clause, Conversions to and from a string type) · package `unicode/utf8` · package `strings` · Internal: `types-numbers-and-conversions`

---

## Integer Division Truncates, Overflow Wraps, Conversions Cut

**Impact: CRITICAL (Prevents averages rounded down, totals that wrap to negative numbers and input parsed as 0)**

## In PHP

```php
<?php
assert(7 / 2 === 3.5);                     // / gives a float when needed
assert(intdiv(-7, 2) === -3);
assert(is_float(PHP_INT_MAX + 1));         // overflow becomes a float
assert(100000 * 30000 === 3000000000);     // fits in PHP's 64-bit int
assert((int) 3.9 === 3);
assert((int) 'abc' === 0 && (int) '12abc' === 12 && (int) ' 42' === 42);

try {
    intdiv(1, 0);
    assert(false);
} catch (DivisionByZeroError $e) {
    assert($e->getMessage() === 'Division by zero');
}
```

## What Changes

| PHP | Go |
|---|---|
| `7 / 2` is `3.5` | `7 / 2` is `3`; `float64(total) / float64(count)` keeps the fraction |
| `intdiv(-7, 2)` is `-3` | `-7 / 2` is `-3`, `-7 % 2` is `-1` |
| `PHP_INT_MAX + 1` becomes a float | `math.MaxInt64 + 1` (at run time) is `math.MinInt64` |
| `(int) 3.9` is `3` | `int(f)` with `f := 3.9` is `3`; `int(3.9)` written as a constant does not compile |
| `(int) 'abc'` is `0`, `(int) '12abc'` is `12` | `strconv.Atoi` returns an error |
| `intdiv(1, 0)` throws `DivisionByZeroError` | integer `1 / 0` (a variable) panics |

- **Integer division truncates**: integer `/` gives `x / y truncated towards zero`; the spec calls it "truncated division". Convert to `float64` before dividing, not after (`float64(total / count)` is already truncated)
- **Overflow wraps silently at run time**: signed integers "may legally overflow and the resulting value exists and is deterministically defined". "Overflow does not cause a run-time panic." `int32` and smaller types reach it quickly: the Incorrect `LineTotal(100_000, 30_000)` returns `-1294967296`
- **Conversions of variables cut, they do not check**: between integer types the value "is then truncated to fit in the result type's size", and "there is no indication of overflow". With `x := 300`, `uint8(x)` is `44`. Float to integer: "the fraction is discarded (truncation towards zero)". Check the range before converting
- **Constants are checked at compile time**: written with constants, the same code does not build. `uint8(300)` gives `constant 300 overflows uint8`, `int32(3_000_000_000)` gives `constant 3000000000 overflows int32`, `int(3.9)` gives `cannot convert 3.9 (untyped float constant) to type int`, and `var total int32 = 100_000 * 30_000` gives `(overflows)`. Values from input or the database are variables, so they get the silent run-time behaviour
- **Parsing is strict**: `strconv.Atoi` "is equivalent to ParseInt(s, 10, 0), converted to type int", and `"abc"`, `"12abc"`, `" 42"`, `"1e3"` and `"3.9"` all return an error. Handle it; do not use `n, _ :=`
- **Integer division by zero panics**: `runtime error: integer divide by zero`. Check the divisor first
- **`int` is 32 or 64 bits depending on the platform** (64 on the usual servers, like PHP's int); keep money in `int64` cents, not `float64`, and check multiplications that could pass `math.MaxInt64`, as the Correct `LineTotal` does. The Incorrect one uses `int32` only to make the overflow easy to see
- **Tested with Go 1.27**: the Incorrect `Average(7, 2)` is `3`, `-7/2` is `-3` and `-7%2` is `-1`; `LineTotal(100_000, 30_000)` is `-1294967296`; an `int` variable at `MaxInt64` plus one is `MinInt64`; for variables, `int32` of `3_000_000_000` is `-1294967296`, `int` of `3.9` is `3` and of `-3.9` is `-3`, `uint8` of `300` is `44`; `go build` on the constant versions reports the four compile errors above; `Atoi` errors on the five inputs above and parses `"-42"`; `Average(1, 0)` panics with the message above; the Correct `Average(7, 2)` is `3.5`, `LineTotal(100_000, 30_000)` is `3000000000`, `LineTotal(math.MaxInt64/2+1, 2)` returns `ErrOverflow`, and a negative price returns an error

## Incorrect

```go
package incorrect

// ❌ PHP habit: / gives a float when it does not divide evenly
func Average(total, count int) float64 {
	return float64(total / count)
}

// ❌ PHP habit: a result too big for an int becomes a float
func LineTotal(priceCents, qty int32) int32 {
	return priceCents * qty
}
```

## Correct

```go
package correct

import (
	"errors"
	"math"
)

// ✅ Convert before dividing
func Average(total, count int) float64 {
	return float64(total) / float64(count)
}

var ErrOverflow = errors.New("line total overflows int64")

// ✅ Money in int64 cents, and an overflow check before multiplying
func LineTotal(priceCents, qty int64) (int64, error) {
	if qty < 0 || priceCents < 0 {
		return 0, errors.New("negative price or quantity")
	}
	if qty != 0 && priceCents > math.MaxInt64/qty {
		return 0, ErrOverflow
	}
	return priceCents * qty, nil
}
```

Reference: The Go Specification (Arithmetic operators, Integer overflow, Conversions between numeric types, Constant expressions) · package `strconv` · package `math` · Internal: `mind-compiler-and-vet`, `err-exceptions-to-errors`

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

---

## Keep panic for Bugs, and recover Only in the Goroutine That Panics

**Impact: CRITICAL (Stops one failing background job from crashing the whole server process)**

## In PHP

```php
<?php

function average(int $total, int $count): int
{
    return intdiv($total, $count);
}

try {
    average(10, 0);
} catch (Throwable $e) {
    $caught = $e;
}

// Engine errors are thrown like exceptions, and catch (Throwable) catches them
assert($caught instanceof DivisionByZeroError);
assert(!($caught instanceof Exception));
assert($caught->getMessage() === 'Division by zero');
```

In PHP, engine errors are thrown and `catch (Throwable)` catches them, and a crash ends only the current request.

## What Changes

- **A panic is not an exception to throw on purpose**: run-time faults (a nil map write, an index out of range, integer division by zero) panic, and `panic(v)` does the same by hand. Use them for bugs. Expected failures such as bad input or a missing record are `error` values (`err-exceptions-to-errors`)
- **An unrecovered panic ends the program, not the request**: the deferred functions run "up to any deferred by the top-level function in the executing goroutine. At that point, the program is terminated and the error condition is reported, including the value of the argument to panic." In a Go server that is every request at once
- **`recover` works only in the same goroutine**: the spec describes D, a deferred function that calls `recover`, catching "a panic occurs in a function on the same goroutine in which G is executing". A `recover` around code that starts goroutines does not see their panics. `sync.WaitGroup.Go` (Go 1.25+) says: "The function f must not panic."
- **`recover` must be called directly by the deferred function**: "The return value of recover is nil when the goroutine is not panicking or recover was not called directly by a deferred function." A helper that calls `recover` from inside a deferred closure gets `nil` and the panic carries on
- **`net/http` recovers a handler's panic, not its goroutines'**: "If ServeHTTP panics, the server (the caller of ServeHTTP) assumes that the effect of the panic was isolated to the active request." A goroutine the handler starts has no such guard
- **Recover at the top of each goroutine you start and turn the value into an `error`**, so the caller sees it and the process keeps running

| PHP | Go |
|---|---|
| `throw` for an expected failure | `return ..., err` |
| `DivisionByZeroError`, `TypeError` | A run-time panic |
| `catch (Throwable $e)` | `defer func() { if r := recover(); r != nil { ... } }()` in the same goroutine |
| A failed job ends that job | A panic in a goroutine ends the process unless that goroutine recovers |

- **`sync.WaitGroup.Go` needs Go 1.25+**: the examples use it; on older versions use `wg.Add(1)` and `go func() { defer wg.Done(); ... }()`
- **Tested with Go 1.27**: the incorrect `RunJobs` with a job that writes to a nil map, run in a child process, exited with status 2 and printed `panic: assignment to entry in nil map`; the incorrect `Safe` did not stop the panic, which reached the test's own `recover` as `assignment to entry in nil map`; the correct `RunJobs` returned `job 1 panicked: assignment to entry in nil map` and `nil` when no job panicked; `Average(10, 0)` returned `average of zero items` and `Average(10, 4)` returned `2`; `10 / zero` panicked with `runtime error: integer divide by zero`; `recover()` outside a panic returned `nil`

## Incorrect

```go
package incorrect

import (
	"fmt"
	"sync"
)

// ❌ The recover runs in RunJobs' goroutine, but a job panics in its own goroutine:
// nothing recovers it and the whole program exits
func RunJobs(jobs []func()) (err error) {
	defer func() {
		if r := recover(); r != nil {
			err = fmt.Errorf("job panicked: %v", r)
		}
	}()
	var wg sync.WaitGroup
	for _, job := range jobs {
		wg.Go(job)
	}
	wg.Wait()
	return nil
}

func logPanic(err *error) {
	if r := recover(); r != nil {
		*err = fmt.Errorf("panicked: %v", r)
	}
}

// ❌ recover is called by logPanic, not directly by the deferred function, so it returns nil
func Safe(f func()) (err error) {
	defer func() { logPanic(&err) }()
	f()
	return nil
}
```

## Correct

```go
package correct

import (
	"errors"
	"fmt"
	"sync"
)

// ✅ Each goroutine recovers its own panic and turns it into an error (wg.Go is Go 1.25+)
func RunJobs(jobs []func()) error {
	errs := make([]error, len(jobs))
	var wg sync.WaitGroup
	for i, job := range jobs {
		wg.Go(func() {
			defer func() {
				if r := recover(); r != nil {
					errs[i] = fmt.Errorf("job %d panicked: %v", i, r)
				}
			}()
			job()
		})
	}
	wg.Wait()
	return errors.Join(errs...)
}

// ✅ An expected failure is an error value, not a panic
func Average(total, count int) (int, error) {
	if count == 0 {
		return 0, errors.New("average of zero items")
	}
	return total / count, nil
}
```

Reference: The Go Specification (Handling panics, Defer statements, Run-time panics) · package `sync` · package `net/http` · Internal: `err-exceptions-to-errors`, `conc-goroutines-wait-and-errors`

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

---

## Declare Small Interfaces Where They Are Used

**Impact: HIGH (Avoids Laravel-style contracts that force every fake to implement methods the code never calls)**

## In PHP

```php
<?php

interface Notifier
{
    public function send(string $to, string $message): bool;
}

class MailGateway implements Notifier
{
    public function send(string $to, string $message): bool
    {
        return true;
    }
}

class SmsGateway // the same method, but no "implements Notifier"
{
    public function send(string $to, string $message): bool
    {
        return true;
    }
}

function notify(Notifier $notifier): bool
{
    return $notifier->send('aisyah@example.com', 'Welcome');
}

assert(notify(new MailGateway()) === true);
assert(!(new SmsGateway() instanceof Notifier));

try {
    notify(new SmsGateway());
} catch (TypeError $e) {
    $caught = $e;
}
assert($caught instanceof TypeError);
```

A PHP class satisfies an interface only if it says `implements`. That is why Laravel declares contracts up front, next to the implementation, and binds them in the container.

## What Changes

- **There is no `implements`**: a type satisfies an interface by having its methods. "A variable of interface type can store a value of any type that is in the type set of the interface. Such a type is said to implement the interface." `SmsGateway` above would satisfy a Go `Notifier` as it is
- **So the consumer declares the interface**: the function that needs one method declares a one-method interface next to itself (`userFinder` below). The concrete type does not need to know about it, and a test fake needs only that method
- **Keep interfaces small**: `io.Reader`, `io.Writer`, `fmt.Stringer` and `error` each have one method. "Reader is the interface that wraps the basic Read method." A small interface is easy to satisfy, to fake and to combine
- **Accept interfaces, return concrete types**: a constructor returns `*UserStore`, not an interface, so callers can use every method and declare their own small interface when they need one
- **Check satisfaction at compile time when it matters**: `var _ userFinder = (*UserStore)(nil)` fails to build if a method is renamed
- **Pointer receivers count**: "The method set of a pointer to a defined type T (where T is neither a pointer nor an interface) is the set of all methods declared with receiver *T or T." A method declared on `*UserStore` is not in the method set of `UserStore`, so `var _ userFinder = UserStore{}` fails with `UserStore does not implement userFinder (method Find has pointer receiver)`
- **No container binding is needed**: pass the concrete value to the constructor or function that needs it (`laravel-go-best-practices`)

| PHP | Go |
|---|---|
| `class Mailer implements Notifier` | Nothing: `Mailer` has the method |
| A contract in `app/Contracts`, many methods | A one- or two-method interface in the package that uses it |
| `$this->app->bind(Contract::class, Impl::class)` | Pass the value: `NewService(store)` |
| `instanceof Notifier` | `n, ok := v.(Notifier)` |

- **Tested with Go 1.27**: a fake with only `Find` did not implement the incorrect four-method `UserRepository` (`reflect` `Implements` was false); the same fake worked with the correct `WelcomeLine`, giving `Welcome, fake@example.com`; `*UserStore` gave `Welcome, aisyah@example.com`, and `user not found` for a missing id; `go build` on a file with `var _ userFinder = UserStore{}` failed with `cannot use UserStore{} (value of struct type UserStore) as userFinder value in variable declaration: UserStore does not implement userFinder (method Find has pointer receiver)`

## Incorrect

```go
package incorrect

import "errors"

type User struct {
	ID    int
	Email string
}

// ❌ A Laravel-style contract: one big interface next to the implementation
type UserRepository interface {
	Find(id int) (User, error)
	Create(u User) int
	Delete(id int)
	All() []User
}

type memoryUsers struct {
	users map[int]User
}

// ❌ The constructor returns the interface, hiding the concrete type
func NewUserRepository() UserRepository {
	return &memoryUsers{users: map[int]User{}}
}

func (m *memoryUsers) Find(id int) (User, error) {
	u, ok := m.users[id]
	if !ok {
		return User{}, errors.New("user not found")
	}
	return u, nil
}

func (m *memoryUsers) Create(u User) int {
	u.ID = len(m.users) + 1
	m.users[u.ID] = u
	return u.ID
}

func (m *memoryUsers) Delete(id int) { delete(m.users, id) }

func (m *memoryUsers) All() []User {
	var all []User
	for _, u := range m.users {
		all = append(all, u)
	}
	return all
}

// ❌ Needs only Find, but every fake passed in must implement all four methods
func WelcomeLine(users UserRepository, id int) (string, error) {
	u, err := users.Find(id)
	if err != nil {
		return "", err
	}
	return "Welcome, " + u.Email, nil
}
```

## Correct

```go
package correct

import "errors"

type User struct {
	ID    int
	Email string
}

// ✅ The concrete type is exported, and the constructor returns it
type UserStore struct {
	users map[int]User
}

func NewUserStore() *UserStore {
	return &UserStore{users: map[int]User{}}
}

func (s *UserStore) Find(id int) (User, error) {
	u, ok := s.users[id]
	if !ok {
		return User{}, errors.New("user not found")
	}
	return u, nil
}

func (s *UserStore) Create(u User) int {
	u.ID = len(s.users) + 1
	s.users[u.ID] = u
	return u.ID
}

// ✅ The consumer declares the one method it needs; *UserStore satisfies it without saying so
type userFinder interface {
	Find(id int) (User, error)
}

// ✅ Optional compile-time check that *UserStore still satisfies userFinder
var _ userFinder = (*UserStore)(nil)

func WelcomeLine(users userFinder, id int) (string, error) {
	u, err := users.Find(id)
	if err != nil {
		return "", err
	}
	return "Welcome, " + u.Email, nil
}
```

Reference: The Go Specification (Interface types, Method sets, Implementing an interface) · package `io` · package `fmt` · Internal: `iface-embedding-not-inheritance`, `iface-magic-methods-to-interfaces`, `laravel-go-best-practices`

---

## Use Embedding to Share Code, Not to Override Methods

**Impact: HIGH (Avoids template methods that silently call the base version instead of the override)**

## In PHP

```php
<?php

abstract class Notification
{
    public function subject(): string
    {
        return 'Notification';
    }

    public function render(): string
    {
        return "[{$this->subject()}]"; // $this is the child object
    }
}

class InvoicePaid extends Notification
{
    public function subject(): string
    {
        return 'Invoice paid';
    }
}

function send(Notification $notification): string
{
    return $notification->render();
}

// The parent's render() calls the child's subject()
assert((new InvoicePaid())->render() === '[Invoice paid]');
// A child object is accepted where the parent type is declared
assert(send(new InvoicePaid()) === '[Invoice paid]');
```

Laravel uses this pattern everywhere: a base `Notification`, `Mailable` or `Model` calls methods that each child overrides.

## What Changes

- **Go has no classes and no `extends`**: a struct can embed another type, and the embedded type's fields and methods are promoted. "A field or method f of an embedded field in a struct x is called promoted if x.f is a legal selector that denotes that field or method f."
- **A promoted method still runs on the embedded value**: `InvoicePaid{}.Render()` is `InvoicePaid{}.Notification.Render()`. Inside `Render`, the receiver is the `Notification`, so `n.Subject()` calls `Notification.Subject`. There is no `$this` that points back to the outer struct, so an "override" in the outer type is never called from the embedded type's methods
- **The outer method only shadows**: `InvoicePaid{}.Subject()` returns `Invoice paid`, because "x.f denotes the field or method at the shallowest depth in T where there is such an f." Only calls written on the outer type see it
- **The outer type is not the embedded type**: passing `InvoicePaid{}` where a `Notification` struct is expected fails with `cannot use InvoicePaid{} (value of struct type InvoicePaid) as Notification value in argument to send`. Code that takes "any notification" takes an interface
- **What replaces the template method**: make the part that varies an interface (`Subject() string`), and write the shared steps as a function that takes the interface. Each type implements only its own part
- **Embedding is still useful** for sharing fields and helper methods that do not call back into the outer type, like a trait: `Recipient` below

| PHP | Go |
|---|---|
| `abstract class Notification` with `render()` calling `$this->subject()` | `type Notification interface { Subject() string }` plus `func Render(n Notification)` |
| `class InvoicePaid extends Notification` | `type InvoicePaid struct{ Recipient; ... }` with its own `Subject()` |
| `use HasRecipient;` (trait) | An embedded `Recipient` struct |
| `parent::subject()` | `paid.Recipient.To()`: name the embedded field |

- **Tested with Go 1.27**: with the incorrect types, `InvoicePaid{}.Subject()` returned `Invoice paid` but `InvoicePaid{}.Render()` returned `[Notification]`; `go build` on a file that passes `InvoicePaid{}` to `send(n Notification)` failed with the message above; with the correct types, `Render` returned `[Invoice paid]` and `[Welcome]`, and the promoted `To()` and `Email` both gave `aisyah@example.com`

## Incorrect

```go
package incorrect

type Notification struct{}

func (Notification) Subject() string { return "Notification" }

func (n Notification) Render() string { return "[" + n.Subject() + "]" }

// ❌ Embedding is not extends: Render is promoted, but its receiver is the embedded
// Notification, so it calls Notification.Subject, never InvoicePaid.Subject
type InvoicePaid struct {
	Notification
}

func (InvoicePaid) Subject() string { return "Invoice paid" }
```

## Correct

```go
package correct

// ✅ The part that varies is an interface
type Notification interface {
	Subject() string
}

// ✅ The shared behaviour is a function that takes the interface
func Render(n Notification) string {
	return "[" + n.Subject() + "]"
}

// ✅ Embedding still shares fields and methods that do not call back into the outer type
type Recipient struct {
	Email string
}

func (r Recipient) To() string { return r.Email }

type InvoicePaid struct {
	Recipient
	Cents int
}

func (InvoicePaid) Subject() string { return "Invoice paid" }

type Welcome struct {
	Recipient
}

func (Welcome) Subject() string { return "Welcome" }
```

Reference: The Go Specification (Struct types, Selectors, Method sets) · Internal: `iface-implicit-small-interfaces`, `val-structs-copy-and-pointers`

---

## Use Type Parameters Instead of any and Docblock Generics

**Impact: HIGH (Moves type mistakes from run-time panics to compile errors)**

## In PHP

```php
<?php

/**
 * @template T
 * @param list<T> $items
 * @return T
 */
function maxOf(array $items): mixed
{
    return max($items);
}

assert(maxOf([3, 9, 2]) === 9);
assert(maxOf([1.5, 0.5]) === 1.5);

// The @template is only a docblock for PHPStan: PHP itself accepts a mixed list
// and compares across types without complaint
assert(maxOf(['apple', 9]) === 'apple');
```

PHP has no generics. `@template` is a comment that PHPStan reads; at run time the function takes and returns `mixed`.

## What Changes

- **`any` is PHP's `mixed`**: a `[]any` holds anything, and every use needs a type assertion (`item.(int)`) that panics when the type is wrong. The caller also gets an `any` back and must assert again
- **Type parameters are checked by the compiler**: `func Max[T cmp.Ordered](items []T) (T, bool)` works for `[]int`, `[]float64` and `[]string`, and returns a `T`. A call with `[]any{1, "a"}` does not compile: `any does not satisfy cmp.Ordered`
- **The constraint says what you can do with `T`**: "A type constraint is an interface that defines the set of permissible type arguments for the respective type parameter and controls the operations supported by values of that type parameter"
  - `any`: any type, but the function can only store, pass and return the values; use it for containers
  - `comparable`: `==` and `!=`, so `T` can be a map key
  - `cmp.Ordered`: "a constraint that permits any ordered type: any type that supports the operators < <= >= >." For floats, mind NaN: "An operator such as == or < will always report false when comparing a NaN value with any other value, NaN or not."
- **Type inference works from the arguments**: `Max([]int{3, 9, 2})` needs no `[int]`. It cannot infer a type that appears only in the result, so `Zero()` for `func Zero[T any]() T` fails with `in call to Zero, cannot infer T`; write `Zero[int]()`. An untyped `nil` gives no type either (`in call to Max, cannot infer T`): write `Max[int](nil)`
- **Go 1.27 adds generic methods**: "If the method declaration specifies type parameters (possibly in addition to type parameters declared by the receiver specification), the method name denotes a generic method". That allows a Collection-style `List[E].Map[F]`. Interface methods still cannot: "Interface methods cannot declare type parameters". Before 1.27, write `Map` as a function
- **Check the standard library first**: `slices.Max`, `slices.Contains`, `slices.SortFunc` and `maps.Keys` are already generic (`coll-collection-to-loops-and-slices`). `slices.Max` "panics if x is empty", which is why the `Max` below returns a `bool`
- **Do not make everything generic**: a function used with one type does not need a type parameter, and behaviour that differs per type is often better as an ordinary interface (`iface-implicit-small-interfaces`)

| PHP | Go |
|---|---|
| `mixed` | `any` |
| `@template T` + `@param list<T>` | `func F[T any](items []T)` |
| `@template T of int\|float\|string` | `[T cmp.Ordered]` |
| `array_count_values($items)` | `func Count[T comparable](items []T) map[T]int` |
| `Collection<T>::map()` | `List[E].Map[F]` (Go 1.27+) or a plain function |

- **Tested with Go 1.27**: the incorrect `Max([]any{3, 9, 2})` returned `9`, `Max([]any{1.5, 0.5})` panicked with `interface conversion: interface {} is float64, not int`, and `Max(nil)` panicked with `runtime error: index out of range [0] with length 0`; `go vet` passed on the incorrect package; the correct `Max` returned `9, true`, `1.5, true`, `apple, true` and `0, false` for `nil`; `Count` gave `map[go:2 php:1]`; `List[int]{1, 2, 3}.Map(strconv.Itoa)` gave `[1 2 3]` as strings; `go build` failed with `any does not satisfy cmp.Ordered`, `in call to Zero, cannot infer T` and `in call to Max, cannot infer T` for the three calls above

## Incorrect

```go
package incorrect

// ❌ PHP's mixed ported as any: the caller gets an any back, and a wrong element panics at run time
func Max(items []any) any {
	best := items[0]
	for _, item := range items[1:] {
		if item.(int) > best.(int) {
			best = item
		}
	}
	return best
}
```

## Correct

```go
package correct

import "cmp"

// ✅ A type parameter constrained by cmp.Ordered: every call is checked when it compiles
func Max[T cmp.Ordered](items []T) (T, bool) {
	var best T
	if len(items) == 0 {
		return best, false
	}
	best = items[0]
	for _, item := range items[1:] {
		best = max(best, item)
	}
	return best, true
}

// ✅ comparable allows == and use as a map key
func Count[T comparable](items []T) map[T]int {
	counts := make(map[T]int)
	for _, item := range items {
		counts[item]++
	}
	return counts
}

// ✅ Go 1.27: a method can declare its own type parameters
type List[E any] []E

func (l List[E]) Map[F any](f func(E) F) List[F] {
	out := make(List[F], 0, len(l))
	for _, item := range l {
		out = append(out, f(item))
	}
	return out
}
```

Reference: The Go Specification (Type parameter declarations, Type constraints, Type inference, Method declarations, Basic interfaces) · package `cmp` · package `slices` · Internal: `iface-implicit-small-interfaces`, `coll-collection-to-loops-and-slices`

---

## Replace Magic Methods With Standard Interfaces and Struct Tags

**Impact: HIGH (Avoids JSON responses that come out as {} and values that print as raw structs, with no error)**

## In PHP

```php
<?php

class Money implements JsonSerializable
{
    public function __construct(private int $cents, private string $currency) {}

    public function __toString(): string
    {
        $sign = $this->cents < 0 ? '-' : '';
        $abs = abs($this->cents);
        return sprintf('%s %s%d.%02d', $this->currency, $sign, intdiv($abs, 100), $abs % 100);
    }

    public function jsonSerialize(): array
    {
        return ['cents' => $this->cents, 'currency' => $this->currency];
    }
}

$price = new Money(1999, 'MYR');
assert("$price" === 'MYR 19.99');
assert((string) new Money(-50, 'MYR') === 'MYR -0.50');
assert(json_encode($price) === '{"cents":1999,"currency":"MYR"}');

// Without jsonSerialize(), private properties are left out
class Plain
{
    public function __construct(private int $cents) {}
}
assert(json_encode(new Plain(1999)) === '{}');

// __get answers for any property name at run time
class Attributes
{
    public function __get(string $name): string
    {
        return "attribute $name";
    }
}
assert((new Attributes())->title === 'attribute title');
```

## What Changes

- **Magic methods become ordinary methods that standard interfaces name**: packages check for them at run time, and a typo or the wrong receiver means the method is silently not used
- **`__toString` becomes `String() string` (`fmt.Stringer`)**: "The String method is used to print values passed as an operand to any format that accepts a string or to an unformatted printer such as [Print]." Declare it on the value receiver (`func (m Money) String()`). With a pointer receiver, only `*Money` has the method, so `fmt.Sprint(price)` prints the raw struct `{1999 MYR}`
- **`json_encode` sees only exported fields**: "Each exported struct field becomes a member of the object, using the field name as the object key, unless the field is omitted for one of the reasons given below." A struct with lowercase fields encodes as `{}` with a `nil` error, like PHP skipping private properties
- **Struct tags replace `jsonSerialize()` for naming**: `json:"cents"` sets the key, and the `encoding/json` docs say a field tagged `json:"-"` is always omitted. That is `$hidden` on a model. `go vet` reports a json tag on an unexported field (`struct field currency has json tag but is not exported`), but says nothing about an unexported field without a tag
- **`jsonSerialize()` with a custom shape becomes `MarshalJSON`**: "Marshaler is the interface implemented by types that can marshal themselves into valid JSON." Implement it when the JSON is not just the fields, such as money as a `"19.99"` string
- **Mind negative amounts when formatting cents**: integer `/` and `%` truncate toward zero, so `-150 % 100` is `-50` and a plain `%d.%02d` prints `-1.-50`. Take the sign off first, as `formatCents` below does
- **`__get`, `__set` and `__call` have no equivalent**: a selector must name a field or method that exists when the code compiles. For attributes known only at run time, use a `map[string]string` (or `map[string]any`) and a method that returns a value and a found flag
- **Other magic**: `__construct` becomes a `NewX` function, `__invoke` becomes a function value, `__destruct` becomes `defer x.Close()`, `__clone` is the default (assigning a struct copies it, `val-structs-copy-and-pointers`)

| PHP | Go |
|---|---|
| `__toString()` | `func (m Money) String() string` |
| `JsonSerializable::jsonSerialize()` | Struct tags, or `MarshalJSON() ([]byte, error)` |
| `protected $hidden = ['password']` | `json:"-"` |
| Private properties left out of `json_encode` | Unexported fields left out of `json.Marshal` |
| `__get($name)` / `__call($name, $args)` | A map, or explicit methods |

- **Tested with Go 1.27**: with the incorrect `Money`, `fmt.Sprint(price)` gave `{1999 MYR}` while `fmt.Sprint(&price)` gave `MYR 19.99`, and `ToJSON` returned `{}` with a `nil` error; `go vet` passed on the incorrect package; with the correct `Money`, `fmt.Sprint` gave `MYR 19.99` for the value and the pointer, `json.Marshal` gave `{"cents":1999,"currency":"MYR"}` without the `json:"-"` field, and `Price` encoded as `{"total":"19.99"}`; a plain `%d.%02d` of `-150` gave `-1.-50`, while `Money` with `-150` and `-50` cents printed `MYR -1.50` and `MYR -0.50`, and `Price` values of `-150`, `-50` and `5` encoded as `["-1.50","-0.50","0.05"]`; `Attributes.Get` returned `Invoice, true` and `false` for a missing name; `go vet` on a struct with one tagged and one untagged unexported field reported only the tagged one

## Incorrect

```go
package incorrect

import (
	"encoding/json"
	"fmt"
)

// ❌ Lowercase fields are unexported: encoding/json skips them without an error
type Money struct {
	cents    int
	currency string
}

// ❌ A pointer receiver: a Money value is not a fmt.Stringer, so fmt prints the raw struct
func (m *Money) String() string {
	return m.currency + " " + formatCents(m.cents)
}

func ToJSON(m Money) (string, error) {
	b, err := json.Marshal(m)
	return string(b), err
}

// formatCents writes -150 as -1.50: / and % truncate toward zero, so take the sign off first
func formatCents(cents int) string {
	sign := ""
	if cents < 0 {
		sign, cents = "-", -cents
	}
	return fmt.Sprintf("%s%d.%02d", sign, cents/100, cents%100)
}
```

## Correct

```go
package correct

import (
	"encoding/json"
	"fmt"
)

// ✅ Exported fields with json tags; "-" hides a field, like $hidden on a model
type Money struct {
	Cents    int    `json:"cents"`
	Currency string `json:"currency"`
	Note     string `json:"-"`
}

// ✅ __toString becomes String() with a value receiver, so Money and *Money are both fmt.Stringer
func (m Money) String() string {
	return m.Currency + " " + formatCents(m.Cents)
}

// ✅ jsonSerialize() becomes MarshalJSON when the JSON shape differs from the fields
type Price struct {
	cents int
}

func (p Price) MarshalJSON() ([]byte, error) {
	return json.Marshal(formatCents(p.cents))
}

// ✅ __get has no equivalent: dynamic attributes are an explicit map
type Attributes map[string]string

func (a Attributes) Get(name string) (string, bool) {
	v, ok := a[name]
	return v, ok
}

// formatCents writes -150 as -1.50: / and % truncate toward zero, so take the sign off first
func formatCents(cents int) string {
	sign := ""
	if cents < 0 {
		sign, cents = "-", -cents
	}
	return fmt.Sprintf("%s%d.%02d", sign, cents/100, cents%100)
}
```

Reference: The Go Specification (Selectors, Struct types, Method sets) · package `fmt` · package `encoding/json` · Internal: `iface-implicit-small-interfaces`, `types-php-arrays-to-slices-maps-structs`, `val-structs-copy-and-pointers`

---

## Replace Collection Chains With Loops and the slices and maps Packages

**Impact: HIGH (Avoids in-place helpers that change the caller's data, and helper libraries that hide simple loops)**

## In PHP

```php
<?php

$orders = [
    ['id' => 1, 'status' => 'paid', 'cents' => 500],
    ['id' => 2, 'status' => 'open', 'cents' => 300],
    ['id' => 3, 'status' => 'paid', 'cents' => 200],
];

$paid = array_filter($orders, fn ($o) => $o['status'] === 'paid');

assert(array_keys($paid) === [0, 2]); // keys are kept, like filter() before values()
assert(count($orders) === 3);         // the input array is not changed
assert(array_sum(array_column($paid, 'cents')) === 700);
assert(array_map(fn ($o) => $o['id'], $orders) === [1, 2, 3]);
assert(in_array('open', array_column($orders, 'status'), true));
```

With `illuminate/collections` 13.45, `collect($orders)->filter(...)` also keeps the keys (`[1 => 2, 3 => 4]` for the even numbers of `[1, 2, 3, 4]`) until `->values()`, and returns a new collection without changing the original.

## What Changes

- **Go has no Collection class**: `filter`, `map`, `pluck`, `sum` and `reduce` are `for` loops over a slice. They are short, typed, and the compiler checks them; a hand-written `Filter`/`Map` helper library adds little
- **A filtered slice has no gaps**: `append` builds a new slice indexed from 0, so there is no `values()` step
- **Some `slices` functions work in place**: "DeleteFunc modifies s in place by removing any elements for which del returns true, and returns the modified slice." and "DeleteFunc zeroes the elements between the new length and the original length." Ported as `filter()`, it rearranges the caller's slice and zeroes its tail. `slices.Sort`, `slices.Compact` and `slices.Reverse` also change their argument. Clone first (`slices.Clone`) when the caller still needs the original
- **Size a mapped slice up front**: `make([]int, 0, len(orders))` for `pluck` and `map`, since the length is known
- **Search helpers**: `slices.Contains(s, v)` and `slices.Index(s, v)` compare with `==`, so they are strict like `containsStrict()`; Laravel's `contains('1')` matches the integer `1`. `slices.ContainsFunc` and `slices.IndexFunc` take a callback, like `contains(fn)` and `search(fn)`
- **`maps.Keys` returns an iterator, not a slice**: "Keys returns an iterator over keys in m. The iteration order is not specified and is not guaranteed to be the same from one call to the next." `len(maps.Keys(m))` fails with `invalid argument: keys (variable of func type iter.Seq[string]) for built-in len`. Collect it with `slices.Collect(maps.Keys(m))`, or `slices.Sorted(maps.Keys(m))` for a stable order
- **Long chains become one loop**: `where(...)->pluck(...)->sum()` is one `for` with an `if` and a `+=`, with no intermediate slices

| Laravel Collection | Go |
|---|---|
| `filter(fn)->values()` | `for` + `if` + `append` to a new slice |
| `map(fn)`, `pluck('id')` | `make([]T, 0, len(s))` + `for` + `append` |
| `sum('cents')`, `reduce(fn, 0)` | `for` + `+=` |
| `contains($v)` / `containsStrict($v)` | `slices.Contains(s, v)` (always strict) |
| `contains(fn)`, `first(fn)` | `slices.ContainsFunc`, `slices.IndexFunc` |
| `keys()` of an associative array | `slices.Sorted(maps.Keys(m))` |
| `isEmpty()` | `len(s) == 0` |

- **Tested with Go 1.27**: the incorrect `Paid` returned the two paid orders but changed the caller's slice to `[{1 paid 500} {3 paid 200} {0  0}]`; the correct `Paid` returned the same two orders and left the input unchanged, and `Paid(nil)` returned `nil`; `Total` gave `700`; `IDs` gave `[1 2 3]`; `HasOpen` and `FirstOpen` found order 2 and found nothing in the paid orders; `Statuses` gave `[draft open paid]`; `slices.Contains` found `open` and `slices.Index` returned `-1` for a missing value; `go build` on `len(maps.Keys(counts))` failed with the message above. The Laravel claims were checked with `illuminate/collections` 13.45

## Incorrect

```go
package incorrect

import "slices"

type Order struct {
	ID     int
	Status string
	Cents  int
}

// ❌ filter() ported as slices.DeleteFunc: it works in place, so the caller's
// slice is rearranged and its tail is zeroed
func Paid(orders []Order) []Order {
	return slices.DeleteFunc(orders, func(o Order) bool { return o.Status != "paid" })
}
```

## Correct

```go
package correct

import (
	"maps"
	"slices"
)

type Order struct {
	ID     int
	Status string
	Cents  int
}

// ✅ filter(): a loop that appends to a new slice; the input is not changed
func Paid(orders []Order) []Order {
	var paid []Order
	for _, o := range orders {
		if o.Status == "paid" {
			paid = append(paid, o)
		}
	}
	return paid
}

// ✅ sum('cents')
func Total(orders []Order) int {
	total := 0
	for _, o := range orders {
		total += o.Cents
	}
	return total
}

// ✅ pluck('id') / map(): size the new slice up front
func IDs(orders []Order) []int {
	ids := make([]int, 0, len(orders))
	for _, o := range orders {
		ids = append(ids, o.ID)
	}
	return ids
}

// ✅ contains() with a callback, and first() as an index
func HasOpen(orders []Order) bool {
	return slices.ContainsFunc(orders, func(o Order) bool { return o.Status == "open" })
}

func FirstOpen(orders []Order) (Order, bool) {
	i := slices.IndexFunc(orders, func(o Order) bool { return o.Status == "open" })
	if i < 0 {
		return Order{}, false
	}
	return orders[i], true
}

// ✅ keys(): maps.Keys returns an iterator; slices.Sorted collects it into a sorted slice
func Statuses(counts map[string]int) []string {
	return slices.Sorted(maps.Keys(counts))
}
```

Reference: The Go Specification (For statements with range clause, Appending to and copying slices) · package `slices` · package `maps` · package `iter` · Internal: `coll-sort-group-unique`, `val-slices-share-backing-arrays`, `types-maps-are-unordered`

---

## Sort, Group and Deduplicate Without Laravel's Helpers

**Impact: HIGH (Avoids sorts that reorder equal rows, groups in a different order on every run, and dedup that keeps duplicates)**

## In PHP

```php
<?php

// 13 orders: odd ids are paid, even ids are open
$orders = [];
for ($id = 1; $id <= 13; $id++) {
    $orders[] = ['id' => $id, 'status' => $id % 2 === 0 ? 'open' : 'paid'];
}

// usort is stable (PHP 8.0+): equal statuses keep their original order
$sorted = $orders;
usort($sorted, fn ($a, $b) => strcmp($a['status'], $b['status']));
assert(array_column($sorted, 'id') === [2, 4, 6, 8, 10, 12, 1, 3, 5, 7, 9, 11, 13]);

// Grouping into an array keeps the keys in first-seen order
$groups = [];
foreach ($orders as $order) {
    $groups[$order['status']][] = $order['id'];
}
assert(array_keys($groups) === ['paid', 'open']);

// array_unique keeps the first of each, wherever the duplicates are
assert(array_values(array_unique(['php', 'go', 'php'])) === ['php', 'go']);
```

With `illuminate/collections` 13.45, `sortBy('status')` is also stable, `groupBy('status')` returns the groups in first-seen order, and `unique()` keeps the first of each value (comparing loosely, so `'01'` and `'1'` count as one; `uniqueStrict()` keeps both).

## What Changes

- **`slices.SortFunc` is not stable**: "This sort is not guaranteed to be stable." Rows with the same status can come out in any order, so a list sorted by status no longer shows each status's rows in date or id order. Use `slices.SortStableFunc`, which sorts "while keeping the original order of equal elements", or add a tie-breaker so no two rows compare equal: `cmp.Or(cmp.Compare(a.Status, b.Status), cmp.Compare(a.ID, b.ID))`. `cmp.Or` "returns the first of its arguments that is not equal to the zero value."
- **The compare function returns an `int`**: negative, zero or positive, like PHP's `<=>`. Use `cmp.Compare` or `strings.Compare`; for descending order swap the arguments, and still use `SortStableFunc` (Laravel's `sortByDesc` is stable too)
- **Sorting is in place**: `slices.SortFunc(orders, ...)` changes `orders` and returns nothing. Clone first if the caller needs the original order
- **`groupBy` becomes a `map[K][]V`, but a map has no order**: ranging over it gives the groups in a different order from run to run (`types-maps-are-unordered`). To keep Laravel's first-seen order, store the groups in a slice and use the map only to find a group's index. For groups sorted by key, sort the keys: `slices.Sorted(maps.Keys(groups))`
- **`slices.Compact` is not `unique()`**: "Compact replaces consecutive runs of equal elements with a single copy." Only neighbours are merged, so `[php go php]` stays as it is. Sort first (`slices.Sort` then `slices.Compact`) when sorted output is fine; keep the first of each with a `map[T]bool` when the original order matters
- **Go equality is strict**: a `map[string]bool` matches `uniqueStrict()`. If the PHP code relied on `'01'` matching `'1'`, convert the values first (for example with `strconv.Atoi`)

| Laravel / PHP | Go |
|---|---|
| `sortBy('status')`, `usort` (stable) | `slices.SortStableFunc` |
| `sortBy([['status', 'asc'], ['id', 'asc']])` | `slices.SortFunc` with `cmp.Or(...)` |
| `sortByDesc('status')` (stable) | `slices.SortStableFunc(s, func(a, b T) int { return cmp.Compare(b.Status, a.Status) })` |
| `groupBy('status')` | A `[]Group` plus a `map[string]int` of indexes |
| `groupBy('status')->sortKeys()` | `map[string][]T` + `slices.Sorted(maps.Keys(m))` |
| `uniqueStrict()->values()` | A loop with a `map[T]bool` of seen values |
| `unique()->sort()->values()` | `slices.Sort` + `slices.Compact` |

- **Tested with Go 1.27**: with 13 orders (odd ids paid, even ids open), the incorrect `SortByStatus` gave ids `[10 2 4 6 8 12 3 5 7 9 1 11 13]`; the incorrect `Statuses` returned both `paid,open` and `open,paid` within 100 runs; the incorrect `UniqueTags` on `[php go php]` returned `[php go php]`; the correct `SortByStatus` and `SortByStatusThenID` both gave `[2 4 6 8 10 12 1 3 5 7 9 11 13]`, and `SortByStatusDesc` gave `[1 3 5 7 9 11 13 2 4 6 8 10 12]`, the same as Laravel's `sortByDesc('status')`; `GroupByStatus` returned `paid` then `open` in all 100 runs, with paid ids `[1 3 5 7 9 11 13]`; `UniqueTags` gave `[php go]` and `SortedUniqueTags` gave `[go php]` without changing the input. The PHP and Laravel claims were checked on PHP 8.4 and `illuminate/collections` 13.45

## Incorrect

```go
package incorrect

import (
	"slices"
	"strings"
)

type Order struct {
	ID     int
	Status string
}

// ❌ sortBy() ported as SortFunc: orders with the same status can come out in any order
func SortByStatus(orders []Order) {
	slices.SortFunc(orders, func(a, b Order) int { return strings.Compare(a.Status, b.Status) })
}

// ❌ groupBy()->keys() ported as a range over a map: the order changes from run to run
func Statuses(orders []Order) []string {
	groups := make(map[string][]Order)
	for _, o := range orders {
		groups[o.Status] = append(groups[o.Status], o)
	}
	var statuses []string
	for status := range groups {
		statuses = append(statuses, status)
	}
	return statuses
}

// ❌ unique() ported as Compact: only neighbouring duplicates are removed
func UniqueTags(tags []string) []string {
	return slices.Compact(tags)
}
```

## Correct

```go
package correct

import (
	"cmp"
	"slices"
)

type Order struct {
	ID     int
	Status string
}

// ✅ SortStableFunc keeps equal elements in their original order, like sortBy()
func SortByStatus(orders []Order) {
	slices.SortStableFunc(orders, func(a, b Order) int { return cmp.Compare(a.Status, b.Status) })
}

// ✅ sortByDesc('status'): swap the arguments, and keep the sort stable
func SortByStatusDesc(orders []Order) {
	slices.SortStableFunc(orders, func(a, b Order) int { return cmp.Compare(b.Status, a.Status) })
}

// ✅ Or make the order total with a tie-breaker: status, then ID
func SortByStatusThenID(orders []Order) {
	slices.SortFunc(orders, func(a, b Order) int {
		return cmp.Or(cmp.Compare(a.Status, b.Status), cmp.Compare(a.ID, b.ID))
	})
}

type Group struct {
	Status string
	Orders []Order
}

// ✅ groupBy(): a map finds the group, a slice keeps the first-seen order
func GroupByStatus(orders []Order) []Group {
	index := make(map[string]int)
	var groups []Group
	for _, o := range orders {
		i, ok := index[o.Status]
		if !ok {
			i = len(groups)
			index[o.Status] = i
			groups = append(groups, Group{Status: o.Status})
		}
		groups[i].Orders = append(groups[i].Orders, o)
	}
	return groups
}

// ✅ unique(): keep the first of each, in the original order
func UniqueTags(tags []string) []string {
	seen := make(map[string]bool, len(tags))
	var unique []string
	for _, tag := range tags {
		if !seen[tag] {
			seen[tag] = true
			unique = append(unique, tag)
		}
	}
	return unique
}

// ✅ Or sort a copy and Compact it, when sorted output is fine
func SortedUniqueTags(tags []string) []string {
	sorted := slices.Clone(tags)
	slices.Sort(sorted)
	return slices.Compact(sorted)
}
```

Reference: The Go Specification (Map types, For statements with range clause) · package `slices` · package `cmp` · package `maps` · Internal: `coll-collection-to-loops-and-slices`, `types-maps-are-unordered`

---

## Wait for Goroutines and Collect Their Errors

**Impact: HIGH (Avoids work that never finishes, errors that vanish, and one panic that stops the whole server)**

## In PHP

```php
<?php
// Plain PHP runs one statement after another: when the loop ends, every send has run
function send(string $email): void
{
    if ($email === 'bad@example.com') {
        throw new RuntimeException('mailbox full');
    }
}

$sent = 0;
$errors = [];
foreach (['a@example.com', 'bad@example.com', 'c@example.com'] as $email) {
    try {
        send($email);
        $sent++;
    } catch (RuntimeException $e) {
        $errors[] = $e->getMessage();
    }
}

assert($sent === 2);
assert($errors === ['mailbox full']);
```

In PHP a function call finishes before the next line runs, so "the loop ended" means "the work is done". Background work goes to a queue worker, not to the same request.

## What Changes

- **`go f()` does not wait**: with a `go` statement, "program execution does not wait for the invoked function to complete". The caller keeps going, and may return before the goroutine has even started
- **Return values are lost**: "If the function has any return values, they are discarded when the function completes". `go send(email)` throws away the `error` that `send` returns
- **Nothing waits at the end either**: when `main` returns, the program exits, and "It does not wait for other (non-main) goroutines to complete." The same is true of a test function: goroutines it started can still be running, or never run, when it ends
- **Wait with `sync.WaitGroup`**: `wg.Go(f)` starts `f` in a goroutine and counts it; `wg.Wait()` blocks until every counted goroutine has returned. `WaitGroup.Go` was added in Go 1.25; older code writes `wg.Add(1)`, `go func() { defer wg.Done(); ... }()`
- **Collect errors yourself**: give each goroutine its own slot in a slice (no two goroutines write the same element, so no lock is needed), then return `errors.Join(errs...)`. Join keeps the non-nil ones ("Any nil error values are discarded.") and "Join returns nil if every value in errs is nil." `errors.Is` still finds each joined error
- **A panic in a goroutine stops the whole process**: `recover` only works for "a panic occurs in a function on the same goroutine in which G is executing". A `recover` in `main` (or in middleware on another goroutine) does not catch it, so the program exits. For `WaitGroup.Go` the docs say: "The function f must not panic." With the older `defer wg.Done()` pattern a panic is worse: as the source puts it, "Calling Done will unblock Wait in the main goroutine, allowing it to race with the fatal panic", so `main` can carry on (or exit 0) while the process is crashing
- **PHP-FPM vs a Go server**: in PHP-FPM an uncaught exception ends one request. `net/http` does recover a panic in the handler itself ("It recovers the panic, logs a stack trace to the server error log"), but not in a goroutine the handler starts: that panic ends the process and every request in flight. Recover inside the goroutine, or return an error instead (see `err-panic-and-recover`)
- **Background work that must survive a restart** still belongs in a queue, not a goroutine (see `laravel-go-best-practices`)

| PHP | Go |
|---|---|
| Call, then the next line | `go f()` runs `f` alongside the caller |
| Work done when the loop ends | `wg.Go(...)` per task, then `wg.Wait()` |
| `try`/`catch` around each call | Each goroutine stores its `error`; `errors.Join` |
| Uncaught exception ends one request | Uncaught panic in a goroutine you start ends the process |

- **Tested with Go 1.27**: the incorrect `NotifyAll` returned while 0 of 3 sends had finished; the correct one returned after all 3 finished, with `err.Error() == "mailbox full"`, `errors.Is(err, errBounce)` true, and `nil` when every send succeeded; its test passed under `go test -race`; a program whose `wg.Go` goroutine panics, with a `recover` in `main`, exited with status 2, stderr starting `panic: mail server down`, and printed neither `recovered` nor `finished`

## Incorrect

```go
package incorrect

// ❌ Starts one goroutine per email and returns at once:
// nothing waits for the sends, and each error from send is thrown away
func NotifyAll(emails []string, send func(email string) error) {
	for _, email := range emails {
		go send(email)
	}
}
```

## Correct

```go
package correct

import (
	"errors"
	"sync"
)

// ✅ Waits for every send and returns all of their errors
func NotifyAll(emails []string, send func(email string) error) error {
	errs := make([]error, len(emails)) // one slot per goroutine: no two write the same element
	var wg sync.WaitGroup
	for i, email := range emails {
		wg.Go(func() {
			errs[i] = send(email)
		})
	}
	wg.Wait()
	return errors.Join(errs...) // nil when every send succeeded
}
```

Reference: The Go Specification (Go statements, Program execution, Handling panics) · package `sync` · package `errors` · package `net/http` · Internal: `conc-shared-state-and-races`, `conc-context-cancellation`, `err-panic-and-recover`, `laravel-go-best-practices`

---

## Guard Shared State With a Mutex, Atomics or Channels

**Impact: HIGH (Avoids data races, corrupted counts and "concurrent map writes" crashes that stop the server)**

## In PHP

```php
<?php
// One PHP request runs on one thread: nothing else can touch $views while this loop runs
$views = [];
foreach (['/home', '/home', '/about'] as $path) {
    $views[$path] = ($views[$path] ?? 0) + 1;
}

assert($views === ['/home' => 2, '/about' => 1]);

// Counts shared by every request go to Redis or the database, e.g. Cache::increment('views:/home')
```

Under PHP-FPM each request has its own memory, so a PHP variable is never written by two requests at once. State that every request sees lives in Redis, the cache or the database.

## What Changes

- **One process, many goroutines, one memory**: a Go server keeps a value in a package variable or a struct field for its whole life, and `net/http` accepts connections "creating a new service goroutine for each". Two requests can read and write the same map or counter at the same moment (see `mind-long-running-process`)
- **That is a data race**: "A data race is defined as a write to a memory location happening concurrently with another read or write to that same location, unless all the accesses involved are atomic data accesses as provided by the sync/atomic package." The memory model's advice: "Programs that modify data being simultaneously accessed by multiple goroutines must serialize such access."
- **A racy map can crash the process**: the runtime may detect concurrent writes to a plain map and stop the program with `fatal error: concurrent map writes`. That is a fatal error, not a panic: a `recover` in the goroutine does not catch it. Without a crash, races can still give wrong values ("races on multiword data structures can lead to inconsistent values not corresponding to a single write")
- **Find races with `-race`**: `go test -race` and `go build -race` add the race detector. "Any implementation can, upon detecting a data race, report the race and halt execution of the program." Tests pass without `-race` while the race is still there; run `-race` in CI
- **The tools**:

| Need | Go |
|---|---|
| A map or struct that requests change | `sync.Mutex` ("A Mutex is a mutual exclusion lock.") held around every read and write |
| Many readers, few writers | `sync.RWMutex` |
| A counter or flag | `atomic.Int64`, `atomic.Bool` from `sync/atomic` |
| Hand work from one goroutine to another | A channel |
| State every server must see | Redis, cache or database, as in PHP |

- **Prefer passing data over sharing it**: the `sync/atomic` docs: "Except for special, low-level applications, synchronization is better done with channels or the facilities of the [sync] package." and "Share memory by communicating; don't communicate by sharing memory."
- **Do not copy a struct that holds a lock**: "A Mutex must not be copied after first use." Use pointer receivers (`func (v *Views)`); `go vet` reports a copy (see `tool-vet-fmt-lint`)
- **Tested with Go 1.27**: the incorrect `Views` counted 2 with one goroutine; with 8 goroutines recording 10000 views each, the program exited with status 2 and stderr starting `fatal error: concurrent map writes`, and the `recover` in each goroutine printed nothing; built with `-race`, two goroutines recording once exited with status 66 and `WARNING: DATA RACE`; the correct `Views` printed `80000` under `-race` with no race report, and counted `/home` 2, `/about` 1, total 3

## Incorrect

```go
package incorrect

// ❌ One plain map shared by every request goroutine, read and written without a lock
type Views struct {
	counts map[string]int
}

func NewViews() *Views {
	return &Views{counts: map[string]int{}}
}

func (v *Views) Record(path string) {
	v.counts[path]++
}

func (v *Views) Count(path string) int {
	return v.counts[path]
}
```

## Correct

```go
package correct

import (
	"sync"
	"sync/atomic"
)

// ✅ The mutex guards the map; the total is an atomic counter that needs no lock
type Views struct {
	mu     sync.Mutex
	counts map[string]int
	total  atomic.Int64
}

func NewViews() *Views {
	return &Views{counts: map[string]int{}}
}

func (v *Views) Record(path string) {
	v.mu.Lock()
	defer v.mu.Unlock()
	v.counts[path]++
	v.total.Add(1)
}

func (v *Views) Count(path string) int {
	v.mu.Lock()
	defer v.mu.Unlock()
	return v.counts[path]
}

func (v *Views) Total() int64 {
	return v.total.Load()
}
```

Reference: The Go Memory Model (Advice, Informal Overview, Implementation Restrictions for Programs Containing Data Races) · package `sync` · package `sync/atomic` · package `net/http` · Internal: `mind-long-running-process`, `conc-goroutines-wait-and-errors`, `tool-vet-fmt-lint`, `tool-tests`

---

## Pass context.Context First and Stop When It Is Done

**Impact: HIGH (Avoids work that keeps running after the client has gone or the deadline has passed)**

## In PHP

```php
<?php
// PHP has no context object: a time limit is passed down by hand (or max_execution_time stops the whole script)
function exportRows(array $rows, float $deadline, callable $write): int
{
    $written = 0;
    foreach ($rows as $row) {
        if (microtime(true) >= $deadline) {
            break;
        }
        $write($row);
        $written++;
    }

    return $written;
}

$out = [];
$write = function (string $row) use (&$out): void {
    $out[] = $row;
};

assert(exportRows(['a', 'b', 'c'], microtime(true) + 60, $write) === 3);
assert(exportRows(['a', 'b', 'c'], microtime(true) - 1, $write) === 0);
assert($out === ['a', 'b', 'c']);
```

In PHP, a time limit for one call is an argument you pass by hand (as above, or `Http::timeout(5)` in Laravel), and `max_execution_time` ends the whole script.

## What Changes

- **`context.Context` carries the deadline and the cancel signal**: the package "carries deadlines, cancellation signals, and other request-scoped values across API boundaries and between processes."
- **Every request already has one**: `r.Context()` in a handler. "For incoming server requests, the context is canceled when the client's connection closes, the request is canceled (with HTTP/2), or when the ServeHTTP method returns."
- **Pass it first, never store it**: "The Context should be the first parameter, typically named ctx". "Do not store Contexts inside a struct type; instead, pass a Context explicitly to each function that needs it." Database and HTTP client calls take it too (`QueryContext`, `http.NewRequestWithContext`)
- **Taking `ctx` is not enough: check it**: nothing stops your code for you. In loops, check `ctx.Err()`: "If Done is not yet closed, Err returns nil." Otherwise it is `context.Canceled` or `context.DeadlineExceeded`. While waiting, `select` on `ctx.Done()`, which "returns a channel that's closed when work done on behalf of this context should be canceled". `time.Sleep` cannot be interrupted
- **Always call `cancel`**: `ctx, cancel := context.WithTimeout(parent, 5*time.Second)` then `defer cancel()`. "Failing to call the CancelFunc leaks the child and its children until the parent is canceled." `go vet` reports a discarded cancel: `the cancel function returned by context.WithTimeout should be called, not discarded, to avoid a context leak`
- **Return the context error**: callers can then tell a timeout from a real failure with `errors.Is(err, context.DeadlineExceeded)`

| PHP | Go |
|---|---|
| `max_execution_time` for the script | `context.WithTimeout` for one call tree |
| A `$deadline` argument passed by hand | `ctx context.Context` as the first parameter |
| `Http::timeout(5)` | `http.NewRequestWithContext(ctx, ...)` |
| `sleep(1)` | `select` on a timer and `ctx.Done()` |

- **Tested with Go 1.27**: with an already canceled context, the incorrect `Export` still wrote all 3 rows, returned `nil` and took at least 600ms; the correct one wrote 0 rows and returned an error matching `context.Canceled`; with a 300ms timeout it wrote 2 rows, returned an error matching `context.DeadlineExceeded` and finished in under 600ms; without a deadline it wrote all 3; `go vet` on a file that discards the cancel function printed the message above and failed

## Incorrect

```go
package incorrect

import (
	"context"
	"time"
)

// ❌ Takes a ctx but never looks at it: after the request is canceled
// it still writes every row, and each pause ignores the deadline
func Export(ctx context.Context, rows []string, write func(row string) error) error {
	for _, row := range rows {
		if err := write(row); err != nil {
			return err
		}
		time.Sleep(200 * time.Millisecond)
	}
	return nil
}
```

## Correct

```go
package correct

import (
	"context"
	"time"
)

// ✅ Checks ctx before each row and stops waiting as soon as ctx is done
func Export(ctx context.Context, rows []string, write func(row string) error) error {
	for _, row := range rows {
		if err := ctx.Err(); err != nil {
			return err // context.Canceled or context.DeadlineExceeded
		}
		if err := write(row); err != nil {
			return err
		}
		if err := pause(ctx, 200*time.Millisecond); err != nil {
			return err
		}
	}
	return nil
}

func pause(ctx context.Context, d time.Duration) error {
	timer := time.NewTimer(d)
	defer timer.Stop()
	select {
	case <-timer.C:
		return nil
	case <-ctx.Done():
		return ctx.Err()
	}
}
```

Reference: The Go Specification (Select statements) · package `context` · package `net/http` · package `time` · Internal: `conc-goroutines-wait-and-errors`, `err-wrapping-is-and-as`, `laravel-go-best-practices`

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

---

## Map Namespaces to Packages, Capital Letters and internal/

**Impact: MEDIUM (Avoids JSON that comes out empty, fields other packages cannot reach, and package layouts that end in import cycles)**

## In PHP

```php
<?php
namespace App\Billing {
    // PSR-4: App\Billing\Invoice lives in app/Billing/Invoice.php; "private" is a keyword on each member
    final class Invoice implements \JsonSerializable
    {
        public function __construct(private string $number, private int $total)
        {
        }

        public function jsonSerialize(): array
        {
            return ['number' => $this->number, 'total' => $this->total];
        }
    }
}

namespace App\Http {
    use App\Billing\Invoice;

    // Any namespace can use any public class: a namespace does not limit who calls it
    $json = json_encode(new Invoice('INV-1', 1250), JSON_THROW_ON_ERROR);
    assert($json === '{"number":"INV-1","total":1250}');
}
```

In PHP, a namespace is a name prefix mapped to a folder by Composer's autoloader, and visibility is a keyword (`public`, `protected`, `private`) on each class member.

## What Changes

- **A package is a directory**: all `.go` files in one directory share one `package` clause (the one exception: `_test.go` files may use `package billing_test` for black-box tests, see `tool-tests`), and the import path is the module path plus the directory (`example.com/shop/billing`). There is no autoloader and no class-per-file rule: one package can hold many types and functions
- **Visibility is the first letter**: "An identifier is exported if both: the first character of the identifier's name is a Unicode uppercase letter (Unicode character category Lu); and the identifier is declared in the package block or it is a field name or method name." "All other identifiers are not exported." There is no `public`/`private` keyword, and no `protected`
- **Unexported means this package only**: a lowercase field is invisible to every other package, including `encoding/json`, which encodes only exported fields ("Each exported struct field becomes a member of the object"). A PHP-style struct with lowercase, PHP-private-style fields marshals to `{}`. Export the fields and use `json:"name"` tags for lowercase keys
- **`internal/` is enforced by the go tool**: "Code in or below a directory named 'internal' is importable only by code that shares the same import path above the internal directory." Use it for code other modules must not import; PHP's `@internal` docblock is only a hint
- **Import cycles do not compile**: "It is illegal for a package to import itself, directly or indirectly". Laravel models can reference each other freely; Go packages cannot. Keep related types (`User`, `Order`) in one package, or move the shared part to a third package
- **Package name vs import path**: you import a path and use the package name: "If the PackageName is omitted, it defaults to the identifier specified in the package clause of the imported package." By convention they match the last path element (`example.com/money/v2` is package `money`). Name packages for what they provide (`billing`, `invoice`), not `helpers` or `models`, and avoid repeating the name (`billing.Service`, not `billing.BillingService`)

| PHP | Go |
|---|---|
| `namespace App\Billing;` and PSR-4 | A directory `billing/` with `package billing` |
| `use App\Billing\Invoice;` | `import "example.com/shop/billing"`, then `billing.Invoice` |
| `public` | Capital first letter: `Invoice`, `Total` |
| `private` / `protected` | Lowercase first letter: visible in the whole package |
| `@internal` (not enforced) | An `internal/` directory (enforced) |
| Classes that use each other | Packages that import each other: an error |

- **Tested with Go 1.27**: the struct with lowercase fields marshaled to `{}`; the exported one to `{"number":"INV-1","total":1250}`; reading `inv.total` from another package failed to build with `inv.total undefined (cannot refer to unexported field total)`; a package under `app/billing` built while importing `app/billing/internal/tax`, and `app/http` failed with `use of internal package lab/mod_namespaces_to_packages/testdata/app/billing/internal/tax not allowed`; two packages importing each other failed with `import cycle not allowed`

## Incorrect

```go
package incorrect

import "encoding/json"

// ❌ PHP habit: "private" properties, so the fields start with a lowercase letter.
// Lowercase means unexported: no other package can read them, not even encoding/json
type Invoice struct {
	number string
	total  int
}

func NewInvoice(number string, total int) Invoice {
	return Invoice{number: number, total: total}
}

func (i Invoice) JSON() (string, error) {
	b, err := json.Marshal(i)
	return string(b), err
}
```

## Correct

```go
package correct

import "encoding/json"

// ✅ Exported (capitalized) fields, with json tags for the lowercase keys
type Invoice struct {
	Number string `json:"number"`
	Total  int    `json:"total"`
}

func (i Invoice) JSON() (string, error) {
	b, err := json.Marshal(i)
	return string(b), err
}
```

Reference: The Go Specification (Exported identifiers, Packages, Package clause, Import declarations) · package `encoding/json` · package `cmd/go` (Internal packages) · Internal: `mod-composer-to-go-modules`, `iface-implicit-small-interfaces`, `laravel-php-to-go`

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

---

## Write Table-Driven Tests With go test, t.Run and t.Cleanup

**Impact: MEDIUM (Avoids parallel subtests that run after their teardown, cached results mistaken for fresh runs, and hunting for an assertion library)**

## In PHP

```php
<?php
// A Pest dataset is a table of cases run through one test body; here the same idea with plain asserts
function priceOf(string $sku): int
{
    return ['tea' => 450, 'coffee' => 900][$sku] ?? throw new InvalidArgumentException("unknown sku $sku");
}

$cases = ['tea' => [450], 'coffee' => [900]];
foreach ($cases as $sku => [$want]) {
    assert(priceOf($sku) === $want, "price of $sku");
}

try {
    priceOf('cake');
    assert(false);
} catch (InvalidArgumentException $e) {
    assert($e->getMessage() === 'unknown sku cake');
}
```

PHPUnit and Pest bring assertions (`assertSame`, `expect()->toBe()`), datasets or data providers, and `setUp`/`tearDown` (`beforeEach`/`afterEach`); Laravel adds HTTP and database assertions on top.

## What Changes

- **Tests live beside the code**: a file ending in `_test.go` in the same directory, with functions `func TestXxx(t *testing.T)`. "The file will be excluded from regular package builds but will be included when the 'go test' command is run." Use `package price` to test unexported names, or `package price_test` to test only the exported API
- **There is no assertion library in the standard library**: compare and report with `t.Errorf` (the test keeps going) or `t.Fatalf` (it stops). "Error is equivalent to Log followed by Fail." "Fatal is equivalent to Log followed by FailNow." Write the message yourself: `PriceOf("tea") = 400, want 450`. `assertSame`, `assertDatabaseHas` and friends do not exist; for HTTP tests use `net/http/httptest` (see `laravel-go-testing`)
- **Datasets become tables**: a slice of structs and a loop, with `t.Run(name, func(t *testing.T) {...})` for each case. Each subtest reports on its own, and `go test -run 'TestPrices/tea'` runs one case
- **Helpers**: call `t.Helper()` first. "Helper marks the calling function as a test helper function." A failure is then reported at the caller's line
- **`t.Parallel` changes when a subtest runs**: `t.Run` "blocks until f returns or calls t.Parallel". A parallel subtest pauses, and runs only after the parent test function has returned, so a `defer db.Close()` in the parent (the `tearDown` habit) runs first. Use `t.Cleanup`: "Cleanup registers a function to be called when the test (or subtest) and all its subtests complete." `t.Setenv` and `t.Chdir` cannot be used in a parallel test: the test panics
- **Results are cached**: when you name packages (`go test ./...`), a passing package is not run again until its code or inputs change, and `go test` prints `(cached)`. "The idiomatic way to disable test caching explicitly is to use -count=1."
- **Run with `-race` in CI**: parallel subtests and goroutines in the code under test can race (see `conc-shared-state-and-races`)
- **Benchmarks and fuzzing are built in**: `func BenchmarkXxx(b *testing.B)` with a `for b.Loop() { ... }` body runs with `go test -bench .`; `func FuzzXxx(f *testing.F)` with `f.Fuzz(...)` runs with `go test -fuzz FuzzXxx`

| PHPUnit / Pest | Go |
|---|---|
| `tests/Unit/PriceTest.php` | `price_test.go` next to `price.go` |
| `it('...')` / `public function test...()` | `func TestXxx(t *testing.T)` |
| `assertSame($want, $got)` / `expect($got)->toBe($want)` | `if got != want { t.Errorf(...) }` |
| Dataset / data provider | Table of structs + `t.Run` per case |
| `setUp` / `tearDown`, `afterEach` | Code at the top of the test, `t.Cleanup` |
| `--filter` | `-run 'TestPrices/tea'` |
| `--parallel` | `t.Parallel()` per test |
| (no cache) | `(cached)`; `-count=1` to rerun |

- **Tested with Go 1.27**: `go test` on the incorrect test failed with `--- FAIL: TestPrices/tea` and `--- FAIL: TestPrices/coffee`, both `db is closed`; the correct tests passed under `go test -race` (`TestPrices/tea`, `TestPrices/coffee`, `TestUnknownSKU`); a second plain `go test` run of the correct package printed `(cached)`, and a run with `-count=1` did not

## Incorrect

```go
package teardown

import "testing"

// ❌ setUp/tearDown habit: the deferred Close runs when TestPrices returns,
// and parallel subtests only start after that, so every subtest finds the DB closed
func TestPrices(t *testing.T) {
	db := &DB{}
	defer db.Close()

	tests := []struct {
		sku  string
		want int
	}{
		{"tea", 450},
		{"coffee", 900},
	}
	for _, tc := range tests {
		t.Run(tc.sku, func(t *testing.T) {
			t.Parallel()
			got, err := db.PriceOf(tc.sku)
			if err != nil {
				t.Fatal(err)
			}
			if got != tc.want {
				t.Errorf("PriceOf(%q) = %d, want %d", tc.sku, got, tc.want)
			}
		})
	}
}
```

## Correct

The code under test (`db.go`; the incorrect test uses the same `DB`):

```go
package correct

import "errors"

// DB stands in for a database connection that tests open and close
type DB struct {
	closed bool
}

func (db *DB) Close() {
	db.closed = true
}

func (db *DB) PriceOf(sku string) (int, error) {
	if db.closed {
		return 0, errors.New("db is closed")
	}
	prices := map[string]int{"tea": 450, "coffee": 900}
	price, ok := prices[sku]
	if !ok {
		return 0, errors.New("unknown sku " + sku)
	}
	return price, nil
}
```

The tests (`db_test.go`):

```go
package correct

import "testing"

// ✅ A table of cases, one named subtest each, and cleanup that waits for the subtests
func TestPrices(t *testing.T) {
	db := &DB{}
	t.Cleanup(db.Close) // runs after this test and all its subtests complete

	tests := []struct {
		sku  string
		want int
	}{
		{"tea", 450},
		{"coffee", 900},
	}
	for _, tc := range tests {
		t.Run(tc.sku, func(t *testing.T) {
			t.Parallel()
			if got := priceOf(t, db, tc.sku); got != tc.want {
				t.Errorf("PriceOf(%q) = %d, want %d", tc.sku, got, tc.want)
			}
		})
	}
}

func TestUnknownSKU(t *testing.T) {
	db := &DB{}
	if _, err := db.PriceOf("cake"); err == nil || err.Error() != "unknown sku cake" {
		t.Errorf("err = %v, want unknown sku cake", err)
	}
}

// priceOf fails the test on an error; t.Helper makes the failure point at the caller's line
func priceOf(t *testing.T, db *DB, sku string) int {
	t.Helper()
	got, err := db.PriceOf(sku)
	if err != nil {
		t.Fatalf("PriceOf(%q): %v", sku, err)
	}
	return got
}
```

Reference: package `testing` · package `cmd/go` (go test, Testing flags) · Internal: `tool-vet-fmt-lint`, `conc-shared-state-and-races`, `laravel-go-testing`
