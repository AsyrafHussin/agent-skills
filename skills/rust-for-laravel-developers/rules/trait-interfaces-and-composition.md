---
title: Turn Interfaces Into Traits, and Inheritance Into Composition
impact: HIGH
impactDescription: Avoids trying to rebuild class hierarchies that Rust does not have
tags: rust, php, laravel, traits, interfaces, inheritance, composition
---

## Turn Interfaces Into Traits, and Inheritance Into Composition

**Impact: HIGH (Avoids trying to rebuild class hierarchies that Rust does not have)**

## In PHP

```php
interface PaymentGateway
{
    public function charge(int $cents): string;
}

abstract class BaseGateway implements PaymentGateway
{
    public function __construct(protected string $key) {}
    public function name(): string { return static::class; }
}

trait LogsCalls
{
    public function log(string $msg): void { /* ... */ }
}

final class StripeGateway extends BaseGateway
{
    use LogsCalls;
    public function charge(int $cents): string { return "ch_{$cents}"; }
    public static function make(string $key): self { return new self($key); }
}
```

PHP traits are "a mechanism for code reuse in single inheritance languages such as PHP".

## What Changes

- **A Rust trait is the interface**: "Traits are similar to a feature often called interfaces in other languages, although with some differences." A trait can also provide **default methods**, which covers what an abstract base class's shared methods did
- **No inheritance of fields**: "There is no way to define a struct that inherits the parent struct's fields and method implementations without using a macro." Shared data goes in a struct that the others contain (composition)
- **PHP traits (copy-in methods)** become default trait methods, plain functions, or a field holding the shared helper
- **Static methods** are associated functions: `fn make(key: &str) -> Self`, called as `StripeGateway::make(..)`. `new` is the conventional constructor name
- **`final`** is the default: a struct cannot be extended, only wrapped

## Incorrect

```rust
// ❌ Imitating abstract class inheritance: a "base" struct and duplicated delegation everywhere
pub struct BaseGateway {
    pub key: String,
}

pub struct StripeGateway {
    pub base: BaseGateway,
}

impl StripeGateway {
    pub fn key(&self) -> &str { &self.base.key }
    pub fn name(&self) -> &str { "StripeGateway" }
    pub fn charge(&self, cents: i64) -> String { format!("ch_{cents}") }
}
```

Nothing ties `StripeGateway` to a gateway contract, so code cannot accept "any gateway".

## Correct

```rust
// ✅ The contract is a trait; shared behaviour is a default method
pub trait PaymentGateway {
    fn name(&self) -> &str;

    fn charge(&self, cents: i64) -> String;

    fn describe(&self) -> String {
        format!("{} gateway", self.name())
    }
}

pub struct StripeGateway {
    key: String,
}

impl StripeGateway {
    pub fn new(key: &str) -> Self {
        Self { key: key.to_owned() }
    }
}

impl PaymentGateway for StripeGateway {
    fn name(&self) -> &str {
        "stripe"
    }

    fn charge(&self, cents: i64) -> String {
        format!("ch_{cents}_{}", self.key.len())
    }
}

// Accepts any gateway, as a PHP function typed PaymentGateway $gateway would;
// ?Sized also accepts a gateway chosen at runtime (&dyn PaymentGateway)
pub fn checkout(gateway: &(impl PaymentGateway + ?Sized), cents: i64) -> String {
    gateway.charge(cents)
}
```

## Why

- **Code depends on the contract**: `checkout` accepts any type that implements the trait, and a `&dyn PaymentGateway`, as PHP type hints on an interface did. Without `+ ?Sized`, `&impl PaymentGateway` rejects a `&dyn PaymentGateway` (error E0277)
- **No fragile hierarchies**: behaviour is added by implementing traits, not by inserting a class into a chain

Reference: The Rust Programming Language, chapters 10.2 (Traits), 18.1 (Characteristics of Object-Oriented Languages) · PHP manual: Interfaces, Traits · Internal: `trait-generics-and-dyn`, `trait-std-conversions`
