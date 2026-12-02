# Rust for Laravel Developers

The agent writes Rust for Laravel and PHP developers, reviews existing Rust for PHP habits, and explains Rust errors in PHP terms. Each rule covers one PHP habit: what changes in Rust, what the habit does there (a compiler error, a panic, a wrong value or needless work), and the idiomatic version. 25 rules across 9 categories.

**Version:** 1.1.3 (December 2026)

**Targets:** Rust 1.85+ (edition 2024) for the language examples, Rust 1.99+ for a Laravel for Rust 0.1.4 app; every Rust code block compiles with rustc 1.100, and the PHP and Laravel examples were checked on PHP 8.4 and Laravel 13

## Overview

A Laravel developer moving to Rust (in Laravel for Rust or any other project) brings habits that PHP allowed. The agent uses this skill in three ways:

- **Writing Rust**: it reads the relevant rules first, so the code it writes does not repeat PHP habits (`.unwrap()` on input, unchecked `as` casts, `HashMap` for records, `panic!` as `throw`)
- **Reviewing Rust**: it runs clippy with the lints that catch PHP habits, searches the code for the patterns listed in `SKILL.md` (`.clone()`, `.unwrap()`, `as` casts, `.dedup()`, `let _ =` and others), confirms each match by reading the code, and reports each finding with the rule that explains it
- **Explaining**: it answers "why does the compiler reject this?" or "what is `??` in Rust?" in terms of the PHP the developer already knows

The habits it catches include:

- `if ($input)` has no Rust equivalent: conditions must be `bool`, and `"0"` is not false
- `$b = $a` copies a PHP array, but moves a Rust `Vec`
- `null`, `??` and `?->` become `Option`, and `unwrap()` is not `??`
- A `HashMap` iterates in an unspecified order, and `map["key"]` panics on a missing key
- `len()` counts bytes, and slicing a string inside a character panics
- `300 as u8` is `44`, and `"12abc".parse()` is an error, not `12`
- `throw` becomes `Result` and `?`; `panic!` is not an exception
- Iterator chains do nothing until consumed, and futures nothing until awaited or spawned
- `dedup()` is not `unique()`: it removes only neighbouring duplicates
- A Rust server process handles many requests from many users, so statics are shared by all of them

For porting Laravel framework code (routes, Eloquent, queues) to Laravel for Rust, use `laravel-php-to-rust`. For auditing a Laravel for Rust app, use `laravel-rust-audit`.

## Categories

### 1. Mindset (Critical)
Compiler errors as early bug reports, process-wide state that a running server keeps across requests, and PHP syntax habits: truthiness, mutability, semicolons and default arguments.

### 2. Ownership (Critical)
Moves instead of copies, borrowing before cloning, closure capture, and owned values instead of lifetimes.

### 3. Types (Critical)
`Option`, structs, `Vec` and maps, strings, numbers and casts, enums and `match`.

### 4. Errors (Critical)
`Result` and `?` instead of exceptions; panics for bugs, not for input.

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
Write this PHP service in Rust without PHP habits
Review this Rust module for PHP habits: clone, unwrap, as casts, HashMap
I know Laravel; explain this Rust borrow error and fix it
What is the Rust version of collect()->filter()->map() and ?? in PHP?
```

## Installation

```bash
npx skills add AsyrafHussin/agent-skills --skill rust-for-laravel-developers
```

## License

MIT
