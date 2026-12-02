---
title: Return Owned Values and Keep Lifetimes Out of App Code
impact: HIGH
impactDescription: Avoids lifetime annotations spreading through structs and functions where an owned value would do
tags: rust, php, laravel, lifetimes, ownership, structs
---

## Return Owned Values and Keep Lifetimes Out of App Code

**Impact: HIGH (Avoids lifetime annotations spreading through structs and functions where an owned value would do)**

## In PHP

```php
class Invoice
{
    public function __construct(public Customer $customer) {}   // holds the object handle
}

function firstTag(array $tags): string
{
    return $tags[0];   // a string value, independent of $tags
}
```

PHP never asks how long a value lives: the garbage collector keeps an object alive while anything refers to it.

## What Changes

- **A reference cannot outlive its owner**: a struct field or return value that is `&T` ties the result to where `T` lives, which the compiler tracks with lifetimes (`'a`)
- **Elision covers most functions**: the compiler applies three rules, and annotations are needed only when it cannot infer the answer. "These aren't rules for programmers to follow; they're a set of particular cases that the compiler will consider"
- **In app code, return and store owned values**: the book's advice when a reference does not work out: "the best fix would be to return an owned data type rather than a reference." Structs that model data (`Invoice`, `User`, a job payload) own their fields: `String`, `Vec<T>`, `i64`
- **Borrow for short-lived helpers**: a function that only reads and returns something derived from its input (`fn first_word(s: &str) -> &str`) is fine with an elided lifetime

## Incorrect

```rust
// ❌ PHP-style "hold the object": a borrowed field forces lifetimes on every user of Invoice
pub struct Customer {
    pub name: String,
}

pub struct Invoice<'a> {
    pub customer: &'a Customer,
    pub total_cents: i64,
}

pub fn invoice_for<'a>(customer: &'a Customer, total_cents: i64) -> Invoice<'a> {
    Invoice { customer, total_cents }
}
```

It works while the customer is in scope, but an `Invoice<'a>` cannot outlive the customer: one that borrows the caller's customer cannot be passed to `tokio::spawn` (which needs `'static`), kept in shared state, or returned after the customer is dropped. For data that travels, owned fields are simpler.

## Correct

```rust
// ✅ The invoice owns what it needs: an ID and the copied name, or the whole customer
pub struct Customer {
    pub id: i64,
    pub name: String,
}

pub struct Invoice {
    pub customer_id: i64,
    pub customer_name: String,
    pub total_cents: i64,
}

pub fn invoice_for(customer: &Customer, total_cents: i64) -> Invoice {
    Invoice { customer_id: customer.id, customer_name: customer.name.clone(), total_cents }
}
```

## Why

- **Values that travel**: owned structs can be serialized, queued, cached and sent between tasks
- **Simpler signatures**: no `'a` to thread through every function that touches the type

Reference: The Rust Programming Language, chapter 10.3 (Validating References with Lifetimes) · Internal: `own-borrow-before-clone`
