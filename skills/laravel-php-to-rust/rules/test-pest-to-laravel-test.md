---
title: Port Pest and PHPUnit Tests to #[laravel::test], Knowing What the Fakes and acting_as Skip
impact: HIGH
impactDescription: Avoids tests that pass because a fake or acting_as hid the behaviour the PHP test was checking
tags: laravel-rust, laravel-php, porting, testing, pest, fakes
---

## Port Pest and PHPUnit Tests to #[laravel::test], Knowing What the Fakes and acting_as Skip

**Impact: HIGH (Avoids tests that pass because a fake or acting_as hid the behaviour the PHP test was checking)**

## In Laravel PHP

```php
uses(RefreshDatabase::class);

it('queues the receipt', function () {
    Queue::fake();

    OrderPlaced::dispatch($order);

    Queue::assertPushed(SendReceipt::class);
});
```

## What Changes

| Pest / PHPUnit | Laravel for Rust |
|---|---|
| `uses(RefreshDatabase::class)` | `.refresh_database()` in `src/testing.rs` (on by default in new apps) |
| `it(..)`, `test(..)`, a PHPUnit `test_..` method | `#[laravel::test] async fn ..(app: Application)` in `tests/*.rs` |
| `actingAs($user)->post(..)`, `$this->actingAs($user)` | `app.post(..).acting_as(&user)` on every request (it does not carry over to the next one) |
| `->post('/x', [..])` on a web route | `.form([..])`; `.json(..)` gets a `422` instead of a redirect |
| `assertSessionHasNoErrors()` | `.assert_valid(&[])` (the default form and JSON errors); add `.assert_session_missing("errors")` when a named form must have none either |
| `->from('/x')->post(..)` + `assertSessionHasErrors('email')` | `.from("/x")` + `.assert_redirect_back_with_errors(&["email"])` |
| `assertRedirect(route('profile.edit'))` | `.assert_redirect_to_route(profile::edit, ())` |
| `assertGuest()`, `assertAuthenticatedAs($user)` | `.assert_guest()`, `.assert_authenticated_as(&user)` |
| `$user->refresh()`, `$user->fresh()` | `user.refresh().await?`, `user.fresh().await?` (an `Option`) |
| `->assertStatus(201)`, `assertJson`, `assertInertia` | `.assert_status(201)`, `.assert_json(json!({..}))`, `.assert_inertia()` |
| `assertSeeText('Saved')`, `assertDontSeeText(..)`, `assertSeeTextInOrder([..])` | `.assert_see_text("Saved")`, `.assert_dont_see_text(..)`, `.assert_see_text_in_order(&[..])` (0.4.0) |
| `Mail::assertQueued(OrderShipped::class, fn ($mail) => $mail->hasTo($user))` | `mail.assert_queued_to::<OrderShipped>(&user)`, or `assert_sent_to` for mail sent at once (0.4.0) |
| `assertDatabaseHas` | `app.assert_database_has("orders", json!({..})).await` |
| `Queue::fake()`, `Mail::fake()`, `Event::fake()`, `Http::fake()` | `let queue = queue::fake();` and the same for `mail`, `event`, `client` (bind the guard) |
| `travel(5)->days()`, `freezeTime()` | `app.travel(5.days())`, `app.freeze_time()` |
| `php artisan test --parallel` | `cargo test` (parallel by default, a database copy per test) |

- **A fake is a guard you must keep**: PHP's `Queue::fake();` is a statement; in Rust, `queue::fake();` returns a guard that is dropped at the semicolon, so the fake is off before the next line. "Each `fake()` function returns a guard handle that stays active until dropped"
- **Fakes swallow each other, as in PHP**: "Because `event::fake()` prevents listeners from running at all, nothing reaches the queue"
- **`acting_as` skips the session**: it puts the user on the request directly, so a global middleware that cannot see the session-based user in production still sees the user in the test. Log in through a real request when the test is about middleware
- **Jobs run inline**: tests send every job to the default connection (`sync`) unless faked
- **IDs keep counting**: "Auto-increment IDs keep counting from one test to the next, because a rollback doesn't reset them." Never hardcode them. Tested on laravel-rust 0.5.0 with PostgreSQL 18: two tests run one after the other on the same database copy got IDs 1 and 2, and 3 and 4 on the next run, because the copies stay between runs

## Incorrect

```rust
use app::events::OrderPlaced;
use laravel::testing::prelude::*;
use laravel::{cache, queue};

// ❌ PHP's `Queue::fake();` ported as a statement: the guard is dropped at once, and the real job runs
#[laravel::test]
async fn placing_an_order_queues_the_receipt(_app: Application) -> laravel::Result<()> {
    queue::fake();

    OrderPlaced { order_id: 1 }.dispatch().await?;

    assert_eq!(cache::get::<bool>("receipt:1").await?, Some(true));

    Ok(())
}
```

Tested on laravel-rust 0.5.0: the receipt job ran for real (its cache entry exists), and the compiler only warned ``unused `QueueFake` that must be used``, with a note to bind the queue fake to a name. There is no handle left to call `assert_pushed` on.

## Correct

```rust
use app::events::OrderPlaced;
use app::jobs::SendReceipt;
use laravel::testing::prelude::*;
use laravel::{cache, queue};

// ✅ Bind the guard for the whole test, then assert on it
#[laravel::test]
async fn placing_an_order_queues_the_receipt(_app: Application) -> laravel::Result<()> {
    let queue = queue::fake();

    OrderPlaced { order_id: 1 }.dispatch().await?;

    queue.assert_pushed_times::<SendReceipt>(1);
    queue.assert_pushed_where::<SendReceipt>(|job| job.order_id == 1);
    assert_eq!(cache::get::<bool>("receipt:1").await?, None);

    Ok(())
}
```

## Why

- **The assertion the PHP test meant**: the job is intercepted and asserted, through the real listener, for the right order and exactly once
- **Bind every fake**, even one you do not assert on: `let _mail = mail::fake();` keeps it alive; `let _ = mail::fake();` does not

Reference: `<docs>/testing.md` · `<docs>/events.md` (Testing events) · `<docs>/queues.md` (Testing) · Internal: `port-plan`, `http-middleware-session`
