---
title: Keep the PHP Migration Names, and Write Forward-Only Migrations Listed in migrations.All
impact: CRITICAL
impactDescription: Prevents migrate failing on tables the PHP app already created, migrations that never run, and reliance on rollbacks that do not exist
tags: laravel-go, laravel-php, porting, migrations, schema, deploy
---

## Keep the PHP Migration Names, and Write Forward-Only Migrations Listed in migrations.All

**Impact: CRITICAL (Prevents migrate failing on tables the PHP app already created, migrations that never run, and reliance on rollbacks that do not exist)**

## In Laravel PHP

```php
// database/migrations/2024_05_01_000000_create_posts_table.php
return new class extends Migration
{
    public function up(): void
    {
        Schema::create('posts', function (Blueprint $table) {
            $table->id();
            $table->foreignId('user_id')->constrained()->cascadeOnDelete();
            $table->string('title', 100);
            $table->timestamps();
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('posts');
    }
};

// php artisan migrate --force, php artisan migrate:rollback
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| a migration class with `up()` | a function `func createPostsTable(ctx context.Context) error` |
| `down()`, `migrate:rollback`, `migrate:reset`, `migrate:refresh` | none: write a new migration that undoes the change |
| files found in `database/migrations` | entries in `All` in `database/migrations/migrations.go` (`make:migration` adds them) |
| the file name as the migration's identity | the entry's `Name` |
| the `migrations` table (`id`, `migration`, `batch`) | the same table and columns |
| `Schema::create`, `Schema::table`, `Schema::dropIfExists` | `schema.Create`, `schema.Alter`, `schema.DropIfExists` |
| `$table->string('title', 100)` | `table.String("title").Length(100)` |
| `foreignId('user_id')->constrained()->cascadeOnDelete()` | `table.ForeignID("user_id").Constrained().CascadeOnDelete()` |
| `->change()` (restate every modifier) | `.Change()`, with the same rule |
| `$withinTransaction = false` | `NoTransaction: true` on the entry |
| `php artisan migrate --force`, `migrate:fresh --seed`, `migrate:status` | `./app migrate --force`, `laravel migrate:fresh --seed`, `laravel migrate:status` |

- **The PHP database already has a `migrations` table**: "Laravel records each migration it runs in a `migrations` table, so the `migrate` command runs only the ones that a database hasn't seen", and Go uses the same table and columns. Give each ported migration the PHP file's name without `.php`, and `migrate` treats it as run. Under a new name it runs again on the live database and fails on the table that is already there
- **Names are identities**: "an edited migration won't run again, and a renamed migration will run a second time". `migrate` runs entries in name order, so the PHP timestamps keep their order
- **The starter's own migrations do not match the PHP skeleton's names**: a new v0.7.0 app lists `0001_01_01_000000_create_users_table`, `0001_01_01_000001_create_sessions_table`, `0001_01_01_000002_create_cache_table` and `0001_01_01_000003_create_jobs_table`. The PHP skeleton creates `sessions` inside its users migration and names the other two `0001_01_01_000001_create_cache_table` and `0001_01_01_000002_create_jobs_table`. On a database the PHP skeleton migrated, `migrate` skips the users entry and runs the sessions entry, which fails on the `sessions` table that is already there. Before the first `migrate`, give the entries the PHP names: have the users entry also call `session.CreateTable`, as the PHP users migration also created `sessions`, and rename the cache and jobs entries. The tables are not the same either: Go's `queue.CreateTables` also makes `job_batch_jobs`, which the PHP jobs migration does not. Compare each table and add a new migration for what is missing
- **`Constrained` guesses the table from the column**: since v0.6.0 it uses the new plural rules, as PHP's `constrained()` does, so `ForeignID("medium_id").Constrained()` references `media`. When the PHP table has another name, name it with `References`, as the upgrade guide does: `table.ForeignID("feedback_id").References("feedbacks")`
- **Forward only**: "Migrations only run forward: there's no `down` function or rollback command". Drop the `down()` methods when porting, and plan a new migration for any undo
- **`migrate:fresh` drops every table and its rows**: run it only on a local or test database, never on the database the PHP app still uses
- **Every migration must be listed**: "Go can't discover the functions in a directory at run time", so a file missing from `All` never runs; `migrate:status` warns about it
- **Rows PHP migrations no longer cover**: rows in `migrations` that no Go entry lists show as `ran, not registered` in `migrate:status`. When the app has a schema dump, `migrate:status` leaves those migrations out of the table it prints (the rows stay in the database) and counts them on its "migrations are squashed into the schema dump" line instead (rests on the docs and `migrate.go`; not run here)
- **MySQL DDL is not transactional in either framework**: keep each table change in its own migration
- **Tested on go.laravel.com v0.7.0**: on a SQLite file holding a PHP-style `migrations` table with `2024_05_01_000000_create_posts_table` in batch 1 and its `posts` table, `db.Migrator.Migrate` with the Incorrect list failed with ``migration `2026_12_03_000000_create_posts_table` failed: SQL logic error: table "posts" already exists``; with the Correct list it ran 0 migrations and returned no error. On a fresh SQLite file, the Correct list ran 1 migration, the stored `posts` schema contained `"user_id" integer not null` and `foreign key ("user_id") references "users" ("id") on delete cascade`, and `posts_user_id_index` existed. SQLite writes `varchar` without a length, so `Length(100)` was not checked. On a fresh PostgreSQL 18 database the Correct list also created `posts_user_id_index`. On a PostgreSQL table with rows, after a failed build left an invalid `posts_user_id_index`, the create failed on the taken name; `drop index concurrently posts_user_id_index` and the create again left a valid index. On a SQLite file with the PHP skeleton's `migrations` rows and tables, the starter's four entries failed with ``migration `0001_01_01_000001_create_sessions_table` failed: SQL logic error: table "sessions" already exists``; under the three PHP names, with `session.CreateTable` called from the users entry, they ran 0 migrations there, and on an empty database ran 3 and created `users`, `sessions`, `cache`, `cache_locks`, `jobs`, `job_batches`, `job_batch_jobs` and `failed_jobs`. `ForeignID("medium_id").Constrained()` created a foreign key to `media`

## Incorrect

```go
package incorrect

import (
	"context"

	"go.laravel.com/db"
	"go.laravel.com/schema"
)

var All = []db.Migration{
	// ❌ A new name for 2024_05_01_000000_create_posts_table.php, which this database already ran
	{Name: "2026_12_03_000000_create_posts_table", Run: createPostsTable},
}

func createPostsTable(ctx context.Context) error {
	return schema.Create(ctx, "posts", func(table *schema.Blueprint) {
		table.ID()
		table.ForeignID("user_id").Constrained().CascadeOnDelete()
		table.String("title").Length(100)
		table.Timestamps()

		table.Index("user_id")
	})
}
```

## Correct

```go
package correct

import (
	"context"

	"go.laravel.com/db"
	"go.laravel.com/schema"
)

var All = []db.Migration{
	// ✅ The PHP file's name without .php, so the shared migrations table already lists it
	{Name: "2024_05_01_000000_create_posts_table", Run: createPostsTable},
}

func createPostsTable(ctx context.Context) error {
	return schema.Create(ctx, "posts", func(table *schema.Blueprint) {
		table.ID()
		table.ForeignID("user_id").Constrained().CascadeOnDelete()
		table.String("title").Length(100)
		table.Timestamps()

		table.Index("user_id")
	})
}
```

The function still runs on every new database, such as a test database or `migrate:fresh`, so its schema must match what the PHP migration created, plus the `user_id` index that PHP's `foreignId()->constrained()` does not add on PostgreSQL. It does not run on the existing PHP database: there, run `create index concurrently posts_user_id_index on posts (user_id)` outside `migrate` (for example in `psql`), and if it fails, run `drop index concurrently posts_user_id_index` and then the create again.

Reference: `<docs>/session.md` (The database session table) · `<docs>/upgrade.md` (Some table names and route parameters have changed) · `<docs>/migrations.md` (Introduction, Migration structure, Changing a migration that has run, Checking which migrations have run, Registering migrations, Running migrations in production) · `<docs>/schema.md` (Creating tables, Changing columns, Foreign keys) · Internal: `data-factories-seeders`, `deploy-binary`, `port-plan`, `laravel-go-database`
