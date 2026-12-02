---
title: Replace Magic Methods With Standard Traits
impact: MEDIUM
impactDescription: Gives types printing, comparison, defaults and conversions the way the rest of Rust expects
tags: rust, php, laravel, display, from, default, derive, magic-methods
---

## Replace Magic Methods With Standard Traits

**Impact: MEDIUM (Gives types printing, comparison, defaults and conversions the way the rest of Rust expects)**

## In PHP

```php
final class Money
{
    public function __construct(public readonly int $cents = 0) {}

    public function __toString(): string { return sprintf('$%.2f', $this->cents / 100); }

    public static function fromDollars(float $d): self { return new self((int) round($d * 100)); }
}

echo new Money(1250);   // $12.50
$a == $b;               // compares properties
```

## What Changes

| PHP | Rust |
|---|---|
| `__toString` | `impl Display` (then `to_string()` and `format!("{m}")` work). `Display` "is for user-facing output, and so cannot be derived" |
| `var_dump`, `print_r` | `#[derive(Debug)]` and `{:?}` / `dbg!(..)` |
| `==` on objects | `#[derive(PartialEq)]` (and `Eq`, `Hash` to use as a map key) |
| Default constructor arguments | `#[derive(Default)]` or `impl Default`; `..Default::default()` |
| `clone $obj` | `#[derive(Clone)]` and `.clone()` |
| Named constructors (`fromDollars`) | `impl From<T>` for conversions that cannot fail, `TryFrom<T>` for ones that can, plus plain `fn new(..)` |
| `__get`, `__set`, `__call` | None: fields and methods are fixed at compile time |
| `JsonSerializable` | serde's `#[derive(Serialize)]` (an external crate) |

- **Derive what applies**: "The `derive` attribute generates code that will implement a trait with its own default implementation." The API Guidelines ask types to "eagerly implement all applicable, common traits"
- **`From` powers `?`**: an `impl From<GatewayError> for AppError` lets `?` convert errors automatically

## Incorrect

```rust
// ❌ A PHP-style to_string method instead of Display, and no derives
pub struct Money {
    pub cents: i64,
}

impl Money {
    pub fn to_string(&self) -> String {
        format!("${}.{:02}", self.cents / 100, self.cents % 100)
    }
}
```

`format!("{money}")` does not compile, and clippy warns (`inherent_to_string`).

## Correct

```rust
use std::fmt;

// ✅ Display for printing; derives for debug, comparison, cloning and a zero default
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Default)]
pub struct Money {
    pub cents: i64,
}

impl fmt::Display for Money {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let sign = if self.cents < 0 { "-" } else { "" };
        let cents = self.cents.unsigned_abs();
        write!(f, "{sign}${}.{:02}", cents / 100, cents % 100)
    }
}

impl From<i64> for Money {
    fn from(cents: i64) -> Self {
        Self { cents }
    }
}
```

`Money::from(1250).to_string()` is `"$12.50"`, `Money::from(-5)` is `"-$0.05"`, `Money::default()` is zero, and `a == b` compares the cents. (Splitting a negative value with `/` and `%` directly would print `$0.-5`: both keep the sign.)

## Why

- **Works with the ecosystem**: `format!`, `assert_eq!`, `HashMap` keys and `?` all rely on these traits
- **No magic**: every behaviour is a trait you can find with "go to implementation"

Reference: The Rust Programming Language, appendix C (Derivable Traits) · std `fmt::Display`, `From`, `TryFrom`, `Default` · Rust API Guidelines C-COMMON-TRAITS · PHP manual: Magic methods · Internal: `err-exceptions-to-result`
