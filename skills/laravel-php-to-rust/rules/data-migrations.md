---
title: Write Forward-Only Migrations That the Build Can See
impact: HIGH
impactDescription: Avoids relying on rollbacks that do not exist, and migrations the binary never includes
tags: laravel-rust, laravel-php, porting, migrations, schema, database
---

## Write Forward-Only Migrations That the Build Can See

**Impact: HIGH (Avoids relying on rollbacks that do not exist, and migrations the binary never includes)**

## In Laravel PHP

```php
return new class extends Migration {
    public function up(): void
    {
        Schema::create('posts', function (Blueprint $table) {
            $table->id();
            $table->foreignId('user_id')->constrained()->cascadeOnDelete();
            $table->string('title');
            $table->softDeletes();
            $table->timestamps();
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('posts');
    }
};
```

## What Changes

- **Forward-only**: "there is no `down` function or rollback command". A migration that already ran in a shared environment is never edited or renamed; write a new one. Locally, `laravel migrate:fresh` rebuilds from scratch
- **A function, not a class**: `pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()>`, run inside a transaction. Take `&Connection` instead for statements that cannot run in one (a concurrent PostgreSQL index). Before 0.3 these were `AnyTransaction` and `AnyConnection`; the upgrade guide lists the renames
- **Compiled into the binary**: `laravel::db::migrations!(fn migrations = "database/migrations");` in `src/app.rs` embeds the folder at compile time and defines a `migrations()` function, passed to `.with_migrations(migrations())`. (Before 0.2 it was an expression, `with_migrations(laravel::db::migrations!("database/migrations"))`; the app's `upgrading-laravel-rust` skill walks through that change.) "Subdirectories are not scanned", and the app's `build.rs` must keep `cargo::rerun-if-changed=database/migrations` so new files are picked up
- **Commands**: `laravel make:migration create_posts_table`, `laravel migrate`, `migrate:status`, `migrate:fresh --seed`
- **The schema builder is close to PHP's**, with Rust names: `foreign_id(..).constrained().cascade_on_delete()`, `soft_deletes()`, `timestamps()`, `enumeration`, `date_time`. On MySQL, InnoDB creates an index for a foreign key itself; on PostgreSQL and SQLite, `constrained()` adds no index, so add `table.index(..)` for the column when no existing index already covers it (`data-indexes-and-migrations` in `laravel-rust-best-practices`). On MySQL and MariaDB, DDL is not transactional: keep one table change per migration
- **`migrate:fresh` drops the tables and their rows**, including ones Laravel did not create, so run it only on a local or test database; on PostgreSQL see `<docs>/migrations.md` (Rebuilding the database) for what else it drops

## Incorrect

```rust
// database/migrations/posts/2026_12_02_000000_create_posts_table.rs
// ❌ In a subfolder (never embedded), and a down() nobody will ever call
use laravel::db::Transaction;

pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .create("posts", |table| {
            table.id();
            table.string("title");
        })
        .await
}

pub async fn down(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema().drop_if_exists("posts").await
}
```

Tested on laravel-rust 0.5.0: once the test database was migrated, the table from a migration in `database/migrations/posts/` did not exist, and the one from a migration directly in `database/migrations` did.

## Correct

```rust
// database/migrations/2026_12_02_000000_create_posts_table.rs
// ✅ Directly in database/migrations, forward-only
use laravel::db::Transaction;

pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .create("posts", |table| {
            table.id();
            table.foreign_id("user_id").constrained().cascade_on_delete();
            table.string("title");
            table.soft_deletes();
            table.timestamps();

            // constrained() adds no index on PostgreSQL or SQLite
            table.index("user_id");
        })
        .await
}
```

## Why

- **Deploys only go forward**: a mistake is fixed by a new migration, the same as on any production database where rolling back would lose data
- **The binary is self-contained**: migrations ship inside it, so the server needs no source tree to migrate

Reference: `<docs>/migrations.md` · `<docs>/schema.md` · Internal: `deploy-release-binary`
