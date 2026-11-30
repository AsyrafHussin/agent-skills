---
title: Use Verdicts and Calibrated Severity
impact: HIGH
impactDescription: Separates what is proven from what is suspected, and ranks proven issues by real damage
tags: security, audit, severity, triage, reporting
---

## Use Verdicts and Calibrated Severity

**Impact: HIGH (Separates what is proven from what is suspected, and ranks proven issues by real damage)**

## Why It Matters

- **Risk**: "HIGH" on a guess and "HIGH" on a proven cross-tenant read look the same in a report, so the guess gets fixed first or the proven issue gets ignored
- **Impact**: Wrong priorities, and a report the team stops trusting after the first false alarm

## Verdicts

| Verdict | Meaning | Severity |
|---|---|---|
| **Confirmed** | Passes `audit-candidate-gate`, and the result was observed (a failing Pest test, or a source trace with no preventing layer) | Yes |
| **Needs validation** | A specific boundary failure is plausible from source, but one named fact is missing (often outside the repo) | **No** — state the missing fact and how to check it |
| **Hardening** | A missing best practice with nothing reachable behind it today | **No** |
| **Rejected** | Investigated and disproved (optional section, useful on re-audits) | No |

A *needs validation* item is not a low-confidence vulnerability. Never give it a severity, and never round it up to *confirmed* because it "probably" holds.

Two edge cases:
- **A broken control that fails closed** (for example `$this->authorize()` on a base controller without `AuthorizesRequests`, which returns a 500 for everyone) blocks the attacker too. No boundary is crossed, so it is not Confirmed; record it under Hardening as a defect to fix, with the safe fix.
- **A confirmed finding whose impact depends on a fact outside the repo** (a leaked token that some other system may accept) is graded on the impact you demonstrated. Name the fact that would raise it, for example "HIGH if any service accepts `api_token`".

## Severity anchors (confirmed only)

- **Critical** — a guest gains code execution, full database or storage access, or takes over arbitrary accounts (e.g. an unauthenticated route that runs `Artisan::call()` with user input; an `APP_KEY` committed and used for encrypted cookies)
- **High** — an explicit control is fully defeated with real consequences: authentication bypass, reading or writing another user's or tenant's records, stored XSS that runs for other users, a customer acting as staff
- **Medium** — a real boundary failure with a narrow reach or unusual preconditions: reading another user's non-sensitive field, a staff user reaching one admin action they should not, CSRF on a low-value state change
- **Low** — disclosure of non-secret internals (framework version, stack traces with no secrets), or abuse needing sustained effort for little gain
- **Informational** — confirmed but minimal on its own; record it when it is a step in a larger finding

Deciding between high and medium: did the result *fully defeat* a control on an action that matters (money, personal data, roles), or only *weaken* it? If you cannot name the concrete damage, the severity is lower than it feels. Severity never exceeds what was demonstrated.

## Incorrect

```markdown
- HIGH: `/api/invoices/{invoice}/pdf` might be accessible to other users
- HIGH: Content-Security-Policy header is missing
```

## Correct

```markdown
### Confirmed
- **HIGH** — Customer downloads another customer's invoice PDF
  (`InvoicePdfController@__invoke` has no policy; `tests/Feature/Security/InvoicePdfTest.php` fails before the fix)

### Needs validation
- Invoice PDFs under `storage/app/public/invoices` may be served directly by the web server.
  Missing fact: whether the production web root exposes `public/storage` with directory paths
  that can be guessed. Check: request a known PDF path while signed out on staging.

### Hardening
- No `Content-Security-Policy` header is set in the app; the React pages render no
  user-supplied HTML today. Add a CSP in middleware or at the proxy.
```

## Why

- **Honest**: The report shows exactly what was proven and what still needs a fact from someone else
- **Rankable**: Severity anchors tie the label to damage, so two auditors grade the same issue the same way
- **Actionable**: Needs-validation items carry their own check, so they get closed instead of argued about

Reference: [OWASP Risk Rating Methodology](https://owasp.org/www-community/OWASP_Risk_Rating_Methodology) · [CVSS v4.0](https://www.first.org/cvss/v4-0/) · Internal: `audit-candidate-gate`
