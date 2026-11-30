---
title: Partial Function Application
impact: HIGH
impactDescription: Replaces one-line wrapper closures with typed callables that keep the original signature
tags: modern-features, partial-application, callables, pipe-operator, functional, php86
phpVersion: "8.6+"
---

# Partial Function Application

Call a function with `?` (one argument) or `...` (the rest) as placeholders to get a callable with those arguments still open (PHP 8.6+). Use it instead of an arrow function whose only job is to fix some arguments.

## Bad Example

```php
<?php

declare(strict_types=1);

// A wrapper closure just to fix two of three arguments
$dashes = array_map(fn(string $s): string => str_replace(' ', '-', $s), $titles);

// The pipe operator passes one argument, so every multi-argument call needs a wrapper
$slug = $title
    |> trim(...)
    |> (fn(string $s): string => str_replace(' ', '-', $s))
    |> (fn(string $s): string => preg_replace('/[^a-z0-9-]/', '', $s));

// Methods too: the wrapper repeats the type and hides the method being called
$priceInEuro = fn(int $cents): string => $formatter->format($cents, 'EUR');
```

## Good Example

```php
<?php

declare(strict_types=1);

// ? leaves one argument open; the result is a Closure
$dashes = array_map(str_replace(' ', '-', ?), $titles);

// Pairs with the pipe operator (8.5): no wrapper per step
$slug = $title
    |> trim(...)
    |> strtolower(...)
    |> str_replace(' ', '-', ?)
    |> preg_replace('/[^a-z0-9-]/', '', ?);

// Methods, static methods and named arguments
$priceInEuro = $formatter->format(?, 'EUR');
$usd = Money::of(currency: 'USD', cents: ?);

// ... leaves every remaining argument open
$log = sprintf('[%s] %s', ?, ...);
```

## Important

- Arguments that are given are **evaluated when the callable is created**, not when it is called. `str_repeat('a', $i++)` increments `$i` once, at creation.
- The callable keeps the original parameter names and types (Reflection shows them), so a wrong type fails at the call, as with the function itself.
- `?` makes that argument required, even where the function has a default: `f(1, ?)` must be called with one argument. Parameters left open by `...` keep their defaults.
- More placeholders than the function has parameters is an error at creation (`ArgumentCountError`).
- Constructors are not supported: `new Order(?)` is a compile error ("Cannot create Closure for new expression").
- Parameter attributes are not copied to the closure, except `#[\SensitiveParameter]` and `#[\NoDiscard]`.
- `foo(...)` alone is still the 8.1 first-class callable syntax. Placeholders are what is new.
- Before 8.6, keep the arrow function. Check `composer.json` first.

## Why

- **Less noise**: No wrapper closures that only reorder or fix arguments
- **Keeps the signature**: Types and parameter names come from the real function, not a hand-written copy
- **Pipe friendly**: Multi-argument functions become one-argument steps for `|>`
- **Clear intent**: The call reads as the function being called, with the open slots marked

Reference: [PHP 8.6 release](https://www.php.net/releases/8.6/en.php) | [RFC: Partial Function Application v2](https://wiki.php.net/rfc/partial_function_application_v2)
