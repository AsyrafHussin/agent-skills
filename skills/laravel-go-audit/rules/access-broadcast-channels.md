---
title: Read Every Channel Callback in routes/channels.go for an Ownership Check
impact: CRITICAL
impactDescription: Finds private channels any signed-in user, or any guest, can subscribe to
tags: laravel-go, audit, broadcasting, channels, websockets, authorization
---

## Read Every Channel Callback in routes/channels.go for an Ownership Check

**Impact: CRITICAL (Finds private channels any signed-in user, or any guest, can subscribe to)**

## Why It Matters

- **Risk**: A private channel is only as private as its callback. `/broadcasting/auth` runs the callback registered for the channel's pattern and signs a grant when it returns `true`. Since v0.2.0, `channel.Private` and `channel.Presence` pass the signed-in user to the callback: "Laravel rejects unauthenticated guests with a `403` before running your callback, so `user` is never `nil`." So guests are no longer the hole; a callback that returns `true` without comparing the record with `user` lets every signed-in user listen to every order's updates
- **The starter ships one**: "New applications include a sample `example-channel` in `routes/channels.go` that authorizes any signed-in user; replace it with your own channels"
- **Guests can still get in** through `channel.PrivateRequest` and `channel.PresenceRequest`, which "pass only `*web.Request` and leave guest checks to your callback", and on an app still on 0.1.x, where `channel.Private` callbacks took only the request and ran for guests too. A `PrivateRequest` callback that returns `true` signs a grant for a guest
- **Presence channels**: the `*broadcast.Member` is what other subscribers see. "Only include member fields that every subscriber on the channel may see, and take them from the signed-in user, never from the request's input"
- **Impact**: Live order status, messages or notifications of other users, pushed to anyone who subscribes
- **How to find it**:
  - `route:list --json` shows only `POST /broadcasting/auth` (handler `go.laravel.com/routing.(*Channels).Authorize`), not the channels. Read `routes/channels.go` (the function `bootstrap/app.go` passes as `Routes.Channels`) and any package that calls `app.Channels`
  - For each `channel.Private(` and `channel.Presence(`: does the callback load the record (`model.FromRoute`) and compare it with `user`? `grep -n 'return true, nil' routes/channels.go` finds open private callbacks. A presence callback returns a `*broadcast.Member`, so an open one is a `return &broadcast.Member{...}, nil` reached without an ownership check: read each `channel.Presence(` callback in full, and check that its `Info` comes from `user`
  - For each `channel.PrivateRequest(` and `channel.PresenceRequest(`: the callback must refuse guests itself (`r.User[models.User]() == nil`), or check a token it can verify
  - Then grep the events for `broadcast.Private(` and `broadcast.Presence(` to see what each channel carries; that sets the severity
- **Tested on go.laravel.com v0.5.0** (with `BROADCAST_CONNECTION=reverb` and test keys): with the Incorrect callback, Alice got `200` and a signed `auth` grant for `private-orders.{Bob's order}`, and a guest got `403`. The starter's `example-channel` gave a signed-in user `200` and a guest `403`. A `channel.PrivateRequest` callback that returns `true` gave a guest `200` and a grant. With the Correct callback Alice and the guest got `403`, Bob `200`, an order ID with no row `403`, and a channel that is not registered (`private-invoices.1`) `403`. A guest got `403` from a `channel.Presence` callback, which did not run

## Incorrect

```go
package routes

import (
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

func Channels(channel *routing.Channels) {
	channel.Private("orders.{order}", order)
}

// ❌ Laravel refuses guests, but any signed-in user may listen to any order
func order(_ *web.Request, _ *models.User) (bool, error) {
	return true, nil
}
```

## Correct

```go
package routes

import (
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

func Channels(channel *routing.Channels) {
	channel.Private("orders.{order}", order)
}

// ✅ Only the order's owner may listen to its updates
func order(r *web.Request, user *models.User) (bool, error) {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return false, err
	}

	return order.UserID == user.ID, nil
}
```

## Why

- **The callback is the policy for the channel**: compare the record's owner with `user`, as a handler's policy would
- **Some errors are refusals**: an error that would respond with `401`, `403` or `404` becomes a `403` for the subscription, so a missing order (`model.FromRoute` fails with a `404`) is refused. "Any other error fails the request as it would fail a handler"
- **Severity**: a channel that carries personal data to other users is High (to guests, through `PrivateRequest` or on 0.1.x, the same or higher); an open channel nothing broadcasts on, such as the starter's example, is Hardening

Reference: `<docs>/broadcasting.md` (Authorizing subscriptions, Testing) · Internal: `access-authorize-records`, `audit-verdicts`
