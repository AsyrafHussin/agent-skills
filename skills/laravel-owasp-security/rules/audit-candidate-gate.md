---
title: Report Boundary Failures, Not Checklist Gaps
impact: CRITICAL
impactDescription: Keeps an audit report to real vulnerabilities, so owners fix what an attacker can use first
tags: security, audit, methodology, findings, owasp
---

## Report Boundary Failures, Not Checklist Gaps

**Impact: CRITICAL (Keeps an audit report to real vulnerabilities, so owners fix what an attacker can use first)**

## Why It Matters

- **Risk**: A report that lists every missing header, every route without `throttle`, and every `$guarded = []` as a FAIL buries the one real cross-user data leak under thirty items nobody can rank
- **Impact**: Owners stop reading, fix the easy cosmetic items, and ship the actual hole
- **The checklist is a map**: The OWASP checklist in `SKILL.md` tells you where to look. A failed checklist item is a lead to investigate, not a finding to report

## The Gate

A candidate becomes a finding only when you can name all five:

| Element | Question | Laravel example |
|---|---|---|
| **Actor** | Who has less trust? | A signed-in customer, a guest, a tenant's staff user |
| **Input** | What do they control? | Route parameter `{order}`, a form field, a webhook body, an uploaded file |
| **Control** | What should have stopped them? | `OrderPolicy::view()`, a query scoped to `auth()->id()`, a Form Request rule |
| **Boundary** | What did they cross? | Read another customer's order, act as staff, write another tenant's row |
| **Result** | What concrete thing happens? | The other customer's address is in the JSON, the refund is created |

If any element is missing, it is not a finding:

- No actor or no crossed boundary (the user can only affect their own data): **not a finding**
- Only a missing best practice with nothing reachable behind it: **hardening note**
- The decisive control lives outside the repository (proxy, CDN, server config): **needs validation** (see `audit-outside-repo-controls`)
- The source disproves it: **drop it**, do not keep it as "maybe"

## Incorrect

```markdown
### Findings
- FAIL `app/Models/User.php` — `$guarded = []` (mass assignment) — HIGH
- FAIL `routes/web.php` — `/orders/{order}` has no `throttle` middleware — HIGH
- FAIL — no `Content-Security-Policy` header — HIGH
- FAIL `config/session.php` — `secure` is `env('SESSION_SECURE_COOKIE')` — MEDIUM
```

Every line is a checklist deviation. None names who gains what. `$guarded = []` is only exploitable if some write path passes unvalidated input into `create()` or `update()`; the missing throttle and header may be handled by middleware or the proxy; the cookie flag depends on production `.env`.

## Correct

```markdown
### Confirmed
**Customer can read another customer's order (HIGH)**
- Actor: signed-in customer. Input: `{order}` in `GET /orders/{order}`.
- Control expected: ownership check. `OrderController@show` loads `Order::findOrFail($id)`
  with no policy call and no `user_id` scope (`app/Http/Controllers/OrderController.php:31`).
- Boundary and result: customer A receives customer B's order with shipping address
  (proved by `tests/Feature/Security/OrderOwnershipTest.php`).
- Fix: `Gate::authorize('view', $order)` with `OrderPolicy::view()` comparing `user_id`.

### Hardening (no severity)
- `User` uses `$guarded = []`; every write path found uses `$request->validated()`,
  so nothing is reachable today. Switch to `#[Fillable]` to keep it that way.
```

## Why

- **Rankable**: Every finding says who gains what, so severity follows from the result instead of from the checklist item's label
- **Trustworthy**: Owners can reproduce a finding that has an actor, an input and a result; they cannot reproduce "missing header"
- **Still complete**: Hardening notes keep the useful checklist observations without inflating them into vulnerabilities

Reference: [OWASP Top 10:2025](https://top10.owasp.org/2025/) · [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) · Internal: `audit-verdicts-severity`, `audit-outside-repo-controls`, `audit-prove-with-tests`
