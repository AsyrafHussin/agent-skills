---
title: Translate Composer to Cargo
impact: MEDIUM
impactDescription: Avoids unlocked builds, missing features, and dependencies that pull in more than the app needs
tags: rust, php, laravel, cargo, composer, dependencies, features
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
