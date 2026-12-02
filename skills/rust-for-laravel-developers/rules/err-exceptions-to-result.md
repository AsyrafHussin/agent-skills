---
title: Replace throw and try/catch With Result and ?
impact: CRITICAL
impactDescription: Makes every failure visible in the signature, and stops errors being swallowed or turned into panics
tags: rust, php, laravel, errors, result, exceptions, question-mark, thiserror
---

## Replace throw and try/catch With Result and ?

**Impact: CRITICAL (Makes every failure visible in the signature, and stops errors being swallowed or turned into panics)**

## In PHP

```php
function chargeCard(PaymentGateway $gateway, int $cents): string
{
    if ($cents <= 0) {
        throw new InvalidArgumentException('Amount must be positive');
    }
    return $gateway->charge($cents);   // may throw too
}

try {
    $id = chargeCard($gateway, $cents);
} catch (InvalidArgumentException $e) {
    report($e);
} finally {
    $lock->release();
}
```

Exceptions travel up the stack invisibly. "`catch (Exception)`" misses `Error`, which is a separate branch under `Throwable`.

## What Changes

- **Errors are return values**: a function that can fail returns `Result<T, E>`. "Returning `Result` is a good default choice when you're defining a function that might fail"
- **`?` is the propagation PHP did implicitly**: on a `Result`, it returns the error early, converting it with `From`: "error values that have the `?` operator called on them go through the `from` function". in app code, `?` on a `Result` needs an enclosing function (or closure, or async block) that returns a `Result`, and `?` on an `Option` one that returns an `Option`; cross between them with `ok_or(..)?` or `.ok()?`
- **Add the error crate**: `cargo add thiserror` (the examples below use it); the derive is `#[derive(thiserror::Error)]`
- **`catch` becomes `match`, `if let Err(..)`, or a combinator**: `map_err` to convert, `unwrap_or_else` to recover, `inspect_err` to log and keep the error
- **Error types**: in app code, an enum of failures with `#[derive(thiserror::Error)]` (or the framework's error type, such as `laravel::Error`). "Error types should always implement the `std::error::Error` trait"
- **`finally` is `Drop`**: values are cleaned up when they go out of scope, including on early return through `?`, so a lock guard releases itself
- **Panics are not exceptions**: `panic!` is for bugs, not for errors you expect (`err-panic-unwrap-expect`)

## Incorrect

```rust
// ❌ PHP's throw ported as panic!: callers get no Result to handle, and in a Laravel for Rust handler the framework catches the unwinding panic and returns a 500
pub fn charge_card(cents: i64) -> String {
    if cents <= 0 {
        panic!("Amount must be positive");
    }
    format!("ch_{cents}")
}
```

## Correct

```rust
#[derive(Debug, thiserror::Error)]
pub enum ChargeError {
    #[error("amount must be positive, got {0}")]
    InvalidAmount(i64),
    #[error("the gateway declined the card")]
    Declined,
}

fn gateway_charge(cents: i64) -> Result<String, ChargeError> {
    if cents > 1_000_000 { Err(ChargeError::Declined) } else { Ok(format!("ch_{cents}")) }
}

// ✅ The failure is part of the signature; ? propagates the gateway's error
pub fn charge_card(cents: i64) -> Result<String, ChargeError> {
    if cents <= 0 {
        return Err(ChargeError::InvalidAmount(cents));
    }

    let id = gateway_charge(cents)?;

    Ok(id)
}

// ✅ try/catch becomes a match on the result
pub fn checkout(cents: i64) -> String {
    match charge_card(cents) {
        Ok(id) => format!("paid {id}"),
        Err(ChargeError::Declined) => "card declined".to_owned(),
        Err(error @ ChargeError::InvalidAmount(_)) => format!("failed: {error}"),
    }
}
```

## Why

- **Callers see what can fail**: the signature lists it, and `Result` is `#[must_use]`, so ignoring one is a compiler warning; callers handle it, pass it on with `?`, or discard it visibly with `let _ =`
- **Exhaustive handling**: matching on an error enum covers every case, like a `catch` list the compiler checks. Name each variant (no `Err(_)` catch-all), so a new variant is a compile error at every `match`

Reference: The Rust Programming Language, chapters 9.2 (Recoverable Errors with Result), 9.3 (To panic! or Not to panic!) · Rust API Guidelines C-GOOD-ERR · PHP manual: Errors and Exceptions · Internal: `err-panic-unwrap-expect`, `types-null-to-option`
