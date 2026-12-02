---
title: Assert Sent or Queued Mail to Match the Code, and Render Mailables to Check Content
impact: MEDIUM
impactDescription: Avoids mail assertions that fail for the wrong reason or cannot express "not sent now"
tags: laravel-rust, testing, mail, notifications, fakes
---

## Assert Sent or Queued Mail to Match the Code, and Render Mailables to Check Content

**Impact: MEDIUM (Avoids mail assertions that fail for the wrong reason or cannot express "not sent now")**

## Why It Matters

- **Sent and queued are different**: "`send` and `send_background` count as sent, and `queue` counts as queued". Assert the one the code uses: `assert_sent`, or `assert_queued` / `assert_queued_where` (with `q.delay()` for delayed mail)
- **`assert_not_sent` covers both**: it means "No mailable of type `T` was sent or queued", so it fails for a queued email. To say "not sent immediately", use `assert_sent_times::<T>(0)`
- **Rendering is checked**: the fake "reads each file attached ... so a template error or a missing attachment fails the test, even for an email you queue". For the subject and body, `mail::render(mailable)?` returns the rendered email
- **Notifications**: `notification::fake()` records sent and queued notifications and "still builds and renders each message"; while it is active, mail does not reach the mail fake
- **Tested on laravel-rust 0.1.4**: for a queued email, `assert_sent` and `assert_not_sent` both failed, and `assert_queued` and `assert_sent_times(0)` passed

## Incorrect

```rust
use app::mail::OrderShipped;
use laravel::mail;
use laravel::testing::prelude::*;

// ❌ The handler queues the email, so assert_sent fails; switching to assert_not_sent fails too
#[laravel::test]
async fn shipping_emails_the_customer(app: Application) {
    let mail = mail::fake();

    app.post("/orders/7/ship").await.assert_redirect();

    mail.assert_sent::<OrderShipped>();
}
```

## Correct

```rust
use app::mail::OrderShipped;
use laravel::mail;
use laravel::testing::prelude::*;

// ✅ Queued to the right address, and not sent during the request
#[laravel::test]
async fn shipping_queues_an_email_to_the_customer(app: Application) {
    let mail = mail::fake();

    app.post("/orders/7/ship").await.assert_redirect();

    mail.assert_queued_where::<OrderShipped>(|queued| queued.has_to("taylor@example.com"));
    mail.assert_sent_times::<OrderShipped>(0);
}
```

## Why

- **Assertions match how the email leaves**, now or through the queue
- **Templates are exercised** even for queued mail

Reference: `<docs>/mail.md` (Testing mailables, Rendering) · `<docs>/notifications.md` (Testing) · Internal: `fake-stacked-fakes`
