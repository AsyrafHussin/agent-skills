---
title: Port Factories and Seeders as Structs and Functions
impact: MEDIUM
impactDescription: Avoids factory chains that do not compile and seeders that fire events or never run
tags: laravel-rust, laravel-php, porting, factories, seeders, testing
---

## Port Factories and Seeders as Structs and Functions

**Impact: MEDIUM (Avoids factory chains that do not compile and seeders that fire events or never run)**

## In Laravel PHP

```php
class PostFactory extends Factory
{
    public function definition(): array
    {
        return ['user_id' => User::factory(), 'title' => fake()->sentence()];
    }

    public function published(): static
    {
        return $this->state(fn () => ['published_at' => now()]);
    }
}

Post::factory()->count(3)->published()->for($user)->create();

class DatabaseSeeder extends Seeder
{
    public function run(): void
    {
        $this->call(RoleSeeder::class);
    }
}
```

## What Changes

- **A factory is a struct**: `#[factory(Post)] pub struct PostFactory;` with `fn definition(fake: &mut Faker) -> impl IntoCreate<Post>` returning a `create!` expression. It lives in the model's file
- **`Faker` is not PHP's Faker**: check the docs' Fake data table. `sentence()` and `paragraph()` take no arguments, so PHP's `fake()->sentence(5)` ported as `fake.sentence(5)` does not compile; `words(5)` and `paragraphs(3)` take a count
- **States are methods** that call `self.state(..)`, and "Always call custom factory state methods before `count`": `Post::factory().count(3).published()` does not compile
- **Relationships**: `.for_(Post::user, &user)` and `.has(User::posts, Post::factory().count(3))`; `.sequence(..)` for varying rows
- **A seeder is a function**: `#[seeder(default)] pub async fn database() -> laravel::Result<()>`, from `laravel::db::seeder`. Other seeders are called as functions: `roles().await?`
- **Seeding mutes events** by default for the default seeder, and `db:seed` runs in one transaction
- **Commands**: `laravel db:seed`, `laravel db:seed roles`, `laravel migrate:fresh --seed`

## Incorrect

```rust
use app::models::{Post, User};
use laravel::testing::prelude::*;

#[laravel::test]
async fn three_published_posts(_app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    // ❌ PHP order: ->count(3)->published(). Custom states after count do not compile:
    // Post::factory().count(3).published().for_(Post::user, &user).create().await?;
    Post::factory().for_(Post::user, &user).create().await?;

    Ok(())
}
```

## Correct

```rust
use app::models::{Post, User};
use laravel::testing::prelude::*;

#[laravel::test]
async fn three_published_posts(_app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    // ✅ States first, then count
    Post::factory().published().count(3).for_(Post::user, &user).create().await?;

    let published = Post::query().filter(Post::user_id.eq(user.id) & Post::published_at.is_not_null()).count().await?;
    assert_eq!(published, 3);

    Ok(())
}
```

## Why

- **The compiler enforces the order**: `count` turns the builder into a list builder, which has no custom states
- **Seeders are plain async functions**: they compose with `?` like any other code

Reference: `<docs>/factories.md` · `<docs>/seeding.md` · Internal: `test-pest-to-laravel-test`
