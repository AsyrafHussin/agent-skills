# Laravel for Rust Testing - Complete Guide

**Version:** 1.5.0
**Laravel for Rust:** 0.7.x (tested 0.7.0)
**Rust:** 1.99+
**Organization:** AsyrafHussin
**Date:** January 2027

## Overview

Testing apps built with Laravel for Rust (the `laravel-rust` crate) with `#[laravel::test]`. Contains 21 rules across 6 categories. Each rule shows a test that passes while the app is broken (or fails for the wrong reason, or is flaky), and the test to write. Every example compiles against `laravel-rust` 0.7.0, and each "Tested on laravel-rust 0.7.0" note records what a test on that version showed.

Laravel for Rust is in beta: check APIs against the docs bundled with the installed version. A new app ships `testing-laravel-rust-apps` in `.agents/skills/`; this guide complements it. To move an app to a new release, use the shipped `upgrading-laravel-rust` skill (from 0.5.x, it follows the v0.6.0 and v0.7.0 sections of the upgrade guide: login attempts are throttled by default, so a test that posts more than five wrong passwords for one email gets `429`; `RelationCount` is now `RelationAggregate<u64>`; a few default table names changed). For app code use `laravel-rust-best-practices`; for a security audit, `laravel-rust-audit`.

## Categories

This guide is organized into 6 categories:

1. **Fakes** (CRITICAL) — Binding and ordering fakes, the sync queue, stacked fakes, the HTTP client, mail, storage, flags
2. **HTTP** (CRITICAL) — Real logins, API tokens and scopes, the authorization matrix, exhaustive, validation and error assertions
3. **Setup** (HIGH) — Isolation and IDs, app factories, factories and seeding
4. **Database** (HIGH) — Awaited, specific database assertions
5. **Background Work** (HIGH) — Job outcomes, commands and scheduled work, workflows, background tasks
6. **Time** (MEDIUM) — Time travel

## Reviewing a Test Suite

Search the tests for these patterns. A match is a place to read, not a finding.

| Search for | What to confirm | Rule |
|---|---|---|
| `let _ = ` with `::fake(`, or a bare `queue::fake();` statement | The fake is bound to a named variable (`storage::fake` and `feature::fake` are the exceptions) | `fake-bind-before-use` |
| `app.swap(`, `app.swap_as(` or `storage::fake(` after a request or after setup code that uses the service or a disk; a swap of a different type than the app resolves | Fakes and swaps of the same type come before anything resolves them | `fake-bind-before-use`, `fake-storage-and-flags` |
| Tests of handlers that dispatch jobs, without `queue::fake()`; `assert_pushed_where` where the count matters | The job ran inline on `sync`; delays, retries and uniqueness untested; `assert_pushed_times` | `fake-queue-vs-sync` |
| `event::fake()` with `queue::fake()`, `notification::fake()` with `mail::fake()`, or `mail::fake()` with `queue::fake()`, in one test | The negative assertions still mean something for the path under test | `fake-stacked-fakes` |
| `process::fake()` without `prevent_stray_processes()`; `client::fake()` without `prevent_stray_requests()` or a final failing `"*"` pattern; a `"*"` pattern first; host-only patterns; `url().contains(` | Full-URL patterns, exact URL assertions and the count, a final `"*"` that fails | `fake-http-client-strict` |
| `assert_sent` / `assert_not_sent` for mail the code queues; `assert_queued_to` / `assert_sent_to` as the only recipient check where nobody else may receive the email | `assert_queued`; `assert_sent_times(0)`; `to()`, `cc()` and `bcc()` in `assert_queued_where` or `assert_sent_where` | `fake-mail-sent-vs-queued` |
| `acting_as` in login, logout, session, token-guard or login-event tests | A real login with `with_cookies_from`, or `.token(..)` | `http-real-login-vs-acting-as` |
| API tests that use only `acting_as`, or `acting_as` without `with_scopes` on routes that need a scope | One real token with `.token(..)` (and a wrong one), and `.with_scopes([..])` for each scope | `http-api-tokens` |
| Tests of protected routes with only the owner | Guest and another user too, with the row checked | `http-authorization-matrix` |
| `assert_inertia()` without a status or `.component(..)`; `missing(`; `assert_json(` or `assert_dont_see` as the only proof that data is hidden; `assert_see(` for text that spans HTML tags | The expected status first; the component; `scope` or `assert_json_matches` without `etc()`; `assert_see_text` | `http-exhaustive-assertions` |
| `assert_valid(` as the only success check | The status and the database change | `http-validation-assertions` |
| `assert_error::<` without a status, or without `assert_nothing_reported` / `assert_reported::<T>()` | The status, and the reporting the case calls for | `http-error-assertions` |
| Message assertions on 5xx responses; no test with `APP_DEBUG=false` | A production-like app factory | `setup-app-factories-and-config` |
| `"/posts/1"` and other literal IDs; `std::env::set_var` | IDs from created models; app factories | `setup-isolation-and-ids`, `setup-app-factories-and-config` |
| Factories without `for_` for the parent; shared seed data many tests rely on | Parents attached with `for_`; data built per test | `setup-factories-and-seeding` |
| `assert_database_` or `assert_model_` without `.await` (compiler warning "unused `DatabaseAssertion`") | Awaited, with the changed columns | `db-assertions-awaited-and-specific` |
| `app.job(..)` whose result is never asserted (even if other assertions follow); `assert_deleted()` | An outcome assertion on the result, and the job's effect | `bg-assert-job-outcomes` |
| `assert_output_contains` for status messages; `schedule:run` in tests | `assert_error_output_contains`; the scheduled function | `bg-commands-ticks-and-schedule` |
| `with_step("` names; `assert_step_tries(.., 0)` alone; workflow tests without a state assertion | Exact step names with `assert_step_ran`; the expected final or suspended state | `bg-workflows` |
| Assertions right after a request or command that starts background work | The function tested directly | `bg-background-tasks` |
| `sleep` used to wait for business time; `SystemTime::now`, `ZonedDateTime::now` or `Instant::now` in the code under test | `app.travel(..)`; `laravel::now()` | `time-travel` |
| Requests whose response is never asserted (`.await;` alone), or asserted only with `assert_valid`, `assert_guest` or `assert_dont_see` | A status assertion (`assert_valid` and `assert_dont_see` pass on a `404` from a route that does not exist, and so does `assert_guest` when a `GET` or `HEAD` gets its `404` from a `web` fallback route, as in new apps; since 0.3.0 other methods get a `404` without the fallback or a session, and `assert_guest` panics there) | `http-validation-assertions`, `http-real-login-vs-acting-as`, `http-exhaustive-assertions` |
| Tests whose only subject is a framework API (`client::get`, `cache::put` called directly, with no app code involved) | A test of the app's handler, job or function (a general check, no dedicated rule) | — |
| `feature::fake` in tests about which users or teams get a flag | `fake_using` or the real resolver | `fake-storage-and-flags` |
| `.rs` files in subfolders of `tests/` | A discovered target declares them as modules (`tests/<folder>/main.rs`, or `#[path]` in a `tests/*.rs` file), or a `[[test]]` entry in `Cargo.toml` names them: the tests are compiled and run at all | `setup-isolation-and-ids` |
| Tests that rely on rows from another connection or a separately started worker; no `refresh_database()` in `src/testing.rs` | Only the default connection is isolated; outside processes cannot see test rows | `setup-isolation-and-ids` |

Report each finding with the test name, how it can pass while the app is broken, the rule, and the corrected test.

### References

- [Laravel for Rust](https://laravel.com/rust)
- [Laravel for Rust documentation](https://laravel.com/rust/docs)
- [laravel/rust skeleton](https://github.com/laravel/rust)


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

---

## Fake the Queue to Test Dispatching; Know What the Sync Queue Hides

**Impact: HIGH (Avoids tests where delayed jobs run at once, retries never happen, and a failing job turns a working request into a 500)**

## Why It Matters

- **Tests use the sync queue**: "In tests, Laravel routes all jobs to the `sync` connection by default, even when a job, chain, batch, or queued notification specifies another connection. Unless you fake the queue, dispatched jobs execute immediately"
- **What sync hides**: a `.delay(10.minutes())` job runs during the request; a job that releases itself runs once and is never retried; "it does not debounce dispatches"; and a job that fails runs its `failed` hook during the request and, when the handler returns the dispatch's error (`.await?`), turns the request into an error response: a `500`, or the status the job's error carries (a `409` for a `#[status(409)]` error). In production the request succeeds once the job is queued, and the worker retries the job only if its `tries` (or its `retry_for` window, which replaces `tries`) allows it ("By default, a job that returns an error or panics is attempted once and not retried")
- **Test the dispatch with the fake**: `queue::fake()` records jobs instead of running them, "round-trips each job through serialization so serialization bugs fail your test immediately", and "respects database transactions and records jobs only after commit". Assert the job, its data and its delay with `assert_pushed_where`, and how many times it was pushed with `assert_pushed_times::<T>(n)` (`assert_pushed_where` also passes when the job is pushed twice)
- **The fake records `dispatch_sync` too**: under `queue::fake()`, `job.dispatch_sync()` is recorded and `handle` does not run
- **Unique jobs**: "The fake tracks unique jobs without taking locks in your application's cache", so a second dispatch of a `#[job(unique)]` job with the same `unique_id` is not recorded, and `assert_pushed_times::<T>(1)` checks that the duplicate was ignored. Since 0.5.0, awaiting a dispatch returns `Option<JobId>` (`queue::bulk` gives `Vec<Option<JobId>>`, `queue::chain` gives `Option<ChainDispatched>`): `None` "when a unique job already holds its lock", so a test can also assert that the second dispatch returned `None`. On `sync`, two dispatches awaited one after the other both run and both return `Some`, because the first releases its lock before the second starts; a dispatch that overlaps one still holding the lock is ignored and returns `None`
- **Batches**: `assert_batched_job_where::<T>(..)` and `assert_batched_job_times::<T>(n)` check the jobs inside dispatched batches, chains included; `assert_pushed` does not see them
- **Queued mail is a job too**: with `queue::fake()` alone, `mail::to(..).queue(..)` is recorded on the queue fake, so `assert_nothing_pushed()` fails in a handler that queues mail
- **Test the job separately** with `app.job(..)` (`bg-assert-job-outcomes`)
- **Tested on laravel-rust 0.7.0**: without a fake, a job dispatched with a 10-minute delay ran during the request; a `tries = 3` job that released itself ran once; a failing job made the request return `500`, and one failing with a `#[status(409)]` error made it return `409`. With the fake, a `#[job(unique)]` job dispatched twice with the same `unique_id` was recorded once, the first dispatch returning `Some` and the second `None`; without it, two dispatches awaited one after the other both ran and both returned `Some`, while of two overlapping dispatches one ran and the other returned `None`; two jobs in a `queue::batch` passed `assert_batched_job_times(2)` while `assert_not_pushed` also passed for that job type

## Incorrect

```rust
use app::models::{Order, User};
use laravel::testing::prelude::*;

// ❌ The receipt job runs inline on sync: its delay is ignored, and if it fails the request is a 500
#[laravel::test]
async fn shipping_sends_a_receipt_later(app: Application) -> laravel::Result<()> {
    let customer = User::factory().create().await?;
    let order = Order::factory().for_(Order::user, &customer).create().await?;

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

// ✅ The dispatch, its data and its delay, without running the job
#[laravel::test]
async fn shipping_queues_a_receipt_for_later(app: Application) -> laravel::Result<()> {
    let customer = User::factory().create().await?;
    let order = Order::factory().for_(Order::user, &customer).create().await?;

    let queue = queue::fake();

    app.post(format!("/orders/{}/ship", order.id)).acting_as(&customer).await.assert_redirect();

    queue.assert_pushed_where::<SendReceipt>(|job| job.order_id == order.id && job.delay() == 10.minutes());
    queue.assert_pushed_times::<SendReceipt>(1);

    Ok(())
}
```

## Why

- **The test checks the contract between the request and the worker**: what is queued, with what data, and when
- **No false 500s or false passes** from running jobs inline

Reference: `<docs>/queues.md` (Testing, Faking the queue) · `<docs>/testing.md` (Fakes) · Internal: `fake-bind-before-use`, `bg-assert-job-outcomes`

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
- **Tested on laravel-rust 0.7.0**: with `event::fake()` and `queue::fake()` both active, `queue.assert_nothing_pushed()` passed although the `OrderPlaced` listener queues a job; with `queue::fake()` alone, the job was pushed. With `mail::fake()` and `queue::fake()`, a queued email was recorded by the mail fake and the queue fake saw nothing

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

---

## Make the HTTP Client Fake Strict, Specific First, and Assert the Requests

**Impact: HIGH (Prevents tests that pass with a wrong URL because every unmatched request gets an empty 200)**

## Why It Matters

- **Unmatched requests succeed**: with `client::fake()`, "every request receives an empty `200` response", and "Unmatched requests receive an empty `200` by default". A misspelled URL or host still "works"
- **Strict mode**: `.prevent_stray_requests()` makes any request no pattern matches return an error (the app may still catch it, so assert the response too). That request is not recorded, so `assert_sent_count` does not count it: a handler that catches the error and then calls the right URL still passes. To record every unexpected request, register a final `"*"` pattern that answers with a failure, such as `.with("*", 500)`
- **Patterns are not anchored at the start of the URL**: the fake puts a `*` in front of every pattern, so `"api.example.com/*"` also matches `wrong-api.example.com`, and even a full-URL pattern matches `https://wrong.example/https://api.example.com/rates/usd`. Register the full URL, and assert the exact URL sent: that assertion, not the pattern, rejects a wrong host
- **Order**: patterns match "in registration order", so a catch-all registered first answers everything; register specific patterns first
- **Assert what was sent**: `http.assert_sent(|request| ..)` and `http.assert_sent_count(n)`. Faked requests "still execute client hooks and retry logic, without sleeping between retries", so retries count
- **Sequences**: `client::sequence().push(503).push(json!(..))` for a failure then a success; an exhausted sequence fails unless `when_empty` sets a fallback
- **Processes too**: `process::fake()` answers every unmatched command with success and empty output, the same trap; add `.prevent_stray_processes()`
- **The fake's limits**: "Third-party SDKs that create their own internal HTTP client bypass this fake"; test them behind a swapped service (`fake-bind-before-use`)
- **Tested on laravel-rust 0.7.0**: a bare `client::fake()` answered an unfaked URL with `200` and an empty body; a catch-all registered before a specific pattern won; `"api.example.com/*"` matched `https://wrong-api.example.com/rates`; with `prevent_stray_requests`, the stray request made the handler fail with `500`, and a stray request followed by the right one left `assert_sent_count(1)` passing; with a final `.with("*", 500)` instead, the same two requests counted 2

## Incorrect

```rust
use laravel::http::client;
use laravel::testing::prelude::*;

// ❌ Any URL gets an empty 200, and nothing checks what was sent: with a typo in the API host this
// passes if the handler accepts an empty body, and fails for the wrong reason (a decode error) if not
#[laravel::test]
async fn the_rate_is_fetched(app: Application) {
    let _http = client::fake();

    app.get("/rates/usd").await.assert_ok();
}
```

## Correct

```rust
use laravel::http::client;
use laravel::testing::prelude::*;

// ✅ Any other URL gets a recorded 500, the exact rate comes back, and only the exact URL and method were sent
#[laravel::test]
async fn the_rate_is_fetched(app: Application) {
    let http = client::fake()
        .with("https://api.example.com/rates/usd", json!({ "rate": 1.08 }))
        .with("*", 500);

    app.get("/rates/usd").await.assert_ok().assert_exact_json(json!({ "rate": 1.08 }));

    http.assert_sent(|request| request.method() == "GET" && request.url() == "https://api.example.com/rates/usd");
    http.assert_sent_count(1);
}
```

## Why

- **Wrong URLs show up** instead of passing on an empty 200: the final `"*"` answers any other URL with a recorded `500`, so the count catches an extra request even when the handler recovers, and the exact URL assertion catches one a pattern still matched
- **A wrong value fails**: `assert_exact_json` rejects `11.08` where `assert_see("1.08")` would accept it
- **The test documents the integration**: which endpoint, how many calls

Reference: `<docs>/http-client.md` (Testing, Stray requests, Response sequences) · Internal: `fake-bind-before-use`

---

## Assert Sent or Queued Mail to Match the Code, and Render Mailables to Check Content

**Impact: MEDIUM (Avoids mail assertions that fail for the wrong reason or cannot express "not sent now")**

## Why It Matters

- **Sent and queued are different**: "`send` and `send_background` count as sent, and `queue` counts as queued". Assert the one the code uses: `assert_sent`, or `assert_queued` / `assert_queued_where` (with `q.delay()` for delayed mail), and the count with `assert_queued_times::<T>(n)`
- **`assert_not_sent` covers both**: it means "No mailable of type `T` was sent or queued", so it fails for a queued email. To assert that it was not sent during the request, use `assert_sent_times::<T>(0)`
- **Rendering is checked**: the fake "reads each file attached ... so a template error or a missing attachment fails the test, even for an email you queue". For the subject and body, `mail::render(mailable)?` returns the rendered email
- **Recipients from the fixture**: derive the expected address from the models the test created, not a literal the handler might also hard-code. `assert_queued_to::<T>(recipient)` and `assert_sent_to::<T>(recipient)` (new in 0.4.0), like `has_to`, check only that the address is among the `To` recipients; check `to()`, `cc()` and `bcc()` in `assert_queued_where` for queued mail, or `assert_sent_where` for sent mail, when nobody else may receive it
- **Notifications**: `notification::fake()` records sent and queued notifications and "still builds and renders each message"; while it is active, mail does not reach the mail fake
- **Tested on laravel-rust 0.7.0**: for a queued email, `assert_sent` and `assert_not_sent` both failed, and `assert_queued`, `assert_sent_times(0)` and `assert_queued_to` passed; `assert_queued_to` also passed for an email queued to two addresses, and `assert_sent_to` failed for it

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

---

## Fake Storage Before Anything Uses the Disk, and Pin Feature Flags With feature::fake

**Impact: MEDIUM (Prevents test uploads landing in real storage, fakes that error because a disk was already used, and flaky flag-dependent tests)**

## Why It Matters

- **Storage**: "Call `storage::fake` at the start of a test". It returns a `Result`: `let disk = storage::fake("public")?;`. Called after anything has resolved any disk (not only the one being faked), it errors with `install storage fakes before resolving disks`. Without it, uploads go to the project's real `storage/` and stay there. "Each test's fake is isolated to its own application"
- **Assertions**: `disk.assert_exists(path).await` and `disk.assert_missing(path).await`
- **Fake uploads**: "Because `Attachment::fake` fills the file with zero bytes, validation rules that inspect file contents (`image` or `mimes`, for example) will reject it." For images, `Attachment::fake_image(name, width, height)` "generates a valid PNG"
- **Feature flags**: tests use the memory store; `feature::fake(features::new_api, true)` pins a flag "for the remainder of the test", for every scope. It takes the flag and its value and returns nothing, so there is no handle to bind. When the test is about which users or teams get the flag, use `fake_using` (varies by scope) or the real resolver instead. Prefer either to fixing lotteries
- **Cache**: "Each test runs with an isolated application and starts with an empty cache", in memory; it follows `app.travel`, so travelling can expire keys a test uses as probes
- **Tested on laravel-rust 0.7.0**: a handler that wrote to the default disk, run without a storage fake, created a real file in `storage/app/private`; `storage::fake` after that request returned the error above

## Incorrect

```rust
use app::models::User;
use laravel::http::client::Attachment;
use laravel::storage;
use laravel::testing::prelude::*;

// ❌ The request resolves the disk first: the late fake errors, and the upload went to real storage
#[laravel::test]
async fn avatars_are_stored(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    app.post("/avatar")
        .acting_as(&user)
        .attach("avatar", Attachment::fake_image("me.png", 64, 64))
        .await
        .assert_redirect_to("/profile");

    let disk = storage::fake("public")?;
    disk.assert_exists(&format!("avatars/{}.png", user.id)).await;

    Ok(())
}
```

## Correct

```rust
use app::models::User;
use laravel::http::client::Attachment;
use laravel::storage;
use laravel::testing::prelude::*;

// ✅ The fake comes first, the request uploads a real image, and the path uses the created user's ID
#[laravel::test]
async fn avatars_are_stored(app: Application) -> laravel::Result<()> {
    let disk = storage::fake("public")?;
    let user = User::factory().create().await?;

    app.post("/avatar")
        .acting_as(&user)
        .attach("avatar", Attachment::fake_image("me.png", 64, 64))
        .await
        .assert_redirect_to("/profile");

    disk.assert_exists(&format!("avatars/{}.png", user.id)).await;

    Ok(())
}
```

## Why

- **No files left behind** in the project
- **Flags and storage are deterministic** for every run

Reference: `<docs>/filesystem.md` (Testing) · `<docs>/feature-flags.md` (Testing) · `<docs>/cache.md` (Testing) · `<docs>/testing.md` (Uploading files) · Internal: `fake-bind-before-use`, `time-travel`

---

## Test Login, Logout and Session Middleware With a Real Login, Not acting_as

**Impact: CRITICAL (Prevents logout, session and guard tests that pass while the feature is broken)**

## Why It Matters

- **What `acting_as` does**: it sets the user on one request. "The user isn't stored in the session, and `Authenticate::via` doesn't run its guard. Redirects that the request follows are sent as the same user, even after a handler logs the user out." It is a method on the request: `app.get(..).acting_as(&user)`, not `app.acting_as(&user)` (which does not compile)
- **What that hides**: a logout that never logs out still passes `assert_guest()`, because the session never held the user. A token guard never runs, so a broken token check still passes. Global middleware that reads the user (`request.user()`, `Auth<User>`) sees it under `acting_as`, although in production global middleware runs before the session starts and sees no user
- **No login events**: "Authenticating a user with a request guard or `acting_as` in a test doesn't dispatch login events." A listener for `LoggedIn<User>` (new in 0.4.0) runs only on a real login
- **Failed logins are throttled** (since 0.6.0): `attempt` and `validate` "allow five attempts per minute for each login from the same client network", and tests share one address, so a test that posts a sixth wrong password for one email gets `429` (JSON) or a wait message on the login field, even with the right password. Travel a minute (`app.travel(1.minutes())`) or use another email between the batches
- **Use it for**: ordinary pages and actions where who the user is matters, not how they signed in
- **Real login**: post the login form, then carry its cookies: `app.post("/logout").with_cookies_from(&login)`. For token-guarded APIs, send the token: `.token("..")`
- **CSRF in tests**: the test client sends `Sec-Fetch-Site: same-origin`, so CSRF protection passes without a token. If a form's token handling matters, test that path explicitly by sending `.header("sec-fetch-site", "cross-site")`: a missing token then gets `403` with an `X-CSRF-Error: token-mismatch` header (since 0.3.0; `419` on 0.2.x), so assert `assert_forbidden()` and that header, and check that nothing changed
- **Guests**: they are redirected to the page marked `#[auth::page(login)]`; "A request expecting JSON, or an application without a login page, receives a `401` instead"
- **Old cookies after logout**: a browser keeps the cookie logout sent, but an attacker may hold a copy of the one login sent. Request a protected page with both. This proves revocation only on a server-side session driver: tests use `SESSION_DRIVER=memory`, and with the `cookie` driver "a copy of an old session cookie remains valid until it expires", so run the test with the driver production uses
- **Tested on laravel-rust 0.7.0**: with `acting_as`, `assert_guest()` passed after a logout handler that did nothing; with a real login and `with_cookies_from`, the same assertion failed with `expected no user to be logged in`; after a real logout on the `memory` driver, the original login cookie was redirected to `/login`; a signed-in `POST` with `Sec-Fetch-Site: cross-site` and no token got `403` with `X-CSRF-Error: token-mismatch`, and wrote nothing; a `LoggedIn<User>` listener did not run for an `acting_as` request and ran for a real login; after five wrong passwords, the sixth attempt and then the right password got `429`, and after `app.travel(1.minutes())` the right password logged in

## Incorrect

```rust
use app::models::User;
use laravel::testing::prelude::*;

// ❌ Passes even if logout does nothing: acting_as never put the user in the session
#[laravel::test]
async fn users_can_log_out(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    app.post("/logout").acting_as(&user).await.assert_redirect().assert_guest();

    Ok(())
}
```

## Correct

```rust
use app::models::User;
use laravel::model::create;
use laravel::testing::prelude::*;

// ✅ A real login whose cookie opens a protected page; after logout, neither the new cookie nor the original one opens it
#[laravel::test]
async fn users_can_log_out(app: Application) -> laravel::Result<()> {
    let user = create!(User::factory() { password: "password" }).await?;

    let login = app.post("/login").form([("email", user.email.as_str()), ("password", "password")]).await;
    login.assert_authenticated_as(&user);
    app.get("/dashboard").with_cookies_from(&login).await.assert_ok();

    let logout = app.post("/logout").with_cookies_from(&login).await;
    logout.assert_redirect_to("/").assert_guest();

    app.get("/dashboard").with_cookies_from(&logout).await.assert_redirect_to("/login");
    app.get("/dashboard").with_cookies_from(&login).await.assert_redirect_to("/login");

    Ok(())
}
```

## Why

- **The test exercises the session**, which is what login and logout change
- **Guards and middleware run** as they do for real users
- **Logout is proven to revoke the session**, not only to replace the browser's cookie

Reference: `<docs>/authentication.md` (Testing) · `<docs>/testing.md` (Acting as a user) · Internal: `http-authorization-matrix`

---

## Test API Routes with a Real Token, and Scopes with with_scopes

**Impact: CRITICAL (Prevents API tests that pass when the route has no guard, when tokens are not turned on, or when a read-only token can delete data)**

## Why It Matters

- **`acting_as` skips the request guard**: "`acting_as` works on routes that a request guard protects too, without running the guard." An app that never called `auth.tokens()` passes every `acting_as` test while every real token gets `401`
- **`acting_as` grants every scope**: "Without `with_scopes`, the user is granted every scope", so a write route that forgot `RequireScopes` passes. Test each scope a route needs with `.acting_as(&user).with_scopes([..])`: "The test doesn't need to create a token"
- **Send one real token the way clients do**: create it with `PersonalAccessToken::create`, call the route with `.token(token.plain_text())`, and check a wrong token and no token too. A rejected token gets `401` with `WWW-Authenticate: Bearer error="invalid_token"`
- **No session on API routes**: a bearer token "doesn't log the user in to your `web` routes"
- **Tested on laravel-rust 0.7.0**: with `auth.tokens()` removed, the `acting_as` test still passed and the Correct token test failed at `PersonalAccessToken::create` (``personal access tokens are off: turn them on with `auth.tokens()` in `with_auth` ``); with `RequireScopes` left off the delete route, the Incorrect test passed and a read-only `with_scopes` request deleted the order (`204` instead of `403`)

## Incorrect

```rust
use app::models::{Order, User};
use laravel::testing::prelude::*;

// ❌ The guard never runs, so a broken or missing guard passes
#[laravel::test]
async fn the_api_returns_the_current_user(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    app.get("/api/me").acting_as(&user).await.assert_ok().assert_json_path("id", user.id);

    Ok(())
}

// ❌ acting_as grants every scope, so a delete route without a scope check passes
#[laravel::test]
async fn users_can_delete_their_orders(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;
    let order = Order::factory().for_(Order::user, &user).create().await?;

    app.delete(format!("/api/orders/{}", order.id)).acting_as(&user).await.assert_no_content();

    Ok(())
}
```

## Correct

```rust
use app::models::{Order, User};
use laravel::auth::PersonalAccessToken;
use laravel::testing::prelude::*;

// ✅ The token guard runs with a real token; a wrong token and no token are rejected
#[laravel::test]
async fn the_api_returns_the_tokens_user(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;
    let token = PersonalAccessToken::create(&user, "test").await?;

    app.get("/api/me").token(token.plain_text()).await.assert_ok().assert_json_path("id", user.id);
    app.get("/api/me")
        .token("wrong-token")
        .await
        .assert_unauthorized()
        .assert_header("www-authenticate", r#"Bearer error="invalid_token""#);
    app.get("/api/me").header("accept", "application/json").await.assert_unauthorized();

    Ok(())
}

// ✅ A read-only token cannot delete; the order is still there
#[laravel::test]
async fn a_read_only_token_cannot_delete_orders(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;
    let order = Order::factory().for_(Order::user, &user).create().await?;
    let url = format!("/api/orders/{}", order.id);

    app.delete(&url).acting_as(&user).with_scopes(["orders:read"]).await.assert_forbidden();
    app.assert_model_exists(&order).await;

    app.delete(&url).acting_as(&user).with_scopes(["orders:delete"]).await.assert_no_content();
    app.assert_model_missing(&order).await;

    Ok(())
}
```

The app calls `auth.tokens()` in `with_auth`, creates the tokens table with `laravel::auth::tokens_table!()`, and the delete route has `RequireScopes::all(["orders:delete"])`.

## Why

- **The test runs the code real clients run**: the token lookup, its owner, and the scope check
- **Guests, bad tokens and missing scopes are part of the contract**, and only these requests exercise them

Reference: `<docs>/api-authentication.md` (Issuing tokens, Protecting routes, Checking scopes, Testing) · `<docs>/authentication.md` (Testing) · Internal: `http-real-login-vs-acting-as`, `http-authorization-matrix`

---

## Test Every Protected Action as a Guest, Another User and the Owner, and Check the Row

**Impact: CRITICAL (Catches routes where any user can change another user's records, which happy-path tests never see)**

## Why It Matters

- **The matrix**: for each route that changes or shows a record (and for each role or tenant boundary that decides access), "send requests as different users with `acting_as`, and check each response": a guest (redirect to login, or `401` for JSON or without a login page), another user (`403`, or `404` when the policy hides records), and the owner (success)
- **Check the data too**: a status alone does not prove nothing changed. After each denied request, assert the row still has its old values (`assert_database_has` with the old columns; `assert_model_exists` only checks the row is there). For protected reads, assert the response does not disclose the record
- **Policies are functions**: "a unit test may also call it directly ... `PostPolicy::update(&user, &post)`. `before` runs in a direct call too"
- **What happy-path tests miss**: an update input marked `#[validate(authenticated)]` lets any logged-in user edit any post; only the "another user" case catches it
- **Tested on laravel-rust 0.7.0**: another user's delete returned `403` and the post still existed; the owner's delete redirected and the post was gone

## Incorrect

```rust
use app::models::Post;
use laravel::testing::prelude::*;

// ❌ Only the owner: an endpoint that lets anyone delete any post still passes
#[laravel::test]
async fn owners_can_delete_posts(app: Application) -> laravel::Result<()> {
    let post = Post::factory().create().await?;
    let owner = app::models::User::find_or_fail(post.user_id).await?;

    app.delete(format!("/posts/{}", post.id)).acting_as(&owner).await.assert_redirect();

    Ok(())
}
```

## Correct

```rust
use app::models::{Post, PostPolicy, User};
use laravel::testing::prelude::*;

// ✅ Guest, another user and owner, with the row checked after each denial
#[laravel::test]
async fn only_owners_can_delete_posts(app: Application) -> laravel::Result<()> {
    let owner = User::factory().create().await?;
    let other = User::factory().create().await?;
    let post = Post::factory().for_(Post::user, &owner).create().await?;
    let url = format!("/posts/{}", post.id);

    app.delete(&url).header("accept", "application/json").await.assert_unauthorized();
    app.assert_database_has("posts", json!({ "id": post.id, "title": post.title, "user_id": owner.id })).await;

    app.delete(&url).acting_as(&other).await.assert_forbidden();
    app.assert_database_has("posts", json!({ "id": post.id, "title": post.title, "user_id": owner.id })).await;

    app.delete(&url).acting_as(&owner).await.assert_redirect();
    app.assert_model_missing(&post).await;

    Ok(())
}

// ✅ The policy on its own
#[laravel::test]
async fn the_delete_policy_checks_ownership(_app: Application) -> laravel::Result<()> {
    let owner = User::factory().create().await?;
    let other = User::factory().create().await?;
    let post = Post::factory().for_(Post::user, &owner).create().await?;

    assert!(PostPolicy::delete(&owner, &post));
    assert!(!PostPolicy::delete(&other, &post));

    Ok(())
}
```

## Why

- **Authorization bugs fail a test** instead of reaching production
- **Data, not just status**, proves the denial

Reference: `<docs>/authorization.md` (Testing) · `<docs>/authentication.md` (Redirecting guests) · Internal: `http-real-login-vs-acting-as`, `db-assertions-awaited-and-specific`

---

## Assert the Status First, and Use Exhaustive Matchers for Props and JSON

**Impact: HIGH (Catches leaked fields and error pages that pass assertions written for the success case)**

## Why It Matters

- **`assert_inertia` does not check the status**: an Inertia error page (a `403`, for example) is still an Inertia page, so `.assert_inertia().missing("post")` passes on it. Start with `assert_ok()` (or the status you expect)
- **`missing` checks one key, not the rest**: `.has("user").missing("user.password")` passes while `user.email` and `user.is_admin` are sent. A scoped matcher is exhaustive: "A scoped closure fails if any prop inside the scoped object goes unasserted"; `assert_json_matches` "fails if any key in the response is left unchecked unless you explicitly opt out with `etc()`"
- **`assert_json` is lenient**: it "ignores any extra keys ... as well as extra trailing items in arrays"
- **Negative text checks need a body**: `assert_dont_see` passes on a redirect's empty body. Pair it with the status and an `assert_see` of what must be there
- **Text split by tags**: `assert_see` matches the raw body, so `assert_see("Order shipped")` fails on `Order <strong>shipped</strong>`. `assert_see_text` (new in 0.4.0) checks the body's text "ignoring tags, decoding character references, and collapsing whitespace"; since tags are removed first, use `assert_dont_see_html` to assert that markup is absent
- **Name the component**: `.component("Posts/Show")` checks the component name, and when `resources/js/pages` exists it also checks that the page file exists there; `assert_ok()` and a bare `assert_inertia()` pass when it is missing
- **A typo in a negative assertion passes** (`missing("user.passwrd")`): prefer exhaustive matchers to lists of `missing`
- **Tested on laravel-rust 0.7.0**: `.has("user").missing("user.password")` passed while the page sent `user.email` and `user.is_admin`; `scope("user", ..)` without `etc()` failed with ``unexpected props in Inertia prop `user` ``. `assert_inertia()` passed on a `403` page; `assert_see("Order shipped today")` failed on `Order <strong>shipped</strong>\n  today` and `assert_see_text` passed

## Incorrect

```rust
use app::models::User;
use laravel::testing::prelude::*;

// ❌ Passes while the page sends the user's email and is_admin, and with no status assertion it
// also passes on an Inertia error page that sends a "user" prop without "user.password"
#[laravel::test]
async fn the_profile_hides_the_password(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    app.get(format!("/profiles/{}", user.id))
        .await
        .assert_inertia()
        .has("user")
        .missing("user.password");

    Ok(())
}
```

## Correct

```rust
use app::models::User;
use laravel::testing::prelude::*;

// ✅ Status first; then every prop of "user" is named with its value, so any extra field fails the test
#[laravel::test]
async fn the_profile_sends_only_public_fields(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    app.get(format!("/profiles/{}", user.id))
        .await
        .assert_ok()
        .assert_inertia()
        .component("Profiles/Show")
        .scope("user", |props| props.equals("id", user.id).equals("name", user.name.as_str()));

    Ok(())
}
```

## Why

- **A new column cannot leak silently**: the test lists every field of `user` and its value, so an extra field, or an `id` that is an object, fails. Props outside `user` are not covered; assert them too when the page must not send anything else
- **Error pages fail** tests written for success

Reference: `<docs>/testing.md` (Available assertions, Fluent JSON assertions) · `<docs>/inertia.md` (Testing pages, Scoping assertions) · Internal: `http-validation-assertions`

---

## Assert Validation the Way the Client Gets It, Never With assert_valid Alone

**Impact: HIGH (Prevents validation tests that pass on a 500, and form tests that assert the JSON behaviour)**

## Why It Matters

- **Two behaviours**: a web or Inertia form gets a redirect back with the errors and old input; "A request that expects JSON, or a route in the `api` group, gets a `422 Unprocessable Content`". Send `.form(..)` with `.from(page)` for the first, `.json(..)` for the second, and assert accordingly
- **`from` sets the page to go back to**: `assert_redirect_back_with_errors` needs it, and fails loudly without it. Old input is flashed, except password fields, which "are never flashed"
- **`assert_valid` alone proves nothing**: it checks that there are no validation errors, and a `500`, or a `404` from a route that does not exist, has none. Pair it with the success status, or assert the change in the database
- **Check that nothing was saved** after invalid input
- **Tested on laravel-rust 0.7.0**: `assert_valid(&["title", "body"])` and `assert_valid(&[])` both passed on a `500` response

## Incorrect

```rust
use app::models::User;
use laravel::testing::prelude::*;

// ❌ Passes even if the handler crashes: a 500 has no validation errors
#[laravel::test]
async fn a_valid_post_is_accepted(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    app.post("/posts")
        .acting_as(&user)
        .form([("title", "Hello"), ("body", "World")])
        .await
        .assert_valid(&["title", "body"]);

    Ok(())
}
```

## Correct

```rust
use app::models::User;
use laravel::testing::prelude::*;

// ✅ Success asserted by status and data
#[laravel::test]
async fn a_valid_post_is_saved(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    app.post("/posts").acting_as(&user).form([("title", "Hello"), ("body", "World")]).await.assert_redirect_to("/posts");
    app.assert_database_has("posts", json!({ "user_id": user.id, "title": "Hello", "body": "World" })).await;

    Ok(())
}

// ✅ A form: redirect back with errors and old input; a JSON client: 422; nothing saved either way
#[laravel::test]
async fn a_post_needs_a_title(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    app.post("/posts")
        .acting_as(&user)
        .from("/posts/create")
        .form([("title", ""), ("body", "World")])
        .await
        .assert_redirect_back_with_errors(&["title"])
        .assert_session_has_input("body", "World");
    app.assert_database_count("posts", 0).await;

    app.post("/posts")
        .acting_as(&user)
        .json(json!({ "title": "", "body": "World" }))
        .await
        .assert_unprocessable()
        .assert_invalid_messages(&[("title", "required")]);

    app.assert_database_count("posts", 0).await;

    Ok(())
}
```

## Why

- **Each test checks what users get**: the form redirect, or the API's `422`
- **Success means success**, not "no validation errors"

Reference: `<docs>/validation.md` (Validation responses, Testing) · `<docs>/testing.md` (Sending input, Redirect assertions) · Internal: `http-error-assertions`, `db-assertions-awaited-and-specific`

---

## Assert an Error's Status and Whether It Was Reported, Not Only Its Type

**Impact: HIGH (Catches expected outcomes that are really 500 server errors, and failures that go unreported)**

## Why It Matters

- **`assert_error::<T>()` checks the type only**: an error type without `#[derive(Status)]` is returned as a `500` and reported as a failure, and `assert_error::<BookingConflict>()` still passes
- **Status and reporting tell them apart**: expected outcomes have a non-5xx status, and "Laravel doesn't report them"; 5xx failures are reported. Assert both: the status (`assert_conflict()`, `assert_status(409)`) and `assert_nothing_reported()` (or `assert_reported::<T>()` for a failure you expect)
- **Messages**: tests run with `APP_DEBUG=true`, so a 5xx failure's message is visible in tests and hidden in production. For a request that expects JSON (such as an `api` route or `Accept: application/json`), the JSON error carries `"Server Error"` unless the error was raised for clients with `abort_with` (`setup-app-factories-and-config`), and keeps the message of a non-5xx error such as a `409` either way. With debug off, any other request, an Inertia visit included, gets an error page with the status's reason (`Service Unavailable`, `Conflict`), except a `403` page, which shows the message; on routes whose `HandleInertiaRequests::error_page` names a component, that text (the reason, or a `403`'s message) is the `error.message` prop of the Inertia page. With debug on, a 5xx error shows the debug page instead ("server failures in debug mode still display the debug page"), except to a request that expects JSON, which gets JSON with the real message
- **Tested on laravel-rust 0.7.0**: `assert_error::<BookingConflict>()` passed on a `500` for an error type without a status, and that error was reported; with `#[status(409)]` the response was `409` and nothing was reported

## Incorrect

```rust
use laravel::testing::prelude::*;

// ❌ Passes whether the booking conflict is a 409 or a reported 500
#[laravel::test]
async fn a_taken_slot_is_rejected(app: Application) {
    app.get("/bookings/9").header("accept", "application/json").await.assert_error::<app::errors::BookingConflict>();
}
```

## Correct

```rust
use laravel::testing::prelude::*;

// ✅ The status, the type, and that it is an expected outcome (not reported)
#[laravel::test]
async fn a_taken_slot_is_a_conflict(app: Application) {
    app.get("/bookings/9")
        .header("accept", "application/json")
        .await
        .assert_conflict()
        .assert_error::<app::errors::BookingConflict>()
        .assert_nothing_reported();
}
```

## Why

- **The test pins the contract**: the client gets a `409`, and the error tracker stays quiet
- **A regression to `500` fails the test**

Reference: `<docs>/errors.md` (Errors with their own status, Reporting errors, Testing errors) · `<docs>/testing.md` (Testing errors) · Internal: `setup-app-factories-and-config`, `http-validation-assertions`

---

## Take the Application When a Test Touches the App, and Never Hard-Code IDs

**Impact: HIGH (Avoids tests that panic outside the application, and tests that pass on SQLite and fail on PostgreSQL or MySQL)**

## Why It Matters

- **Two kinds of test**: "a test with no parameters runs as a lightweight unit test without booting an application". A test that uses models, factories, `laravel::config()` or the cache takes `app: Application` (or `_app` when it only needs the app to exist). An `async` test without it that calls a factory panics with `` `a model factory` can only be used inside the application ``
- **Isolation**: "Each test runs with isolated services, clock, and memoized values so concurrent tests never interfere", and "Cargo runs your tests in parallel". With `refresh_database()` (in the starter's `src/testing.rs`), each test's work on the default connection runs in a transaction that is never committed. Other connections are not isolated, and a separate process (a worker you start yourself) cannot see the test's rows
- **IDs keep counting**: "Auto-increment IDs keep counting from one test to the next" on PostgreSQL and MySQL. On a fresh, unseeded SQLite test database they restart at 1 in every test, so `"/posts/1"` passes locally and fails in CI. Use the IDs of the models the test created
- **Tables come from migrations**: "Create tables in migrations, not in tests. On MySQL, a statement like `CREATE TABLE` commits the transaction"
- **Test files in subfolders are not test targets on their own**: Cargo's auto-discovery makes a target of each `tests/*.rs` and `tests/<folder>/main.rs`, nothing deeper. `tests/jobs/receipt.rs` is compiled only if a target reaches it: a module declared from a discovered target (`mod receipt;` in `tests/jobs/main.rs`, or `#[path = "jobs/receipt.rs"] mod receipt;` in a `tests/*.rs` file), or an explicit `[[test]]` entry in `Cargo.toml` with that `path`. The shipped testing skill groups tests this way (declaring each file in `tests/<folder>/main.rs`); check that every test file is reached
- **The library is `app`**: `#[laravel::test]` builds the app with `app::testing::create`, so keep `[lib] name = "app"`
- **Tested on laravel-rust 0.7.0**: an `async` test without `Application` that called `User::factory()` panicked with the message above; on SQLite, parallel tests each saw IDs starting at 1; on PostgreSQL 18, two tests run one after another on the same database copy got consecutive IDs (their values depend on earlier runs on that copy), and the second test saw only its own row

## Incorrect

```rust
use app::models::{Post, User};
use laravel::testing::prelude::*;

// ❌ Hard-coded ID: passes on a fresh SQLite database (IDs restart per test), fails where IDs keep counting
#[laravel::test]
async fn the_first_post_page_loads(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;
    Post::factory().for_(Post::user, &user).create().await?;

    app.get("/posts/1").acting_as(&user).await.assert_ok();

    Ok(())
}
```

## Correct

```rust
use app::models::{Post, User};
use laravel::testing::prelude::*;

// ✅ The test uses the ID of the post it created
#[laravel::test]
async fn the_post_page_loads(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;
    let post = Post::factory().for_(Post::user, &user).create().await?;

    app.get(format!("/posts/{}", post.id)).acting_as(&user).await.assert_ok();

    Ok(())
}

// ✅ Pure logic: no application, a plain unit test
#[laravel::test]
fn slugs_are_lowercase() {
    assert_eq!("Hello World".to_lowercase().replace(' ', "-"), "hello-world");
}
```

## Why

- **Tests pass for the right reason** on every database engine
- **Fast unit tests** where no app is needed, isolated app tests where it is

Reference: `<docs>/testing.md` (Writing tests, Refreshing the database) · Internal: `setup-app-factories-and-config`

---

## Change Settings With an App Factory, and Keep a Production-Like Test

**Impact: HIGH (Avoids tests that only pass because tests run with debug on and in-memory drivers)**

## Why It Matters

- **Per-test settings**: write an app factory and name it in the attribute: `#[laravel::test(app = app_in_euros)]` with `app::testing::configure().with_env("BILLING_CURRENCY", "eur").create()`. Never set `std::env` in a test: tests run in parallel and share the process
- **What tests change**: `src/testing.rs` overrides settings for every test, including `APP_DEBUG=true`, `CACHE_STORE=memory`, `QUEUE_CONNECTION=sync`, `MAIL_MAILER=log` and `SESSION_DRIVER=memory`. `.env.testing`, when present, is read instead of `.env`, "and the overrides in `src/testing.rs` still apply on top of it"
- **What that hides**: with debug on, error responses carry the real message, file and line. "When `APP_DEBUG=false`, Laravel replaces failure messages with `"Server Error"`", so an assertion on a 5xx failure's message passes in tests and fails in production. "The only exception is a failure raised intentionally for clients with `abort_with`", whose message the JSON error keeps. That JSON error is for requests that expect JSON (such as an `api` route or `Accept: application/json`), and it keeps the message of a non-5xx error, such as a `409`, either way. With debug off, other requests, Inertia visits included, get an error page that shows the status's reason instead (`Service Unavailable`, `Conflict`), except a `403` page, which shows the message
- **Keep one production-like test** per important error path, with `APP_DEBUG=false`, asserting what users really see
- **Tested on laravel-rust 0.7.0**: a status-less error's message matched in the default test app; with `APP_DEBUG=false` the JSON `message` was `Server Error` and the same assertion failed. With `APP_DEBUG=false`, an `abort_with(503, ..)` message and a `#[status(409)]` error's message were still in the JSON; on routes behind `HandleInertiaRequests` whose `error_page` returns `"Error"`, an Inertia visit to the same `409` and `503` routes got the `Error` page with `error.message` "Conflict" and "Service Unavailable"

## Incorrect

```rust
use laravel::testing::prelude::*;

// ❌ No status asserted: if the conflict error has no status (a 500), this passes only because
// tests run with APP_DEBUG=true, and production users see "Server Error"
#[laravel::test]
async fn a_double_booking_explains_itself(app: Application) {
    app.get("/bookings/9")
        .header("accept", "application/json")
        .await
        .assert_json_path("message", "This time slot is already booked");
}
```

## Correct

```rust
use laravel::testing::prelude::*;

fn production_like() -> Application {
    app::testing::configure().with_env("APP_DEBUG", "false").create()
}

// ✅ Asserts the status and the message users get, with debug off
#[laravel::test(app = production_like)]
async fn a_double_booking_explains_itself(app: Application) {
    app.get("/bookings/9")
        .header("accept", "application/json")
        .await
        .assert_conflict()
        .assert_json_path("message", "This time slot is already booked");
}

#[laravel::test(app = production_like)]
async fn failures_hide_internal_messages(app: Application) {
    app.get("/reports/broken")
        .header("accept", "application/json")
        .await
        .assert_internal_server_error()
        .assert_json_path("message", "Server Error");
}
```

## Why

- **Tests describe production**, not the debug build of it
- **Per-test configuration** without races between parallel tests

Reference: `<docs>/testing.md` (Configuring your tests) · `<docs>/errors.md` (Debug mode) · Internal: `http-error-assertions`

---

## Build Test Data With Factories, States Before count, and for_ for Parents

**Impact: MEDIUM (Avoids states that do not compile after count, stray parent rows, and tests that depend on shared seed data)**

## Why It Matters

- **States before `count`**: "Always call custom factory state methods before `count` ... (so `User::factory().count(3).unverified()` will not compile)". States apply in order: "later states overriding earlier values"
- **Parents**: `for_(Post::user, &user)` attaches to an existing user, and "the definition's default `user: User::factory()` is skipped so no extra users are created". `recycle(&user)` reuses one model for every matching relationship
- **No `make`**: factories create rows; there is no unsaved `make()` in 0.7.0
- **Hooks**: `insert` "skips model hooks, events, and `after_creating` callbacks"; use `create` when the test relies on them
- **Fake values are fixed per test**: tests "seed the application's faker from the test's name", so values repeat across runs (and change when the test is renamed). `unique()` "only tracks values generated in memory, not existing rows"
- **Seeders**: prefer factories in each test; when a test needs the seed data, `app.seed(seeders::database).await` runs inside the test's transaction (both `seed` and `seed_once` "require `refresh_database`")

## Incorrect

```rust
use app::models::{Post, User};
use laravel::testing::prelude::*;

// ❌ Three posts, each creating its own extra user; and an assertion on the users table that is now wrong
#[laravel::test]
async fn a_user_sees_their_posts(app: Application) -> laravel::Result<()> {
    let _user = User::factory().create().await?;
    Post::factory().published().count(3).create().await?;

    app.assert_database_count("users", 1).await;

    Ok(())
}
```

## Correct

```rust
use app::models::{Post, User};
use laravel::testing::prelude::*;

// ✅ The posts belong to the user and are published; no stray users
#[laravel::test]
async fn published_posts_fixture_belongs_to_one_user(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;
    let posts = Post::factory().published().count(3).for_(Post::user, &user).create().await?;

    app.assert_database_count("users", 1).await;
    assert!(posts.iter().all(|post| post.user_id == user.id && post.published_at.is_some()));

    Ok(())
}
```

## Why

- **Each test states its own data**, so it reads on its own and does not break when shared seeds change
- **Counts are exact**: no rows the test did not mean to create

Reference: `<docs>/factories.md` (Factory states, Factory relationships, Recycling models, Fake data) · `<docs>/testing.md` (Seeding the database) · Internal: `setup-isolation-and-ids`

---

## Await Every Database Assertion, and Assert the Changed Values

**Impact: HIGH (Prevents database assertions that never run, and checks that pass whether or not the change happened)**

## Why It Matters

- **They are futures**: "Each one reads the table when you await it". Without `.await` the assertion never runs, and the test passes with only a warning (``unused `DatabaseAssertion` that must be used``). Treat that warning as an error
- **Assert the new value**: `assert_database_has("posts", json!({ "id": post.id }))` passes before and after an update. Include the changed column, and check the old value is gone with `assert_database_missing`
- **Models**: `assert_model_exists(&post)` and `assert_model_missing(&post)` check by primary key
- **Timestamps**: "Write dates and times in the database's own text format". A Rust `Timestamp`'s `to_string()` does not match what SQLite stores, so compare timestamps by loading the model instead
- **Other connections**: `.connection("reporting")` checks a non-default connection; only the default connection gets an isolated copy per test
- **Tested on laravel-rust 0.7.0**: the Incorrect test below passed, and the build printed the warning for the line without `.await`

## Incorrect

```rust
use app::models::{Post, User};
use laravel::testing::prelude::*;

// ❌ The first assertion never runs; the second passes whether or not the title changed
#[laravel::test]
async fn the_title_can_be_changed(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;
    let post = Post::factory().for_(Post::user, &user).create().await?;

    app.put(format!("/posts/{}", post.id)).acting_as(&user).form([("title", "New"), ("body", "b")]).await;

    app.assert_database_has("posts", json!({ "title": "New" }));
    app.assert_database_has("posts", json!({ "id": post.id })).await;

    Ok(())
}
```

## Correct

```rust
use app::models::{Post, User};
use laravel::testing::prelude::*;

// ✅ Awaited, with the new value present and the old one gone
#[laravel::test]
async fn the_title_can_be_changed(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;
    let post = Post::factory().for_(Post::user, &user).create().await?;

    app.put(format!("/posts/{}", post.id)).acting_as(&user).form([("title", "New"), ("body", "b")]).await.assert_redirect();

    app.assert_database_has("posts", json!({ "id": post.id, "title": "New" })).await;
    app.assert_database_missing("posts", json!({ "id": post.id, "title": post.title })).await;

    Ok(())
}
```

## Why

- **Every assertion runs**, and fails when the change did not happen
- **One look at the test** says what the request changed

Reference: `<docs>/testing.md` (Database assertions) · Internal: `http-authorization-matrix`

---

## Run Jobs With app.job and Always Assert How the Attempt Ended

**Impact: HIGH (Prevents job tests that pass when the job errors, panics, or never runs because its model is missing)**

## Why It Matters

- **`app.job(job)` runs one attempt**: "The job runs through its middleware as it would on a worker. Call `attempt(n)` ..." The job is serialized and deserialized first, so models are read again from the database
- **A failing job does not fail the test**: the source says it plainly: "A job that fails or panics doesn't fail the test, so assert how the job ended on the result." `app.job(X).await;` with no assertion passes, and there is not even a warning. End every call with `assert_succeeded()`, `assert_failed_with::<E>()`, `assert_released_after(..)` or `assert_deleted()`
- **`failed` does not run**: "Test attempts run once without retrying or invoking `failed`." Test the cleanup in `failed` by calling it directly, or through the code it calls
- **Missing models**: when a job's model row is gone, "the worker deletes the job without running it". `assert_deleted()` also matches that case, so it passes when `handle` never ran; assert the job's effect as well
- **Tested on laravel-rust 0.7.0**: `app.job(FailingJob { .. }).await;` passed with no assertion; `failed` did not run under `app.job`; a job whose post had been deleted passed `assert_deleted()` without running `handle`

## Incorrect

```rust
use app::jobs::SendReceipt;
use laravel::testing::prelude::*;

// ❌ Passes whether the job succeeds, returns an error or panics
#[laravel::test]
async fn the_receipt_job_runs(app: Application) {
    app.job(SendReceipt { order_id: 7 }).await;
}
```

## Correct

```rust
use app::jobs::SendReceipt;
use laravel::cache;
use laravel::testing::prelude::*;

// ✅ The attempt's outcome, and the job's effect
#[laravel::test]
async fn the_receipt_job_records_the_receipt(app: Application) -> laravel::Result<()> {
    app.job(SendReceipt { order_id: 7 }).await.assert_succeeded();

    assert_eq!(cache::get::<bool>("receipt:7").await?, Some(true));

    Ok(())
}
```

For a retry policy, run a later attempt: `app.job(job).attempt(3).await.assert_failed_with::<PaymentDeclined>();`.

## Why

- **A broken job fails its test**
- **Each attempt's outcome is explicit**, including releases and deletions

Reference: `<docs>/queues.md` (Testing a job, Models in jobs, Failed jobs) · Internal: `fake-queue-vs-sync`

---

## Test Commands on the Right Stream, and Scheduled Work Through Its Function

**Impact: MEDIUM (Avoids command tests that check the wrong output stream, tests with real side effects, and untestable scheduled closures)**

## Why It Matters

- **Commands**: `app.command("posts:publish 42").await` returns a result to assert: `assert_successful()`, the exit code, and the output. Status messages such as `console.success(..)` go to standard error, so check them with `assert_error_output_contains`, not `assert_output_contains`
- **Prompts**: "Once you script any answer, you must script every prompt". For a `console.search` prompt (new in 0.4.0), `.expects_search(prompt, query, value)` runs the search with that query and fails the test if the value isn't among the results
- **Real side effects**: "Commands execute their real side effects in tests"; for example `key:generate` without `--show` changes `.env`. Fake what the command touches
- **Background work**: "Tests do not wait for a command's background work", so assert it by testing the function the task runs
- **The schedule**: tests "don't need to run" the scheduler, and "An inline closure in `schedule` can't be called from a test". Schedule a named function or a job and test that directly; travel the clock first when the function reads the date
- **Ticks**: "Tests do not run ticks on a timer"; `app.tick("name").await?` runs one directly (it panics on an unknown name, and its `Result` must be checked)
- **Tested on laravel-rust 0.7.0**: for a `drafts:prune` command that ends with `console.success("Pruned stale drafts.")`, `assert_output_contains("Pruned")` failed and `assert_error_output_contains("Pruned")` passed; a command's `task::background` work had not run when `app.command(..)` returned, and had after a short wait; `expects_search("Which user?", "Tay", user.id)` passed for a matching user and failed with a query that did not find them

## Incorrect

```rust
use laravel::testing::prelude::*;

// ❌ The success message is on stderr, so this fails although the command worked
#[laravel::test]
async fn the_prune_command_reports(app: Application) {
    app.command("drafts:prune").await.assert_output_contains("Pruned");
}
```

## Correct

```rust
use app::models::Post;
use laravel::testing::prelude::*;

// ✅ The exit status and the status message on stderr
#[laravel::test]
async fn the_prune_command_reports(app: Application) {
    app.command("drafts:prune").await.assert_successful().assert_error_output_contains("Pruned");
}

// ✅ The scheduled work tested as a function, with the clock moved first;
// a fresh draft and an old published post must survive
#[laravel::test]
async fn stale_drafts_are_pruned(app: Application) -> laravel::Result<()> {
    let stale_draft = Post::factory().create().await?;
    let old_published = Post::factory().published().create().await?;

    app.travel(31.days());
    let fresh_draft = Post::factory().create().await?;
    app::console::prune_stale_drafts().await?;

    app.assert_model_missing(&stale_draft).await;
    app.assert_model_exists(&old_published).await;
    app.assert_model_exists(&fresh_draft).await;

    Ok(())
}
```

## Why

- **Commands are tested as users see them**: exit code and messages
- **Scheduled logic is reachable** from a test without the scheduler
- **The test pins what is kept**: a prune that deletes every post, or ignores the age or the published state, fails

Reference: `<docs>/console.md` (Testing commands) · `<docs>/scheduling.md` (Testing) · `<docs>/tasks.md` (Ticks) · Internal: `bg-background-tasks`, `time-travel`

---

## Drive Workflows to a Final State, and Stub Steps by Their Exact Name

**Impact: MEDIUM (Prevents workflow tests that pass while the run is stuck retrying, and stubs that silently run the real step)**

## Why It Matters

- **`app.workflow(..)`**: "starts a run and advances it until it completes or suspends". Move time with `app.travel(..)` and continue with `run.advance().await`; assert where it ends: `assert_completed()`, `assert_completed_with(..)`, `assert_failed()`, `assert_sleeping()`
- **A failing step retries**: by default a step gets three attempts in total, waiting 10 seconds and then 1 minute between them (the docs say "retried up to three times with backoffs of 10 seconds and 1 minute"), so after one failure the run is waiting to retry, not failed. A test that checks only side effects passes while the run is stuck
- **Stubs match by exact name**: `.with_step("charge card", value)` replaces that step. A name that does not match is ignored and the real step runs. "Stubbed steps record as completed with zero attempts". A step that never ran also has zero attempts, so pair `assert_step_tries("charge card", 0)` with `assert_step_ran("charge card")`
- **Was it started?** `workflow::fake()` records starts without running them
- **Tested on laravel-rust 0.7.0**: a stub named `"charge-card"` for a step named `"charge card"` was ignored and the real step ran before `app.workflow(..)` returned; a failing step left the run retrying until the test travelled past both backoffs

## Incorrect

```rust
use app::workflows::Checkout;
use laravel::testing::prelude::*;

// ❌ The stub name does not match the step ("charge card"), so the real charge runs; and no final state is asserted
#[laravel::test]
async fn checkout_charges_the_card(app: Application) {
    app.workflow(Checkout { order_id: 1 }).with_step("charge-card", "receipt-1".to_owned()).await;
}
```

## Correct

```rust
use app::workflows::Checkout;
use laravel::testing::prelude::*;

// ✅ The step ran as the stub (zero real attempts), the run sleeps, and after the sleep it completes with the stub's value
#[laravel::test]
async fn checkout_completes_after_three_days(app: Application) {
    let run = app.workflow(Checkout { order_id: 1 }).with_step("charge card", "receipt-1".to_owned()).await;

    run.assert_step_ran("charge card").assert_step_tries("charge card", 0).assert_sleeping();

    app.travel(3.days());

    run.advance().await.assert_completed_with("receipt-1");
}
```

## Why

- **The test proves where the run ended**, not just that something happened
- **A misnamed stub fails the test**, but only after the real step has run: `app.workflow(..)` advances the run before the assertions. When the step has real side effects (a card charge), also swap the service it calls (`fake-bind-before-use`)

Reference: `<docs>/workflows.md` (Running a workflow in a test, Retries and timeouts) · Internal: `time-travel`, `fake-bind-before-use`

---

## Test Background Work Through Its Function, Not After the Request

**Impact: MEDIUM (Prevents flaky tests that race task::background, and tests that pass because the work had not run yet)**

## Why It Matters

- **The request does not wait for it**: `task::background` starts its work at once, while the handler returns its response, and tests do not wait for it either ("Tests do not wait for a command's background work"). `event::dispatch_background` and `mail::send_background` also run in the background, but inside a database transaction they start only when it commits (a rollback discards them), and `send_background` builds and renders the email before it returns
- **Fakes record at once**: with `event::fake()` or `mail::fake()` active, `dispatch_background` and `send_background` record the event or email when they start, instead of running listeners or delivering. Outside a database transaction that is at once, so those fake assertions can run right after the request; inside one the fake records only when it commits, and a rollback records nothing. Only the real listeners and the real delivery race the test
- **What goes wrong**: asserting the side effect right after the request fails (the work has not run) or passes by luck; adding a sleep makes the test slow and still flaky; and a negative assertion ("nothing was written") passes because the work has not happened yet
- **Transactions**: background work runs outside the caller's database transaction, so in production it cannot see rows that transaction has not committed. A test does not show this: with `refresh_database()`, the test's own transaction holds the connection, and a background task found a user the test had created and never committed. Test the commit order separately, not through the background task
- **The fix**: put the work in a named function and test it directly. That test covers the work, not whether the handler starts it; when starting it is part of the contract, test that at the boundary (or queue the work and assert the dispatch). If the work must happen reliably, it belongs on the queue (`run-background-vs-queue` in `laravel-rust-best-practices`), where `queue::fake()` asserts the dispatch
- **Tested on laravel-rust 0.7.0**: right after a request that started a background task, its cache write was missing; it appeared after a short wait. A background task started in a test found a user the test had created, on PostgreSQL 18

## Incorrect

```rust
use app::models::{Order, User};
use laravel::cache;
use laravel::testing::prelude::*;

// ❌ Races the background task: usually None right after the request
#[laravel::test]
async fn shipping_warms_the_recent_orders_cache(app: Application) -> laravel::Result<()> {
    let customer = User::factory().create().await?;
    let order = Order::factory().for_(Order::user, &customer).create().await?;

    app.post(format!("/orders/{}/ship", order.id)).acting_as(&customer).await.assert_redirect();

    assert_eq!(cache::get::<bool>(&format!("recent-order:{}", order.id)).await?, Some(true));

    Ok(())
}
```

## Correct

```rust
use laravel::cache;
use laravel::prelude::*;

pub async fn remember_recent_order(order_id: i64) -> laravel::Result<()> {
    cache::put(&format!("recent-order:{order_id}"), true, 1.minutes()).await
}

// ✅ The background work is a function; the test calls it directly
#[laravel::test]
async fn recent_orders_are_remembered(_app: Application) -> laravel::Result<()> {
    remember_recent_order(7).await?;

    assert_eq!(cache::get::<bool>("recent-order:7").await?, Some(true));

    Ok(())
}
```

In the app, the handler starts it with `task::background(async move { remember_recent_order(id).await })?;`.

## Why

- **No timing in tests**: the function's behaviour is checked directly
- **No false passes** from work that had not run yet

Reference: `<docs>/tasks.md` (Background work) · `<docs>/console.md` (Testing commands) · Internal: `bg-commands-ticks-and-schedule`, `fake-queue-vs-sync`

---

## Move the Application Clock With travel, Never Sleep, and Know What It Moves

**Impact: MEDIUM (Avoids slow sleeping tests, expiry tests that cannot pass, and probes that vanish when the clock moves)**

## Why It Matters

- **The tools**: `app.travel(31.days())`, `app.travel_to(timestamp)`, `app.freeze_time()`, `app.freeze_second()` ("so a time your test compares with one the database stored to the second matches exactly") and `app.travel_back()`. "After it travels, the application's time stands still until you call `travel_back`"
- **What moves**: `laravel::now()`, model timestamps, cache expiry in the `memory` store tests use ("Cache expirations follow the application's clock"), rate limits and signed URL expiry. A Redis cache expires keys on the Redis server's own clock, so travel does not expire them
- **What does not**: `SystemTime::now()`, `ZonedDateTime::now()`, `Instant::now()`, and `task::sleep`, which uses real time unless the test calls `task::fake_sleep()` (since 0.6.0: every `task::sleep` returns at once and is recorded in `sleeps.slept()`; chain `.and_travel()` to move the clock by each sleep). Code that reads those cannot be tested with travel; read `laravel::now()` in the app
- **Never sleep to wait for time**: travel instead. A test that sleeps for a TTL is slow and still depends on the machine
- **Side effect**: travelling also expires cache keys the test itself wrote, so read probes before travelling
- **Check both sides of a lifetime**: present a second before it ends and gone exactly when it ends (the `memory` store treats a key as expired at its expiry instant), with the clock frozen before the value is written; a check at the start and one well past the end also passes for a much shorter lifetime
- **Tested on laravel-rust 0.7.0**: with the clock frozen, a 10-minute cache key was present after `travel(599.seconds())` and gone after a further `travel(1.seconds())`, at exactly 10 minutes, while a key written with a 601-second lifetime was still present there; `laravel::now()` returned the same instant twice after travelling; `SystemTime::now()` did not move; `task::sleep(300.milliseconds())` still took 300 ms; with `task::fake_sleep()` a 5-second `task::sleep` returned at once, was recorded and left the clock alone, and with `.and_travel()` a 5-minute sleep moved `laravel::now()` 5 minutes

## Incorrect

```rust
use app::jobs::SendReceipt;
use laravel::cache;
use laravel::testing::prelude::*;

// ❌ Sleeps through real time to wait out the receipt's 10-minute cache entry: far too slow to run
#[laravel::test]
async fn the_receipt_marker_expires(app: Application) -> laravel::Result<()> {
    app.job(SendReceipt { order_id: 7 }).await.assert_succeeded();

    laravel::task::sleep(601.seconds()).await;

    assert_eq!(cache::get::<bool>("receipt:7").await?, None);

    Ok(())
}
```

## Correct

```rust
use app::jobs::SendReceipt;
use laravel::cache;
use laravel::testing::prelude::*;

// ✅ The clock is frozen before the job writes its 10-minute marker, then moved to a second
// before the 10 minutes and to exactly 10 minutes: a lifetime a second shorter or longer fails
#[laravel::test]
async fn the_receipt_marker_expires(app: Application) -> laravel::Result<()> {
    app.freeze_time();
    app.job(SendReceipt { order_id: 7 }).await.assert_succeeded();

    app.travel(599.seconds());
    assert_eq!(cache::get::<bool>("receipt:7").await?, Some(true));

    app.travel(1.seconds());
    assert_eq!(cache::get::<bool>("receipt:7").await?, None);

    Ok(())
}
```

## Why

- **Fast, deterministic time tests**
- **The app and its tests share one clock**

Reference: `<docs>/testing.md` (Time travel) · `<docs>/time.md` (The current time, Testing) · `<docs>/cache.md` (Testing) · Internal: `bg-workflows`, `bg-commands-ticks-and-schedule`
