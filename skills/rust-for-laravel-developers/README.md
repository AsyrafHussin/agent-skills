# Rust for Laravel Developers

The Rust language explained for Laravel and PHP developers: each PHP habit, what changes in Rust, and the compiler error or panic the habit causes. 25 rules across 9 categories.

**Version:** 1.0.0 (December 2026)

**Targets:** Rust 1.85+ (edition 2024); every Rust code block compiles with rustc 1.100, and the PHP and Laravel behaviour was checked on PHP 8.4 and Laravel 13

## Overview

A Laravel developer moving to Rust (in Laravel for Rust or any other project) brings habits that PHP allowed. This skill maps each one to Rust, and shows what goes wrong when the habit is carried over:
- `if ($input)` has no Rust equivalent: conditions must be `bool`, and `"0"` is not false
- `$b = $a` copies a PHP array, but moves a Rust `Vec`
- `null`, `??` and `?->` become `Option`, and `unwrap()` is not `??`
- A `HashMap` iterates in random order, and `map["key"]` panics on a missing key
- `len()` counts bytes, and slicing a string inside a character panics
- `300 as u8` is `44`, and `"12abc".parse()` is an error, not `12`
- `throw` becomes `Result` and `?`; `panic!` is not an exception
- Iterator chains and futures do nothing until consumed or awaited
- `dedup()` is not `unique()`: it removes only neighbouring duplicates
- A Rust server is one long-running process, so statics are shared by every user

For porting Laravel framework code (routes, Eloquent, queues) to Laravel for Rust, use `laravel-php-to-rust`. For auditing a Laravel for Rust app, use `laravel-rust-audit`.

## Categories

### 1. Mindset (Critical)
The compiler finds what PHP found at runtime; the process never restarts between requests; truthiness, mutability, expressions and default arguments.

### 2. Ownership (Critical)
Moves instead of copies, borrowing before cloning, closure capture, and owned values instead of lifetimes.

### 3. Types (Critical)
`Option`, structs, `Vec` and maps, strings, numbers and casts, enums and `match`.

### 4. Errors (Critical)
`Result` and `?` instead of exceptions; panics only for bugs.

### 5. Traits (High)
Traits and composition instead of inheritance; generics and `dyn`; standard traits instead of magic methods.

### 6. Collections (High)
Lazy iterators instead of Collection chains; grouping, sorting and deduplicating.

### 7. Async (High)
Futures, `.await`, blocking work and shared state.

### 8. Modules and Cargo (Medium)
The module tree instead of PSR-4; Cargo instead of Composer.

### 9. Tooling (Medium)
`cargo check`, clippy and rustfmt; unit, integration and doc tests.

## Rules

| Rule | Category | Impact |
|------|----------|--------|
| `mind-compiler-errors` | Mindset | CRITICAL |
| `mind-long-running-process` | Mindset | CRITICAL |
| `mind-syntax-habits` | Mindset | HIGH |
| `own-move-not-copy` | Ownership | CRITICAL |
| `own-borrow-before-clone` | Ownership | CRITICAL |
| `own-closures-capture` | Ownership | HIGH |
| `own-return-owned-values` | Ownership | HIGH |
| `types-null-to-option` | Types | CRITICAL |
| `types-arrays-to-structs-and-maps` | Types | CRITICAL |
| `types-strings-bytes-chars` | Types | HIGH |
| `types-numbers` | Types | HIGH |
| `types-enums-and-match` | Types | HIGH |
| `err-exceptions-to-result` | Errors | CRITICAL |
| `err-panic-unwrap-expect` | Errors | HIGH |
| `trait-interfaces-and-composition` | Traits | HIGH |
| `trait-generics-and-dyn` | Traits | MEDIUM |
| `trait-std-conversions` | Traits | MEDIUM |
| `coll-collection-to-iterators` | Collections | HIGH |
| `coll-group-sort-unique` | Collections | MEDIUM |
| `async-futures-await` | Async | HIGH |
| `async-shared-state` | Async | HIGH |
| `mod-namespaces-to-modules` | Modules and Cargo | MEDIUM |
| `mod-composer-to-cargo` | Modules and Cargo | MEDIUM |
| `tool-clippy-fmt-check` | Tooling | MEDIUM |
| `tool-tests` | Tooling | MEDIUM |

## Usage

```
I know Laravel; explain this Rust borrow error
Why does my Rust code clone everything? Review it for PHP habits
What is the Rust version of collect()->filter()->map() and ?? in PHP?
```

## Installation

```bash
npx skills add AsyrafHussin/agent-skills --skill rust-for-laravel-developers
```

## License

MIT
