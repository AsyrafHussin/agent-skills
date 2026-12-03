---
title: Integer Division Truncates, Overflow Wraps, Conversions Cut
impact: CRITICAL
impactDescription: Prevents averages rounded down, totals that wrap to negative numbers and input parsed as 0
tags: go, php, laravel, integers, division, overflow, conversion, strconv
---

## Integer Division Truncates, Overflow Wraps, Conversions Cut

**Impact: CRITICAL (Prevents averages rounded down, totals that wrap to negative numbers and input parsed as 0)**

## In PHP

```php
<?php
assert(7 / 2 === 3.5);                     // / gives a float when needed
assert(intdiv(-7, 2) === -3);
assert(is_float(PHP_INT_MAX + 1));         // overflow becomes a float
assert(100000 * 30000 === 3000000000);     // fits in PHP's 64-bit int
assert((int) 3.9 === 3);
assert((int) 'abc' === 0 && (int) '12abc' === 12 && (int) ' 42' === 42);

try {
    intdiv(1, 0);
    assert(false);
} catch (DivisionByZeroError $e) {
    assert($e->getMessage() === 'Division by zero');
}
```

## What Changes

| PHP | Go |
|---|---|
| `7 / 2` is `3.5` | `7 / 2` is `3`; `float64(total) / float64(count)` keeps the fraction |
| `intdiv(-7, 2)` is `-3` | `-7 / 2` is `-3`, `-7 % 2` is `-1` |
| `PHP_INT_MAX + 1` becomes a float | `math.MaxInt64 + 1` (at run time) is `math.MinInt64` |
| `(int) 3.9` is `3` | `int(f)` with `f := 3.9` is `3`; `int(3.9)` written as a constant does not compile |
| `(int) 'abc'` is `0`, `(int) '12abc'` is `12` | `strconv.Atoi` returns an error |
| `intdiv(1, 0)` throws `DivisionByZeroError` | integer `1 / 0` (a variable) panics |

- **Integer division truncates**: integer `/` gives `x / y truncated towards zero`; the spec calls it "truncated division". Convert to `float64` before dividing, not after (`float64(total / count)` is already truncated)
- **Overflow wraps silently at run time**: signed integers "may legally overflow and the resulting value exists and is deterministically defined". "Overflow does not cause a run-time panic." `int32` and smaller types reach it quickly: the Incorrect `LineTotal(100_000, 30_000)` returns `-1294967296`
- **Conversions of variables cut, they do not check**: between integer types the value "is then truncated to fit in the result type's size", and "there is no indication of overflow". With `x := 300`, `uint8(x)` is `44`. Float to integer: "the fraction is discarded (truncation towards zero)". Check the range before converting
- **Constants are checked at compile time**: written with constants, the same code does not build. `uint8(300)` gives `constant 300 overflows uint8`, `int32(3_000_000_000)` gives `constant 3000000000 overflows int32`, `int(3.9)` gives `cannot convert 3.9 (untyped float constant) to type int`, and `var total int32 = 100_000 * 30_000` gives `(overflows)`. Values from input or the database are variables, so they get the silent run-time behaviour
- **Parsing is strict**: `strconv.Atoi` "is equivalent to ParseInt(s, 10, 0), converted to type int", and `"abc"`, `"12abc"`, `" 42"`, `"1e3"` and `"3.9"` all return an error. Handle it; do not use `n, _ :=`
- **Integer division by zero panics**: `runtime error: integer divide by zero`. Check the divisor first
- **`int` is 32 or 64 bits depending on the platform** (64 on the usual servers, like PHP's int); keep money in `int64` cents, not `float64`, and check multiplications that could pass `math.MaxInt64`, as the Correct `LineTotal` does. The Incorrect one uses `int32` only to make the overflow easy to see
- **Tested with Go 1.27**: the Incorrect `Average(7, 2)` is `3`, `-7/2` is `-3` and `-7%2` is `-1`; `LineTotal(100_000, 30_000)` is `-1294967296`; an `int` variable at `MaxInt64` plus one is `MinInt64`; for variables, `int32` of `3_000_000_000` is `-1294967296`, `int` of `3.9` is `3` and of `-3.9` is `-3`, `uint8` of `300` is `44`; `go build` on the constant versions reports the four compile errors above; `Atoi` errors on the five inputs above and parses `"-42"`; `Average(1, 0)` panics with the message above; the Correct `Average(7, 2)` is `3.5`, `LineTotal(100_000, 30_000)` is `3000000000`, `LineTotal(math.MaxInt64/2+1, 2)` returns `ErrOverflow`, and a negative price returns an error

## Incorrect

```go
package incorrect

// ❌ PHP habit: / gives a float when it does not divide evenly
func Average(total, count int) float64 {
	return float64(total / count)
}

// ❌ PHP habit: a result too big for an int becomes a float
func LineTotal(priceCents, qty int32) int32 {
	return priceCents * qty
}
```

## Correct

```go
package correct

import (
	"errors"
	"math"
)

// ✅ Convert before dividing
func Average(total, count int) float64 {
	return float64(total) / float64(count)
}

var ErrOverflow = errors.New("line total overflows int64")

// ✅ Money in int64 cents, and an overflow check before multiplying
func LineTotal(priceCents, qty int64) (int64, error) {
	if qty < 0 || priceCents < 0 {
		return 0, errors.New("negative price or quantity")
	}
	if qty != 0 && priceCents > math.MaxInt64/qty {
		return 0, ErrOverflow
	}
	return priceCents * qty, nil
}
```

Reference: The Go Specification (Arithmetic operators, Integer overflow, Conversions between numeric types, Constant expressions) · package `strconv` · package `math` · Internal: `mind-compiler-and-vet`, `err-exceptions-to-errors`
