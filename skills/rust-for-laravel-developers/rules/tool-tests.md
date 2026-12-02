---
title: Write Unit, Integration and Doc Tests the Rust Way
impact: MEDIUM
impactDescription: Avoids test files that never run and logic that tests cannot reach
tags: rust, php, laravel, testing, unit-tests, integration-tests, doctests, pest
---

## Write Unit, Integration and Doc Tests the Rust Way

**Impact: MEDIUM (Avoids test files that never run and logic that tests cannot reach)**

## In PHP

```php
// tests/Unit/MoneyTest.php
it('formats cents', function () {
    expect(Money::format(1250))->toBe('$12.50');
});
```

PHPUnit and Pest run the test suites in `phpunit.xml`; in a Laravel app, every `*Test.php` under `tests/Unit` and `tests/Feature`, in any subfolder.

## What Changes

- **Unit tests live beside the code**: a `#[cfg(test)] mod tests` at the bottom of the file, which "tells Rust to compile and run the test code only when you run cargo test". They can test private functions
- **Integration tests are top-level files in `tests/`**: "Each file in the tests directory is a separate crate." "Files in subdirectories of the tests directory don't get compiled as separate crates", so `tests/unit/money.rs` never runs on its own; use `tests/money.rs` (or `tests/money/main.rs`), `tests/common/mod.rs` for shared helpers, or declare a custom path with `[[test]]` in `Cargo.toml`
- **Integration tests that call your code need a library**: they import your crate like any other user, so logic must be in `src/lib.rs` (not only `src/main.rs`): "Only library crates expose functions". (A binary can still be tested by running it, through the `CARGO_BIN_EXE_<name>` path Cargo provides.) In a Laravel for Rust app the library is always named `app`, so tests write `use app::models::User;`
- **Doc tests**: code blocks in `///` comments run with `cargo test` ("Running cargo test will run the code examples in your documentation as tests!"). Like integration tests, they use the crate by its name (`my_app` below stands for your library crate name: the package name with `-` written as `_`, unless `[lib] name` sets another, as Laravel for Rust's `app` does)
- **Assertions**: `assert_eq!(left, right)`, `assert!(cond)`, `#[should_panic]`, and tests that return `Result` so `?` works
- **Filtering**: `cargo test money` runs tests whose names contain `money`. Tests run in parallel by default
- **Framework tests**: Laravel for Rust adds `#[laravel::test]` for HTTP and database tests (see `laravel-php-to-rust`, rule `test-pest-to-laravel-test`)

## Incorrect

```rust
// ❌ A test with no #[test] attribute and no cfg(test) module: it is an ordinary dead function
pub fn format_cents(cents: i64) -> String {
    format!("${}.{:02}", cents / 100, cents % 100)
}

pub fn formats_cents() {
    assert_eq!(format_cents(1250), "$12.50");
}
```

## Correct

```rust
/// Formats cents as dollars.
///
/// ```
/// assert_eq!(my_app::format_cents(1250), "$12.50");
/// ```
pub fn format_cents(cents: i64) -> String {
    let sign = if cents < 0 { "-" } else { "" };
    let abs = cents.unsigned_abs();
    format!("{sign}${}.{:02}", abs / 100, abs % 100)
}

// ✅ Unit tests in the same file, compiled only for cargo test
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn formats_cents() {
        assert_eq!(format_cents(1250), "$12.50");
        assert_eq!(format_cents(-5), "-$0.05");
        assert_eq!(format_cents(i64::MIN), "-$92233720368547758.08");
    }

    #[test]
    fn formats_whole_dollars() -> Result<(), String> {
        let formatted = format_cents(500);
        if formatted == "$5.00" { Ok(()) } else { Err(formatted) }
    }
}
```

## Why

- **Every test runs**: unit tests compile with the module, and integration tests sit where Cargo looks
- **Examples stay true**: a doc test fails when the code no longer does what its assertions show; edge cases (negative amounts, `i64::MIN`) need their own assertions

Reference: The Rust Programming Language, chapter 11 (Writing Automated Tests), 14.2 (Documentation comments as tests) · Internal: `mod-namespaces-to-modules`
