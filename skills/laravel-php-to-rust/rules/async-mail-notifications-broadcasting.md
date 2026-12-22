---
title: Port Mail, Notifications and Broadcasting to What Exists
impact: HIGH
impactDescription: Avoids a production app that logs its email instead of sending it, notification channels that do not exist, and Echo listeners that never fire
tags: laravel-rust, laravel-php, porting, mail, notifications, broadcasting, reverb, echo
---

## Port Mail, Notifications and Broadcasting to What Exists

**Impact: HIGH (Avoids a production app that logs its email instead of sending it, notification channels that do not exist, and Echo listeners that never fire)**

## In Laravel PHP

```php
// .env
MAIL_MAILER=smtp

Mail::to($order->user)->queue(new OrderShipped($order));

class InvoicePaid extends Notification
{
    public function via($notifiable): array { return ['mail', 'database', 'broadcast']; }
}

// resources/js: Echo.private(`orders.${id}`).listen('OrderShipped', ...)
```

## What Changes

- **No SMTP**: "Laravel does not bundle an SMTP transport out of the box." The transports are `resend`, `ses`, `failover` and `log`, and "The `log` mailer is the default, so a new application sends nothing until you choose a provider"
- **Mailables**: `#[derive(Mailable)] #[mail(subject = "..")] pub struct OrderShipped { .. }` renders `resources/views/mail/order-shipped.html`. Send with `mail::to(&user).queue(..)` or `.send(..)`; a user recipient needs `impl From<&User> for Address`. Queued mail is rendered when queued. Markdown mail is replaced by the `laravel::mail.message` layout and its components
- **Translated mail** (0.5.0): "Subjects defined in a mailable's `#[mail(subject = "...")]` attribute are translated automatically", so PHP's `__('Welcome to :app', ..)` in `envelope()` becomes the plain attribute plus an entry in `lang/es.json` keyed by the subject exactly as written, `{app_name}` included. A subject with plurals or conditions is a method, `#[mail(subject = Self::subject)]`, that calls `lang::choice!`. `Mail::to($user)->locale('es')` is `mail::to(&user).locale("es")`, and PHP's `HasLocalePreference` is `.with_locale(..)` on the `Address` built in `impl From<&User> for Address`. Notifications use that locale only for email channels; "For other channels such as SMS, implement `preferred_locale` on the channel's recipient trait" (`ReceivesSms` for SMS). One email to several recipients uses their language "only if every recipient shares the same locale". Tested on laravel-rust 0.5.0: with `"Welcome to {app_name}": "Bienvenido a {app_name}"` in `lang/es.json`, the `Welcome` mailable below, queued with `.locale("es")` under `mail::fake()`, was recorded with the subject `Bienvenido a Acme`
- **Notifications**: a struct with a `#[notification] impl` whose `mail`, `sms` or `slack` methods build each message; `channels(..)` replaces `via()`. There are no `database` or `broadcast` channels, and SMS goes through Telnyx, not Vonage. Channel methods are synchronous, so load data before sending
- **Broadcasting**: `#[event(broadcast(private = "orders.{order_id}"))]` on an event; channels in `src/routes/channels.rs`. Only `pub` fields are sent. If `BROADCAST_CONNECTION` is not set, broadcasts are dropped. Reverb runs locally with `laravel reverb:start`
- **Echo**: configure it with `namespace: false`, because "Echo prefixes event names with `App.Events`, which Laravel Rust's events do not use"

## Incorrect

```ini
# .env ported from the PHP app
# ❌ There is no smtp transport, and the default mailer only writes to the log
MAIL_MAILER=smtp
MAIL_HOST=smtp.example.com
MAIL_PORT=587
```

## Correct

```ini
# ✅ A transport Laravel for Rust ships, with its key
MAIL_MAILER=resend
RESEND_API_KEY=re_...
MAIL_FROM_ADDRESS=hello@example.com
```

```rust
use laravel::mail::{self, Mailable};
use laravel::prelude::*;

use crate::models::User;

#[derive(Mailable)]
#[mail(subject = "Welcome to {app_name}")]
pub struct Welcome {
    pub app_name: String,
    pub name: String,
}

pub async fn send_welcome(Authenticated(user): Authenticated<User>) -> laravel::Result<Redirect> {
    mail::to(&user).queue(Welcome { app_name: "Acme".into(), name: user.name.clone() }).await?;

    Ok(Redirect::back())
}
```

The mailable renders `resources/views/mail/welcome.html`, which reads `{{ name }}`. Each request queues an email, so give the route its own limit: `route.post("/welcome", send_welcome).middleware(Throttle::per_minute(3).bucket("welcome"))` (`laravel::http::middleware::Throttle`), which counts per user ID for a signed-in user.

## Why

- **Mail that leaves the server**: an explicit transport, checked in staging, instead of the default `log` mailer in production
- **Notifications that compile**: each channel is a method, and sending to a type without the right routing trait does not compile

Reference: `<docs>/mail.md` · `<docs>/localization.md` (Mail subjects, Writing in the recipient's language) · `<docs>/notifications.md` · `<docs>/sms.md` · `<docs>/broadcasting.md` · Internal: `async-jobs-and-queues`, `auth-passwords-verification`
