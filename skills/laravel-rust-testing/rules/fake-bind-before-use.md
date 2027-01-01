---
title: Bind Every Fake to a Variable, and Install Fakes and Swaps Before the First Request
impact: CRITICAL
impactDescription: Prevents tests that send real email, real HTTP requests and real jobs while asserting against a fake that is no longer active
tags: laravel-rust, testing, fakes, queue, mail, http-client, storage, swap
---

## Bind Every Fake to a Variable, and Install Fakes and Swaps Before the First Request

**Impact: CRITICAL (Prevents tests that send real email, real HTTP requests and real jobs while asserting against a fake that is no longer active)**

## Why It Matters

- **Fakes live as long as their handle**: "Each fake function returns a guard handle that stays active until dropped, so bind it to a variable (`let mail = mail::fake();`) rather than discarding it with `let _ = ...`." `let _ = queue::fake();` drops it at once: the real job runs, and for the HTTP client, "dropping it restores live network requests". This applies to the queue, mail, events, notifications, broadcasts, SMS, processes, the HTTP client, workflows and `task::fake_sleep()` (since 0.6.0; "dropping it restores real pauses")
- **Two exceptions**: `storage::fake(disk)?` stays active for the test even when its handle is dropped, and `feature::fake(feature, value)` returns nothing and pins the value "for the remainder of the test"
- **Order matters**: "Be sure to swap the service before sending any requests that resolve it", and before any setup code resolves it. A service already built keeps the original: swapping `Gateway` after a `Billing` singleton that holds a `Gateway` was built leaves `Billing` on the real one. `storage::fake` after anything has resolved any disk returns an error (`install storage fakes before resolving disks`)
- **Without a storage fake**, files a test uploads land in the project's real `storage/` and stay there between runs
- **Tested on laravel-rust 0.7.0**: with `let _ = queue::fake()`, the real job ran; swapping a dependency after its dependent singleton was built left the real one in use, and swapping first gave the fake; `storage::fake` after a request had used the disk returned the error above

## Incorrect

```rust
use app::models::{Order, User};
use laravel::queue;
use laravel::testing::prelude::*;

// ❌ The fake is dropped on the same line: the request runs the real job, and nothing is recorded
#[laravel::test]
async fn shipping_queues_a_receipt(app: Application) -> laravel::Result<()> {
    let customer = User::factory().create().await?;
    let order = Order::factory().for_(Order::user, &customer).create().await?;

    let _ = queue::fake();

    app.post(format!("/orders/{}/ship", order.id)).acting_as(&customer).await.assert_redirect();

    Ok(())
}
```

## Correct

```rust
use app::jobs::SendReceipt;
use app::models::{Order, User};
use laravel::queue;
use laravel::testing::prelude::*;

// ✅ The handle lives for the whole test, installed before the request
#[laravel::test]
async fn shipping_queues_a_receipt(app: Application) -> laravel::Result<()> {
    let customer = User::factory().create().await?;
    let order = Order::factory().for_(Order::user, &customer).create().await?;

    let queue = queue::fake();

    app.post(format!("/orders/{}/ship", order.id)).acting_as(&customer).await.assert_redirect();

    queue.assert_pushed_where::<SendReceipt>(|job| job.order_id == order.id);

    Ok(())
}
```

For services, swap the same type the app resolves, before anything resolves it: `let stripe = app.swap(Stripe::fake());` where `Stripe::fake()` builds a `Stripe` for tests. A `FakeStripe` type would register a different service. For a trait object, use `app.swap_as(Arc::new(..) as Arc<dyn PaymentGateway>)`.

## Why

- **Nothing real leaves the test**: no email, no HTTP call, no job on a real queue
- **Assertions see what happened**, because the fake was active the whole time

Reference: `<docs>/testing.md` (Fakes, Swapping services) · `<docs>/queues.md` · `<docs>/mail.md` · `<docs>/http-client.md` · `<docs>/filesystem.md` · `<docs>/feature-flags.md` (Testing) · Internal: `fake-queue-vs-sync`, `fake-stacked-fakes`
