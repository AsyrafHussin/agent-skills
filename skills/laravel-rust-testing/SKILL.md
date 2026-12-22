---
name: laravel-rust-testing
description: "Testing apps built with Laravel for Rust (the laravel-rust crate, 0.5.x) with #[laravel::test]. Use when writing, reviewing or fixing tests — fakes for the queue, mail, events, notifications, the HTTP client and storage; acting_as and real logins; authorization; response, Inertia, validation and error assertions; database assertions; factories; jobs, commands, workflows and background tasks; time travel. Each rule shows a test that passes while the app is broken, fails for the wrong reason or is flaky (a dropped fake, acting_as hiding a broken logout, assert_valid passing on a 500, a lenient Inertia assertion, an unawaited database assertion, an unasserted job, stacked fakes, the sync queue running delayed jobs at once) and the test to write. Every example compiles against laravel-rust 0.5.0, and the main claims were tested on that version. Complements the testing skill a new app ships; for writing app code use laravel-rust-best-practices."
license: MIT
metadata:
  author: AsyrafHussin
  version: "1.4.0"
  laravelRustVersion: "0.5.x (tested 0.5.0)"
  rustVersion: "1.99+"
---

# Laravel for Rust Testing

Testing apps built with [Laravel for Rust](https://laravel.com/rust) (`laravel-rust` 0.5.x) with `#[laravel::test]`. Contains 20 rules across 6 categories. Every example compiles against `laravel-rust` 0.5.0, and each "Tested on laravel-rust 0.5.0" note records what a test on that version showed. Examples use the routes, handlers and commands of a typical app (`/login`, `/posts`, `/orders/{id}/ship`, `drafts:prune`); adapt the names to yours.

**Version 1.4.0 (December 2026).** Laravel for Rust is in beta; check APIs against the docs bundled with the version you install (`node .agents/skills/writing-laravel-rust-apps/scripts/docs-path.mjs`, which needs `node`, `cargo` and `rustc` on `PATH`; apps created before 0.3 ship `docs-path.sh` instead; otherwise `~/.cargo/registry/src/*/laravel-rust-<version>/docs`).

## When to Apply

- Writing tests for a Laravel for Rust app
- Reviewing a test suite: tests that pass while the app is broken, flaky tests, tests with real side effects
- A test fails or passes and you are not sure why

## How This Skill Fits

A new app ships `testing-laravel-rust-apps` in `.agents/skills/`, which lists the testing tools. This skill covers the ways those tools give false confidence, with the test to write instead. The copy a new app gets on 0.5 shows `acting_as` as a method on the request (`app.post(..).acting_as(&user)`) and `feature::fake(flag, value)` with two arguments and no handle, and now lists the AI SDK fakes too; the copy shipped with 0.1.4 apps got both wrong, so prefer these rules if your app still has it. The app also ships nine skills in all (0.5 adds `ai-sdk`), including `upgrading-laravel-rust` for moving to a new release (it follows the crate's `docs/upgrade.md`; from 0.4.x, follow its v0.5.0 section, where awaiting `queue::dispatch`, `queue::bulk` or `queue::chain` returns an `Option` (`None` when a unique job's lock is held), so tests that bind the returned `JobId` need updating, and `App {` struct literals need the new `locale` and `fallback_locale` fields; from 0.3.x, also its v0.4.0 section, where `laravel::str::Ulid` values are now lowercase, so tests that compare them with uppercase text need updating; from 0.2.x, also search tests for `419` and `Page Expired`, since a CSRF failure is a `403` from 0.3.0). For the app code itself use `laravel-rust-best-practices`; for a security audit, `laravel-rust-audit`.

## Rule Categories by Priority

| Priority | Category | Impact | Prefix |
|----------|----------|--------|--------|
| 1 | Fakes | CRITICAL | `fake-` |
| 2 | HTTP | CRITICAL | `http-` |
| 3 | Setup | HIGH | `setup-` |
| 4 | Database | HIGH | `db-` |
| 5 | Background Work | HIGH | `bg-` |
| 6 | Time | MEDIUM | `time-` |

## Quick Reference

### 1. Fakes (CRITICAL)

- `fake-bind-before-use` - Bind every fake (`let _ =` drops it); install fakes and swaps before the first request
- `fake-queue-vs-sync` - Tests run jobs inline on `sync`: delays, retries, failures and unique jobs behave differently; fake the queue to test dispatch
- `fake-stacked-fakes` - `event::fake` hides queued work from `queue::fake`; one layer per assertion
- `fake-http-client-strict` - Unmatched requests get an empty `200`; `prevent_stray_requests`, specific patterns first
- `fake-mail-sent-vs-queued` - `assert_sent` versus `assert_queued`; `assert_not_sent` counts both; `assert_queued_to` allows other recipients
- `fake-storage-and-flags` - `storage::fake` first; `feature::fake(flag, value)`; `fake_image` for image rules

### 2. HTTP (CRITICAL)

- `http-real-login-vs-acting-as` - `acting_as` skips the session, guards and login events; test login and logout for real
- `http-authorization-matrix` - Guest, another user, owner; check the row after each denial
- `http-exhaustive-assertions` - Status first; `scope` and `assert_json_matches` instead of `missing`; `assert_see_text` for text split by tags
- `http-validation-assertions` - Form redirect versus JSON `422`; never `assert_valid` alone
- `http-error-assertions` - Status and reporting, not only `assert_error::<T>()`

### 3. Setup (HIGH)

- `setup-isolation-and-ids` - Take `Application` when touching the app; never hard-code IDs
- `setup-app-factories-and-config` - `#[laravel::test(app = ..)]` for settings; one test with `APP_DEBUG=false`
- `setup-factories-and-seeding` - States before `count`; `for_` for parents

### 4. Database (HIGH)

- `db-assertions-awaited-and-specific` - `.await` every assertion; assert the changed value

### 5. Background Work (HIGH)

- `bg-assert-job-outcomes` - `app.job(..)` result must be asserted; `failed` does not run; missing models
- `bg-commands-ticks-and-schedule` - Status messages on stderr; scheduled work as functions; `app.tick`
- `bg-workflows` - Drive to a final state; stub steps by exact name
- `bg-background-tasks` - Test the function, not the race after the request

### 6. Time (MEDIUM)

- `time-travel` - `travel` and `freeze_time`, never sleep; what the clock moves and what it does not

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

## How to Use the Rules

```
rules/fake-bind-before-use.md
rules/http-real-login-vs-acting-as.md
rules/bg-assert-job-outcomes.md
```

Each rule file contains why it matters (with quotes from the docs bundled with `laravel-rust` 0.5.0), the test that passes for the wrong reason, and the test to write.

## References

- [Laravel for Rust](https://laravel.com/rust)
- [Laravel for Rust documentation](https://laravel.com/rust/docs)
- [laravel/rust skeleton](https://github.com/laravel/rust)

## Full Compiled Document

For the complete guide with all rules expanded: `AGENTS.md`
