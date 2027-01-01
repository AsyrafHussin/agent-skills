---
title: Read ip_address Columns as IpAddr, and Query Networks With inet Operators
impact: MEDIUM
impactDescription: Prevents models that fail to load after 0.6.0 made ip_address an inet column, and subnet checks done with text matching
tags: laravel-rust, rust, postgresql, inet, ip-address, gist, column-types
---

## Read ip_address Columns as IpAddr, and Query Networks With inet Operators

**Impact: MEDIUM (Prevents models that fail to load after 0.6.0 made ip_address an inet column, and subnet checks done with text matching)**

## Why It Matters

- **The column type changed in 0.6.0**: "On PostgreSQL, `table.ip_address(..)` now creates an `inet` column instead of `varchar(45)`. Your existing columns don't change, and `IpAddr` fields read both types. A `String` field can't read an `inet` column, though, so it fails on any database you migrate from scratch, such as your test database". Production keeps working while tests and new environments fail, or the other way round
- **Use `IpAddr` on the model**: "Use `std::net::IpAddr` (or `Ipv4Addr` and `Ipv6Addr`) to read and write `ip_address` columns, whether your database stores them as PostgreSQL's native `inet` type or as text". Parsing also rejects a value that is not an address before it reaches the database. If you must keep a `String` field, create the column with `table.string("ip_address").length(45)` instead (the upgrade guide's other option)
- **Networks are values, not prefixes**: a network whose prefix length is not a multiple of eight, such as `10.1.16.0/20`, has no text prefix to match, and IPv6 addresses have several text forms. With `inet`, PostgreSQL's `<<=` operator (contained by or equal to) checks membership of a network such as `10.1.0.0/16`; write it with `db::raw!`, which binds the network (`{network}::inet`). Check that the network parses before the query: a malformed value makes the `::inet` cast fail, and the request answers `500`
- **Index for network lookups**: a B-tree index on an `inet` column serves `<<=` only while the planner sees the network (a literal, or a custom plan for a prepared statement); once a prepared statement switches to a generic plan it filters every row. A GiST index with the `inet_ops` operator class serves it either way. The schema builder has no operator class option, so create it with SQL, online on a table with data
- **Tested on laravel-rust 0.7.0 on PostgreSQL 18** (asserted): on a table created with `table.ip_address("ip_address")`, the column's type was `inet`; loading a row through the Incorrect model returned an error instead of the model (observed: ``mismatched types; Rust type `String` is not compatible with PostgreSQL type `inet` ``), and the Correct model loaded it. The Correct model also read the same address from a `varchar(45)` column. With 100,000 devices after `VACUUM ANALYZE`, `in_network("10.1.16.0/20")` returned only devices from `10.1.16.0` to `10.1.31.255`, and its query used `devices_ip_address_gist` (a `Bitmap Index Scan`)

## Incorrect

```rust
use laravel::model::model;
use laravel::time::Timestamp;

// ❌ The migration used table.ip_address("ip_address"): an inet column since 0.6.0, which a
// String field cannot read, so every query that loads a Device fails
#[model]
pub struct Device {
    pub id: i64,
    pub user_id: u64,
    pub ip_address: String,
    pub created_at: Timestamp,
    pub updated_at: Timestamp,
}
```

## Correct

```rust
use std::net::IpAddr;

use laravel::db::Connection;
use laravel::model::model;
use laravel::time::Timestamp;

// ✅ IpAddr reads inet (and older varchar(45)) columns
#[model]
pub struct Device {
    pub id: i64,
    pub user_id: u64,
    pub ip_address: IpAddr,
    pub created_at: Timestamp,
    pub updated_at: Timestamp,
}

// ✅ A GiST index with inet_ops serves <<= network lookups; built online
pub async fn migrate(connection: &Connection) -> laravel::Result<()> {
    connection
        .query("CREATE INDEX CONCURRENTLY devices_ip_address_gist ON devices USING gist (ip_address inet_ops)")
        .statement()
        .await?;

    Ok(())
}
```

```rust
use laravel::db;

use crate::models::Device;

// ✅ Devices inside a network such as 10.1.16.0/20; the network is a bound value
pub async fn in_network(network: &str) -> laravel::Result<Vec<Device>> {
    Device::query()
        .filter(db::raw!("ip_address <<= {network}::inet"))
        .order_by(Device::id)
        .limit(100)
        .get()
        .await
}
```

## Why

- **The model loads on every database**, new or old, because `IpAddr` reads both column types
- **Network checks are exact and can use an index**, instead of text prefixes that match the wrong addresses

Reference: `<docs>/database.md` (IP addresses) · `<docs>/schema.md` (Column types) · `<docs>/upgrade.md` (v0.6.0) · Internal: `type-string-length`, `diag-explain-built-queries`
