---
title: Fake One Layer at a Time: Stacked Fakes Make "Nothing Happened" Assertions Meaningless
impact: HIGH
impactDescription: Prevents assert_nothing_pushed and assert_nothing_sent passing because another fake swallowed the work first
tags: laravel-rust, testing, fakes, events, queues, mail, notifications
---

## Fake One Layer at a Time: Stacked Fakes Make "Nothing Happened" Assertions Meaningless

**Impact: HIGH (Prevents assert_nothing_pushed and assert_nothing_sent passing because another fake swallowed the work first)**

## Why It Matters

- **An outer fake stops the work before the inner one sees it**:
  - Events and the queue: "Because `event::fake()` prevents listeners from running at all, nothing reaches the queue when both are active." A queued listener is never pushed, and `queue.assert_nothing_pushed()` passes
  - Notifications and mail: "While the notification fake is active, notifications do not reach the mail fake or SMS fake"
  - Mail and the queue: a queued email is recorded by the mail fake, not pushed to the queue fake
  - Events and broadcasts: an event fake records the event without broadcasting it, so `broadcast::fake()` sees nothing
- **Choose the layer you assert**:
  - To test that an event fires: `event::fake()` and `assert_dispatched_where`
  - To test a listener's work: `app.listener(listener, event).await?`
  - To test that a queued listener is queued: `queue::fake()` alone and `assert_pushed_where::<Queued<listener>>`
- **Tested on laravel-rust 0.5.0**: with `event::fake()` and `queue::fake()` both active, `queue.assert_nothing_pushed()` passed although the `OrderPlaced` listener queues a job; with `queue::fake()` alone, the job was pushed. With `mail::fake()` and `queue::fake()`, a queued email was recorded by the mail fake and the queue fake saw nothing

## Incorrect

```rust
use app::models::{Order, User};
use laravel::event;
use laravel::queue;
use laravel::testing::prelude::*;

// ❌ The event fake stops the OrderPlaced listener, so the receipt job is never queued,
// and "nothing pushed" passes although in production the listener queues it
#[laravel::test]
async fn placing_an_order_queues_nothing_extra(app: Application) -> laravel::Result<()> {
    let customer = User::factory().create().await?;
    let order = Order::factory().for_(Order::user, &customer).create().await?;

    let _events = event::fake();
    let queue = queue::fake();

    app.post(format!("/orders/{}/place", order.id)).acting_as(&customer).await.assert_redirect();

    queue.assert_nothing_pushed();

    Ok(())
}
```

## Correct

```rust
use app::events::OrderPlaced;
use app::jobs::SendReceipt;
use app::models::{Order, User};
use laravel::event;
use laravel::queue;
use laravel::testing::prelude::*;

// ✅ One fake per thing asserted: the event on the event fake
#[laravel::test]
async fn placing_an_order_dispatches_the_event(app: Application) -> laravel::Result<()> {
    let customer = User::factory().create().await?;
    let order = Order::factory().for_(Order::user, &customer).create().await?;

    let events = event::fake();

    app.post(format!("/orders/{}/place", order.id)).acting_as(&customer).await.assert_redirect();

    events.assert_dispatched_where::<OrderPlaced>(|event| event.order_id == order.id);

    Ok(())
}

// ✅ ...and the job the listener queues, on the queue fake alone
#[laravel::test]
async fn placing_an_order_queues_the_receipt(app: Application) -> laravel::Result<()> {
    let customer = User::factory().create().await?;
    let order = Order::factory().for_(Order::user, &customer).create().await?;

    let queue = queue::fake();

    app.post(format!("/orders/{}/place", order.id)).acting_as(&customer).await.assert_redirect();

    queue.assert_pushed_where::<SendReceipt>(|job| job.order_id == order.id);

    Ok(())
}
```

## Why

- **Negative assertions mean what they say**, because no other fake intercepted the work
- **Each test names one layer**, so a failure points at it

Reference: `<docs>/events.md` (Testing events) · `<docs>/notifications.md` (Testing) · `<docs>/mail.md` (Testing) · `<docs>/queues.md` (Testing) · Internal: `fake-bind-before-use`, `fake-mail-sent-vs-queued`
