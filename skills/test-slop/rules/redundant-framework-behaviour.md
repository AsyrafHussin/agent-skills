---
title: Do Not Test the Framework
impact: HIGH
impactDescription: "Tests that Eloquent saves, that `required` rejects empty, or that a relation returns a model test Laravel, which Laravel already tests"
tags: redundant, framework, eloquent, validation, laravel
---

## Do Not Test the Framework

**Impact: HIGH (Tests that Eloquent saves, that `required` rejects empty, or that a relation returns a model test Laravel, which Laravel already tests)**

A favourite AI filler: "it has a user relation", "it casts amount to decimal", "it can be created with a factory", "it requires the name field". These pass as long as the framework works and fail only when someone renames something. What *is* worth a test is your decision on top of the framework: which fields are required for which user, what the cast means for the money, who may see the relation.

## Incorrect

```php
// ❌ Testing Eloquent and the validator
it('belongs to a user', function () {
    $order = Order::factory()->create();
    expect($order->user)->toBeInstanceOf(User::class);
});

it('can be created', function () {
    $order = Order::factory()->create();
    $this->assertDatabaseHas('orders', ['id' => $order->id]);
});

it('requires a name', function () {
    $this->post('/products', [])->assertSessionHasErrors('name');
});
```

**Why it's slop:**
- `belongsTo` and `create()` are Laravel's code; the test proves the factory works
- Which fields are required is *your* rule and is worth a test, but as one dataset over the whole rule set (missing, too long, duplicate), not one test per field that stops at `required`

## Correct

```php
// ✅ Your rule on top of the framework
it('refuses a product name already used in the same shop, allows it in another', function () {
    $shop = Shop::factory()->create();
    Product::factory()->for($shop)->create(['name' => 'Blue Mug']);

    $this->actingAs($shop->owner)->post('/products', ['name' => 'Blue Mug'])->assertSessionHasErrors('name');
    $this->actingAs(Shop::factory()->create()->owner)->post('/products', ['name' => 'Blue Mug'])->assertSessionHasNoErrors();
});

it('keeps cents exact when it adds the items up', function () {
    $order = Order::factory()->withItemPrices(['0.10', '0.20'])->create();

    expect($order->total())->toBe('0.30');   // summing as floats gives 0.30000000000000004
});
```

**Why it's better:**
- Each test fails on a decision a developer could get wrong, not on the framework
- The relation and the `required` row are still exercised, as setup of tests that check something

## Verdict

DELETE pure framework tests when a behaviour test exercises the same model or request (holder: that test). STRENGTHEN when the model has a real rule nobody tests.

## Detection

```bash
grep -rnE "it\('(belongs to|has (many|one)|can be created|has fillable|casts)" tests
grep -rnE "toBeInstanceOf\((User|BelongsTo|HasMany)::class\)" tests
```

Reference: [Laravel — Testing](https://laravel.com/docs/13.x/testing) · Internal: [`weak-asserts-the-fixture`](weak-asserts-the-fixture.md), [`weak-type-only`](weak-type-only.md)
