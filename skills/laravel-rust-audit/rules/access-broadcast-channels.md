---
title: Authorize Every Private and Presence Channel
impact: HIGH
impactDescription: Stops guests and other users from subscribing to broadcasts meant for someone else
tags: laravel-rust, audit, broadcasting, websockets, reverb, channels, authorization
---

## Authorize Every Private and Presence Channel

**Impact: HIGH (Stops guests and other users from subscribing to broadcasts meant for someone else)**

## Why It Matters

- **Risk**: The docs warn: "Registering a channel does not require authentication on its own. A callback that returns `true` without checking the user allows guests to subscribe as well." New apps ship a sample `example-channel` in `src/routes/channels.rs` that returns `true`
- **Impact**: Anyone, signed in or not, receives order updates, chat messages or notifications broadcast on that channel
- **How to find it**: Read `src/routes/channels.rs` (and any file passed to `.channels(..)` in `src/app.rs`). For every `channel.private(..)` and `channel.presence(..)`, check that the callback extracts `Authenticated<User>` and compares the user with the bound record. Then grep for what is broadcast on each channel name: a channel nothing broadcasts on is Hardening, not a finding
- **Presence channels**: the `Member` data a callback returns is visible to every subscriber, so it should hold only fields they may all see

## Incorrect

```rust
use laravel::broadcast::Channels;

// ❌ Any visitor may subscribe to any post's channel
pub fn routes(channel: &mut Channels) {
    channel.private("posts.{post}", async || true);
}
```

## Correct

```rust
use laravel::broadcast::Channels;
use laravel::prelude::*;

use crate::models::{Post, User};

// ✅ Guests get 403 before the callback runs; other users are denied
pub fn routes(channel: &mut Channels) {
    channel.private("posts.{post}", post_owner);
}

async fn post_owner(post: Post, user: Authenticated<User>) -> bool {
    post.user_id == user.id
}
```

"Extracting `Authenticated<User>` denies guests with a `403` response automatically without calling your callback". Channel parameters bind models like routes do, and a missing record is rejected with `403`.

## Why

- **Same rule as routes**: A channel carries data; who may read it is an authorization decision
- **Proving it**: Tests run with `BROADCAST_CONNECTION=discard`. Before relying on a test of `POST /broadcasting/auth`, check that it accepts a user who should be allowed; if it answers `403` for everyone, the test proves nothing, so grade from the callback's source and say so

Reference: `<docs>/broadcasting.md` (Authorizing subscriptions) · Internal: `access-authorize-records`, `audit-verdicts`
