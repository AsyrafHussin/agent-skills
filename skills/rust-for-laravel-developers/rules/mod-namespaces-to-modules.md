---
title: Replace Namespaces and PSR-4 With the Module Tree
impact: MEDIUM
impactDescription: Avoids files that are never compiled, and items that are private by default
tags: rust, php, laravel, modules, namespaces, psr-4, visibility
---

## Replace Namespaces and PSR-4 With the Module Tree

**Impact: MEDIUM (Avoids files that are never compiled, and items that are private by default)**

## In PHP

```php
// app/Services/Billing/Invoice.php, found by Composer's PSR-4 autoloader
namespace App\Services\Billing;

class Invoice { public function total(): int { return 0; } }

// elsewhere
use App\Services\Billing\Invoice;
```

Composer generates `vendor/autoload.php`, and any class in a mapped folder is found when first used.

## What Changes

- **No autoloading**: apart from the targets Cargo finds itself (`src/lib.rs`, `src/main.rs`, `src/bin/`, `tests/`, `examples/`, `benches/`) and those declared in `Cargo.toml` (`[lib]`, `[[bin]]`, `[[test]]`, `[[example]]`, `[[bench]]` with a `path`), the build script (`build.rs`), and files pasted in with the `include!` macro, a file is compiled only when a parent module declares it: `mod billing;` in `src/lib.rs` loads `src/billing.rs` or `src/billing/mod.rs`. "`mod` is not an “include” operation", and "you only need to load a file using a `mod` declaration once in your module tree". A file that no `mod` declares and nothing else above pulls in is ignored without a warning
- **Private by default**: "code within a module is private by default." Mark items `pub` to use them outside the module. A `pub struct` still has private fields unless each is `pub`; a `pub enum` makes all its variants public
- **Paths**: `crate::billing::Invoice` is absolute (like a fully qualified class name); `self::` and `super::` are relative. `use` creates a shortcut, but only "for the particular scope in which the `use` occurs"
- **No one-class-per-file rule**: a module may hold several types; split by responsibility, not by count. Frameworks have their own layout (Laravel for Rust: `src/http/handlers/`, `src/models/`)

## Incorrect

```rust
// src/lib.rs
// ❌ PSR-4 habit: src/billing.rs exists, but there is no `mod billing;` here, so it is never compiled
pub mod models {
    pub struct Invoice {
        total_cents: i64,
    }
}

// error[E0451]: field `total_cents` of struct `Invoice` is private
// pub fn make() -> models::Invoice { models::Invoice { total_cents: 1250 } }
```

`Invoice` is public but `total_cents` is private, so code outside `models` cannot build an `Invoice` or read the total. Tested with rustc 1.100: the commented line fails with E0451.

## Correct

```rust
// src/lib.rs
// ✅ Declare every module; make what other modules use pub
pub mod billing {
    pub struct Invoice {
        pub total_cents: i64,
    }

    impl Invoice {
        pub fn total(&self) -> i64 {
            self.total_cents
        }
    }
}

pub fn invoice_total() -> i64 {
    let invoice = crate::billing::Invoice { total_cents: 1250 };
    invoice.total()
}
```

In a real project the module lives in its own file: `pub mod billing;` in `src/lib.rs`, and the contents in `src/billing.rs`.

## Why

- **Nothing is half-included**: the module tree is exactly what compiles
- **Visibility is a design decision**: private by default keeps the API of each module small

Reference: The Rust Programming Language, chapter 7 (Managing Growing Projects with Packages, Crates, and Modules) · Composer docs: Autoloading · Internal: `mod-composer-to-cargo`
