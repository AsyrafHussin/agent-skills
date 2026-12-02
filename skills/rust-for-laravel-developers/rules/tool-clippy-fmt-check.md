---
title: Replace PHPStan and Pint With cargo check, clippy and fmt
impact: MEDIUM
impactDescription: Gives a Rust project the same static analysis and formatting gates a Laravel project has
tags: rust, php, laravel, clippy, rustfmt, phpstan, pint, ci
---

## Replace PHPStan and Pint With cargo check, clippy and fmt

**Impact: MEDIUM (Gives a Rust project the same static analysis and formatting gates a Laravel project has)**

## In PHP

```bash
./vendor/bin/pint            # formatting
./vendor/bin/phpstan analyse --level=8   # static analysis
./vendor/bin/pest            # tests
```

## What Changes

| PHP tool | Rust |
|---|---|
| `php -l`, PHPStan's type checks | `cargo check` (the compiler: "much faster than `cargo build`") |
| PHPStan rules, Rector suggestions | `cargo clippy` (lints in groups: correctness and suspicious deny or warn, style and complexity warn; pedantic, restriction and nursery are off) |
| Pint | `cargo fmt` ("should only change the code style"), configured in `rustfmt.toml` |
| `@phpstan-ignore` | `#[allow(clippy::lint_name)]` on the item, ideally with a reason; or `#[expect(..)]`, which warns when the lint no longer fires |
| PHPStan level | Opt-in clippy groups or single lints in `Cargo.toml`'s `[lints.clippy]` |

- **Lints worth turning on for code written by PHP developers**: `unwrap_used` and `expect_used` (restriction), `indexing_slicing` and `string_slice` (restriction), `cast_possible_truncation` (pedantic). Nursery lints such as `redundant_clone` and `needless_collect` are not run by default either
- **In CI**: `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test`

## Incorrect

```rust
// ❌ unwrap_used is on in Cargo.toml, and this silences it for the whole crate,
// the way a broad ignoreErrors entry in phpstan.neon hides every future finding
#![allow(clippy::unwrap_used)]

pub fn first_char(s: &str) -> char {
    s.chars().next().unwrap()
}
```

## Correct

```rust
// ✅ Fix what the lint found; allow narrowly, with a reason, when the code is right
pub fn first_char(s: &str) -> Option<char> {
    s.chars().next()
}

pub fn percent(part: u64, whole: u64) -> Option<u8> {
    if whole == 0 || part > whole {
        return None;
    }

    let value = u128::from(part) * 100 / u128::from(whole);

    #[allow(clippy::cast_possible_truncation, reason = "part <= whole, so value is 0..=100")]
    Some(value as u8)
}
```

```toml
# Cargo.toml: opt-in lints for the whole package
[lints.clippy]
unwrap_used = "warn"
indexing_slicing = "warn"
```

## Why

- **The same gates as a Laravel repo**: format, analyse, test
- **Narrow exceptions**: an `allow` on one item, with a reason, is reviewable; a crate-wide one hides every future finding

Reference: The Rust Programming Language, appendix D (Useful Development Tools) · The Clippy Book (lint groups, configuration) · The Cargo Book (`[lints]`) · Internal: `mind-compiler-errors`, `err-panic-unwrap-expect`
