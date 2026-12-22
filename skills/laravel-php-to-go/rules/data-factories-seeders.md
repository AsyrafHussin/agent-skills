---
title: Port Factories to factory.New Values and Seeders to Named Entries That Mute Events
impact: HIGH
impactDescription: Avoids seeders that fire welcome emails and other listeners for every seeded row, and factory habits that have no Go form
tags: laravel-go, laravel-php, porting, factories, seeders, model-events
---

## Port Factories to factory.New Values and Seeders to Named Entries That Mute Events

**Impact: HIGH (Avoids seeders that fire welcome emails and other listeners for every seeded row, and factory habits that have no Go form)**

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

class DemoSeeder extends Seeder
{
    use WithoutModelEvents;

    public function run(): void
    {
        User::factory()->count(3)->create();
    }
}

Post::factory()->count(3)->published()->for($user)->create();
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `class PostFactory extends Factory` with `definition()` | `var Post = factory.New(func(fake *factory.Faker) models.Post {...})` in `database/factories` |
| `'user_id' => User::factory()` | `.For(User)` at the end of the factory (`.For(User, "user")` when `Post` has several parent relationships to `User`) |
| a state method `published()` | a function applied with `.State(factories.Published)` |
| `fake()->sentence()`, `fake()->unique()->safeEmail()` | `fake.Sentence()`, `fake.Unique()...` (check the docs' Fake data table) |
| `->count(3)->create()` in a test | `client.CreateMany(3, factories.Post)` |
| `->count(3)->create()` in a seeder | `factories.Post.CreateMany(ctx, 3)` |
| `->create(['name' => 'Taylor'])` | an override: `func(u *models.User) { u.Name = "Taylor" }` |
| `->make()`, `->sequence(...)`, `->recycle($users)` | `Make`, `.Sequence(...)`, `.Recycle(users)` |
| `->for($user)`, `->has(Post::factory()->count(3))` | `.For(user)`, `.Has(3, factories.Post)`; a relationship name, when needed, goes last |
| `afterCreating(fn)` | `.AfterCreating(fn)` |
| `HasFactory`, `Post::factory()` | no trait: use the package variable `factories.Post` |
| a `Seeder` class with `run()` | `laravel.Seeder{Name: "demo-users", Run: demoUsers}` in `seeders.All` |
| `$this->call(UserSeeder::class)` | `laravel.CallSeeder(ctx, "users")` |
| `use WithoutModelEvents` | `WithoutEvents: true` on the entry, or `event.Muted(ctx)` |
| `php artisan db:seed --class=DemoSeeder` | `laravel db:seed demo-users` |

- **Events fire unless you mute them**: "Factories dispatch model events for every model they create, so a listener might send a welcome email to each seeded user". A PHP seeder with `use WithoutModelEvents` ported without its Go counterpart runs every `model.Created` listener. "Set `WithoutEvents: true` on a seeder in `database/seeders/seeders.go` to mute model events for the whole seeder". Hooks still run
- **A seeder runs at most once per run**: "Each seeder runs at most once per `db:seed` run, even when `All` lists it and other seeders call it too". For work that must repeat with different arguments, write a plain function that takes `ctx` and call it
- **One transaction for the run**: "Laravel wraps each `db:seed` run in a single transaction", so a failing seeder rolls back everything the run wrote, except on MySQL after a statement that changes a table
- **Overriding the foreign key works**: an override that sets `UserID` skips the factory's own `For(User)`, as in PHP. `.For(user)` also fills `post.User`
- **No equivalent**: `HasFactory`, `newFactory()`, `configure()`, `->raw()`, and seeder classes found by name; each seeder is an entry in `All`
- **Tested on go.laravel.com v0.5.0**: with a `model.Created[models.User]` listener counting welcome emails, seeding `demo-users` (the Incorrect entry) sent 3 and `demo-users-muted` (the Correct entry) sent 0; 6 users were stored either way. A seeder that called `laravel.CallSeeder(ctx, "counted")` twice ran `counted` once. `CreateMany(ctx, 3, ...)` with an override setting `UserID`, and `.For(user).CreateMany(ctx, 3)`, each created 3 posts and no extra user, and the `.For` posts had `User` filled. `factories.User.Has(2, factories.Post)` created a user with 2 posts

## Incorrect

```go
package incorrect

import (
	"context"

	laravel "go.laravel.com"

	"app/database/factories"
)

var Seeders = []laravel.Seeder{
	{Name: "demo-users", Run: demoUsers}, // ❌ WithoutModelEvents was dropped, so model events fire
}

func demoUsers(ctx context.Context) error {
	_, err := factories.User.CreateMany(ctx, 3)

	return err
}
```

## Correct

```go
package correct

import (
	"context"

	laravel "go.laravel.com"

	"app/database/factories"
)

var Seeders = []laravel.Seeder{
	{Name: "demo-users-muted", Run: demoUsers, WithoutEvents: true}, // ✅ use WithoutModelEvents
}

func demoUsers(ctx context.Context) error {
	_, err := factories.User.CreateMany(ctx, 3)

	return err
}
```

The lab appends these entries to `seeders.All`; in an app they are written in `All` directly.

Reference: `<docs>/factories.md` (Parents in a factory, Factory states, Creating models with factories, Using factories in seeders, Overriding columns, Belongs to) · `<docs>/seeding.md` (Introduction, Calling other seeders, Muting model events, Running seeders) · Internal: `data-observers-to-hooks`, `data-migrations`, `test-pest-to-go-test`
