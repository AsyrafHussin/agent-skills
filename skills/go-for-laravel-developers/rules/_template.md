---
title: Rule Title Here
impact: HIGH
impactDescription: What goes wrong when the PHP habit is carried into Go
tags: go, php, laravel, tag1
---

## Rule Title Here

**Impact: HIGH (What goes wrong when the PHP habit is carried into Go)**

## In PHP

```php
<?php
// The PHP behaviour the developer knows, run with assertions on PHP 8.4
```

## What Changes

- Each difference, with a quote from the Go specification, the memory model or the standard library's documentation
- **Tested with Go 1.27**: what a test in the lab asserted

## Incorrect

```go
// ❌ Go written with the PHP habit (compiles with Go 1.27, but is wrong)
```

## Correct

```go
// ✅ Idiomatic Go (compiles with Go 1.27)
```

Reference: The Go Specification (Section) · package `strings` · Internal: `related-rule`
