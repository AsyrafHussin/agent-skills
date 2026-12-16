---
title: Assert Sent or Queued Mail to Match the Code, and Render Mailables to Check Content
impact: MEDIUM
impactDescription: Avoids mail assertions that fail for the wrong reason or cannot express "not sent now"
tags: laravel-rust, testing, mail, notifications, fakes
---

## Assert Sent or Queued Mail to Match the Code, and Render Mailables to Check Content

**Impact: MEDIUM (Avoids mail assertions that fail for the wrong reason or cannot express "not sent now")**

## Why It Matters

- **Sent and queued are different**: "`send` and `send_background` count as sent, and `queue` counts as queued". Assert the one the code uses: `assert_sent`, or `assert_queued` / `assert_queued_where` (with `q.delay()` for delayed mail), and the count with `assert_queued_times::<T>(n)`
- **`assert_not_sent` covers both**: it means "No mailable of type `T` was sent or queued", so it fails for a queued email. To assert that it was not sent during the request, use `assert_sent_times::<T>(0)`
- **Rendering is checked**: the fake "reads each file attached ... so a template error or a missing attachment fails the test, even for an email you queue". For the subject and body, `mail::render(mailable)?` returns the rendered email
- **Recipients from the fixture**: derive the expected address from the models the test created, not a literal the handler might also hard-code. `assert_queued_to::<T>(recipient)` and `assert_sent_to::<T>(recipient)` (new in 0.4.0), like `has_to`, check only that the address is among the `To` recipients; check `to()`, `cc()` and `bcc()` in `assert_queued_where` for queued mail, or `assert_sent_where` for sent mail, when nobody else may receive it
- **Notifications**: `notification::fake()` records sent and queued notifications and "still builds and renders each message"; while it is active, mail does not reach the mail fake
- **Tested on laravel-rust 0.4.0**: for a queued email, `assert_sent` and `assert_not_sent` both failed, and `assert_queued`, `assert_sent_times(0)` and `assert_queued_to` passed; `assert_queued_to` also passed for an email queued to two addresses, and `assert_sent_to` failed for it

## Incorrect

```rust
use app::mail::OrderShipped;
use app::models::{Order, User};
use laravel::mail;
use laravel::testing::prelude::*;

// ❌ The handler queues the email, so assert_sent fails; switching to assert_not_sent fails too
#[laravel::test]
async fn shipping_emails_the_customer(app: Application) -> laravel::Result<()> {
    let mail = mail::fake();
    let customer = User::factory().create().await?;
    let order = Order::factory().for_(Order::user, &customer).create().await?;

    app.post(format!("/orders/{}/ship", order.id)).acting_as(&customer).await.assert_redirect();

    mail.assert_sent::<OrderShipped>();

    Ok(())
}
```

## Correct

```rust
use app::mail::OrderShipped;
use app::models::{Order, User};
use laravel::mail;
use laravel::testing::prelude::*;

// ✅ Queued once, for this order, to its customer and nobody else, and not sent during the request
#[laravel::test]
async fn shipping_queues_an_email_to_the_customer(app: Application) -> laravel::Result<()> {
    let mail = mail::fake();
    let customer = User::factory().create().await?;
    let order = Order::factory().for_(Order::user, &customer).create().await?;

    app.post(format!("/orders/{}/ship", order.id)).acting_as(&customer).await.assert_redirect();

    mail.assert_queued_times::<OrderShipped>(1);
    mail.assert_queued_where::<OrderShipped>(|queued| {
        queued.mailable().order_id == order.id
            && queued.to().len() == 1
            && queued.has_to(&customer.email)
            && queued.cc().is_empty()
            && queued.bcc().is_empty()
    });
    mail.assert_sent_times::<OrderShipped>(0);

    Ok(())
}
```

## Why

- **Assertions match how the email leaves**, now or through the queue
- **Templates are exercised** even for queued mail

Reference: `<docs>/mail.md` (Testing, Previewing mail) · `<docs>/notifications.md` (Testing) · Internal: `fake-stacked-fakes`
