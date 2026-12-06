---
title: Store Money in decimal Columns and Read It as Decimal
impact: HIGH
impactDescription: Prevents totals like 0.9999999999999999 and balances that drift by fractions of a cent
tags: laravel-rust, rust, postgresql, decimal, numeric, money, column-types
---

## Store Money in decimal Columns and Read It as Decimal

**Impact: HIGH (Prevents totals like 0.9999999999999999 and balances that drift by fractions of a cent)**

## Why It Matters

- **Floats cannot hold most cents exactly**: `float` and `double` columns decode to `f64`, a binary fraction. Ten payments of 0.10 do not add up to exactly 1.00
- **Use `decimal` and `Decimal`**: "For exact decimals such as prices or account balances, use `laravel::numeric::Decimal` rather than floating-point numbers". `table.decimal(name, total, places)` creates "An exact decimal with `total` digits, `places` of them after the decimal point", and it decodes to `laravel::numeric::Decimal`; "`Decimal` maps to `NUMERIC` on PostgreSQL"
- **Parse, do not convert from floats**: "Parse decimals from strings rather than floats so they preserve every digit". Exact arithmetic does not validate anything: check the sign, the range the column holds (`decimal(12, 2)` holds values up to 9999999999.99) and the number of decimal places the currency allows. `.round(2)` rounds half to even (the crate's doc comment on `Decimal::round`), so reject extra places, as the example does, unless your rules name a rounding mode
- **Sums stay exact in SQL too**: "A `sum` of integers decodes into `i64` or `Decimal`, and a sum of decimals into `Decimal`"
- **Tested on laravel-rust 0.2.0 on PostgreSQL 18**: ten rows of 0.10 summed to `0.9999999999999999` as `f64` from the Incorrect `double` column, and to `1.00` as `Decimal` from the Correct `decimal(12, 2)` column. `record_payment` refused `-1.00`, `0`, `0.105` and `10000000000.00`. The `double` column's SQL type was `double precision`, the `decimal` column's `numeric(12,2)`

## Incorrect

```rust
use laravel::db::{self, AnyTransaction};

// ❌ A binary floating-point column for money
pub async fn migrate(tx: &mut AnyTransaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .create("payments", |table| {
            table.id();
            table.double("amount");
            table.timestamps();
        })
        .await
}

pub async fn total_paid() -> laravel::Result<f64> {
    Ok(db::table("payments").sum("amount").await?.unwrap_or(0.0))
}
```

## Correct

```rust
use laravel::db::{self, AnyTransaction, values};
use laravel::numeric::Decimal;

// ✅ An exact decimal column: 12 digits, 2 after the point
pub async fn migrate(tx: &mut AnyTransaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .create("payments", |table| {
            table.id();
            table.decimal("amount", 12, 2);
            table.timestamps();
        })
        .await
}

/// Amounts in a two-decimal currency: positive, at most two decimal places (no silent rounding),
/// and below 10^10, the exclusive upper bound of decimal(12, 2) (its largest value is 9999999999.99).
pub async fn record_payment(amount: &str) -> laravel::Result<bool> {
    let amount: Decimal = amount.parse()?;

    if amount <= Decimal::from(0) || amount.round(2) != amount || amount >= Decimal::from(10_000_000_000_i64) {
        return Ok(false);
    }

    db::table("payments").insert(values! { amount: amount }).await?;

    Ok(true)
}

pub async fn total_paid() -> laravel::Result<Decimal> {
    Ok(db::table("payments").sum("amount").await?.unwrap_or_default())
}
```

## Why

- **Totals, refunds and balances add up to the cent**, in the database and in Rust
- **The column's scale documents the unit**: two places for a currency with two decimal places; use the scale your currencies need

Reference: `<docs>/database.md` (Decimals) · `<docs>/schema.md` (Column types) · `<docs>/queries.md` (Aggregates) · Internal: `lock-read-modify-write`
