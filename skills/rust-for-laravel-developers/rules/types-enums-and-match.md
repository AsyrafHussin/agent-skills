---
title: Model States as Enums With Data, and Match Exhaustively
impact: HIGH
impactDescription: Replaces string constants and nullable fields with states the compiler checks, so a new case cannot be forgotten
tags: rust, php, laravel, enums, match, pattern-matching, state
---

## Model States as Enums With Data, and Match Exhaustively

**Impact: HIGH (Replaces string constants and nullable fields with states the compiler checks, so a new case cannot be forgotten)**

## In PHP

```php
enum Status: string
{
    case Pending = 'pending';
    case Shipped = 'shipped';
}

class Order
{
    public Status $status;
    public ?string $trackingNumber = null;   // only meaningful when Shipped
}

$label = match ($order->status) {
    Status::Pending => 'Waiting',
    Status::Shipped => "Shipped ({$order->trackingNumber})",
};   // UnhandledMatchError at runtime if a case is missing
```

PHP's `match` "must be exhaustive", but a missing arm is found at runtime: "an `UnhandledMatchError` is thrown."

## What Changes

- **Variants can carry data**: the tracking number lives inside the `Shipped` variant, so a pending order cannot have one and a shipped order cannot lack one
- **`match` is checked at compile time**: "The arms' patterns must cover all possibilities." Adding a variant makes every `match` that misses it a compile error
- **Avoid a catch-all `_ =>`** on your own enums: it compiles today and silently swallows the variant added tomorrow
- **Backed enums**: a PHP backed enum stored as `'shipped'` maps to a Rust enum of unit variants with serde's `#[serde(rename_all = "snake_case")]` (in Laravel for Rust, also `#[derive(Enum)]` for a model column). An enum whose variants carry data, like the one below, serializes as an object (`{"shipped":{"tracking":".."}}`), so keep a separate unit enum for the stored status, or convert between the two
- **`if let` for one case**: `if let Status::Shipped { tracking } = &order.status { .. }`; it does not check the others

## Incorrect

```rust
// ❌ PHP shape: a status string plus a field that is only sometimes valid
pub struct Order {
    pub status: String,
    pub tracking_number: Option<String>,
}

pub fn label(order: &Order) -> String {
    match order.status.as_str() {
        "pending" => "Waiting".to_owned(),
        "shipped" => format!("Shipped ({})", order.tracking_number.clone().unwrap_or_default()),
        _ => "Unknown".to_owned(),
    }
}
```

A typo such as `"shiped"` compiles and shows "Unknown".

## Correct

```rust
// ✅ Each state carries exactly its own data; the match must cover them all
pub enum Status {
    Pending,
    Shipped { tracking: String },
    Cancelled { reason: String },
}

pub fn label(status: &Status) -> String {
    match status {
        Status::Pending => "Waiting".to_owned(),
        Status::Shipped { tracking } => format!("Shipped ({tracking})"),
        Status::Cancelled { reason } => format!("Cancelled: {reason}"),
    }
}
```

## Why

- **Impossible states cannot be built**: there is no "shipped without a tracking number"
- **New cases are found by the compiler**, not by an `UnhandledMatchError` in production

Reference: The Rust Programming Language, chapters 6.1 (Enums), 6.2 (match), 19 (Patterns) · PHP manual: Enumerations, match · Internal: `types-null-to-option`
