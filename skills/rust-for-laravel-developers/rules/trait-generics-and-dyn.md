---
title: Use Generics by Default, dyn Trait for Mixed Collections
impact: MEDIUM
impactDescription: Avoids boxing everything to imitate PHP's runtime polymorphism, and the compile errors from impl Trait misuse
tags: rust, php, laravel, generics, dyn, trait-objects, impl-trait
---

## Use Generics by Default, dyn Trait for Mixed Collections

**Impact: MEDIUM (Avoids boxing everything to imitate PHP's runtime polymorphism, and the compile errors from impl Trait misuse)**

## In PHP

```php
function notifyAll(array $channels, string $message): void   // array of Channel, checked at runtime
{
    foreach ($channels as $channel) {
        $channel->send($message);
    }
}

function make(string $kind): Channel   // returns different classes
{
    return $kind === 'mail' ? new MailChannel : new SmsChannel;
}
```

## What Changes

- **Generics (`impl Trait` or `<T: Trait>`)** produce one compiled copy per type (static dispatch). Use them for "any type that implements X" in a parameter
- **`dyn Trait`** is runtime dispatch, like PHP: "When we use trait objects, Rust must use dynamic dispatch ... This lookup incurs a runtime cost that doesn't occur with static dispatch." Use it when one collection or one return value holds different types: `Vec<Box<dyn Channel>>`
- **`impl Trait` in return position is one concrete type**: "you can only use `impl Trait` if you're returning a single type." A function that returns `MailChannel` or `SmsChannel` depending on input must return `Box<dyn Channel>`, or an enum of the two
- **An enum is often better**: when the set of kinds is known (mail, SMS), an enum with a `match` is simpler and exhaustively checked

## Incorrect

```rust
pub trait Channel {
    fn send(&self, message: &str) -> String;
}

pub struct Mail;
pub struct Sms;

impl Channel for Mail {
    fn send(&self, message: &str) -> String { format!("mail: {message}") }
}

impl Channel for Sms {
    fn send(&self, message: &str) -> String { format!("sms: {message}") }
}

// ❌ Boxing a single value only to pass it in: dyn where a generic would do
pub fn notify(channel: Box<dyn Channel>, message: &str) -> String {
    channel.send(message)
}
```

## Correct

```rust
pub trait Channel {
    fn send(&self, message: &str) -> String;
}

pub struct Mail;
pub struct Sms;

impl Channel for Mail {
    fn send(&self, message: &str) -> String { format!("mail: {message}") }
}

impl Channel for Sms {
    fn send(&self, message: &str) -> String { format!("sms: {message}") }
}

// ✅ Generic for one value of any channel type
pub fn notify(channel: &impl Channel, message: &str) -> String {
    channel.send(message)
}

// ✅ dyn for a list that mixes types, and for "returns one of several types"
pub fn notify_all(channels: &[Box<dyn Channel>], message: &str) -> Vec<String> {
    channels.iter().map(|c| c.send(message)).collect()
}

pub fn make(kind: &str) -> Box<dyn Channel> {
    if kind == "mail" { Box::new(Mail) } else { Box::new(Sms) }
}
```

## Why

- **The cheapest tool that fits**: generics cost nothing at runtime; `dyn` is there for real mixing
- **Return types that compile**: knowing the "single type" rule avoids a confusing `impl Trait` error

Reference: The Rust Programming Language, chapters 10.1 (Generic Data Types), 10.2 (Traits), 18.2 (Trait Objects) · Internal: `trait-interfaces-and-composition`, `types-enums-and-match`
