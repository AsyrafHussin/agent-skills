---
title: Do Not Assert Details the Rule Does Not Care About
impact: MEDIUM
impactDescription: "Exact ids, array order, timestamps and whole payloads make tests fail on harmless changes and hide what they check"
tags: brittle, change-detector, ordering, ids, json, timestamps
---

## Do Not Assert Details the Rule Does Not Care About

**Impact: MEDIUM (Exact ids, array order, timestamps and whole payloads make tests fail on harmless changes and hide what they check)**

`assertExactJson` on a 40-field payload, `toBe([1, 2, 3])` on ids from auto-increment, `toBe('2026-11-30 10:00:01')` on `now()`, the order of a list the UI sorts anyway. When the test fails, nobody can tell which of the 40 fields mattered. Assert what the rule is about; let the rest vary. Order is asserted only when order is the rule (a sorted report, a queue).

## Incorrect

```php
// ❌ Every field, every id, the order, the timestamp
it('lists the member orders', function () {
    Order::factory()->for($this->member)->count(2)->create();

    $this->actingAs($this->member)->getJson('/api/orders')->assertExactJson([
        'data' => [
            ['id' => 1, 'total' => '10.00', 'status' => 'paid', 'created_at' => '2026-11-30T10:00:00.000000Z', /* 12 more */],
            ['id' => 2, 'total' => '10.00', 'status' => 'paid', 'created_at' => '2026-11-30T10:00:00.000000Z', /* 12 more */],
        ],
    ]);
});
```

**Why it's slop:**
- Adding a field to the resource, running tests in parallel (ids differ), or a slow second breaks it
- The real rules (only my orders, newest first, paginated) are buried or missing

## Correct

```php
// ✅ The rules: scope, order, and the fields the app reads
it('lists only the member orders, newest first', function () {
    $old = Order::factory()->for($this->member)->create(['created_at' => now()->subDay()]);
    $new = Order::factory()->for($this->member)->create();
    Order::factory()->create();   // someone else's

    $this->actingAs($this->member)->getJson('/api/orders')
        ->assertOk()
        ->assertJsonCount(2, 'data')
        ->assertJsonPath('data.0.id', $new->id)
        ->assertJsonPath('data.1.id', $old->id)
        ->assertJsonStructure(['data' => ['*' => ['id', 'total', 'status']]]);
});
```

**Why it's better:**
- The other member's order makes the scope part of the test
- Ids come from the created models, so parallel runs and new fields do not matter

## Verdict

STRENGTHEN (narrow the assertion to the rule, add the missing rule cases). Keep exact payloads only for an external contract a partner parses (`keep-protected-contracts`), and then pin the contract, not the ids and timestamps.

## Detection

```bash
grep -rnc "assertExactJson" tests | sort -t: -k2 -rn | head
grep -rnE "'id' => [0-9]+|toBe\(\[1, ?2" tests | head
```

Reference: [Laravel — HTTP Tests (fluent JSON)](https://laravel.com/docs/13.x/http-tests) · Internal: [`brittle-snapshot`](brittle-snapshot.md), [`dead-flaky`](dead-flaky.md)
