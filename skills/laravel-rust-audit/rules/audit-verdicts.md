---
title: Report Boundary Failures With Verdicts and Calibrated Severity
impact: CRITICAL
impactDescription: Keeps the report to what an attacker or a user can actually hit, ranked by real damage
tags: laravel-rust, audit, verdicts, severity, findings
---

## Report Boundary Failures With Verdicts and Calibrated Severity

**Impact: CRITICAL (Keeps the report to what an attacker or a user can actually hit, ranked by real damage)**

## Why It Matters

- **Risk**: A report that lists every `unwrap()` and every missing rate limit as HIGH buries the one cross-user write under items nobody can rank
- **Impact**: Owners fix the easy items and ship the real hole
- **Grep hits are leads**: A search result from `audit-recon` is a candidate to investigate, not a finding
- **Rule impact is not finding severity**: A rule's impact label says how early to look. Grade each finding by the consequence you demonstrated

## The Gate

A security candidate becomes a finding only when you can name all five:

| Element | Question | Laravel for Rust example |
|---|---|---|
| **Actor** | Who has less trust? | A signed-in user, a guest, another tenant |
| **Input** | What do they control? | `{post}` in the URI, a form field, `?sort=`, an upload |
| **Control** | What should have stopped them? | `#[validate(authorize(PostPolicy::update, route("post")))]`, `scope_bindings`, an allow-list |
| **Boundary** | What did they cross? | Edited another user's post, read another tenant's record |
| **Result** | What concrete thing happens? | The row changes, the column reaches the browser |

Correctness candidates (a listener that never runs, a fake that does not intercept, a workflow that charges twice on replay) skip the actor column: name the input, the expected behaviour and what happens instead.

## Verdicts

| Verdict | Meaning | Severity |
|---|---|---|
| **Confirmed** | Passes the gate, and the result was observed. Prefer a failing `#[laravel::test]` (`audit-prove-with-tests`). When a test is not practical, a source trace from input to result with no layer that stops it is enough; say which you used | Yes |
| **Needs validation** | Plausible from source, but one named fact is missing (often outside the repo: production `.env`, load balancer, cache store) | No: state the fact and how to check it |
| **Hardening** | A best practice is missing, and nothing reaches it today (no route, no caller, no input) | No |
| **Rejected** | Investigated and disproved (optional, useful on re-audits) | No |

## Severity Anchors (Confirmed only)

- **Critical**: a guest, or anyone who can sign up, runs SQL of their choice, reads or changes any record in the app (not just one kind), or takes over accounts
- **High**: an explicit control is fully defeated with real consequences: a user edits or deletes another user's records, reads another tenant's data, or the app sends a column that holds personal or secret data
- **Medium**: a real failure with narrow reach: a non-sensitive column leaks, brute force is possible but slow, a job or listener silently never runs
- **Low**: a reachable `500` on bad input, a plain-text error page, disclosure of non-secret internals

Never give a severity above what you demonstrated. A `500` alone does not show that input reached a query: middleware, extraction or the handler can fail first. The SQL in the error, or a result that changes with the input, shows it reached the query; reading data shows what an attacker gains.

## Incorrect

```markdown
- HIGH: `src/http/handlers/report.rs:12` uses `unwrap()`
- HIGH: no rate limit on `/register` (production uses Laravel Cloud; not checked)
- CRITICAL: SQL injection possible in `posts::index` (`?sort=` returned 500)
```

## Correct

```markdown
### Confirmed
- **CRITICAL** Any signed-in user reads other users' data through `?sort=` on `GET /posts`
  (`AssertSqlSafe(filters.sort)` in `src/http/handlers/posts.rs:24`;
  `tests/post_sort.rs` leaks the first letter of another user's email by
  comparing the order of results for a true and a false condition)
- **LOW** `GET /reports?year=abc` returns `500`
  (`year.parse().unwrap()` in `src/http/handlers/report.rs:12`). Use a typed
  `#[laravel::query]` field with a default.

### Needs validation
- Login throttle counts by email and client network. Missing fact: whether production runs
  behind a load balancer that the app trusts (`trust_proxies`). Check: on staging, does
  `request().ip()` return the client's address or the load balancer's?
```

## Why

- **Rankable**: Every finding says who gains what, so severity follows from the result
- **Honest**: Needs-validation items carry their own check instead of a guessed severity

Reference: [OWASP Risk Rating Methodology](https://owasp.org/www-community/OWASP_Risk_Rating_Methodology) · Internal: `audit-recon`, `audit-prove-with-tests`
