# Sections

This file defines all sections, their ordering, impact levels, and descriptions.
The section ID (in parentheses) is the filename prefix used to group rules.

---

## 1. Mindset (mind)

**Impact:** CRITICAL
**Description:** Compiler errors as early bug reports, process-wide state that a running server keeps across requests, and PHP syntax habits (truthiness, mutability, semicolons, default arguments) that do not carry over.

## 2. Ownership (own)

**Impact:** CRITICAL
**Description:** Moves instead of copied arrays and shared objects, borrowing before cloning, closure capture, and owned values instead of lifetimes in app code.

## 3. Types (types)

**Impact:** CRITICAL
**Description:** `null` to `Option`, PHP arrays to structs, `Vec` and maps, strings as UTF-8 bytes, integer types and casts, and enums with exhaustive `match`.

## 4. Errors (err)

**Impact:** CRITICAL
**Description:** Exceptions to `Result` and `?`, and when `unwrap`, `expect` and `panic` are acceptable.

## 5. Traits (trait)

**Impact:** HIGH
**Description:** Interfaces and inheritance to traits and composition, generics and `dyn`, and magic methods to standard traits.

## 6. Collections (coll)

**Impact:** HIGH
**Description:** Laravel Collection chains to lazy iterators, and grouping, sorting and deduplicating without Laravel's helpers.

## 7. Async (async)

**Impact:** HIGH
**Description:** Lazy futures, `.await`, blocking work, and shared state with `Arc`, atomics and the right mutex.

## 8. Modules and Cargo (mod)

**Impact:** MEDIUM
**Description:** Namespaces and PSR-4 to the module tree, and Composer to Cargo.

## 9. Tooling (tool)

**Impact:** MEDIUM
**Description:** PHPStan and Pint to `cargo check`, clippy and rustfmt; PHPUnit and Pest to unit, integration and doc tests.
