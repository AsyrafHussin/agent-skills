# Sections

This file defines all sections, their ordering, impact levels, and descriptions.
The section ID (in parentheses) is the filename prefix used to group rules.

---

## 1. Mindset (mind)

**Impact:** CRITICAL
**Description:** Compiler and `go vet` errors as early bug reports, package-level state that a running server keeps across requests, and PHP syntax habits (truthiness, `:=` shadowing, unused variables, default arguments) that do not carry over.

## 2. Values and Pointers (val)

**Impact:** CRITICAL
**Description:** Structs copied on assignment, pointer receivers, slices that share a backing array, and closures that capture variables.

## 3. Types (types)

**Impact:** CRITICAL
**Description:** `null` to zero values and `nil`, PHP arrays to slices, maps and structs, unordered maps, strings as UTF-8 bytes, integer types and conversions, and enums as typed constants.

## 4. Errors (err)

**Impact:** CRITICAL
**Description:** Exceptions to returned `error` values, wrapping with `%w` and `errors.Is`/`errors.As`, `panic` and `recover`, and the typed-nil error.

## 5. Interfaces and Generics (iface)

**Impact:** HIGH
**Description:** Implicit, small interfaces; embedding instead of inheritance; generics; and magic methods to standard interfaces.

## 6. Collections (coll)

**Impact:** HIGH
**Description:** Laravel Collection chains to loops and the `slices` and `maps` packages, and grouping, sorting and deduplicating.

## 7. Concurrency (conc)

**Impact:** HIGH
**Description:** Goroutines that are waited for and report errors, shared state with mutexes and the race detector, and `context` cancellation.

## 8. Modules and Packages (mod)

**Impact:** MEDIUM
**Description:** Composer to Go modules, and namespaces and PSR-4 to packages, exported names and `internal`.

## 9. Tooling (tool)

**Impact:** MEDIUM
**Description:** PHPStan and Pint to `go vet` and `gofmt`; PHPUnit and Pest to `go test`, table tests and `-race`.
