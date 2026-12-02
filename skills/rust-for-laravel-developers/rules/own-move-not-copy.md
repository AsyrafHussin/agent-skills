---
title: Assignment Moves Values; It Does Not Copy Arrays or Share Objects
impact: CRITICAL
impactDescription: Explains the most common first compile error, and stops the clone-everything workaround
tags: rust, php, laravel, ownership, move, copy, clone
---

## Assignment Moves Values; It Does Not Copy Arrays or Share Objects

**Impact: CRITICAL (Explains the most common first compile error, and stops the clone-everything workaround)**

## In PHP

```php
$a = [1, 2];
$b = $a;
$b[] = 3;
// $a is [1, 2], $b is [1, 2, 3]: "Array assignment always involves value copying."

$o = new stdClass;
$o->tags = [];
$p = $o;
$p->tags[] = 'x';
// $o->tags is ['x']: both variables hold the same object identifier
```

PHP copies arrays (lazily, on write) and shares objects through their handle. Neither ever makes the old variable unusable.

## What Changes

- **One owner**: "Each value in Rust has an owner. There can only be one owner at a time. When the owner goes out of scope, the value will be dropped"
- **Assignment and passing move**: `let b = a;` on a `Vec` or `String` moves it; using `a` afterwards is error `E0382: borrow of moved value`. Passing a value to a function moves it into the function too
- **Small values copy**: integers, floats, `bool`, `char` and tuples of them are `Copy`; they behave like PHP scalars
- **Deep copies are explicit**: "Rust will never automatically create 'deep' copies of your data." `.clone()` is the PHP array copy, written out and visible in review
- **Sharing is explicit too**: PHP's shared object handle is a borrow (`&T`, `&mut T`) or, across threads and tasks, `Arc<T>` (`async-shared-state`)

## Incorrect

```rust
// ❌ Ported from PHP: $b = $a; then both used. Fixed with .clone() to quiet E0382
pub fn tags_with_new(tags: Vec<String>) -> (Vec<String>, Vec<String>) {
    let mut with_new = tags.clone();
    with_new.push("new".to_owned());

    (tags, with_new)
}
```

The clone is correct only if both lists are really needed. Most ports need just one.

## Correct

```rust
// ✅ Take ownership, change it, give it back: no copy
pub fn add_tag(mut tags: Vec<String>, tag: &str) -> Vec<String> {
    tags.push(tag.to_owned());
    tags
}

// ✅ Or change it in place through a mutable borrow
pub fn add_tag_in_place(tags: &mut Vec<String>, tag: &str) {
    tags.push(tag.to_owned());
}
```

## Why

- **Copies you can see**: every `clone()` is a deliberate choice, and the rest is free
- **No accidental sharing**: there is no PHP-style object handle that two parts of the code change behind each other's backs

Reference: The Rust Programming Language, chapter 4.1 (What Is Ownership?) · PHP manual: Arrays, Objects and references · Internal: `own-borrow-before-clone`
