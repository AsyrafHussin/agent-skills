---
title: Readonly Property Defaults
impact: MEDIUM
impactDescription: Fixed values on readonly properties without constructor boilerplate
tags: modern-features, readonly, immutability, defaults, php86
phpVersion: "8.6+"
---

# Readonly Property Defaults

Give a readonly property a default value where it is declared (PHP 8.6+). Before 8.6 a readonly property could not have a default, so fixed values were assigned in the constructor or turned into constants.

## Bad Example

```php
<?php

declare(strict_types=1);

final readonly class HttpClientConfig
{
    public int $retries;
    public string $userAgent;

    public function __construct(public string $baseUrl)
    {
        // Fixed values pushed into the constructor only because readonly forbade defaults
        $this->retries = 3;
        $this->userAgent = 'billing-client/1.0';
    }
}
```

## Good Example

```php
<?php

declare(strict_types=1);

final readonly class HttpClientConfig
{
    public int $retries = 3;
    public string $userAgent = 'billing-client/1.0';

    public function __construct(public string $baseUrl) {}
}

// When the value must vary per instance, it is a constructor parameter, not a default
final readonly class RetryPolicy
{
    public function __construct(public int $attempts = 3) {}
}
```

## Important

- The default **is** the initialization: the property cannot be written again, not even in the constructor (`Error: Cannot modify readonly property`).
- So a default is for a value that is fixed for every instance. A value the caller may choose stays a promoted constructor parameter with a default.
- Works on readonly properties and inside readonly classes. A default on a promoted constructor parameter is still only a parameter default, and static properties are not affected.
- Before 8.6 this is a fatal error ("Readonly property … cannot have default value"); keep the constructor assignment.

## Why

- **Less boilerplate**: The value sits next to the property it belongs to
- **Same immutability**: Still written once, still readonly
- **Clear split**: Defaults for fixed values, constructor parameters for chosen values

Reference: [PHP 8.6 release](https://www.php.net/releases/8.6/en.php) | [RFC: Readonly property defaults](https://wiki.php.net/rfc/readonly_property_defaults)
