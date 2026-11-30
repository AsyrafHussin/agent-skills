---
title: Do Not Guess Controls That Live Outside the Repository
impact: HIGH
impactDescription: Prevents both false alarms and false all-clears about production configuration
tags: security, audit, configuration, deployment, needs-validation
---

## Do Not Guess Controls That Live Outside the Repository

**Impact: HIGH (Prevents both false alarms and false all-clears about production configuration)**

## Why It Matters

- **Risk**: Many real Laravel controls are not in the codebase: the production `.env`, the web server, the proxy or CDN, the queue and cache servers, cloud storage permissions. An audit that assumes they are missing raises false alarms; an audit that assumes they are present gives a false all-clear
- **Impact**: Either the team chases issues that are already handled, or a real gap (debug mode on in production) is marked PASS because `.env.example` looks fine

## What usually lives outside the repo

| Control | Where it actually is | What the repo can show |
|---|---|---|
| `APP_DEBUG`, `APP_ENV`, `SESSION_SECURE_COOKIE` | Production `.env` / secret store | Only defaults in `config/*.php` and `.env.example` |
| Security headers (HSTS, CSP, frame-ancestors) | Middleware **or** web server / proxy / CDN | Middleware if present; absence proves nothing |
| TLS, HTTP to HTTPS redirect | Proxy / load balancer | `URL::forceScheme`, `TrustProxies` settings |
| Rate limits | `throttle` middleware **or** WAF / CDN rules | Only the middleware side |
| Public file access | Web root, `storage:link`, bucket ACLs | Disk names and visibility in `config/filesystems.php` |
| Trusted proxies and client IP | `TrustProxies` plus proxy behaviour | The middleware config only |
| Queue, Redis, database exposure | Network and server config | Connection names, not reachability |

## Rule

When a finding depends on one of these, do not decide it from the repo:

1. If the repo already settles it (the app sets the header in middleware for every response; the route is behind `auth`), decide it from source.
2. If the decisive fact is outside the repo, mark it **needs validation**, name the exact fact, and give a safe way to check it: read the production value, look at the proxy config, or request a URL on staging. No severity.
3. Never probe production or shared environments to settle it yourself.

## Incorrect

```markdown
- FAIL — APP_DEBUG is enabled (.env.example has APP_DEBUG=true) — CRITICAL
- PASS — HTTPS enforced (APP_URL starts with https)
```

`.env.example` is a template, not production. `APP_URL` does not redirect HTTP.

## Correct

```markdown
### Needs validation
- Debug mode in production. The repo cannot show it: `config/app.php` reads `APP_DEBUG`
  from the environment. Check: the production value of `APP_DEBUG` is `false`, and an error
  page on staging shows no stack trace.
- HTTPS redirect. No `URL::forceScheme('https')` and no redirect middleware in the app;
  it may be done by the proxy. Check: `curl -I http://<staging-host>/` returns a 301 to https.
```

## Why

- **Accurate**: The report says what the code does and hands the rest to whoever owns the server, with a concrete check
- **No false comfort**: A PASS is only given for what the repository can actually prove
- **Safe**: The auditor never needs production access or live probing to write the report

Reference: [Laravel 13 — Configuration: Environment](https://laravel.com/docs/13.x/configuration#environment-configuration) · [Laravel 13 — Requests: Trusting Proxies](https://laravel.com/docs/13.x/requests#configuring-trusted-proxies) · [OWASP HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html) · Internal: `audit-verdicts-severity`, `sec-security-misconfiguration`
