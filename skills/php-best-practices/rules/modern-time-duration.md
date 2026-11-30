---
title: Time\Duration for Lengths of Time
impact: MEDIUM
impactDescription: Removes unit bugs (seconds vs milliseconds) from timeouts, delays and TTLs
tags: modern-features, duration, time, value-objects, php86
phpVersion: "8.6+"
---

# Time\Duration for Lengths of Time

Pass lengths of time as `Time\Duration` (PHP 8.6+) instead of bare integers whose unit lives only in a name or a comment.

## Bad Example

```php
<?php

declare(strict_types=1);

final class ApiClient
{
    // Seconds? Milliseconds? The caller has to read the body to know
    public function __construct(private int $timeout = 5000) {}
}

$client = new ApiClient(timeout: 30); // meant 30 seconds, got 30 ms

// Unit conversions spread through the code
$cacheTtl = 60 * 60 * 24;
usleep($retryDelayMs * 1000);
```

## Good Example

A default value cannot call a static factory (`= Duration::fromSeconds(5)` is "Constant expression contains invalid operations"), so take a nullable `Duration` and set the default in the body:

```php
<?php

declare(strict_types=1);

use Time\Duration;

final class ApiClient
{
    private Duration $timeout;

    public function __construct(?Duration $timeout = null)
    {
        $this->timeout = $timeout ?? Duration::fromSeconds(5);
    }

    private function curlTimeoutMs(): int
    {
        // Convert to the integer an API needs only at the boundary
        return $this->timeout->seconds * 1000 + intdiv($this->timeout->nanoseconds, 1_000_000);
    }
}

$client = new ApiClient(Duration::fromSeconds(30)); // the unit is in the call

$cacheTtl = Duration::fromHours(24);
$retryDelay = Duration::fromMilliseconds(250)->multiplyBy($attempt);

// Durations compare and sum
if (Duration::compare($elapsed, Duration::fromMinutes(1)) > 0) { /* ... */ }
$total = $connect->add($read);
```

## Important

- `Duration` is a `final readonly` value object built only through factories: `fromSeconds()`, `fromMilliseconds()`, `fromMicroseconds()`, `fromNanoseconds()`, `fromMinutes()`, `fromHours()`, `fromIso8601DurationString()`. `new Duration()` is not allowed.
- It is an elapsed length (a stopwatch), not a calendar interval. "One month" or "next Monday" is still `DateInterval` / `DateTimeImmutable`.
- `$d->seconds` is the whole seconds and `$d->nanoseconds` the remainder (250 ms is `0` and `250000000`). A negative duration (from `negate()`) keeps both numbers positive and sets `$d->negative`. Built-in functions such as `usleep()` and cURL options still take integers, so convert once, at that boundary.
- Before 8.6, keep integers and put the unit in the name (`$timeoutMs`), or use a small value object of your own.

## Why

- **No unit bugs**: The unit is chosen at the call site and carried by the type
- **One place to convert**: Integers appear only where an API demands them
- **Typed**: A parameter typed `Duration` cannot receive a stray count or ID

Reference: [PHP 8.6 release](https://www.php.net/releases/8.6/en.php) | [RFC: Duration class](https://wiki.php.net/rfc/duration_class) | [Time\Duration manual](https://www.php.net/manual/en/class.time-duration.php)
