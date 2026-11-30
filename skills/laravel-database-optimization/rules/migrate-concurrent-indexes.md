---
title: Create Indexes Without Locking Tables
impact: HIGH
impactDescription: "Prevents table locks during index creation on large production tables"
tags: migrations, indexes, locking, production
---

## Create Indexes Without Locking Tables

**Impact: HIGH (Prevents table locks during index creation on large production tables)**

Laravel's `$table->index()` runs a standard `CREATE INDEX` which acquires a table-level lock on large tables. On a table with millions of rows, index creation can take minutes, blocking all writes and potentially reads during that time. MySQL, PostgreSQL and SQL Server support non-locking index creation that allows normal operations to continue, and Laravel 13 exposes it on the index definition: `online()` for PostgreSQL / SQL Server, `inplace()->lock('none')` for MySQL.

## Incorrect

```php
// ❌ Standard index creation — locks the table during the entire build
return new class extends Migration
{
    public function up(): void
    {
        Schema::table('orders', function (Blueprint $table): void {
            $table->index('customer_email');
        });
    }
};

// On a table with 50 million rows, this can lock the table for 5-10 minutes
// All INSERT, UPDATE, DELETE operations are blocked during this time
// Web requests that write to this table will timeout
```

**Problems:**
- Table-level lock blocks all write operations for the duration of index creation
- On large tables, index creation can take minutes, causing application downtime
- No way to cancel without rolling back the entire migration

## Correct

```php
// ✅ MySQL (Laravel 13.33+) — ALGORITHM=INPLACE with LOCK=NONE allows concurrent DML
return new class extends Migration
{
    public function up(): void
    {
        Schema::table('orders', function (Blueprint $table): void {
            $table->index('customer_email')->inplace()->lock('none');
            // alter table `orders` add index `orders_customer_email_index`(`customer_email`),
            //   algorithm=inplace, lock=none
        });
    }

    public function down(): void
    {
        Schema::table('orders', function (Blueprint $table): void {
            $table->dropIndex(['customer_email']);
        });
    }
};

// MySQL 8 usually builds a secondary index in place already. Stating
// inplace()->lock('none') makes the migration FAIL if MySQL cannot honour it,
// instead of silently falling back to a locking build. inplace() on a foreign
// key needs foreign key checks disabled.

// ✅ PostgreSQL — online() adds CONCURRENTLY
//    (on SQL Server the same online() adds WITH (online = on); there, keep the
//    default transaction and drop with $table->dropIndex() in down())
return new class extends Migration
{
    // CREATE INDEX CONCURRENTLY cannot run inside a transaction block,
    // and PostgreSQL migrations run in one by default
    public $withinTransaction = false;

    public function up(): void
    {
        Schema::table('orders', function (Blueprint $table): void {
            $table->index('customer_email')->online();
            // create index concurrently "orders_customer_email_index" on "orders" ("customer_email")
        });
    }

    public function down(): void
    {
        // dropIndex() has no concurrent option; use raw SQL (PostgreSQL) to avoid the lock
        DB::statement('DROP INDEX CONCURRENTLY IF EXISTS orders_customer_email_index');
    }
};

// A failed CREATE INDEX CONCURRENTLY leaves an INVALID index behind. Drop it
// (DROP INDEX CONCURRENTLY ...) before running the migration again. The build
// still waits for transactions already running on the table, so it is
// non-blocking for new writes, not instant.

// ✅ Older Laravel versions: the same with raw SQL
DB::statement(
    'ALTER TABLE orders ADD INDEX orders_customer_email_index (customer_email), ALGORITHM=INPLACE, LOCK=NONE'
);
```

**Benefits:**
- Tables remain readable and writable during index creation
- No application downtime or blocked requests during deployment
- The schema builder keeps index names and `down()` consistent; raw SQL is only needed where Laravel has no modifier (concurrent drop, older versions)
- Standard `$table->index()` is still fine for small tables and initial migrations

Reference: [Laravel 13 — Migrations: Online Index Creation](https://laravel.com/docs/13.x/migrations#online-index-creation) · [Laravel 13 — Migrations: DDL Locking](https://laravel.com/docs/13.x/migrations#ddl-locking) · [MySQL — Online DDL Operations](https://dev.mysql.com/doc/refman/8.0/en/innodb-online-ddl-operations.html)
