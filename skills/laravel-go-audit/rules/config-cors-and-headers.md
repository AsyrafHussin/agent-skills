---
title: Check CORS Origins Wherever Credentials Are Allowed, and Keep the Security Headers
impact: HIGH
impactDescription: Stops other sites reading a signed-in user's data through CORS, and pages being framed for clickjacking
tags: laravel-go, audit, cors, credentials, security-headers, clickjacking
---

## Check CORS Origins Wherever Credentials Are Allowed, and Keep the Security Headers

**Impact: HIGH (Stops other sites reading a signed-in user's data through CORS, and pages being framed for clickjacking)**

## Why It Matters

- **Risk**: `HandleCORS` is global middleware. Its zero value opens `api/*` to every origin without credentials, which is safe for token APIs because the browser adds no token. The risk starts with `AllowCredentials`: "If you set `AllowCredentials`, also list the origins you trust in `AllowedOrigins` or `AllowedOriginPatterns`. Otherwise, any site may call your application as the signed-in visitor"
- **Patterns match anywhere**: "Laravel allows an origin when the expression matches any part of it, so start the expression with `^` and end it with `$` to match the whole origin". `https://[a-z0-9-]+\.example\.com` without anchors allows `https://app.example.com.attacker.example`, a domain anyone can register. Even anchored, a pattern for every subdomain trusts whoever controls any one of them (a tenant's subdomain, user-hosted pages, a dangling DNS record), so ask who controls each host it matches
- **Paths widen it**: adding session routes such as `account/*` to `Paths` puts pages that read the session user behind the CORS answer
- **Security headers**: Laravel adds `X-Frame-Options: SAMEORIGIN` and `X-Content-Type-Options: nosniff` to every response. "If your load balancer or CDN already adds these headers, you may remove the middleware with `m.Remove(middleware.SecurityHeaders{})`", so a removal is a finding only when nothing else adds them. Laravel sets no `Strict-Transport-Security` or `Content-Security-Policy`; report their absence as hardening, not as a vulnerability
- **How to find it**:
  - `grep -rnE 'HandleCORS\{|AllowCredentials|AllowedOrigin|regexp\.MustCompile|SecurityHeaders' --include='*.go' bootstrap`. Flag `AllowCredentials: true` with no origins, `"*"` in `AllowedOrigins` with credentials, any pattern not starting with `^` and ending with `$`, `Paths` that cover session routes, and `m.Remove(middleware.SecurityHeaders{})`
  - Prove it against the app: `curl -si -H 'Origin: https://app.example.com.attacker.example' https://<host>/account/profile | grep -i '^access-control-allow'` and `curl -sI https://<host>/ | grep -iE '^x-frame-options|^x-content-type-options'`
  - Grade with the session cookie: its `SameSite` is `lax` unless `SESSION_SAME_SITE` says otherwise. By browser rules (not something the framework or these tests show), a lax cookie goes with requests from the same site, including sibling subdomains such as `tenant.example.com`, but not with another site's `fetch`. So a credentialed CORS hole is exploitable from a subdomain someone else controls, or from any site with `SESSION_SAME_SITE=none`; from an unrelated domain with a lax cookie, mark it **Needs validation** and name the cookie setting
- **Tested on go.laravel.com v0.5.0** (signed in with a real session; `/account/profile` returns the user's email): with the Incorrect middleware, requests from `https://app.example.com.attacker.example` and `https://tenant.example.com` got the user's email with `Access-Control-Allow-Origin` set to their origin and `Access-Control-Allow-Credentials: true`, so a browser would let their scripts read it, and responses had no `X-Frame-Options` or `X-Content-Type-Options`. With the Correct middleware those two origins got neither CORS header, `https://app.example.com` and `https://pr-42.preview.example.com` were allowed with credentials, and the two headers were `SAMEORIGIN` and `nosniff`. `AllowCredentials: true` with no origins allowed `https://attacker.example` by name with credentials on the email response; the zero value answered `/api/*` with `*` and no `Access-Control-Allow-Credentials`, and sent neither header for `/account/*`. Whether the browser attaches the session cookie to such a request (the `SameSite` point above) was not tested

## Incorrect

```go
package edge

import (
	"regexp"

	laravel "go.laravel.com"
	"go.laravel.com/config"
	"go.laravel.com/middleware"
)

func Middleware(m *laravel.Middleware, cfg *config.Config) {
	m.Replace(middleware.HandleCORS{
		Paths: []string{"api/*", "account/*"},
		// ❌ Not anchored: https://app.example.com.attacker.example matches too
		AllowedOriginPatterns: []*regexp.Regexp{regexp.MustCompile(`https://[a-z0-9-]+\.example\.com`)},
		AllowCredentials:      true,
	})

	// ❌ Removed for every response, with no proxy or CDN adding the headers instead
	m.Remove(middleware.SecurityHeaders{})
}
```

## Correct

```go
package edge

import (
	"regexp"

	laravel "go.laravel.com"
	"go.laravel.com/config"
	"go.laravel.com/middleware"
)

func Middleware(m *laravel.Middleware, cfg *config.Config) {
	m.Replace(middleware.HandleCORS{
		Paths: []string{"api/*", "account/*"},
		// ✅ The exact origin of the app's front end
		AllowedOrigins: []string{"https://app.example.com"},
		// ✅ Anchored at both ends, and only hosts the team deploys to (one per pull request)
		AllowedOriginPatterns: []*regexp.Regexp{regexp.MustCompile(`^https://pr-\d+\.preview\.example\.com$`)},
		AllowCredentials:      true,
	})
}
```

## Why

- **Anchored patterns**: the whole origin must match, so a domain that only contains yours is refused
- **Keep the headers global**: to let one page be framed, the docs move `SecurityHeaders` into the `web` group and exclude that route, rather than removing it everywhere

Reference: `<docs>/routing.md` (CORS) · `<docs>/middleware.md` (Laravel's default middleware, Security headers) · `<docs>/session.md` (Configuration) · Internal: `audit-verdicts`
