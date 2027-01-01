---
title: Store Money in Decimal Columns, and Round It Yourself
impact: HIGH
impactDescription: Prevents totals that are off by fractions of a cent, and amounts the database rounds or refuses without the code noticing
tags: laravel-go, postgresql, column-types, decimal, money, numeric
---

## Store Money in Decimal Columns, and Round It Yourself

**Impact: HIGH (Prevents totals that are off by fractions of a cent, and amounts the database rounds or refuses without the code noticing)**

## Why It Matters

- **`Float` and `Double` are binary floating point**: "For exact decimals such as prices or account balances, use `numeric.Decimal` rather than a `float64`, because floats round: `0.1 + 0.2` is `0.30000000000000004`". On PostgreSQL both `table.Float` and `table.Double` create `double precision`
- **`Decimal(name, total, places)` is exact, and maps to `numeric.Decimal`**: "`Decimal` maps to a `decimal` column, which the schema builder creates with `table.Decimal`". Sums stay exact too: "Sum a `decimal` column, such as an order's total, into a `numeric.Decimal`"
- **The column rounds extra places without an error**: a `decimal(12, 2)` column stores `19.999` as `20.00`. Round in code to the column's places (with the rounding your business uses) before writing, so the stored value is the one you computed: "`Add`, `Sub`, and `Mul` are exact, while `Div` and `Round` round half away from zero to the number of places you give them"
- **Too many digits before the point is an error**: a value larger than the column holds fails, and `db.FailureOf` returns `db.InvalidValue`
- **Tested on go.laravel.com v0.7.0 on PostgreSQL 18**: ten payments of `0.1` in the Incorrect `double precision` column summed (`Sum[float64]`) to `0.9999999999999999`; ten of `0.10` in the Correct `decimal(12, 2)` column summed (`Sum[numeric.Decimal]`) to `1.00`. `19.999` written to the Correct column read back as `20.00`; `numeric.MustParse("19.999").Round(2)` is `20.00` too, and `Round(2)` of `0.125` is `0.13`. `12345678901.00` failed with `numeric field overflow` (SQLSTATE 22003), which `db.FailureOf` reported as `db.InvalidValue`. `Record` called twice with the same reference stored one row, and through a lab proxy that dropped the connection after PostgreSQL had run the insert, `Record` returned `nil` and stored one row (a plain `Insert` stored two). `numeric.MustParse("1.5").Equal(numeric.MustParse("1.50"))` is `true`, and a function that compares two decimals with `==` failed to compile (`invalid operation`)

## Incorrect

```go
package migrations

import (
	"context"

	"go.laravel.com/schema"
)

// ❌ double precision: amounts are binary fractions, and sums drift
func createPaymentsTable(ctx context.Context) error {
	return schema.Create(ctx, "payments", func(table *schema.Blueprint) {
		table.ID()
		table.Double("amount")
		table.Timestamps()
	})
}
```

## Correct

```go
package migrations

import (
	"context"

	"go.laravel.com/schema"
)

// ✅ An exact decimal with 2 places, up to 9,999,999,999.99, and one row per provider reference
func createPaymentsTable(ctx context.Context) error {
	return schema.Create(ctx, "payments", func(table *schema.Blueprint) {
		table.ID()
		table.String("reference").Unique()
		table.Decimal("amount", 12, 2)
		table.Timestamps()
	})
}
```

```go
package payments

import (
	"context"

	"go.laravel.com/db"
	"go.laravel.com/numeric"
)

// ✅ The amount is rounded to the column's 2 places before it is stored. reference is the
// payment provider's id from a verified webhook, never client input, so a repeat (the webhook
// sent again, or Laravel's retry after a dropped connection) stores nothing
func Record(ctx context.Context, reference string, amount numeric.Decimal) error {
	_, err := db.Table("payments").InsertOrIgnore(ctx, db.Values{"reference": reference, "amount": amount.Round(2)})

	return err
}
```

## Why

- **Totals add up exactly** once you choose where rounding happens: rounding each line and then summing can differ from summing and then rounding, so pick one place (per line, per invoice) and use it everywhere
- **When the insert succeeds, the value stored is the rounded value the code chose**, not one the column rounded on its own. Since v0.5.0 a plain insert outside a transaction runs again when the connection drops after it ran, storing the payment twice; `InsertOrIgnore` on the unique `reference` makes a repeat a no-op (`index-unique-under-concurrency`)
- **Parse amounts from text** with `numeric.Parse`, "rather than from floats, so they preserve every digit". Since v0.7.0, "You can't compare decimals with `==`. Use `Equal` or `Cmp`, which treat `1.5` and `1.50` as equal". A map keyed by an amount uses its text (`Round` first, since `1.5` and `1.50` have different text). Keep money out of JSON floats: "A `Decimal` encodes to JSON as a string (`"149.99"`), so a JavaScript client keeps every digit"

Reference: `<docs>/database.md` (Dates, times, and decimals) · `<docs>/schema.md` (Column types) · `<docs>/queries.md` (Aggregates) · lab tests `TestTypesDecimalForMoney` · Internal: `query-aggregate-in-the-database`
