---
title: Choose Integer Types Deliberately, and Never Cast Blindly
impact: HIGH
impactDescription: Avoids overflow panics, silently truncated casts, strict parsing surprises and float money
tags: rust, php, laravel, integers, overflow, casting, parsing, floats, money
---

## Choose Integer Types Deliberately, and Never Cast Blindly

**Impact: HIGH (Avoids overflow panics, silently truncated casts, strict parsing surprises and float money)**

## In PHP

```php
PHP_INT_MAX + 1;   // float(9.223372036854776E+18): "will return a float instead"
7 / 2;             // float(3.5); 6 / 2 is int(3)
intdiv(-7, 2);     // -3
(int) "12abc";     // 12; (int) "abc" is 0; (int) "1e3" is 1000
(int) 3.9;         // 3
```

## What Changes

- **Many integer types**: `i64` for IDs and counts that may be negative, `u32`/`u64` for sizes, `usize` for lengths and indexes. Mixing them needs an explicit conversion
- **Overflow does not become a float**: "When you're compiling in debug mode, Rust includes checks for integer overflow that cause your program to panic." In release builds, by default, it "performs two's complement wrapping" (`overflow-checks` in the Cargo profile changes this); `i64::MIN / -1` still panics. Use `checked_add` (returns `Option`), `saturating_sub`, or a wider type
- **Integer division truncates**: `7 / 2` is `3`; `-7 / 2` is `-3`, like `intdiv`. Division by zero panics in every build
- **Parsing is strict**: `"12abc".parse::<i64>()` is an `Err`, and so is `" 42"`. It returns a `Result` to handle, not a best guess
- **`as` never fails, and can silently change the value**: `300_i32 as u8` is `44` (high bits dropped); `3.9_f64 as i64` is `3`; `f64::NAN as i64` is `0`; `1e30 as i64` is `i64::MAX`. Use `u8::try_from(x)` when the value may not fit
- **Floats**: `f64` has no total order, so `v.sort()` does not compile; use `v.sort_by(|a, b| a.total_cmp(b))`. `format!("{:.0}", 2.5)` gives `"2"` (half to even), while PHP's `number_format(2.5)` gives `"3"`
- **Money**: integer minor units (`i64` cents), or a decimal type (Laravel for Rust provides `laravel::numeric::Decimal`; elsewhere the `rust_decimal` crate), never `f64`. Do not convert a form value such as `"12.50"` with `parse::<f64>()` and `* 100.0`: it accepts `"12.505"` (PHP's `round()` port gives 1251) and `"1e3"`. Parse the whole and fraction parts as integers, or parse into the decimal type, and reject more than two decimal places

## Incorrect

```rust
// ❌ PHP's (int) cast habits: unwrap on user input, and `as` to make the types match
pub fn quantity(input: &str) -> u8 {
    let n: i64 = input.parse().unwrap();
    n as u8
}
```

`quantity("300")` returns `44`, and `quantity("12abc")` panics.

## Correct

```rust
use std::num::{IntErrorKind, TryFromIntError};

#[derive(Debug, PartialEq)]
pub enum QuantityError {
    NotANumber,
    OutOfRange,
}

impl From<TryFromIntError> for QuantityError {
    fn from(_: TryFromIntError) -> Self {
        QuantityError::OutOfRange
    }
}

// ✅ Parse into a Result, and convert with a checked conversion
pub fn quantity(input: &str) -> Result<u8, QuantityError> {
    let n: i64 = input.trim().parse().map_err(|e: std::num::ParseIntError| match e.kind() {
        IntErrorKind::PosOverflow | IntErrorKind::NegOverflow => QuantityError::OutOfRange,
        _ => QuantityError::NotANumber,
    })?;

    Ok(u8::try_from(n)?)
}
```

## Why

- **Wrong input is an error, not a different number**: `300` is rejected instead of becoming `44`
- **The same behaviour in debug and release**: checked conversions do not depend on the build profile

Reference: The Rust Programming Language, chapter 3.2 (Data Types: integer overflow) · std `i64::checked_add`, `TryFrom`, `f64::total_cmp` · PHP manual: Integers, Type juggling · Internal: `err-exceptions-to-result`
