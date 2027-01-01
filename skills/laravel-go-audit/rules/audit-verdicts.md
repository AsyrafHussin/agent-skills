---
title: Report Boundary Failures With Verdicts and Calibrated Severity
impact: CRITICAL
impactDescription: Keeps the report to what an attacker or a user can actually hit, ranked by the damage shown
tags: laravel-go, audit, verdicts, severity, findings
---

## Report Boundary Failures With Verdicts and Calibrated Severity

**Impact: CRITICAL (Keeps the report to what an attacker or a user can actually hit, ranked by the damage shown)**

## Why It Matters

- **Risk**: A report that lists every grep hit as HIGH buries the one cross-user write under items nobody can rank. A search result from `audit-recon` is a candidate, not a finding
- **Impact**: Owners fix the easy items and ship the real hole
- **Rule impact is not finding severity**: a rule's impact says how early to look. Grade each finding by the result you showed. The Incorrect handler below is an authorization hole (a CRITICAL-impact rule), yet what it leaks is a draft's title and vote count, so the finding is Medium
- **How to find it**: run every candidate through the gate below before writing it up
- **Tested on go.laravel.com v0.7.0**: with the Incorrect handler a guest's `GET /posts/{Bob's draft}/stats` returned `200` with `{"title":"Unannounced launch","votes":0}`. With the Correct handler the guest and another user got `403`, Bob got his draft's stats, and a guest still got a published post's stats

## The Gate

A security candidate becomes a finding only when you can name all five:

| Element | Question | Laravel for Go example |
|---|---|---|
| **Actor** | Who has less trust? | A guest, a signed-in user, another team |
| **Input** | What do they control? | `{post}` in the URI, a body field, `?sort=`, a partial reload's prop names |
| **Control** | What should have stopped them? | `auth.Authorize` with a policy, `model.Related`, `ValidateSignature`, a channel callback |
| **Boundary** | What did they cross? | Read another user's draft, cancelled another user's order |
| **Result** | What concrete thing happens? | The title reaches the browser, the row changes |

Correctness candidates (a listener missing from `listeners.All`, a fake installed after the request, a workflow that charges twice on replay) skip the actor: name the input, the expected behaviour and what happens instead.

## Verdicts

| Verdict | Meaning | Severity |
|---|---|---|
| **Confirmed** | Passes the gate, and the result was observed. Prefer a failing `laraveltest` test (`audit-prove-with-tests`); when a test is not practical, a source trace from input to result with no layer that stops it. Say which you used | Yes |
| **Needs validation** | Plausible from source, but one named fact is missing (often outside the repo: production `.env`, the load balancer, `m.TrustedProxies`) | No: state the fact and how to check it |
| **Hardening** | A best practice is missing and nothing reaches it today (no route, no caller, nothing broadcast on the channel) | No |
| **Rejected** | Investigated and disproved, or on the Do Not Report list in `audit-recon` (optional, useful on re-audits) | No |

## Severity Anchors (Confirmed only)

- **Critical**: a guest, or anyone who can sign up, runs SQL of their choice, reads or changes any record in the app (not just one kind), or takes over accounts
- **High**: a control is fully defeated with real consequences: a user changes or deletes another user's records, reads another user's personal data (another customer's order email, a mention box returning emails and `is_admin`), or a private channel carries it to them
- **Medium**: a real failure with narrow reach: a non-personal column leaks (a draft's title), brute force is possible but slow, a listener silently never runs
- **Low**: a reachable `500` on bad input, disclosure of non-secret internals

Never grade above what you showed. A `500` alone does not show that input reached a query; the response or the row that changes with the input does.

```markdown
### Confirmed
- **HIGH** Any signed-in user cancels any order: `DELETE /orders/{order}`
  (`auth.Authorize(r, CancelOrder(&order))` with its error dropped in `handlers/orders/orders.go:47`;
  `tests/feature/orders_test.go` cancels another user's order and reads the row)
- **MEDIUM** Guests read the title and votes of any draft: `GET /posts/{post}/stats`
  (no policy in `handlers/poststats/poststats.go:17`; proved by test)

### Needs validation
- Guest throttle counts by IP, and `m.TrustedProxies` is `"*"`. Missing fact: can the server be reached
  without the load balancer, or does a CDN sit in front? Check the security group, and `r.IP()` on staging.

### Hardening
- The starter's `example-channel` authorizes any signed-in user; nothing broadcasts on it. Remove it.
```

## Incorrect

```go
package poststats

import (
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

type Stats struct {
	Title string `json:"title"`
	Votes int64  `json:"votes"`
}

// ❌ No policy: a guest reads the title and votes of any draft
func Show(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(Stats{Title: post.Title, Votes: post.Votes})
}

func Routes(route *routing.Router) {
	route.Get("/posts/{post}/stats", Show)
}
```

## Correct

```go
package poststats

import (
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

type Stats struct {
	Title string `json:"title"`
	Votes int64  `json:"votes"`
}

// ✅ The same policy as the post's page: published posts for everyone, drafts for their author
func Show(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	return web.JSON(Stats{Title: post.Title, Votes: post.Votes})
}

func Routes(route *routing.Router) {
	route.Get("/posts/{post}/stats", Show)
}
```

## Why

- **Rankable**: every finding says who gains what, so the severity follows from the result
- **Honest**: Needs-validation items carry their own check instead of a guessed severity, and the fix for a Medium is as clear as for a High: the same policy as the post's page

Reference: `<docs>/authorization.md` (Guests, Checking abilities) · [OWASP Risk Rating Methodology](https://owasp.org/www-community/OWASP_Risk_Rating_Methodology) · Internal: `audit-recon`, `audit-prove-with-tests`, `access-authorize-records`
