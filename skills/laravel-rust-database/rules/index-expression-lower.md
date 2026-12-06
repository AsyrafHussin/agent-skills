---
title: Index lower(email) for Case-Insensitive Lookups and Uniqueness
impact: HIGH
impactDescription: Prevents duplicate accounts that differ only in letter case, and login lookups that scan the users table
tags: laravel-rust, rust, postgresql, indexes, expression-index, unique, email
---

## Index lower(email) for Case-Insensitive Lookups and Uniqueness

**Impact: HIGH (Prevents duplicate accounts that differ only in letter case, and login lookups that scan the users table)**

## Why It Matters

- **`unique()` is case-sensitive here**: with the starter's `varchar` column and the database's default collation, `table.string("email").unique()` accepted `Taylor@Example.com` and `taylor@example.com` as two users
- **`like` is no fix**: on PostgreSQL, `like`, `starts_with`, `contains` and `ends_with` compile to `ilike` ("`like` | `like`, or `ilike` on PostgreSQL"), which the plain unique index on `email` did not serve in the test (a `Seq Scan`), and `like(..)` treats `%` (any run of characters) and `_` (one character) in the input as wildcards
- **An expression index serves an expression query**: a unique index on `lower(email)` rejects the second spelling (the stored value keeps its case), and a filter written as the same expression, `lower(email) = lower({email})` with `db::raw!` (which binds the value), uses it. The schema builder indexes columns only, so create it with SQL in the migration
- **On a table that already holds data, build online**: a plain `CREATE INDEX` blocks writes to the table until it finishes, so build in a migration that takes `&AnyConnection` (`data-indexes-and-migrations` in `laravel-rust-best-practices`). If a run fails partway, it can leave an invalid index; `schema-online-index-retries` shows how to clear it and rerun
- **Or normalize on write**: lowercasing emails before every insert and lookup works too, if every path does it; the index enforces it for paths that forget
- **Tested on laravel-rust 0.2.0 on PostgreSQL 18** (50,000 users, after `ANALYZE`): with the starter's `users_email_unique` only, inserting `Taylor@Example.com` after `taylor@example.com` succeeded, and the `like` lookup below was a `Seq Scan` that removed 50,000 rows by filter. With `users_email_lower_unique`, the second insert failed with `duplicate key value violates unique constraint "users_email_lower_unique"` and `db::is_unique_violation` returned `true`, and the Correct lookup was an `Index Scan` on `users_email_lower_unique` that found the user from three spellings

## Incorrect

```rust
use crate::models::User;

// ❌ ilike on PostgreSQL: the email index is not used, and `%` (any run of characters) or `_`
// (any one character) in the input act as wildcards
pub async fn find_by_email(email: &str) -> laravel::Result<Option<User>> {
    User::query().filter(User::email.like(email)).first().await
}
```

## Correct

```rust
use laravel::db::AnyConnection;

// ✅ One account per address in any letter case; built online.
// Merge or fix accounts whose emails differ only in case first, or the build fails.
pub async fn migrate(connection: &AnyConnection) -> laravel::Result<()> {
    connection
        .query("CREATE UNIQUE INDEX CONCURRENTLY users_email_lower_unique ON users (lower(email))")
        .statement()
        .await?;

    Ok(())
}
```

```rust
use laravel::db;

use crate::models::User;

// ✅ The same expression as the index, with the value bound
pub async fn find_by_email(email: &str) -> laravel::Result<Option<User>> {
    User::query().filter(db::raw!("lower(email) = lower({email})")).first().await
}
```

## Why

- **The database enforces the rule**, so a sign-up form, an import and an admin tool cannot create the duplicate between them
- **Login and password-reset lookups can use the index** as the users table grows (an `Index Scan` in the test; the planner still chooses per query)

Reference: `<docs>/queries.md` (Comparing columns and values, Raw expressions) · `<docs>/migrations.md` (Supporting several databases) · `<docs>/database.md` (Handling errors) · Internal: `index-trigram-for-contains`
