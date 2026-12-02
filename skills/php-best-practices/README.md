# PHP Best Practices

Modern PHP 8.x patterns, PSR standards, and SOLID principles for clean, maintainable code.

**Version:** 2.2.0 (November 2026)

## Overview

**Important:** Always detect the project's PHP version (`composer.json` or `php -v`) before giving advice. Only suggest features available in the detected version.

This skill provides guidance for:
- PHP 8.0 - 8.6 modern features (version-annotated)
- Type system best practices
- PSR standards compliance
- SOLID principles

## Categories (57 rules)

### 1. Type System (Critical) — 9 rules
Strict types, return types, union/intersection types, nullable handling, void/never.

### 2. Modern PHP Features (Critical) — 20 rules
8.0: constructor promotion, match, named args. 8.1: enums, readonly. 8.2: readonly classes. 8.3: typed constants, #[\Override]. 8.4: property hooks, asymmetric visibility. 8.5: pipe operator. 8.6: partial function application, readonly property defaults, clamp(), Time\Duration.

### 3. PSR Standards (High) — 6 rules
PSR-4 autoloading, PSR-12 coding style, naming conventions, file structure, namespaces.

### 4. SOLID Principles (High) — 5 rules
Single responsibility, open/closed, Liskov substitution, interface segregation, dependency inversion.

### 5. Error Handling (High) — 6 rules
Custom exceptions, exception hierarchy, specific catches, finally cleanup, never suppress errors, stream errors as exceptions (8.6).

### 6. Performance (Medium) — 5 rules
Generators, lazy loading, native array/string functions, avoiding globals.

### 7. Security (Critical) — 6 rules
Input validation, output escaping, password hashing, prepared statements, file upload security, secure session defaults (8.6).

## Usage

Ask Claude to:
- "Review my PHP code"
- "Check PHP types"
- "Audit PHP for SOLID"
- "Check PHP best practices"
- "What changes when we upgrade to PHP 8.6?"

## Key Guidelines

### Always Use
- `declare(strict_types=1)` at file start
- Constructor property promotion
- Readonly properties for immutable data
- Enums instead of class constants
- Match expressions over switch
- Named arguments for clarity
- Type declarations everywhere
- 8.6+: partial function application instead of wrapper closures (`array_map(str_replace(' ', '-', ?), $titles)`)
- 8.6+: `Time\Duration` for timeouts and delays, `clamp()` for bounded values
- 8.6+: `StreamErrorMode::Exception` instead of `@fopen`

### Avoid
- Mixed type when specific type possible
- Hard-coded dependencies
- Fat interfaces
- Suppressing errors with @
- Global variables
- God classes
- `return` inside `finally` (deprecated in 8.6)
- Functions deprecated in 8.6: `is_integer()`, `is_long()`, `is_double()`, `doubleval()`, `spl_object_hash()`, `strcoll()`, `mb_ereg*()` (full table in `SKILL.md`)
- Turning off the 8.6 session defaults (`use_strict_mode`, `cookie_httponly`, `cookie_samesite=Lax`)

## References

- [PHP Manual](https://www.php.net/manual/)
- [PHP 8.6 Release](https://www.php.net/releases/8.6/en.php)
- [PHP 8.6 RFCs (PHP.Watch)](https://php.watch/versions/8.6/rfcs)
- [PHP-FIG PSR Standards](https://www.php-fig.org/psr/)
- [PHP The Right Way](https://phptherightway.com/)
