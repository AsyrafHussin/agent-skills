---
name: rust-for-laravel-developers
description: The Rust language explained for Laravel and PHP developers. Use when a PHP developer writes or reviews Rust (including Laravel for Rust apps) and reaches for PHP habits — truthy checks, default arguments, copying arrays, null and ??, throw/try-catch, associative arrays, strlen and substr, (int) casts, interfaces and inheritance, __toString, Collection chains, use() closures, static state, Composer and PSR-4, PHPStan, Pint and Pest — or hits ownership, borrow, lifetime, Option, Result, iterator or async errors. Maps each PHP behaviour to its Rust equivalent, with the compiler errors and runtime panics the habit causes. Every Rust code block compiles with rustc 1.100 (edition 2024), and the PHP and Laravel behaviour was checked on PHP 8.4 and Laravel 13. For porting Laravel framework code use laravel-php-to-rust; for auditing a Laravel for Rust app use laravel-rust-audit.
license: MIT
metadata:
  author: AsyrafHussin
  version: "1.0.0"
  rustVersion: "1.85+ (edition 2024; tested 1.100)"
  phpVersion: "8.3+ (tested 8.4)"
---

# Rust for Laravel Developers

The Rust language, explained against the PHP a Laravel developer already knows. Contains 25 rules across 9 categories. Every Rust code block compiles with rustc 1.100 (edition 2024; the examples use `serde`, `thiserror` and `tokio`). The PHP behaviour the rules describe was run on PHP 8.4, and the Collection behaviour on Laravel 13 (`illuminate/collections` 13.45). Claims that something panics, returns a value or fails to compile were checked with a test or the compiler.

**Version 1.0.0 (December 2026).** This skill is about the language. For the framework (routes, Eloquent, queues, Blade) in Laravel for Rust, use `laravel-php-to-rust`; for auditing a Laravel for Rust app, use `laravel-rust-audit`.

## When to Apply

- A PHP or Laravel developer writing their first Rust, in Laravel for Rust or any other Rust project
- Reviewing Rust that carries PHP habits: `.clone()` everywhere, `.unwrap()` on input, `as` casts, `HashMap` for records, `panic!` as `throw`
- Explaining a compiler error (moved value, borrow, lifetime, type annotations needed) to someone who knows PHP

## How to Use It

1. Find the PHP habit in the Quick Map below, and read its rule
2. Each rule shows the PHP behaviour (as PHP 8.4 runs it), what changes in Rust with quotes from the official docs, Rust written with the PHP habit, and the idiomatic version
3. When the compiler rejects code, read `mind-compiler-errors` first: the error is usually the bug PHP would have found at runtime

## Quick Map

| PHP | Rust | Rule |
|---|---|---|
| Errors at runtime, PHPStan | Errors at compile time; `cargo check` | `mind-compiler-errors` |
| Fresh state per request (PHP-FPM) | One long-running process; no per-user statics | `mind-long-running-process` |
| `if ($x)`, `$x += 1`, default and named arguments | `bool` conditions, `let mut`, shadowing, expression blocks, options structs | `mind-syntax-habits` |
| `$b = $a` copies arrays, shares objects | Assignment moves; `.clone()` is explicit | `own-move-not-copy` |
| `&$arr` parameters, by-value strings | `&mut Vec<T>`; `&str` and `&[T]` parameters | `own-borrow-before-clone` |
| `use ($x)`, `fn () =>` | Capture inferred from use; `move` | `own-closures-capture` |
| Objects held anywhere (GC) | Owned fields; lifetimes only in short helpers | `own-return-owned-values` |
| `?T`, `??`, `?->` | `Option<T>`, `unwrap_or_else`, `map`/`and_then`, `?` | `types-null-to-option` |
| One array type for everything | `struct`, `Vec`, `HashMap` (random order), `BTreeMap` | `types-arrays-to-structs-and-maps` |
| `strlen`, `substr`, `.` | `len()` is bytes; `chars()`; `format!` | `types-strings-bytes-chars` |
| Overflow to float, `(int)` casts | Overflow panics or wraps; `parse` and `TryFrom` | `types-numbers` |
| Backed enums, `match` at runtime | Enums with data; exhaustive `match` at compile time | `types-enums-and-match` |
| `throw`, `try`/`catch`/`finally` | `Result`, `?`, `match`, `Drop` | `err-exceptions-to-result` |
| `findOrFail`, fatal errors | `unwrap`/`expect` only for bugs | `err-panic-unwrap-expect` |
| Interfaces, abstract classes, traits | Traits with default methods; composition | `trait-interfaces-and-composition` |
| Polymorphic parameters and returns | Generics; `dyn Trait` for mixed values | `trait-generics-and-dyn` |
| `__toString`, `==`, named constructors | `Display`, derives, `From`/`TryFrom` | `trait-std-conversions` |
| Collection chains (eager, keep keys) | Lazy iterators; `collect` with a type | `coll-collection-to-iterators` |
| `groupBy`, `sortBy`, `unique` | Entry API, `sort_by_key`, `HashSet` (not `dedup`) | `coll-group-sort-unique` |
| Synchronous calls | Lazy futures, `.await`, no blocking | `async-futures-await` |
| Shared state in Redis or cache | `Arc`, atomics, a mutex not held across `.await` | `async-shared-state` |
| Namespaces, PSR-4 autoload | `mod` tree; private by default | `mod-namespaces-to-modules` |
| Composer | Cargo, `Cargo.lock`, features | `mod-composer-to-cargo` |
| PHPStan, Pint | `cargo check`, clippy, `cargo fmt` | `tool-clippy-fmt-check` |
| PHPUnit, Pest | `#[test]`, `tests/*.rs`, doc tests | `tool-tests` |

## Rule Categories by Priority

| Priority | Category | Impact | Prefix |
|----------|----------|--------|--------|
| 1 | Mindset | CRITICAL | `mind-` |
| 2 | Ownership | CRITICAL | `own-` |
| 3 | Types | CRITICAL | `types-` |
| 4 | Errors | CRITICAL | `err-` |
| 5 | Traits | HIGH | `trait-` |
| 6 | Collections | HIGH | `coll-` |
| 7 | Async | HIGH | `async-` |
| 8 | Modules and Cargo | MEDIUM | `mod-` |
| 9 | Tooling | MEDIUM | `tool-` |

## Quick Reference

### 1. Mindset (CRITICAL)

- `mind-compiler-errors` - The compiler finds PHP's runtime bugs; fix the cause, do not quiet it with clone, unwrap or `as`
- `mind-long-running-process` - No per-request reset: never keep per-user data in statics or shared state
- `mind-syntax-habits` - No truthiness; immutable by default; shadowing; blocks are expressions; no default or named arguments

### 2. Ownership (CRITICAL)

- `own-move-not-copy` - Assignment moves `String` and `Vec`; `.clone()` is the explicit copy
- `own-borrow-before-clone` - Take `&str`, `&[T]`, `&mut T`; own only to keep or consume
- `own-closures-capture` - Capture is inferred; `move` for closures that outlive the scope
- `own-return-owned-values` - Owned fields and return values in app code; few lifetimes

### 3. Types (CRITICAL)

- `types-null-to-option` - `Option` instead of null; `unwrap_or_else`, `and_then`, `let else`
- `types-arrays-to-structs-and-maps` - Structs for records; `HashMap` order is random; `get` instead of indexing
- `types-strings-bytes-chars` - `len()` counts bytes; byte slicing can panic; `format!`
- `types-numbers` - Overflow panics in debug; `as` truncates; `parse` is strict; no float money
- `types-enums-and-match` - Enums carry data; `match` is exhaustive; avoid `_ =>`

### 4. Errors (CRITICAL)

- `err-exceptions-to-result` - `Result` and `?`; error enums with `thiserror`; `match` instead of `catch`
- `err-panic-unwrap-expect` - Panics are for bugs; input errors stay errors

### 5. Traits (HIGH)

- `trait-interfaces-and-composition` - Traits with default methods; no inheritance
- `trait-generics-and-dyn` - Generics by default; `dyn` for mixed collections and returns
- `trait-std-conversions` - `Display`, derives, `From`/`TryFrom` instead of magic methods

### 6. Collections (HIGH)

- `coll-collection-to-iterators` - Lazy chains, `collect` with a type, no keys to keep
- `coll-group-sort-unique` - Group with the entry API; in-place sorts; `dedup` removes only neighbours

### 7. Async (HIGH)

- `async-futures-await` - Futures do nothing until awaited; never block the runtime
- `async-shared-state` - `Arc`, atomics, `Mutex`; no std guard across `.await`

### 8. Modules and Cargo (MEDIUM)

- `mod-namespaces-to-modules` - Files compile only when declared with `mod`; private by default
- `mod-composer-to-cargo` - `Cargo.toml`, `Cargo.lock`, `cargo add`, features

### 9. Tooling (MEDIUM)

- `tool-clippy-fmt-check` - `cargo check`, clippy groups, `cargo fmt`, narrow `allow` with a reason
- `tool-tests` - Unit tests beside the code, integration tests in top-level `tests/`, doc tests

## How to Use the Rules

Read individual rule files for the PHP original, the differences, and the incorrect and correct Rust:

```
rules/own-move-not-copy.md
rules/types-null-to-option.md
rules/err-exceptions-to-result.md
```

Each rule file contains:
- The PHP behaviour, as PHP 8.4 runs it
- What changes in Rust, with quotes from the official documentation
- Rust written with the PHP habit, and what it does (a panic, a wrong value, or a compiler error)
- Idiomatic Rust

## References

- [The Rust Programming Language](https://doc.rust-lang.org/book/)
- [The Rust Edition Guide (2024)](https://doc.rust-lang.org/edition-guide/)
- [Rust standard library documentation](https://doc.rust-lang.org/std/)
- [Rust API Guidelines](https://rust-lang.github.io/api-guidelines/)
- [Clippy lints](https://rust-lang.github.io/rust-clippy/master/)
- [The Cargo Book](https://doc.rust-lang.org/cargo/)
- [PHP manual](https://www.php.net/manual/en/)
- [Laravel 13 Collections](https://laravel.com/docs/13.x/collections)

## Full Compiled Document

For the complete guide with all rules expanded: `AGENTS.md`
