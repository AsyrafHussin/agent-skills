# Rust for Laravel Developers - Complete Guide

**Version:** 1.1.3
**Rust:** 1.85+ (edition 2024; tested 1.100)
**PHP:** 8.3+ (tested 8.4)
**Organization:** AsyrafHussin
**Date:** December 2026

## Overview

Write Rust for Laravel and PHP developers, review existing Rust for PHP habits, and explain Rust errors in PHP terms: the agent reads these rules before writing Rust, checks existing Rust against them (see Reviewing Rust for PHP Habits below), and uses them to explain compiler errors. Contains 25 rules across 9 categories. Each rule shows the PHP behaviour (checked on PHP 8.4; Collections on Laravel 13), what changes in Rust with quotes from the official documentation, Rust written with the PHP habit and what it does, and the idiomatic version. Every Rust code block compiles with rustc 1.100 (edition 2024; the examples use serde, thiserror and tokio). Rust 1.85 is the edition 2024 floor for the language examples; a Laravel for Rust 0.1.4 app needs Rust 1.99 or later.

This guide is about the language. For porting Laravel framework code to Laravel for Rust, use `laravel-php-to-rust`; for auditing a Laravel for Rust app, use `laravel-rust-audit`.

## Categories

This guide is organized into 9 categories:

1. **Mindset** (CRITICAL) — Compiler errors as early bug reports, process-wide state kept across requests, and PHP syntax habits
2. **Ownership** (CRITICAL) — Moves, borrowing before cloning, closure capture, owned values
3. **Types** (CRITICAL) — `Option`, structs and maps, strings, numbers, enums and `match`
4. **Errors** (CRITICAL) — `Result` and `?`; panics for bugs, not for input
5. **Traits** (HIGH) — Traits and composition, generics and `dyn`, standard traits
6. **Collections** (HIGH) — Lazy iterators; grouping, sorting and deduplicating
7. **Async** (HIGH) — Futures, `.await`, blocking work, shared state
8. **Modules and Cargo** (MEDIUM) — The module tree; Cargo instead of Composer
9. **Tooling** (MEDIUM) — `cargo check`, clippy, rustfmt; Rust tests

## Reviewing Rust for PHP Habits

1. **Run the compiler and clippy.** The default lints already catch some habits (unused futures, iterators and `Result`s, `&String` parameters, a std mutex guard held across `.await`). Then turn on the lints for the rest, on the app code without the tests, where `unwrap()` is fine:

   ```bash
   cargo clippy --all-targets
   cargo clippy --lib --bins -- -W clippy::unwrap_used -W clippy::expect_used -W clippy::indexing_slicing -W clippy::string_slice -W clippy::cast_possible_truncation -W clippy::cast_sign_loss -W clippy::cast_possible_wrap
   ```

2. **Search for the patterns below.** A match is a place to read, not a finding: an `expect()` on a value the code guarantees, a `clone()` of a value that is needed twice, or a `.dedup()` on sorted data is fine.

| Search for | The habit to confirm | Rule |
|---|---|---|
| `.clone()`, and `String` or `Vec<T>` parameters | Cloned to end a move or borrow error, or a parameter that takes ownership only to read | `own-borrow-before-clone`, `mind-compiler-errors` |
| `.unwrap()`, `.expect(` | Panics on input, configuration, rows or responses | `err-panic-unwrap-expect` |
| `panic!(` | Used as `throw` for an expected failure | `err-exceptions-to-result` |
| `.unwrap_or(` with a function call or `to_owned()` | A default built eagerly; PHP's `??` evaluates it only when needed | `types-null-to-option` |
| `as` casts between number types | A cast that can truncate, wrap or lose the sign | `types-numbers` |
| `f64`, `f32` or `parse::<f64>` for money | Floats for amounts | `types-numbers` |
| `HashMap<String, _>` or `serde_json::Value` with fixed keys | A map where a struct belongs | `types-arrays-to-structs-and-maps` |
| A `HashMap` iterated into output, JSON or snapshots | Order that is unspecified where the output needs one | `types-arrays-to-structs-and-maps` |
| Indexing `x[..]` on maps, vectors and strings | Panics on a missing key, index or character boundary | `types-arrays-to-structs-and-maps`, `types-strings-bytes-chars`, `err-panic-unwrap-expect` |
| `.len()` on user text | Bytes counted as characters | `types-strings-bytes-chars` |
| `_ =>` in a `match` on the app's own enum | New variants silently swallowed | `types-enums-and-match` |
| `.dedup()` | Used as `unique()` on unsorted data | `coll-group-sort-unique` |
| `let _ =`, and calls whose result is not used | A future, iterator or `Result` thrown away | `async-futures-await`, `coll-collection-to-iterators`, `err-exceptions-to-result` |
| `std::thread::sleep`, `std::fs::`, heavy loops in `async fn` or `async` blocks (and the functions they call) | Blocking the runtime | `async-futures-await` |
| `tokio::spawn` whose handle is dropped | Work that must survive a restart, which belongs on a queue | `async-futures-await` |
| A `std::sync` `Mutex` or `RwLock` guard still alive at an `.await` (not `tokio::sync::Mutex::lock().await`) | A std guard held across an await | `async-shared-state` |
| `static`, `static mut`, `OnceLock`, `LazyLock`, `thread_local!`, singletons | Per-user data in process-wide state | `mind-long-running-process` |
| `#![allow(`, `#[allow(`, `[lints]` in `Cargo.toml` | A lint silenced more widely than one item, or without a reason | `tool-clippy-fmt-check` |
| `.rs` files that no `mod` declares, and files in `tests/` subfolders | Code Cargo never compiles: a PSR-4 or `tests/Unit` habit. Report it only after checking it is not a target Cargo finds itself (`src/lib.rs`, `src/main.rs`, `src/bin/`, `tests/name.rs`, `tests/name/main.rs`, `examples/`, `benches/`) or one declared in `Cargo.toml` (`[lib]`, `[[bin]]`, `[[test]]`, `[[example]]`, `[[bench]]`), not the build script (`build.rs`, or the `build` path in `[package]`), and not pulled in with `include!` (search for the word with `rg -w include` and read each hit: the call may use `()`, `[]` or `{}`, with spaces, a newline or a comment before the `!`). `cargo metadata --no-deps` lists every target, the build script included, with its path | `mod-namespaces-to-modules`, `tool-tests` |

3. **Report each finding** with the file and line, the PHP habit, the rule that explains it, and the fix the rule describes (its Correct example when it fits). Say which findings came from clippy and which from reading the code.

### References

- [The Rust Programming Language](https://doc.rust-lang.org/book/)
- [The Rust Edition Guide](https://doc.rust-lang.org/edition-guide/)
- [Rust standard library](https://doc.rust-lang.org/std/)
- [Rust API Guidelines](https://rust-lang.github.io/api-guidelines/)
- [Clippy lints](https://rust-lang.github.io/rust-clippy/master/)
- [The Cargo Book](https://doc.rust-lang.org/cargo/)
- [PHP manual](https://www.php.net/manual/en/)
- [Laravel 13 Collections](https://laravel.com/docs/13.x/collections)



---

## Treat Compiler Errors as the Bugs PHP Found at Runtime

**Impact: CRITICAL (Stops fighting the compiler with clone, unwrap and casts until it is quiet, which hides the bug it found)**

## In PHP

```php
function total(array $items): int
{
    return array_sum(array_column($items, 'price'));
}

$user = null;
echo $user->name();   // Error: Call to a member function name() on null, at runtime
```

PHP finds a missing method, a `null`, a wrong type or a missing array key when that line runs, in production if no test reached it. PHPStan finds some of them earlier.

## What Changes

- **The compiler is the first test run**: types, `null` (there is none: "Rust doesn't have the null feature that many other languages have"), mutability, thread safety and lifetimes are checked before anything runs. An error is usually a real bug in the design, not noise
- **Read the whole message**: the compiler names the line, explains the rule, and often prints the fix (`help: consider borrowing here`). `rustc --explain E0382` prints a longer explanation of any error code
- **`cargo check` is the fast loop**: it is "much faster than cargo build" because it skips producing a binary. Run `cargo clippy` for idiom and correctness lints on top
- **Quieting is not fixing**: `.clone()` to end a borrow error, `.unwrap()` to end an `Option` error and `as` to end a type error each compile, and each can turn a compile-time error into a runtime one. Fix the cause the message names

## Incorrect

```rust
// ❌ .clone() added wherever a move error might appear: every string is copied twice,
// though each value is used once and neither function needed ownership
pub fn greet(name: String) -> String {
    format!("Hello, {name}")
}

pub fn greet_all(names: Vec<String>) -> Vec<String> {
    let mut out = Vec::new();
    for name in names.clone() {
        out.push(greet(name.clone()));
    }
    out
}
```

## Correct

```rust
// ✅ Neither function needs ownership: take &str and &[String] instead
pub fn greet(name: &str) -> String {
    format!("Hello, {name}")
}

pub fn greet_all(names: &[String]) -> Vec<String> {
    names.iter().map(|name| greet(name)).collect()
}
```

## Why

- **The signature is the design review**: taking `&str` says "I only read this", which removed every clone
- **Fewer runtime surprises**: what the compiler accepts without workarounds does not fail in the ways PHP code does at runtime

Reference: The Rust Programming Language, chapters 1.3 (cargo check), 4 (ownership), 6.1 (no null) · `rustc --explain` · Internal: `own-borrow-before-clone`, `err-panic-unwrap-expect`

---

## Remember the Server Never Restarts Between Requests

**Impact: CRITICAL (Prevents data leaking between users and memory growing forever through statics and shared state)**

## In PHP

```php
class Cart
{
    public static array $items = [];   // under PHP-FPM, each request starts with this empty
}
```

Under PHP-FPM, each request runs a fresh copy of your script, so statics and globals start over. Laravel's Octane docs describe what changes when that stops: "Octane boots your application once, keeps it in memory, and then feeds it requests", and "adding data to a statically maintained array will result in a memory leak".

## What Changes

- **A Rust web app is always like Octane**: each server process handles many requests, from many users, until it is restarted. A `static`, a value in shared state, or a container singleton lives as long as its process (and is not shared with other processes or servers)
- **Per-user data never goes in shared state**: keep it in the request (handler arguments, the session, the database). Laravel for Rust's docs say: "A singleton serves every request for as long as your application runs ... So a service's fields hold what every request shares, never anything about one request"
- **Shared mutable state needs synchronization**: in edition 2024, taking a reference to a `static mut` is an error (the `static_mut_refs` lint is "deny by default"), and any access needs `unsafe`. Shared counters use atomics; shared maps use a lock (`async-shared-state`)
- **Memory is reclaimed only when values are dropped**: a cache that is never trimmed grows until the process is restarted

## Incorrect

```rust
use std::sync::Mutex;

// ❌ A PHP-style static cart: every user shares it, and it never empties
static CART: Mutex<Vec<String>> = Mutex::new(Vec::new());

pub fn add_to_cart(item: &str) -> usize {
    let mut cart = CART.lock().expect("cart lock");
    cart.push(item.to_owned());
    cart.len()
}
```

## Correct

```rust
// ✅ The cart belongs to one request (or one session); nothing is shared between users
#[derive(Default)]
pub struct Cart {
    items: Vec<String>,
}

impl Cart {
    pub fn new() -> Self {
        Self { items: Vec::new() }
    }

    pub fn add(&mut self, item: &str) -> usize {
        self.items.push(item.to_owned());
        self.items.len()
    }
}
```

In a Laravel for Rust app, keep the cart in the database or the session, not in the process. Two requests for the same cart can run at the same time, and Laravel for Rust reads the session when a request starts and writes all of it back when the request ends, so a cart loaded at the start and saved at the end can overwrite an item the other request added. Store each item as its own row (one insert per add), or change the cart in one atomic database update.

## Why

- **No cross-user leaks**: each request builds its own state, as PHP-FPM gave you for free
- **No growth across requests**: values owned by the request are dropped when it ends

Reference: Laravel 13 docs (Octane) · The Edition Guide, Rust 2024 (static mut references) · Laravel for Rust docs, `container.md` · Internal: `async-shared-state`

---

## Drop PHP Syntax Habits: Truthiness, Mutability, Semicolons and Default Arguments

**Impact: HIGH (Avoids the first compiler errors every PHP developer hits, and the silent changes when they are fixed the wrong way)**

## In PHP

```php
function paginate(array $items, int $perPage = 15, int $page = 1, ?string $search = null): array
{
    $total = 0;                       // every variable can change
    $total += count($items);

    if ($items) { /* ... */ }         // truthy: non-empty array
    if ($search) { /* ... */ }        // falsy for null, '', and '0'

    return array_slice($items, ($page - 1) * $perPage, $perPage);
}

paginate($posts, page: 2);            // named argument, default for $perPage
```

## What Changes

- **No truthiness**: an `if` condition must be a `bool`. "Rust will not automatically try to convert non-Boolean types to a Boolean." Write the test: `!items.is_empty()`, `count != 0`, `name.is_some()`. Decide on purpose whether `"0"` and `""` count as missing: in PHP, `if ($input)` treats the string `"0"` as false, which is rarely what a form meant
- **Immutable by default**: `let total = 0; total += 1;` is error E0384 ("cannot assign twice to immutable variable"). Write `let mut` only for values that change
- **Shadowing is idiomatic**: `let input = input.trim();` and `let quantity: u32 = quantity.parse()?;` reuse the name, even with a new type, instead of `$quantityString` and `$quantityInt`
- **Blocks are expressions**: `if`, `match` and `{ }` produce values, and the last expression without a `;` is the return value. A stray `;` turns it into `()`: error E0308 ("mismatched types ... expected `String`, found `()`"). Early exits still use `return`
- **No default or named arguments**: every argument is passed, in order. Use `Option<T>` parameters, separate functions (`paginate`, `paginate_with`), or an options struct with `Default` and `..Default::default()`

## Incorrect

```rust
// ❌ PHP habits made to compile: mut everywhere, flags for "truthy", sentinel arguments
pub fn paginate(items: &[String], per_page: usize, page: usize) -> Vec<String> {
    let mut per_page = per_page;
    if per_page == 0 {
        per_page = 15; // 0 means "use the default", like an omitted PHP argument
    }
    let mut start = (page - 1) * per_page;
    if start > items.len() {
        start = items.len();
    }
    let end = (start + per_page).min(items.len());
    return items[start..end].to_vec();
}
```

Tested with rustc 1.100: `paginate(&posts, 0, 0)` panics in a debug build with "attempt to subtract with overflow" (`page - 1` on a `usize`), and in release it wraps and returns an empty page. The `0` that means "default" for `per_page` is a panic or an empty page for `page`.

## Correct

```rust
// ✅ An options struct with defaults; values computed by expressions; no sentinels
#[derive(Debug, Clone, Copy)]
pub struct Page {
    pub per_page: usize,
    pub number: usize,
}

impl Default for Page {
    fn default() -> Self {
        Self { per_page: 15, number: 1 }
    }
}

pub fn paginate(items: &[String], page: Page) -> &[String] {
    let start = page.number.saturating_sub(1).saturating_mul(page.per_page).min(items.len());
    let end = start.saturating_add(page.per_page).min(items.len());

    &items[start..end]
}

pub fn has_name(name: Option<&str>) -> bool {
    // Say what "present" means: here, any non-blank string, including "0"
    name.is_some_and(|n| !n.trim().is_empty())
}
```

`paginate(&posts, Page { number: 2, ..Page::default() })` is PHP's `paginate($posts, page: 2)`. Page `0` is a choice here: this version treats it as page 1, while PHP's `array_slice` reads the offset `-15` from the end (items 6 to 20 of 20). Reject `0` where the request is validated if it should be an error.

## Why

- **Conditions say what they test**: no value is silently false because it is `"0"` or empty
- **Call sites stay readable** without named arguments, and defaults live in one `Default` impl

Reference: The Rust Programming Language, chapters 3.1 (Variables and Mutability, Shadowing), 3.3 (Functions: statements and expressions), 3.5 (Control Flow: `if`) · std `Default` · PHP manual: Booleans (converting to boolean), Function arguments (default and named) · Internal: `types-null-to-option`, `trait-std-conversions`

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

---

## Borrow First, Clone Last

**Impact: CRITICAL (Avoids needless allocation and the borrow errors that come from taking ownership you do not need)**

## In PHP

```php
function add(array &$arr): void   // by reference: the caller's array changes
{
    $arr[] = 1;
}

function count_words(string $text): int   // by value: PHP copies on write if needed
{
    return count(preg_split('/\s+/', $text, -1, PREG_SPLIT_NO_EMPTY));
}
```

## What Changes

- **Two kinds of borrow**: `&T` to read, `&mut T` to change. "At any given time, you can have either one mutable reference or any number of immutable references." PHP's `&$arr` parameter is `&mut Vec<T>`
- **Parameters that only read take a borrow**, and the most general one: `&str` not `&String`, `&[T]` not `&Vec<T>`. The book's advice: `&str` "allows us to use the same function on both `&String` values and `&str` values." Clippy's `ptr_arg` (warn by default) flags `&String` and `&Vec` parameters
- **Take ownership only to keep or consume**: a function that stores the value in a struct, sends it to another task, or returns a changed version takes `String` or `Vec<T>` by value
- **Whitespace differs**: `split_whitespace()` splits on Unicode whitespace, so `"a\u{a0}b"` (a no-break space) is two words, while PHP's `\s` without the `u` flag leaves it one by default, because it matches only space, `\t`, `\n`, `\x0B`, `\x0C` and `\r`. PHP's answer also depends on the locale: after `setlocale(LC_CTYPE, 'en_US.UTF-8')` on macOS, `\s` also matches the byte `\xA0` and cuts the no-break space in half, giving two words. The examples below take the Unicode rule; to match PHP's default count, split on those six characters
- **Clone is the last resort**: when the compiler says a value was moved, first ask whether the function needed ownership at all

## Incorrect

```rust
// ❌ Takes ownership just to read, so callers that still need the value must clone it
pub fn word_count(text: String) -> usize {
    text.split_whitespace().count()
}

pub fn shout(names: &Vec<String>) -> Vec<String> {
    names.iter().map(|n| n.to_uppercase()).collect()
}
```

## Correct

```rust
// ✅ Borrow the most general slice type
pub fn word_count(text: &str) -> usize {
    text.split_whitespace().count()
}

pub fn shout(names: &[String]) -> Vec<String> {
    names.iter().map(|n| n.to_uppercase()).collect()
}

// ✅ PHP's function add(array &$arr)
pub fn add_one(arr: &mut Vec<i32>) {
    arr.push(1);
}
```

## Why

- **Callers keep their values**: `word_count(&post.body)` works without a clone, and so does a string literal
- **The signature documents intent**: `&` reads, `&mut` changes, by value keeps

Reference: The Rust Programming Language, chapters 4.2 (References and Borrowing), 4.3 (The Slice Type) · Clippy `ptr_arg` · Internal: `own-move-not-copy`, `types-strings-bytes-chars`

---

## Closures Capture by Use, Not by a use() List

**Impact: HIGH (Explains closure borrow errors, and when async move with an owned copy is required)**

## In PHP

```php
$x = 1;
$byValue = function () use ($x) { return $x; };   // value from when the closure was defined
$byRef   = function () use (&$x) { return $x; };  // reference
$arrow   = fn () => $x;                            // by value, automatically
$x = 2;
// $byValue() is 1, $byRef() is 2, $arrow() is 1
```

The manual: "Inherited variable's value is from when the function is defined, not when called", and arrow functions "use by-value variable binding ... it is not possible to modify any values from the outer scope."

## What Changes

- **Capture is inferred from the body**: "Closures can capture values from their environment in three ways ... borrowing immutably, borrowing mutably, and taking ownership." A closure that only reads borrows; one that pushes to a `Vec` borrows mutably
- **A borrowing closure must not outlive what it borrows**: `thread::spawn` and `tokio::spawn` need `'static` closures and futures: they cannot keep a borrow of the caller's local variables, so they own what they use (or borrow only `'static` data, such as a string literal), and a closure returned or stored for later can borrow only what outlives it; `move` makes the closure take ownership. Closures that run before the borrow ends (`thread::scope`, an awaited `join!`, iterator adapters) can borrow. `move` on a reference moves the reference, not the value, so it does not make the borrow last longer
- **`move` moves**: after `move || ..`, the captured values belong to the closure. Copy what the rest of the function still needs before the closure (an ID, a cloned `String`)
- **Laravel for Rust callbacks run later**: Inertia prop callbacks "can't borrow local variables from the handler. Capture owned values with `async move`"

## Incorrect

```rust
use std::thread;

// ❌ PHP habit: assume the closure gets its own copy of $greeting, as use ($greeting) would
pub fn greet_later(name: String) -> thread::JoinHandle<String> {
    let greeting = format!("Hello, {name}");
    let handle = thread::spawn(move || greeting);
    // println!("{greeting}"); // error[E0382]: borrow of moved value: `greeting`
    handle
}
```

The commented line does not compile: `move` took `greeting`, unlike PHP's `use ($greeting)`, which left the outer variable usable.

## Correct

```rust
use std::thread;

// ✅ Give the closure its own copy, keep the original
pub fn greet_later(name: String) -> (String, thread::JoinHandle<String>) {
    let greeting = format!("Hello, {name}");
    let for_thread = greeting.clone();
    let handle = thread::spawn(move || for_thread);

    (greeting, handle)
}
```

## Why

- **The compiler enforces what PHP left implicit**: who owns the value while the closure runs later
- **Copy small things**: an `i64` ID is `Copy`, so `let id = user.id;` before `async move` costs nothing

Reference: The Rust Programming Language, chapter 13.1 (Closures) · PHP manual: Anonymous functions, Arrow functions · Laravel for Rust docs, `inertia.md` · Internal: `own-move-not-copy`, `async-futures-await`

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

---

## Replace null, ?? and ?-> With Option

**Impact: CRITICAL (Removes the null errors PHP finds at runtime, and avoids unwrap and eager defaults in their place)**

## In PHP

```php
function nickname(?User $user): string
{
    return $user?->nickname ?? 'guest';   // nullsafe, then null coalescing
}

$user = null;
$user->name();   // Error: Call to a member function name() on null
```

`?T` means "`T` or `null`", `??` "evaluates to expr2 if expr1 is null", and `?->` returns null instead of throwing.

## What Changes

- **No null**: "Rust doesn't have the null feature that many other languages have." A value that may be absent is `Option<T>`: `Some(value)` or `None`, and "you have to convert an `Option<T>` to a `T` before you can perform `T` operations with it"
- **The PHP operators**:

| PHP | Rust |
|---|---|
| `?User $user` | `user: Option<User>` (or `Option<&User>`) |
| `$a ?? 'guest'` | `a.unwrap_or("guest")`; computed default: `unwrap_or_else(\|\| ..)`; type's default: `unwrap_or_default()` |
| `$user?->name`, `$user?->nickname` | `user.map(\|u\| u.name)` for a field that is always set (`name: String`), `user.and_then(\|u\| u.nickname)` when the field is itself optional (`nickname: Option<String>`; for an owned `Option<User>`; with `Option<&User>`, borrow: `user.and_then(\|u\| u.nickname.as_deref())`) |
| `if ($x !== null) { .. }` | `if let Some(x) = x { .. }` |
| early `return` on null | `let Some(x) = x else { return .. };`, or `x?` in a function that returns `Option` |
| `$x ?? throw new ..` | `x.ok_or(MyError::Missing)?` in a function that returns `Result` |

- **Defaults are evaluated eagerly**: "Arguments passed to `unwrap_or` are eagerly evaluated". `unwrap_or(load_default())` always calls `load_default()`; use `unwrap_or_else`
- **`unwrap()` is not `??`**: it panics on `None`, the Rust version of the "on null" error
- **Two states, not three**: with serde, an omitted JSON field and an explicit `null` both become `None`. A PATCH that must tell "leave it" from "clear it" needs a third state (Laravel for Rust's `Sometimes<Option<T>>`; see `laravel-php-to-rust`, rule `data-writes`)

## Incorrect

```rust
pub struct User {
    pub nickname: Option<String>,
}

fn default_nickname() -> String {
    "guest".to_owned()
}

// ❌ PHP's $user->nickname, as unwrap: panics on a guest; and the default is always built
pub fn nickname(user: Option<&User>) -> String {
    let user = user.unwrap();

    user.nickname.clone().unwrap_or(default_nickname())
}
```

## Correct

```rust
pub struct User {
    pub nickname: Option<String>,
}

fn default_nickname() -> String {
    "guest".to_owned()
}

// ✅ $user?->nickname ?? 'guest'
pub fn nickname(user: Option<&User>) -> String {
    user.and_then(|u| u.nickname.clone()).unwrap_or_else(default_nickname)
}
```

## Why

- **Absence is in the type**: a function that takes `&User` can never receive a missing user; one that takes `Option<&User>` must handle it
- **The same shape as PHP's operators**, without the runtime error when one is forgotten

Reference: The Rust Programming Language, chapters 6.1 (Option), 6.3 (if let, let else) · std `Option` · PHP manual: Type declarations, Comparison operators (`??`), Nullsafe operator · Internal: `err-exceptions-to-result`, `err-panic-unwrap-expect`

---

## Turn PHP Arrays Into Structs, Vec and Maps, and Mind the Order

**Impact: CRITICAL (Avoids unpredictable iteration order, panics on missing keys, and untyped maps where a struct belongs)**

## In PHP

```php
$user = ['id' => 1, 'name' => 'Taylor', 'roles' => ['admin']];   // a record
$ids = [3, 1, 2];                                                 // a list
$totals = ['b' => 2, 'a' => 1];                                   // a map; foreach keeps insertion order
$missing = $totals['z'] ?? 0;                                     // no error for a missing key
```

One PHP array type plays four roles: record, list, map and ordered map.

## What Changes

| PHP array used as | Rust |
|---|---|
| A record with fixed keys | A `struct` with typed fields (derive `Serialize`/`Deserialize` with serde for JSON) |
| A list `[3, 1, 2]` | `Vec<T>`, or an array `[T; N]` for a fixed size |
| A map, order irrelevant | `HashMap<K, V>`: iteration order is unspecified ("in arbitrary order"), and with the default hasher it usually differs from run to run |
| A map whose order matters | `BTreeMap<K, V>` (sorted by key), or `Vec<(K, V)>` (insertion order) |

- **Missing keys and indexes panic**: `map["z"]` panics with "no entry found for key", and `v[5]` with "index out of bounds", in release builds too. Use `map.get("z")` and `v.get(5)`, which return `Option`
- **`$a[$k] ?? 0`** is `map.get(k).copied().unwrap_or(0)`; **`$a[$k] += 5`** with a default is `*map.entry(k).or_insert(0) += 5`
- **Comparisons are strict**: `v.contains(&x)` is like `in_array($x, $a, true)`; there is no loose comparison
- **JSON objects**: a `HashMap` serializes its keys in its unspecified order; a struct serializes fields in declaration order

## Incorrect

```rust
use std::collections::HashMap;

// ❌ A PHP associative array as HashMap: unpredictable order in the report, and a panic for a missing key
pub fn report(totals: &HashMap<String, i64>) -> Vec<String> {
    let mut lines: Vec<String> = totals.iter().map(|(k, v)| format!("{k}: {v}")).collect();
    lines.push(format!("refunds: {}", totals["refunds"]));
    lines
}
```

## Correct

```rust
use std::collections::BTreeMap;

// ✅ BTreeMap for a stable order; get() for keys that may be missing
pub fn report(totals: &BTreeMap<String, i64>) -> Vec<String> {
    let mut lines: Vec<String> = totals
        .iter()
        .filter(|(k, _)| k.as_str() != "refunds")
        .map(|(k, v)| format!("{k}: {v}"))
        .collect();
    let refunds = totals.get("refunds").copied().unwrap_or(0);
    lines.push(format!("refunds: {refunds}"));
    lines
}

// ✅ A record is a struct, not a map of strings
#[derive(serde::Serialize, serde::Deserialize)]
pub struct UserRecord {
    pub id: i64,
    pub name: String,
    pub roles: Vec<String>,
}
```

## Why

- **The type says which role the data plays**, and the compiler checks every field name
- **Stable output**: reports, JSON and tests do not change from run to run

Reference: The Rust Programming Language, chapters 5 (Structs), 8.1 (Vec), 8.3 (HashMap) · std `HashMap`, `BTreeMap` · PHP manual: Arrays · Internal: `coll-collection-to-iterators`

---

## Know String From &str, and Bytes From Characters

**Impact: HIGH (Avoids panics when slicing non-ASCII text, wrong lengths, and string concatenation that does not compile)**

## In PHP

```php
$s = "héllo";
strlen($s);          // 6 (bytes)
mb_strlen($s);       // 5 (characters)
substr($s, 0, 2);    // cuts "é" in half, silently
mb_substr($s, 0, 2); // "hé"
$greeting = 'Hello, ' . $name;
```

"Internally, PHP strings are byte arrays", and the `mb_` functions count characters.

## What Changes

- **Two types**: `String` is owned and growable; `&str` is a borrowed view. Both are always UTF-8. Parameters that only read take `&str`
- **`len()` is bytes**: `"héllo".len()` is 6; `"héllo".chars().count()` is 5
- **No indexing**: "Rust strings don't support indexing." `s[0]` does not compile
- **Byte slicing can panic**: `&s[0..2]` on `"héllo"` panics with "byte index 2 is not a char boundary; it is inside 'é'". Use `s.get(0..2)` (returns `Option`) or work with `chars()`
- **Concatenation**: `"a" + "b"` does not compile (`cannot add &str to &str`). Use `format!("Hello, {name}")`, or `String + &str`, or `push_str`
- **The PHP functions**:

| PHP | Rust |
|---|---|
| `explode(',', $s)` | `s.split(',')` (lazy; keeps empty pieces) |
| `implode(', ', $a)` | `a.join(", ")` |
| `str_contains`, `str_starts_with` | `contains`, `starts_with` |
| `trim`, `rtrim($s, '/')` | `trim()`, `trim_end_matches('/')`. Not identical: PHP's default `trim` strips NUL bytes and leaves a non-breaking space; Rust's strips Unicode whitespace (including the non-breaking space) and leaves NUL |
| `strtoupper`, `mb_strtoupper` | `to_uppercase()` (Unicode-aware, like `mb_`) |
| `str_replace` | `replace` (returns a new `String`) |
| `sprintf('%05.2f', $x)` | `format!("{:05.2}", x)` |
| `mb_substr($s, 1, 3)` | `s.chars().skip(1).take(3).collect::<String>()` |

- **A `char` is a Unicode scalar value**, like a PHP `mb_` character. An emoji with a skin tone or a letter with a combining accent is several `char`s; to count what a reader sees as one character, use grapheme clusters (the `unicode-segmentation` crate)

## Incorrect

```rust
// ❌ PHP's substr($title, 0, 20): panics when byte 20 falls inside a character
pub fn excerpt(title: &str) -> &str {
    if title.len() > 20 { &title[..20] } else { title }
}
```

## Correct

```rust
// ✅ Count characters, like mb_substr
pub fn excerpt(title: &str) -> String {
    title.chars().take(20).collect()
}

pub fn greeting(name: &str) -> String {
    format!("Hello, {name}")
}
```

## Why

- **No panics on user input**: names, titles and messages are often not ASCII
- **Lengths that mean what the UI means**: validation limits are about characters, not bytes

Reference: The Rust Programming Language, chapters 4.3 (String slices), 8.2 (Storing UTF-8 Encoded Text with Strings) · std `str`, `String` · PHP manual: Strings · Internal: `own-borrow-before-clone`

---

## Choose Integer Types Deliberately, and Never Cast Blindly

**Impact: HIGH (Avoids overflow panics, silently truncated casts, strict parsing surprises and float money)**

## In PHP

```php
PHP_INT_MAX + 1;   // float(9.223372036854776E+18): "will return a float instead"
7 / 2;             // float(3.5); 6 / 2 is int(3)
intdiv(-7, 2);     // -3
(int) "12abc";     // 12; (int) "abc" is 0; (int) "1e3" is 1000
(int) 3.9;         // 3
```

## What Changes

- **Many integer types**: `i64` for IDs and counts that may be negative, `u32`/`u64` for sizes, `usize` for lengths and indexes. Mixing them needs an explicit conversion
- **Overflow does not become a float**: "When you're compiling in debug mode, Rust includes checks for integer overflow that cause your program to panic." In release builds, by default, it "performs two's complement wrapping" (`overflow-checks` in the Cargo profile changes this); `i64::MIN / -1` still panics. Use `checked_add` (returns `Option`), `saturating_sub`, or a wider type
- **Integer division truncates**: `7 / 2` is `3`; `-7 / 2` is `-3`, like `intdiv`. Division by zero panics in every build
- **Parsing is strict**: `"12abc".parse::<i64>()` is an `Err`, and so is `" 42"`. It returns a `Result` to handle, not a best guess
- **`as` never fails, and can silently change the value**: `300_i32 as u8` is `44` (high bits dropped); `3.9_f64 as i64` is `3`; `f64::NAN as i64` is `0`; `1e30 as i64` is `i64::MAX`. Use `u8::try_from(x)` when the value may not fit
- **Floats**: `f64` has no total order, so `v.sort()` does not compile; use `v.sort_by(|a, b| a.total_cmp(b))`. `format!("{:.0}", 2.5)` gives `"2"` (half to even), while PHP's `number_format(2.5)` gives `"3"`
- **Money**: integer minor units (`i64` cents), or a decimal type (Laravel for Rust provides `laravel::numeric::Decimal`; elsewhere the `rust_decimal` crate), never `f64`. Do not convert a form value such as `"12.50"` with `parse::<f64>()` and `* 100.0`: it accepts `"12.505"` (PHP's `round()` port gives 1251) and `"1e3"`. Parse the whole and fraction parts as integers, or parse into the decimal type, and reject more than two decimal places

## Incorrect

```rust
// ❌ PHP's (int) cast habits: unwrap on user input, and `as` to make the types match
pub fn quantity(input: &str) -> u8 {
    let n: i64 = input.parse().unwrap();
    n as u8
}
```

`quantity("300")` returns `44`, and `quantity("12abc")` panics.

## Correct

```rust
use std::num::{IntErrorKind, TryFromIntError};

#[derive(Debug, PartialEq)]
pub enum QuantityError {
    NotANumber,
    OutOfRange,
}

impl From<TryFromIntError> for QuantityError {
    fn from(_: TryFromIntError) -> Self {
        QuantityError::OutOfRange
    }
}

// ✅ Parse into a Result, and convert with a checked conversion
pub fn quantity(input: &str) -> Result<u8, QuantityError> {
    let n: i64 = input.trim().parse().map_err(|e: std::num::ParseIntError| match e.kind() {
        IntErrorKind::PosOverflow | IntErrorKind::NegOverflow => QuantityError::OutOfRange,
        _ => QuantityError::NotANumber,
    })?;

    Ok(u8::try_from(n)?)
}
```

## Why

- **Wrong input is an error, not a different number**: `300` is rejected instead of becoming `44`
- **The same behaviour in debug and release**: checked conversions do not depend on the build profile

Reference: The Rust Programming Language, chapter 3.2 (Data Types: integer overflow) · std `i64::checked_add`, `TryFrom`, `f64::total_cmp` · PHP manual: Integers, Type juggling · Internal: `err-exceptions-to-result`

---

## Model States as Enums With Data, and Match Exhaustively

**Impact: HIGH (Replaces string constants and nullable fields with states the compiler checks, so a new case cannot be forgotten)**

## In PHP

```php
enum Status: string
{
    case Pending = 'pending';
    case Shipped = 'shipped';
}

class Order
{
    public Status $status;
    public ?string $trackingNumber = null;   // only meaningful when Shipped
}

$label = match ($order->status) {
    Status::Pending => 'Waiting',
    Status::Shipped => "Shipped ({$order->trackingNumber})",
};   // UnhandledMatchError at runtime if a case is missing
```

PHP's `match` "must be exhaustive", but a missing arm is found at runtime: "an `UnhandledMatchError` is thrown."

## What Changes

- **Variants can carry data**: the tracking number lives inside the `Shipped` variant, so a pending order cannot have one and a shipped order cannot lack one
- **`match` is checked at compile time**: "The arms' patterns must cover all possibilities." Adding a variant makes every `match` that misses it a compile error
- **Avoid a catch-all `_ =>`** on your own enums: it compiles today and silently swallows the variant added tomorrow
- **Backed enums**: a PHP backed enum stored as `'shipped'` maps to a Rust enum of unit variants with serde's `#[serde(rename_all = "snake_case")]` (in Laravel for Rust, also `#[derive(Enum)]` for a model column). An enum whose variants carry data, like the one below, serializes as an object (`{"shipped":{"tracking":".."}}`), so keep a separate unit enum for the stored status, or convert between the two
- **`if let` for one case**: `if let Status::Shipped { tracking } = &order.status { .. }`; it does not check the others

## Incorrect

```rust
// ❌ PHP shape: a status string plus a field that is only sometimes valid
pub struct Order {
    pub status: String,
    pub tracking_number: Option<String>,
}

pub fn label(order: &Order) -> String {
    match order.status.as_str() {
        "pending" => "Waiting".to_owned(),
        "shipped" => format!("Shipped ({})", order.tracking_number.clone().unwrap_or_default()),
        _ => "Unknown".to_owned(),
    }
}
```

A typo such as `"shiped"` compiles and shows "Unknown".

## Correct

```rust
// ✅ Each state carries exactly its own data; the match must cover them all
pub enum Status {
    Pending,
    Shipped { tracking: String },
    Cancelled { reason: String },
}

pub fn label(status: &Status) -> String {
    match status {
        Status::Pending => "Waiting".to_owned(),
        Status::Shipped { tracking } => format!("Shipped ({tracking})"),
        Status::Cancelled { reason } => format!("Cancelled: {reason}"),
    }
}
```

## Why

- **Impossible states cannot be built**: there is no "shipped without a tracking number"
- **New cases are found by the compiler**, not by an `UnhandledMatchError` in production

Reference: The Rust Programming Language, chapters 6.1 (Enums), 6.2 (match), 19 (Patterns) · PHP manual: Enumerations, match · Internal: `types-null-to-option`

---

## Replace throw and try/catch With Result and ?

**Impact: CRITICAL (Makes every failure visible in the signature, and stops errors being swallowed or turned into panics)**

## In PHP

```php
function chargeCard(PaymentGateway $gateway, int $cents): string
{
    if ($cents <= 0) {
        throw new InvalidArgumentException('Amount must be positive');
    }
    return $gateway->charge($cents);   // may throw too
}

try {
    $id = chargeCard($gateway, $cents);
} catch (InvalidArgumentException $e) {
    report($e);
} finally {
    $lock->release();
}
```

Exceptions travel up the stack invisibly. "`catch (Exception)`" misses `Error`, which is a separate branch under `Throwable`.

## What Changes

- **Errors are return values**: a function that can fail returns `Result<T, E>`. "Returning `Result` is a good default choice when you're defining a function that might fail"
- **`?` is the propagation PHP did implicitly**: on a `Result`, it returns the error early, converting it with `From`: "error values that have the `?` operator called on them go through the `from` function". in app code, `?` on a `Result` needs an enclosing function (or closure, or async block) that returns a `Result`, and `?` on an `Option` one that returns an `Option`; cross between them with `ok_or(..)?` or `.ok()?`
- **Add the error crate**: `cargo add thiserror` (the examples below use it); the derive is `#[derive(thiserror::Error)]`
- **`catch` becomes `match`, `if let Err(..)`, or a combinator**: `map_err` to convert, `unwrap_or_else` to recover, `inspect_err` to log and keep the error
- **Error types**: in app code, an enum of failures with `#[derive(thiserror::Error)]` (or the framework's error type, such as `laravel::Error`). "Error types should always implement the `std::error::Error` trait"
- **`finally` is `Drop`**: values are cleaned up when they go out of scope, including on early return through `?`, so a lock guard releases itself
- **Panics are not exceptions**: `panic!` is for bugs, not for errors you expect (`err-panic-unwrap-expect`)

## Incorrect

```rust
// ❌ PHP's throw ported as panic!: callers get no Result to handle, and in a Laravel for Rust handler the framework catches the unwinding panic and returns a 500
pub fn charge_card(cents: i64) -> String {
    if cents <= 0 {
        panic!("Amount must be positive");
    }
    format!("ch_{cents}")
}
```

## Correct

```rust
#[derive(Debug, thiserror::Error)]
pub enum ChargeError {
    #[error("amount must be positive, got {0}")]
    InvalidAmount(i64),
    #[error("the gateway declined the card")]
    Declined,
}

fn gateway_charge(cents: i64) -> Result<String, ChargeError> {
    if cents > 1_000_000 { Err(ChargeError::Declined) } else { Ok(format!("ch_{cents}")) }
}

// ✅ The failure is part of the signature; ? propagates the gateway's error
pub fn charge_card(cents: i64) -> Result<String, ChargeError> {
    if cents <= 0 {
        return Err(ChargeError::InvalidAmount(cents));
    }

    let id = gateway_charge(cents)?;

    Ok(id)
}

// ✅ try/catch becomes a match on the result
pub fn checkout(cents: i64) -> String {
    match charge_card(cents) {
        Ok(id) => format!("paid {id}"),
        Err(ChargeError::Declined) => "card declined".to_owned(),
        Err(error @ ChargeError::InvalidAmount(_)) => format!("failed: {error}"),
    }
}
```

## Why

- **Callers see what can fail**: the signature lists it, and `Result` is `#[must_use]`, so ignoring one is a compiler warning; callers handle it, pass it on with `?`, or discard it visibly with `let _ =`
- **Exhaustive handling**: matching on an error enum covers every case, like a `catch` list the compiler checks. Name each variant (no `Err(_)` catch-all), so a new variant is a compile error at every `match`

Reference: The Rust Programming Language, chapters 9.2 (Recoverable Errors with Result), 9.3 (To panic! or Not to panic!) · Rust API Guidelines C-GOOD-ERR · PHP manual: Errors and Exceptions · Internal: `err-panic-unwrap-expect`, `types-null-to-option`

---

## Keep unwrap, expect and panic for Bugs, Not for Input

**Impact: HIGH (Prevents request data, missing rows and API failures from crashing a handler with a 500)**

## In PHP

```php
$user = User::findOrFail($id);   // throws ModelNotFoundException -> 404
$port = (int) env('PORT');        // silently 0 if missing
```

## What Changes

- **`unwrap()` and `expect()` panic on `None` or `Err`**: a panic is not an exception to catch: `std::panic::catch_unwind` exists for boundaries such as a web framework, not for control flow, and with `panic = "abort"` the whole process stops. In a Laravel for Rust handler it becomes a `500` ("Laravel catches the panic, logs the file and line where it happened, and renders a 500 response")
- **When panicking is right**: "In situations such as examples, prototype code, and tests, it's more appropriate to write code that panics", and when a failure means a bug: a value the code itself guarantees, or a broken invariant
- **When it is not**: "when failure is expected, it's more appropriate to return a `Result`": user input, a row that may be missing, a network call, a file
- **Prefer `expect` with a reason over `unwrap`**: "In production-quality code, most Rustaceans choose `expect` rather than `unwrap` and give more context." Write the reason as what you expected: `.expect("the regex is a valid literal")`
- **Let clippy find them**: `clippy::unwrap_used` and `clippy::expect_used` are in the restriction group (off by default); turn them on with `cargo clippy -- -W clippy::unwrap_used -W clippy::expect_used` to list every call in the checked code
- **Indexing panics too**: `v[i]`, `map[key]` and string slicing all panic out of range; prefer `get`

## Incorrect

```rust
use std::collections::HashMap;

// ❌ unwrap on configuration: a missing or bad value is a crash
pub fn port(env: &HashMap<String, String>) -> u16 {
    env.get("PORT").unwrap().parse().unwrap()
}
```

## Correct

```rust
use std::collections::HashMap;

// ✅ Missing or invalid configuration is an error the caller can report
pub fn port(env: &HashMap<String, String>) -> Result<u16, String> {
    let raw = env.get("PORT").ok_or("PORT is not set")?;

    raw.parse().map_err(|_| format!("PORT is not a valid port number: {raw}"))
}

// ✅ expect for something the code itself guarantees
pub fn max_of(values: &[i32]) -> i32 {
    assert!(!values.is_empty(), "max_of needs at least one value");

    *values.iter().max().expect("checked non-empty above")
}
```

## Why

- **Input errors stay errors**: they become validation messages or `4xx` responses, not crashes
- **Panics point at bugs**: every remaining `expect` says why the author believed it could not fail

Reference: The Rust Programming Language, chapters 9.2, 9.3 · Clippy `unwrap_used`, `expect_used`, `indexing_slicing` · Laravel for Rust docs, `errors.md` (Panics) · Internal: `err-exceptions-to-result`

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

---

## Replace Magic Methods With Standard Traits

**Impact: MEDIUM (Gives types printing, comparison, defaults and conversions the way the rest of Rust expects)**

## In PHP

```php
final class Money
{
    public function __construct(public readonly int $cents = 0) {}

    public function __toString(): string { return sprintf('$%.2f', $this->cents / 100); }

    public static function fromDollars(float $d): self { return new self((int) round($d * 100)); }
}

echo new Money(1250);   // $12.50
$a == $b;               // compares properties
```

## What Changes

| PHP | Rust |
|---|---|
| `__toString` | `impl Display` (then `to_string()` and `format!("{m}")` work). `Display` "is for user-facing output, and so cannot be derived" |
| `var_dump`, `print_r` | `#[derive(Debug)]` and `{:?}` / `dbg!(..)` |
| `==` on objects | `#[derive(PartialEq)]` (and `Eq`, `Hash` to use as a map key) |
| Default constructor arguments | `#[derive(Default)]` or `impl Default`; `..Default::default()` |
| `clone $obj` | `#[derive(Clone)]` and `.clone()` |
| Named constructors (`fromDollars`) | `impl From<T>` for conversions that cannot fail, `TryFrom<T>` for ones that can, plus plain `fn new(..)` |
| `__get`, `__set`, `__call` | None: fields and methods are fixed at compile time |
| `JsonSerializable` | serde's `#[derive(Serialize)]` (an external crate) |

- **Derive what applies**: "The `derive` attribute generates code that will implement a trait with its own default implementation." The API Guidelines ask types to "eagerly implement all applicable, common traits"
- **`From` powers `?`**: an `impl From<GatewayError> for AppError` lets `?` convert errors automatically

## Incorrect

```rust
// ❌ A PHP-style to_string method instead of Display, and no derives
pub struct Money {
    pub cents: i64,
}

impl Money {
    pub fn to_string(&self) -> String {
        format!("${}.{:02}", self.cents / 100, self.cents % 100)
    }
}
```

`format!("{money}")` does not compile, and clippy warns (`inherent_to_string`).

## Correct

```rust
use std::fmt;

// ✅ Display for printing; derives for debug, comparison, cloning and a zero default
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Default)]
pub struct Money {
    pub cents: i64,
}

impl fmt::Display for Money {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let sign = if self.cents < 0 { "-" } else { "" };
        let cents = self.cents.unsigned_abs();
        write!(f, "{sign}${}.{:02}", cents / 100, cents % 100)
    }
}

impl From<i64> for Money {
    fn from(cents: i64) -> Self {
        Self { cents }
    }
}
```

`Money::from(1250).to_string()` is `"$12.50"`, `Money::from(-5)` is `"-$0.05"`, `Money::default()` is zero, and `a == b` compares the cents. (Splitting a negative value with `/` and `%` directly would print `$0.-5`: both keep the sign.)

## Why

- **Works with the ecosystem**: `format!`, `assert_eq!`, `HashMap` keys and `?` all rely on these traits
- **No magic**: every behaviour is a trait you can find with "go to implementation"

Reference: The Rust Programming Language, appendix C (Derivable Traits) · std `fmt::Display`, `From`, `TryFrom`, `Default` · Rust API Guidelines C-COMMON-TRAITS · PHP manual: Magic methods · Internal: `err-exceptions-to-result`

---

## Turn Collection Chains Into Iterator Chains

**Impact: HIGH (Avoids iterator chains that never run, collect calls that do not compile, and keys that PHP kept but Rust drops)**

## In PHP

```php
$names = collect($users)
    ->filter(fn ($u) => $u->active)
    ->map(fn ($u) => mb_strtoupper($u->name))
    ->values()
    ->all();

collect([1, 2, 3, 4])->filter(fn ($n) => $n > 2)->all();   // [2 => 3, 3 => 4]: keys are kept
```

Laravel's docs: "In general, collections are immutable, meaning every Collection method returns an entirely new Collection instance" (a few, such as `push`, `put` and `transform`, change the collection itself). Each step runs eagerly. `filter`, `sortBy` and `unique` keep the original keys; `values()` resets them.

## What Changes

- **Iterators are lazy**: "iterators are lazy, meaning they have no effect until you call methods that consume the iterator." A chain ending in `.map(..)` does nothing, and the compiler warns: "iterators are lazy and do nothing unless consumed". Its suggestion, `let _ = ...`, only silences the warning: the chain still never runs. Laravel's `LazyCollection` is the closer PHP model
- **`collect()` needs a target type**: `let names: Vec<String> = ..collect();` or `.collect::<Vec<_>>()`. Without one: `error[E0283]: type annotations needed`
- **No keys to keep**: a `Vec` has positions, not keys, so `filter` simply drops items; there is no `values()` step and no JSON object surprise
- **`iter()`, `iter_mut()`, `into_iter()`**: borrow, borrow mutably, or consume the collection
- **Common methods**:

| Laravel | Rust |
|---|---|
| `map`, `filter`, `reject` | `map`, `filter`, `filter(\|x\| !..)` |
| `filter()` with no callback (drops `null`, `''`, `'0'`, `0`, `[]`) | No equivalent: Rust has no truthiness. Say which values to drop: `filter(\|s\| !s.is_empty())`, `flatten()` for `Option` items |
| `pluck('name')` | `map(\|u\| u.name.clone())` |
| `first(fn)`, `firstWhere` | `find(\|x\| ..)` (returns `Option`). `firstWhere('id', '1')` compares loosely, so it also matches `'01'`; Rust's `==` is strict, so normalise the values if the PHP code relied on that |
| `contains(fn)`, `every(fn)` | `any`, `all` |
| `sum`, `count`, `isEmpty` | `sum::<i64>()`, `count()`; `is_empty()` on the `Vec` or slice, `next().is_none()` on an iterator |
| `reduce` | `fold(init, \|acc, x\| ..)` |
| `flatMap`, `chunk(3)` | `flat_map` (for list results), `slice.chunks(3)` |
| `each` | a `for` loop (allows `break` and `?`) |
| `implode(', ')` | `collect::<Vec<_>>().join(", ")` |
| `keyBy('id')` | `map(\|u\| (u.id, u)).collect::<HashMap<_, _>>()` (last duplicate wins, as in Laravel, but Laravel keeps the first-seen key order and a `HashMap`'s order is unspecified: use the `indexmap` crate for that order, or a `BTreeMap` for sorted keys) |
| `partition` | `partition(\|x\| ..)` into two collections |

- **Collecting results**: `.map(|s| s.parse::<i64>()).collect::<Result<Vec<_>, _>>()` returns the first error; `.filter_map(|s| s.parse::<i64>().ok())` skips bad items

## Incorrect

```rust
pub struct User {
    pub name: String,
    pub active: bool,
}

// ❌ Laravel's eager each() habit: this map never runs
pub fn mark_seen(users: &[User], seen: &mut Vec<String>) {
    users.iter().map(|u| seen.push(u.name.clone()));
}
```

## Correct

```rust
pub struct User {
    pub name: String,
    pub active: bool,
}

// ✅ A consumed chain, with the target type named
pub fn active_names(users: &[User]) -> Vec<String> {
    users.iter().filter(|u| u.active).map(|u| u.name.to_uppercase()).collect()
}

// ✅ Side effects in a for loop
pub fn mark_seen(users: &[User], seen: &mut Vec<String>) {
    for user in users {
        seen.push(user.name.clone());
    }
}
```

## Why

- **Nothing runs by accident, or fails to run**: a consumed chain is explicit about when work happens
- **One pass**: lazy adapters fuse into a single loop, with no intermediate collections

Reference: The Rust Programming Language, chapter 13.2 (Processing a Series of Items with Iterators) · std `Iterator` · Laravel 13 docs: Collections · Internal: `coll-group-sort-unique`, `types-arrays-to-structs-and-maps`

---

## Group, Sort and Deduplicate Without Laravel's Helpers

**Impact: MEDIUM (Avoids dedup that only removes neighbours, sorts that do not compile on floats, and groups in an unexpected order)**

## In PHP

```php
collect($orders)->groupBy('status');          // groups in first-seen order: ['paid' => [...], 'open' => [...]]
collect($users)->sortBy('age')->values();     // a sorted copy
collect([1, 1, 2, 1])->unique()->values();    // [1, 2]
collect(['01', '1'])->unique()->values();     // ['01']: loose comparison; uniqueStrict() keeps both
collect($prices)->max();                       // works on floats
```

## What Changes

- **No `group_by` on iterators**: build a map with the entry API. Laravel keeps groups in first-seen order; a `BTreeMap` sorts them by key (like `groupBy(..)->sortKeys()`), and a `HashMap`'s order is unspecified. For first-seen order, collect the keys in a `Vec` as you go, or use the `indexmap` crate. `slice::chunk_by` exists, but it only groups **neighbouring** equal items
- **Derived `Ord` on an enum sorts by discriminant, which is declaration order unless you set values**, not by name: a `BTreeMap<Status, _>` with `Paid, Open` declared in that order lists `Paid` first, while `sortKeys()` on the strings gives `open, paid`. Key by the string (`status.as_str()`) when the PHP code sorted names. The `BTreeMap<&str, _>` below matches `sortKeys()` for names such as `paid` and `open`. Numeric-looking keys differ: PHP turns the key `"2"` into the integer `2` but keeps `"010"` a string, so on Laravel 13 statuses `"010"`, `"2"`, `"10"` sort as `2, "010", 10`, while string keys sort byte by byte (`"010"`, `"10"`, `"2"`) and parsing them all as integers merges `"010"` with `"10"`. Port such keys with a key type and comparison written for them
- **Sorting is in place**: `v.sort_by_key(|u| u.age)` sorts the `Vec` itself and returns `()`; it is stable. Descending: `sort_by_key(|u| std::cmp::Reverse(u.age))`. Several keys: `sort_by(|a, b| a.x.cmp(&b.x).then_with(|| a.y.cmp(&b.y)))`
- **Floats do not sort with `sort()`**: `f64` has no total order (`the trait bound f64: Ord is not satisfied`); use `sort_by(|a, b| a.total_cmp(b))`, and `max_by(|a, b| a.total_cmp(b))` for the maximum
- **`dedup()` is not `unique()`**: it removes only **consecutive** duplicates: `[1, 1, 2, 1]` becomes `[1, 2, 1]`. Sort first, or keep the first of each with a `HashSet`
- **Rust equality is strict**: a `HashSet` matches `uniqueStrict()`. Laravel's `unique()` compares loosely, so `'01'` and `'1'` count as one; normalise the values first if the PHP code relied on that
- **Ties**: `max_by_key` returns the last of equal maxima; `min_by_key` returns the first

## Incorrect

```rust
// ❌ PHP's unique() ported as dedup(): only neighbours are removed
pub fn unique_tags(mut tags: Vec<String>) -> Vec<String> {
    tags.dedup();
    tags
}
```

`["php", "rust", "php"]` stays `["php", "rust", "php"]`.

## Correct

```rust
use std::collections::{BTreeMap, HashSet};

// ✅ Keep the first of each, in the original order (like uniqueStrict()->values())
pub fn unique_tags(tags: Vec<String>) -> Vec<String> {
    let mut seen = HashSet::new();
    tags.into_iter().filter(|t| seen.insert(t.clone())).collect()
}

pub struct Order {
    pub status: String,
    pub cents: i64,
}

// ✅ groupBy('status')->sortKeys() for named statuses (paid, open): groups sorted by key
pub fn by_status(orders: &[Order]) -> BTreeMap<&str, Vec<&Order>> {
    let mut groups: BTreeMap<&str, Vec<&Order>> = BTreeMap::new();
    for order in orders {
        groups.entry(order.status.as_str()).or_default().push(order);
    }
    groups
}
```

## Why

- **Results you can predict**: the order and the equality rule are chosen in the code, not left to `dedup` or a `HashMap`
- **Explicit cost**: an in-place sort and one map build, instead of hidden copies

Reference: std `slice::sort_by_key`, `slice::dedup`, `slice::chunk_by`, `f64::total_cmp`, `BTreeMap::entry` · Laravel 13 docs: Collections · Internal: `coll-collection-to-iterators`, `types-arrays-to-structs-and-maps`

---

## Await Every Future, and Never Block Inside async Code

**Impact: HIGH (Avoids work that silently never runs, and one slow call stalling every request on the thread)**

## In PHP

```php
$response = Http::get($url);   // the call runs here, and the line waits
sleep(1);                       // pauses this request only
```

PHP code is synchronous: each request has its own process or worker, so a slow call only slows that request.

## What Changes

- **An `async fn` call returns a future that does nothing yet**: "futures in Rust are lazy: they don't do anything until you ask them to with the `await` keyword." Forgetting `.await` means the work never happens; the compiler warns "futures do nothing unless you `.await` or poll them", and `let _ = ..` silences that warning without running anything
- **A runtime drives futures**: "Most languages that support async bundle a runtime, but Rust does not." A web framework (Laravel for Rust uses Tokio) provides it; your handlers are `async fn`
- **Many requests share a few threads**: "Everything between await points is synchronous ... that future will block any other futures from making progress." So `std::thread::sleep`, `std::fs`, and CPU-heavy work inside an `async fn` stall other requests. Use the async versions (`tokio::time::sleep`, which needs Tokio's `time` feature; `tokio::fs`) or move the work to a blocking thread (`tokio::task::spawn_blocking`, or `laravel::task::spawn_blocking` in Laravel for Rust)
- **Concurrency is explicit**: two awaited calls in a row run one after the other; to run them together, join them (`tokio::join!`, or `laravel::task::try_join!`). Laravel for Rust's `laravel::task` also has `map` (a list of items with a concurrency limit), `timeout` and `select!`
- **A spawned task is not a queue job**: `tokio::spawn` starts the work without `.await`, and dropping its `JoinHandle` detaches it, but the task lives only in this process: a restart or deploy can drop it unfinished, and nothing retries it. Work that must happen (a receipt, a webhook) goes on a queue, as in Laravel PHP (`laravel-php-to-rust`, rule `async-jobs-and-queues`)

## Incorrect

```rust
use std::time::Duration;

async fn send_receipt(order_id: i64) -> String {
    format!("receipt {order_id}")
}

// ❌ The receipt future is created and dropped; and the sleep blocks the runtime thread
pub async fn finish_order(order_id: i64) {
    send_receipt(order_id);
    std::thread::sleep(Duration::from_millis(50));
}
```

## Correct

```rust
use std::time::Duration;

async fn send_receipt(order_id: i64) -> String {
    format!("receipt {order_id}")
}

async fn update_stock(order_id: i64) -> i64 {
    order_id
}

// ✅ Await the work; wait without blocking; run independent calls together
pub async fn finish_order(order_id: i64) -> (String, i64) {
    tokio::time::sleep(Duration::from_millis(50)).await;

    tokio::join!(send_receipt(order_id), update_stock(order_id))
}
```

## Why

- **Work that is written runs**: every future is awaited, deliberately spawned, or queued when it must survive a restart
- **One slow request stays one slow request**: blocking work moves off the threads that serve everyone

Reference: The Rust Programming Language, chapter 17 (Async and Await) · std `Future` · Tokio docs (`time::sleep`, `join!`, `spawn_blocking`) · Internal: `async-shared-state`, `mind-long-running-process`

---

## Share State With Arc, Atomics and the Right Mutex

**Impact: HIGH (Avoids data races the compiler rejects, deadlocks, and std Mutex guards held across await)**

## In PHP

```php
Cache::increment('page_views');                         // shared state lives outside PHP
Cache::lock('report', 10)->get(fn () => buildReport());
```

Under PHP-FPM, each request starts with fresh memory, so shared state goes through Redis, the database or the cache.

## What Changes

- **Memory can be shared**: a Rust server shares memory between requests and threads, so the compiler checks how. `Send`: a value's "ownership ... can be transferred between threads"; `Sync`: it is "safe ... to be referenced from multiple threads"
- **The tools**:

| Need | Rust |
|---|---|
| Share read-only data between tasks | `Arc<T>` ("like `Rc<T>` ... safe to use in concurrent situations") |
| A shared counter | `AtomicU64` (no lock) |
| A shared value that changes | `Arc<Mutex<T>>` or `Arc<RwLock<T>>` |
| Single-threaded sharing | `Rc<T>` and `RefCell<T>` ("only for use in single-threaded scenarios") |

- **Do not hold a std `Mutex` guard across `.await`**: clippy's `await_holding_lock` (warn by default) flags it, because the std mutex is "not designed to operate in an async context across await points". Drop the guard before awaiting, or use `tokio::sync::Mutex` when the lock must be held across an await
- **Shared state is still per process**: two servers or a web process and a queue worker do not share memory. State every instance must see still belongs in the database, Redis or a shared cache, as in PHP
- **`Arc<Mutex<T>>` everywhere is the clone-everything of concurrency**: keep shared state small, and prefer passing owned data

## Incorrect

```rust
use std::sync::{Arc, Mutex};

async fn fetch_price(_id: i64) -> i64 {
    1250
}

// ❌ The std Mutex guard is held while awaiting: clippy::await_holding_lock
pub async fn refresh(prices: Arc<Mutex<Vec<i64>>>, id: i64) {
    let mut guard = prices.lock().expect("prices lock");
    let price = fetch_price(id).await;
    guard.push(price);
}
```

## Correct

```rust
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex};

async fn fetch_price(_id: i64) -> i64 {
    1250
}

// ✅ Await first, then lock briefly
pub async fn refresh(prices: Arc<Mutex<Vec<i64>>>, id: i64) {
    let price = fetch_price(id).await;

    prices.lock().expect("prices lock").push(price);
}

// ✅ A counter needs no lock
pub fn record_view(views: &AtomicU64) -> u64 {
    views.fetch_add(1, Ordering::Relaxed).wrapping_add(1)
}
```

## Why

- **No data races**: the compiler refuses to share non-`Sync` data between threads
- **No stalled runtime**: a lock held across an await can block other tasks that need it

Reference: The Rust Programming Language, chapters 15.4 (Rc), 15.5 (RefCell), 16.3 (Shared-State Concurrency), 16.4 (Send and Sync) · Clippy `await_holding_lock` · Internal: `mind-long-running-process`, `async-futures-await`

---

## Replace Namespaces and PSR-4 With the Module Tree

**Impact: MEDIUM (Avoids files that are never compiled, and items that are private by default)**

## In PHP

```php
// app/Services/Billing/Invoice.php, found by Composer's PSR-4 autoloader
namespace App\Services\Billing;

class Invoice { public function total(): int { return 0; } }

// elsewhere
use App\Services\Billing\Invoice;
```

Composer generates `vendor/autoload.php`, and any class in a mapped folder is found when first used.

## What Changes

- **No autoloading**: apart from the targets Cargo finds itself (`src/lib.rs`, `src/main.rs`, `src/bin/`, `tests/`, `examples/`, `benches/`) and those declared in `Cargo.toml` (`[lib]`, `[[bin]]`, `[[test]]`, `[[example]]`, `[[bench]]` with a `path`), the build script (`build.rs`), and files pasted in with the `include!` macro, a file is compiled only when a parent module declares it: `mod billing;` in `src/lib.rs` loads `src/billing.rs` or `src/billing/mod.rs`. "`mod` is not an “include” operation", and "you only need to load a file using a `mod` declaration once in your module tree". A file that no `mod` declares and nothing else above pulls in is ignored without a warning
- **Private by default**: "code within a module is private by default." Mark items `pub` to use them outside the module. A `pub struct` still has private fields unless each is `pub`; a `pub enum` makes all its variants public
- **Paths**: `crate::billing::Invoice` is absolute (like a fully qualified class name); `self::` and `super::` are relative. `use` creates a shortcut, but only "for the particular scope in which the `use` occurs"
- **No one-class-per-file rule**: a module may hold several types; split by responsibility, not by count. Frameworks have their own layout (Laravel for Rust: `src/http/handlers/`, `src/models/`)

## Incorrect

```rust
// src/lib.rs
// ❌ PSR-4 habit: src/billing.rs exists, but there is no `mod billing;` here, so it is never compiled
pub mod models {
    pub struct Invoice {
        total_cents: i64,
    }
}

// error[E0451]: field `total_cents` of struct `Invoice` is private
// pub fn make() -> models::Invoice { models::Invoice { total_cents: 1250 } }
```

`Invoice` is public but `total_cents` is private, so code outside `models` cannot build an `Invoice` or read the total. Tested with rustc 1.100: the commented line fails with E0451.

## Correct

```rust
// src/lib.rs
// ✅ Declare every module; make what other modules use pub
pub mod billing {
    pub struct Invoice {
        pub total_cents: i64,
    }

    impl Invoice {
        pub fn total(&self) -> i64 {
            self.total_cents
        }
    }
}

pub fn invoice_total() -> i64 {
    let invoice = crate::billing::Invoice { total_cents: 1250 };
    invoice.total()
}
```

In a real project the module lives in its own file: `pub mod billing;` in `src/lib.rs`, and the contents in `src/billing.rs`.

## Why

- **Nothing is half-included**: the module tree is exactly what compiles
- **Visibility is a design decision**: private by default keeps the API of each module small

Reference: The Rust Programming Language, chapter 7 (Managing Growing Projects with Packages, Crates, and Modules) · Composer docs: Autoloading · Internal: `mod-composer-to-cargo`

---

## Translate Composer to Cargo

**Impact: MEDIUM (Avoids unlocked builds, missing features, and dependencies that pull in more than the app needs)**

## In PHP

```bash
composer require guzzlehttp/guzzle      # adds to composer.json, updates composer.lock
composer install                        # installs the exact versions in composer.lock
composer update                         # moves to newer allowed versions
composer dump-autoload
```

Composer's docs: "Commit your `composer.lock` file to version control".

## What Changes

| Composer | Cargo |
|---|---|
| `composer.json` | `Cargo.toml` |
| `composer.lock` | `Cargo.lock` ("keeps track of the exact versions of dependencies"; new projects track it in version control by default) |
| `composer require pkg` | `cargo add pkg` (`cargo add serde --features derive`) |
| `composer install` | `cargo build --locked` (fetches and compiles; `--locked` fails instead of changing `Cargo.lock`, as CI should) |
| `composer update` | `cargo update` |
| `require-dev` | `[dev-dependencies]` (only for tests, examples, benches) |
| `scripts` | Not built in; use the framework CLI or a task runner |
| `dump-autoload` | Not needed: the module tree is the autoloader |
| Packagist | crates.io |

- **Version requirements**: `serde = "1"` means `^1` (compatible updates), as in Composer
- **Features**: optional parts of a crate are turned on per dependency: `tokio = { version = "1", features = ["macros", "rt-multi-thread"] }`. Features "provide a mechanism to express conditional compilation and optional dependencies", and "should be additive". A missing feature shows up as an item that does not exist (an unresolved import or macro)
- **Everything compiles from source**: the first build is slow and the `target/` folder grows large; later builds reuse it
- **Edition**: `edition = "2024"` in `Cargo.toml` selects the language edition (the latest)

## Incorrect

```toml
# Cargo.toml
# ❌ A Composer-style wildcard, and tokio without the features the code uses
[dependencies]
serde = "*"
tokio = "1"
```

`serde = "*"` accepts any version. Tested with Cargo 1.100: `#[tokio::main]` fails with "cannot find `main` in `tokio`" and "`main` function is not allowed to be `async`", because the `macros` and `rt-multi-thread` features are not enabled.

## Correct

```toml
# Cargo.toml (excerpt)
# ✅ Compatible-version requirements, and the features the code uses
[package]
edition = "2024"

[dependencies]
serde = { version = "1", features = ["derive"] }
tokio = { version = "1", features = ["macros", "rt-multi-thread", "time"] }

[dev-dependencies]
pretty_assertions = "1"
```

## Why

- **Reproducible builds**: the lock file pins every version, as `composer.lock` does
- **No surprises from missing features**: the manifest names what the code needs. (A crate's default features, and features other dependencies turn on, are enabled too: Cargo unifies features across the build)

Reference: The Rust Programming Language, chapters 1.3 (Hello, Cargo!), 14 (More about Cargo and crates.io) · The Cargo Book: Features, `cargo add`, FAQ · Composer docs: Basic usage · Internal: `mod-namespaces-to-modules`

---

## Replace PHPStan and Pint With cargo check, clippy and fmt

**Impact: MEDIUM (Gives a Rust project the same static analysis and formatting gates a Laravel project has)**

## In PHP

```bash
./vendor/bin/pint            # formatting
./vendor/bin/phpstan analyse --level=8   # static analysis
./vendor/bin/pest            # tests
```

## What Changes

| PHP tool | Rust |
|---|---|
| `php -l`, PHPStan's type checks | `cargo check` (the compiler: "much faster than `cargo build`") |
| PHPStan rules, Rector suggestions | `cargo clippy` (lints in groups: correctness and suspicious deny or warn, style and complexity warn; pedantic, restriction and nursery are off) |
| Pint | `cargo fmt` ("should only change the code style"), configured in `rustfmt.toml` |
| `@phpstan-ignore` | `#[allow(clippy::lint_name)]` on the item, ideally with a reason; or `#[expect(..)]`, which warns when the lint no longer fires |
| PHPStan level | Opt-in clippy groups or single lints in `Cargo.toml`'s `[lints.clippy]` |

- **Lints worth turning on for code written by PHP developers**: `unwrap_used` and `expect_used` (restriction), `indexing_slicing` and `string_slice` (restriction), `cast_possible_truncation` (pedantic). Nursery lints such as `redundant_clone` and `needless_collect` are not run by default either
- **In CI**: `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test`

## Incorrect

```rust
// ❌ unwrap_used is on in Cargo.toml, and this silences it for the whole crate,
// the way a broad ignoreErrors entry in phpstan.neon hides every future finding
#![allow(clippy::unwrap_used)]

pub fn first_char(s: &str) -> char {
    s.chars().next().unwrap()
}
```

## Correct

```rust
// ✅ Fix what the lint found; allow narrowly, with a reason, when the code is right
pub fn first_char(s: &str) -> Option<char> {
    s.chars().next()
}

pub fn percent(part: u64, whole: u64) -> Option<u8> {
    if whole == 0 || part > whole {
        return None;
    }

    let value = u128::from(part) * 100 / u128::from(whole);

    #[allow(clippy::cast_possible_truncation, reason = "part <= whole, so value is 0..=100")]
    Some(value as u8)
}
```

```toml
# Cargo.toml: opt-in lints for the whole package
[lints.clippy]
unwrap_used = "warn"
indexing_slicing = "warn"
```

## Why

- **The same gates as a Laravel repo**: format, analyse, test
- **Narrow exceptions**: an `allow` on one item, with a reason, is reviewable; a crate-wide one hides every future finding

Reference: The Rust Programming Language, appendix D (Useful Development Tools) · The Clippy Book (lint groups, configuration) · The Cargo Book (`[lints]`) · Internal: `mind-compiler-errors`, `err-panic-unwrap-expect`

---

## Write Unit, Integration and Doc Tests the Rust Way

**Impact: MEDIUM (Avoids test files that never run and logic that tests cannot reach)**

## In PHP

```php
// tests/Unit/MoneyTest.php
it('formats cents', function () {
    expect(Money::format(1250))->toBe('$12.50');
});
```

PHPUnit and Pest run the test suites in `phpunit.xml`; in a Laravel app, every `*Test.php` under `tests/Unit` and `tests/Feature`, in any subfolder.

## What Changes

- **Unit tests live beside the code**: a `#[cfg(test)] mod tests` at the bottom of the file, which "tells Rust to compile and run the test code only when you run cargo test". They can test private functions
- **Integration tests are top-level files in `tests/`**: "Each file in the tests directory is a separate crate." "Files in subdirectories of the tests directory don't get compiled as separate crates", so `tests/unit/money.rs` never runs on its own; use `tests/money.rs` (or `tests/money/main.rs`), `tests/common/mod.rs` for shared helpers, or declare a custom path with `[[test]]` in `Cargo.toml`
- **Integration tests that call your code need a library**: they import your crate like any other user, so logic must be in `src/lib.rs` (not only `src/main.rs`): "Only library crates expose functions". (A binary can still be tested by running it, through the `CARGO_BIN_EXE_<name>` path Cargo provides.) In a Laravel for Rust app the library is always named `app`, so tests write `use app::models::User;`
- **Doc tests**: code blocks in `///` comments run with `cargo test` ("Running cargo test will run the code examples in your documentation as tests!"). Like integration tests, they use the crate by its name (`my_app` below stands for your library crate name: the package name with `-` written as `_`, unless `[lib] name` sets another, as Laravel for Rust's `app` does)
- **Assertions**: `assert_eq!(left, right)`, `assert!(cond)`, `#[should_panic]`, and tests that return `Result` so `?` works
- **Filtering**: `cargo test money` runs tests whose names contain `money`. Tests run in parallel by default
- **Framework tests**: Laravel for Rust adds `#[laravel::test]` for HTTP and database tests (see `laravel-php-to-rust`, rule `test-pest-to-laravel-test`)

## Incorrect

```rust
// ❌ A test with no #[test] attribute and no cfg(test) module: it is an ordinary dead function
pub fn format_cents(cents: i64) -> String {
    format!("${}.{:02}", cents / 100, cents % 100)
}

pub fn formats_cents() {
    assert_eq!(format_cents(1250), "$12.50");
}
```

## Correct

```rust
/// Formats cents as dollars.
///
/// ```
/// assert_eq!(my_app::format_cents(1250), "$12.50");
/// ```
pub fn format_cents(cents: i64) -> String {
    let sign = if cents < 0 { "-" } else { "" };
    let abs = cents.unsigned_abs();
    format!("{sign}${}.{:02}", abs / 100, abs % 100)
}

// ✅ Unit tests in the same file, compiled only for cargo test
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn formats_cents() {
        assert_eq!(format_cents(1250), "$12.50");
        assert_eq!(format_cents(-5), "-$0.05");
        assert_eq!(format_cents(i64::MIN), "-$92233720368547758.08");
    }

    #[test]
    fn formats_whole_dollars() -> Result<(), String> {
        let formatted = format_cents(500);
        if formatted == "$5.00" { Ok(()) } else { Err(formatted) }
    }
}
```

## Why

- **Every test runs**: unit tests compile with the module, and integration tests sit where Cargo looks
- **Examples stay true**: a doc test fails when the code no longer does what its assertions show; edge cases (negative amounts, `i64::MIN`) need their own assertions

Reference: The Rust Programming Language, chapter 11 (Writing Automated Tests), 14.2 (Documentation comments as tests) · Internal: `mod-namespaces-to-modules`
