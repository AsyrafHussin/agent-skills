---
title: Turn Eloquent Models Into Typed Structs
impact: HIGH
impactDescription: Avoids leaked columns, missing casts and a search for $hidden, $appends and accessors
tags: laravel-rust, laravel-php, porting, eloquent, models, casts, serialization
---

## Turn Eloquent Models Into Typed Structs

**Impact: HIGH (Avoids leaked columns, missing casts and a search for $hidden, $appends and accessors)**

## In Laravel PHP

```php
class Post extends Model
{
    protected $fillable = ['title', 'body'];
    protected $hidden = ['internal_note'];
    protected $appends = ['excerpt'];

    protected function casts(): array
    {
        return ['published_at' => 'datetime', 'status' => PostStatus::class];
    }

    public function user(): BelongsTo
    {
        return $this->belongsTo(User::class);
    }

    protected function excerpt(): Attribute
    {
        return Attribute::get(fn () => Str::limit($this->body, 100));
    }
}
```

## What Changes

- **Every column is a field**: `#[model] pub struct Post { .. }`. A nullable column must be `Option<T>`. `$table`, `$primaryKey` and `$connection` become `#[model(table = "..", connection = "..")]` and `#[key]`
- **Check each default table name against the PHP table**: the default is "The struct's name in snake case, made plural", and since 0.6.0 "a few models now read from a different table by default" (`Feedback` reads `feedback`, `Medium` reads `media`). The port keeps the PHP tables, so where the default differs from the existing table, name it with `#[model(table = "..")]`, and use `.references("..")` instead of `.constrained()` in new migrations
- **Casts are field types**: dates are `laravel::time::Timestamp`, enums derive `Enum`, JSON columns derive `db::Json`, encrypted columns are `Encrypted<T>`, money is `laravel::numeric::Decimal`
- **Timestamps come from fields**: they are maintained "If your model defines `created_at` and `updated_at` fields"; there is no `$timestamps` flag
- **`$hidden` is `#[serde(skip)]`**: "By default, every column on your struct is included in the serialized output." There is no `$visible` or `$appends`: return a response struct instead
- **Accessors are methods**: write an `impl Post` method, or a `From<Post>` response struct. Mutators that change values on save become hooks: `#[model(hooks)]` and `impl Hooks`
- **`$fillable` lives on the input**: see `data-writes`
- **Field names to avoid**: a field cannot be named `query`, `find`, `create`, `update` or `delete`; use `#[column("query")]`

## Incorrect

```rust
use laravel::model::model;
use laravel::time::Timestamp;

// ❌ A PHP-shaped model: nullable columns as plain types, a computed field stored as a column
#[model]
pub struct Article {
    pub id: i64,
    pub title: String,
    pub summary: String,
    pub excerpt: String,
    pub created_at: Timestamp,
    pub updated_at: Timestamp,
}
```

`summary` is nullable in the database and `excerpt` is not a column at all. Tested on laravel-rust 0.7.0, one mistake per struct: with `summary: String`, loading a row whose summary is `NULL` failed with an error containing ``unexpected null; try decoding as an `Option` ``; with an `excerpt` field and `summary` fixed, loading any row failed with PostgreSQL's `column articles.excerpt does not exist`, because the query selects every field by name.

## Correct

```rust
use laravel::model::model;
use laravel::str::Str;
use laravel::time::Timestamp;
use serde::Serialize;

// ✅ Columns only, nullable as Option; the accessor becomes a method
#[model]
pub struct Article {
    pub id: i64,
    pub title: String,
    pub body: String,
    pub summary: Option<String>,
    #[serde(skip)]
    pub internal_note: Option<String>,
    pub created_at: Timestamp,
    pub updated_at: Timestamp,
}

impl Article {
    pub fn excerpt(&self) -> String {
        self.body.as_str().limit(100)
    }
}

// ✅ $appends becomes a response struct
#[derive(Serialize)]
pub struct ArticleResource {
    pub id: i64,
    pub title: String,
    pub excerpt: String,
}

impl From<Article> for ArticleResource {
    fn from(article: Article) -> Self {
        Self { excerpt: article.excerpt(), id: article.id, title: article.title }
    }
}
```

## Why

- **The struct is the schema**: the compiler checks every column name and type in queries, filters and writes
- **Serialization is explicit**: what reaches JSON or Inertia is the struct's fields minus `#[serde(skip)]`, or exactly what a response struct lists

Reference: `<docs>/models.md` (Declaring models, Serializing models, Hooks) · `<docs>/strings.md` · `<docs>/encryption.md` · Internal: `data-writes`, `view-inertia`
