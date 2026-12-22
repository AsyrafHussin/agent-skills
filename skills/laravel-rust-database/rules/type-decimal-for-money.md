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
- **Parse, do not convert from floats**: "Parse decimals from strings rather than floats so they preserve every digit". Exact arithmetic does not validate anything: check the sign, the range the column holds (`decimal(12, 2)` holds values up to 9999999999.99) and the number of decimal places the currency allows. Since 0.4.0, `.round(2)` rounds halfway values away from zero (0.3.x rounded half to even), so a value's rounding can change with the release; reject extra places, as the example does, unless your rules name a rounding mode. The comparison `amount.round(2) != amount` is true for any nonzero digit past the second place, whichever way `round` breaks ties; trailing zeros such as `1.230` compare equal to `1.23` and pass, which is the same amount
- **Record each payment once**: since 0.5.0, outside a transaction Laravel reruns a statement once on a new connection if the connection drops, so an insert that had already committed stores a second row, or with a unique index fails with the unique violation for a write that happened (`lock-read-modify-write`). Give each payment a unique key the server trusts and write it so a repeat is a no-op: the Correct `record_payment` uses `insert_or_ignore` ("To skip rows that would violate a unique constraint"), then reads the stored row and refuses a different amount under the same reference. Unlike calling `insert` and catching `db::is_unique_violation` yourself, it also works inside a caller's transaction, which PostgreSQL aborts on any failed statement. The reference must come from the payment provider (a verified webhook), never from the client
- **Sums stay exact in SQL too**: "A `sum` of integers decodes into `i64` or `Decimal`, and a sum of decimals into `Decimal`"
- **Tested on laravel-rust 0.5.0 on PostgreSQL 18**: ten rows of 0.10 summed to `0.9999999999999999` as `f64` from the Incorrect `double` column, and to `1.00` as `Decimal` from the Correct `decimal(12, 2)` column. `record_payment` refused `-1.00`, `0`, `0.105` and `10000000000.00`, and accepted `9999999999.99` and `1.230`; recording `1.230` again under the same reference returned `true` and left one row, and the same reference with `999.00` returned an error and left `1.23` stored; inside a `db::transaction`, recording an existing reference returned `true` and the next statement in that transaction ran. Through a proxy that closed the connection after PostgreSQL answered the insert, an insert without a reference (the 0.4.0 `record_payment`) returned `true` and left two rows for one payment; the Correct `record_payment` returned `true` and left one. `round(2)` turned `0.125` into `0.13`, `0.135` into `0.14` and `-0.125` into `-0.13`. The `double` column's SQL type was `double precision`, the `decimal` column's `numeric(12,2)`

## Incorrect

```rust
use laravel::db::{self, Transaction};

// ❌ A binary floating-point column for money
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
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
use laravel::db::{self, Transaction, col, values};
use laravel::numeric::Decimal;

// ✅ An exact decimal column: 12 digits, 2 after the point
pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .create("payments", |table| {
            table.id();
            table.string("reference").unique();
            table.decimal("amount", 12, 2);
            table.timestamps();
        })
        .await
}

/// Amounts in a two-decimal currency: positive, at most two decimal places (no silent rounding),
/// and below 10^10, the exclusive upper bound of decimal(12, 2) (its largest value is 9999999999.99).
/// `reference` is the payment provider's id from its verified webhook, never a value the client
/// sends. Recording it again, as Laravel's retry after a lost connection can, keeps one row.
pub async fn record_payment(reference: &str, amount: &str) -> laravel::Result<bool> {
    let amount: Decimal = amount.parse()?;

    if amount <= Decimal::from(0) || amount.round(2) != amount || amount >= Decimal::from(10_000_000_000_i64) {
        return Ok(false);
    }

    db::table("payments").insert_or_ignore([values! { reference: reference, amount: amount.clone() }]).await?;

    let stored: Option<Decimal> =
        db::table("payments").filter(col("reference").eq(reference)).use_write_connection().value("amount").await?;

    if stored != Some(amount) {
        return Err(laravel::Error::msg("payment reference already recorded with another amount"));
    }

    Ok(true)
}

pub async fn total_paid() -> laravel::Result<Decimal> {
    Ok(db::table("payments").sum("amount").await?.unwrap_or_default())
}
```

## Why

- **Totals, refunds and balances add up to the cent**, in the database and in Rust
- **The column's scale documents the unit**: two places for a currency with two decimal places; use the scale your currencies need

Reference: `<docs>/database.md` (Decimals, Handling errors) · `<docs>/schema.md` (Column types) · `<docs>/queries.md` (Aggregates, Inserts) · Internal: `lock-read-modify-write`
