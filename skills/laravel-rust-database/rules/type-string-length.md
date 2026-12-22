---
title: Validate String Lengths to Match the Column, or Use text
impact: MEDIUM
impactDescription: Prevents a too-long value from turning a form submission into a 500
tags: laravel-rust, rust, postgresql, varchar, text, validation, column-types
---

## Validate String Lengths to Match the Column, or Use text

**Impact: MEDIUM (Prevents a too-long value from turning a form submission into a 500)**

## Why It Matters

- **`string` has a limit**: "`char`, `string` | Text of up to 255 characters. Set another length with `.length(n)`". On PostgreSQL it is `varchar(255)`, and an ordinary insert of the 300-character test value was rejected
- **The database error is a `500`**: "Query failures return standard `laravel::Error` values, so propagating them with `?` from a handler produces a `500` response". Validate the length first, so the user gets a validation error instead
- **Keep the two numbers together**: the input struct's `max_length` should not exceed the column's length. `max_length` counts characters (the validation crate compares `chars().count()`). For free text with no natural limit (bios, comments, notes), use `text`, which has no declared length (PostgreSQL still limits the size of one value), and still cap input length in validation. Length is not the only check: PostgreSQL rejected a value containing a NUL character in both column types, so the Correct struct refuses it with `not_regex(r"\x00")`
- **Native enum columns take plain strings (since 0.3.0)**: "Native PostgreSQL `ENUM` columns bind and cursor-paginate from Rust string and `#[derive(Enum)]` values without manual casts". The other side of that change: "raw SQL expressions that give no type hint for those parameters, such as `concat('%', $1, '%')` or `($1 IS NULL OR status = $2)`, need an explicit cast like `$1::text`". In a test, a `&str` matched a row of an `ENUM` column through `db::query!` and through a builder `eq` with no cast, and `concat('%', {search}, '%')` failed with `could not determine data type of parameter $1` until written `{search}::text` (asserted)
- **Tested on laravel-rust 0.5.0 on PostgreSQL 18**: a 300-character title in a `string` column failed with `value too long for type character varying(255)`; the same title went into a `text` column. A JSON handler that took `Valid<NewPost>` and created the post answered a 300-character title with `500` using the Incorrect struct, and `422` using the Correct one. A value containing a NUL character failed in both a `text` and a `varchar` column (observed error `invalid byte sequence for encoding "UTF8": 0x00`), and the Correct struct answered a title containing NUL with `422`

## Incorrect

```rust
use laravel::prelude::*;

// ❌ No length rule: a 300-character title reaches the varchar(255) column and fails as a 500
#[laravel::input]
#[validate(authenticated)]
pub struct NewPost {
    #[validate(required)]
    pub title: String,
}
```

## Correct

```rust
use laravel::prelude::*;

// ✅ The rule matches the column (string("title") is varchar(255)), and NUL is refused,
// which PostgreSQL rejects in any text value
#[laravel::input]
#[validate(authenticated)]
pub struct NewPost {
    #[validate(required, max_length(255), not_regex(r"\x00"))]
    pub title: String,
}
```

## Why

- **Bad input is a validation error** (a `422` from the tested JSON endpoint), not a server error in your logs
- **The schema and the rules agree**, so neither surprises the other

Reference: `<docs>/schema.md` (Column types) · `<docs>/database.md` (Handling errors, Running queries) · `<docs>/upgrade.md` (v0.3.0) · `<docs>/validation.md` · Internal: `schema-table-rewrites`
