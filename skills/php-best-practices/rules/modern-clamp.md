---
title: clamp() for Bounded Values
impact: LOW
impactDescription: One readable call instead of nested min()/max() that is easy to get backwards
tags: modern-features, clamp, math, readability, php86
phpVersion: "8.6+"
---

# clamp() for Bounded Values

Use `clamp($value, $min, $max)` to keep a value within a range (PHP 8.6+).

## Bad Example

```php
<?php

declare(strict_types=1);

// Nested min/max: which one is the floor? Easy to swap by mistake
$perPage = max(1, min(100, (int) $request->query('per_page', 25)));

// Swapped: always returns 100
$percent = min(100, max($percent, 100));

// Hand-written branches
if ($quantity < 1) {
    $quantity = 1;
} elseif ($quantity > $stock) {
    $quantity = $stock;
}
```

## Good Example

```php
<?php

declare(strict_types=1);

$perPage = clamp((int) $request->query('per_page', 25), min: 1, max: 100);

$percent = clamp($percent, 0, 100);

$quantity = clamp($quantity, 1, $stock);

// Any comparable values, Time\Duration included
$timeout = clamp($requested, min: Duration::fromSeconds(1), max: Duration::fromSeconds(30));
```

## Important

- `min` greater than `max` throws `ValueError`, and so does `NAN` as a bound. `NAN` as the value is returned unchanged.
- Clamping silently corrects input. For user input that is out of range, validation that reports the error is often the better answer; clamp is for values you may safely bound (pagination size, a progress bar, a retry delay).
- Before 8.6, keep `max($min, min($max, $value))` and name the arguments in a helper.

## Why

- **Readable**: Value first, then the bounds, by name if you like
- **Hard to get backwards**: No min/max nesting to swap
- **Works on any comparable type**: ints, floats, `Time\Duration`

Reference: [PHP 8.6 release](https://www.php.net/releases/8.6/en.php) | [RFC: clamp](https://wiki.php.net/rfc/clamp_v2) | [clamp() manual](https://www.php.net/manual/en/function.clamp.php)
