---
title: Port Queued Mail Knowing It Is Rendered When Queued, Not When Sent
impact: HIGH
impactDescription: Prevents emails and notifications that show data as it was at queue time, and broadcasts that leak or drop fields
tags: laravel-go, laravel-php, porting, mail, mailables, notifications, broadcasting, reverb, queues
---

## Port Queued Mail Knowing It Is Rendered When Queued, Not When Sent

**Impact: HIGH (Prevents emails and notifications that show data as it was at queue time, and broadcasts that leak or drop fields)**

## In Laravel PHP

```php
class OrderStatus extends Mailable implements ShouldQueue
{
    use Queueable, SerializesModels;

    public function __construct(public Order $order) {}

    public function envelope(): Envelope
    {
        return new Envelope(subject: "Order #{$this->order->id}");
    }

    public function content(): Content
    {
        return new Content(text: 'mail.order-status');
    }
}

// Rendered by the worker, after SerializesModels has read the order again
Mail::to($order->email)->queue(new OrderStatus($order));
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `Mailable` with `envelope()` and `content()` | a type with `Build(ctx context.Context) mail.Message` (`Subject`, `View`, `Data`, `Text`) in the `mails` package |
| Blade or Markdown mail views | `resources/views/mails/*.html` with mail components |
| `Mail::to($u)->send(...)` | `mail.To(addr).Send(ctx, m)` (no retry) |
| `Mail::to($u)->queue(...)`, a `ShouldQueue` mailable | `mail.To(addr).Queue(ctx, m)` (rendered now; three tries) |
| `->later($when, ...)` | `mail.To(addr).Delay(d).Queue(ctx, m)` |
| `Mail::fake()`, `assertSent`, `assertQueued` | `mailtest.New(client)`, `AssertSent[T]`, `AssertQueued[T]` |
| `Notification` with `via()` and `toMail()`, `toVonage()`, `toSlack()` | a type with `Messages(ctx context.Context, notifiable) (notification.Messages, error)` |
| `route(...)`, `__(...)` inside a mailable or notification | `urls.Route(ctx, ...)`, `lang.Get(ctx, ...)` with the `ctx` that `Build` or `Messages` receives |
| `Mail::to($u)->locale('es')`, `HasLocalePreference` | `mail.To(&user).Locale("es")`, a `PreferredLocale() string` method on `models.User` |
| `routeNotificationForMail()` | `MailAddress()`, `SMSNumber()`, `SlackRoute()` on the notifiable |
| `$user->notify(...)`, `Notification::send(...)` | `notification.Send(ctx, n, &user)` or `notification.Queue(ctx, n, &user)` |
| `ShouldBroadcast` with `broadcastOn()` | `BroadcastOn() []broadcast.Channel` on any event |
| `ShouldBroadcastNow` | `BroadcastNow() bool` returning `true` |
| `broadcastWith()`, default public properties | the event's JSON encoding |
| Reverb and Echo | Reverb (`laravel reverb:start` locally), Echo unchanged |

- **Queued mail is rendered at queue time**: "Laravel renders the email when you queue it, and encrypts it with your application key". On PHP a queued mailable is serialized, the worker reads its models again, and it renders then. In Go, "The email's content is fixed when you queue it, so a delayed email shows the order as it was then. When an email must show data as of sending, dispatch a job of your own that loads the data and calls `Send`"
- **Keep the recipient from queue time**: `Mail::to($order->email)` fixed the address when the mailable was queued; only the mailable's models were read again. A job that reads the order again and mails `j.Order.Email` would send to an address changed in the meantime, so the Correct job stores the address in its own `To` field
- **`Send` does not retry**: "Laravel doesn't retry a failed send, so use `Send` in a command, or in a job that retries on its own". The job in the Correct example sets its own `Tries`
- **`ShouldQueue` on a mailable has no equivalent**: the call site chooses `Queue` or `Send`
- **`Build` and `Messages` receive the sender's `ctx`**: "Use the `ctx` that `Build` receives to read your configuration or build a URL", and for a notification, "Use its `ctx` to build URLs or read your configuration." It does not replace `SerializesModels`: "Load the models you need before you send the notification, and give the notification a field for each one, because a query in `Messages` runs again for every notifiable." Text is translated in the sender's language, in the recipient's when the recipient has a `PreferredLocale` method ("Give your `User` model a `PreferredLocale` method so Laravel automatically uses that locale whenever you send mail or a notification to that user"), or in the one you pass to `Locale`, so "translate your text inside the mailable's template, its `Build` method, or a notification's `Messages` method rather than in the handler that queues it"
- **Notifications are rendered at queue time too**: "`Queue` builds and renders every message right away", one job per notifiable and channel. There is no `database` channel (`port-missing-features`)
- **Broadcast payloads come from JSON**: "Laravel builds the broadcast payload from the event's JSON encoding, so the event's `json` tags decide what the browser receives." PHP sends public properties; Go sends exported fields, so tag a secret `json:"-"` as you would hide it from PHP's payload
- **Transactions**: mail, notifications and broadcasts queued with a transaction's `ctx` wait for the commit, and a rollback discards them. "`Send` doesn't wait for the commit, so queue the notifications you send inside a transaction"
- **Tested on go.laravel.com v0.5.0** (database queue, a mail transport that records what it delivers): the order's status changed from `pending` to `shipped`, and its email from `a@example.com` to `new@example.com`, after the email was queued and before the worker ran. The Incorrect `Queue` delivered one email, `Your order is pending.`; the Correct job delivered one email, `Your order is shipped.`; both went to `a@example.com`. A mailable whose `Build` called `urls.Route(ctx, "orders.show", m.OrderID)`, queued from a test, was delivered with `http://example.com/orders/7`. A mailable that translated its text with `lang.Get(ctx, ...)` in `Build`, queued three times, was delivered in English to a plain address, in Spanish to a recipient whose `PreferredLocale` returned `es` (no `Locale` call), and in French with `.Locale("fr")`. The notification and broadcasting rows rest on the docs; no lab test ran them for this rule

## Incorrect

Both versions send this mailable:

```go
package mails

import (
	"context"
	"fmt"

	"go.laravel.com/mail"

	"app/models"
)

type OrderStatus struct {
	Order models.Order
}

func (m OrderStatus) Build(ctx context.Context) mail.Message {
	return mail.Message{
		Subject: fmt.Sprintf("Order #%d", m.Order.ID),
		Text:    "Your order is " + m.Order.Status + ".",
	}
}
```

```go
package notify

import (
	"context"

	"go.laravel.com/mail"

	"app/mails"
	"app/models"
)

// ❌ Mail::to($order->email)->queue(new OrderStatus($order)): Queue renders the email now,
// so it shows the order as it is now, not as it is when the worker sends it
func OrderStatus(ctx context.Context, order models.Order) error {
	return mail.To(mail.Addr(order.Email)).Queue(ctx, mails.OrderStatus{Order: order})
}
```

## Correct

```go
package notify

import (
	"context"
	"time"

	"go.laravel.com/mail"
	"go.laravel.com/queue"

	"app/mails"
	"app/models"
)

// SendOrderStatus keeps the address the email was meant for when it was
// queued, as PHP's Mail::to($order->email) did, and reads the order again
// when the worker runs
type SendOrderStatus struct {
	To    string       `json:"to"`
	Order models.Order `queue:"model"`
}

func (SendOrderStatus) JobOptions() queue.Options {
	return queue.Options{Tries: 3, Backoff: []time.Duration{10 * time.Second, time.Minute}}
}

func (j SendOrderStatus) Handle(ctx context.Context) error {
	return mail.To(mail.Addr(j.To)).Send(ctx, mails.OrderStatus{Order: j.Order})
}

// ✅ The email shows the order as of sending, as a queued mailable did on PHP
func OrderStatus(ctx context.Context, order models.Order) error {
	_, err := queue.Dispatch(ctx, SendOrderStatus{To: order.Email, Order: order})
	return err
}
```

List `notify.SendOrderStatus{}` in `jobs.All` (`port-plan`). When the email should show the order as it was when the customer acted, such as a receipt, plain `Queue` is the right call.

Reference: `<docs>/mail.md` (Writing mailables, Sending mail, Queueing mail, Testing) · `<docs>/notifications.md` (Writing notifications, Notifiables, Sending notifications, Queueing notifications) · `<docs>/broadcasting.md` (Broadcasting events, The payload, Queues and transactions) · `<docs>/queues.md` (Models in jobs) · `<docs>/localization.md` (Queued jobs and emails, Writing in the recipient's language, User preferred locales) · Internal: `async-jobs-and-queues`, `port-plan`, `port-missing-features`, `test-pest-to-go-test`
