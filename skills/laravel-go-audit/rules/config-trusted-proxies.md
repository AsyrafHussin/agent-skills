---
title: Trust Only the Load Balancer's Addresses, and Prove What r.IP() Returns
impact: HIGH
impactDescription: Stops visitors choosing their own IP address to escape rate limits and fool IP checks, and stops every visitor sharing one limit
tags: laravel-go, audit, proxies, x-forwarded-for, rate-limiting, ip, hosts
---

## Trust Only the Load Balancer's Addresses, and Prove What r.IP() Returns

**Impact: HIGH (Stops visitors choosing their own IP address to escape rate limits and fool IP checks, and stops every visitor sharing one limit)**

## Why It Matters

- **Risk**: "Any client can send those headers, so Laravel ignores them unless the request came through a proxy you trust". `m.Proxies = []string{"*"}` trusts every peer, and then "The visitor's IP address is then the first one in `X-Forwarded-For`". The docs' warning: "Trust `"*"` only when your load balancer replaces any `X-Forwarded-For` header the visitor sent. Otherwise, the first address is whatever the visitor claims, and the visitor may choose the address that rate limits count". That warning has a second condition the docs leave implicit: `"*"` trusts whoever connects, so it is safe only when the app cannot be reached except through the load balancer. On Laravel Cloud, "Unless you list proxies yourself, Laravel trusts every proxy there"
- **A wide network is trusted too**: with a list, Laravel walks `X-Forwarded-For` from the right and skips every address in the list. Listing a whole private range such as `10.0.0.0/8` trusts every other machine in it: an internal client (another service, a compromised container) can put any address before its own and choose `r.IP()`. List the load balancer's own addresses or its dedicated subnet
- **Too narrow fails the other way**: "Without a trusted proxy, `r.IP()` returns your load balancer's address, and the URLs your application generates start with `http://`". For guests, "Laravel counts by IP address, as your trusted proxies report it", so every guest shares one throttle count, and a login limit locks everyone out at once
- **Scheme and host come from the same headers**: from a trusted peer, `X-Forwarded-Proto` sets the scheme and `X-Forwarded-Host` the host. `urls` functions build links from "the scheme and host that the request arrived with", and `Verify` in `urls/signed.go` checks a signed URL against the request's own scheme and host (read from the source, not tested here). In production `TrustHosts` answers `400` to a host that is not `APP_URL`'s host or one of its subdomains, but it accepts every subdomain by default and does not check the port. So a visitor whose `X-Forwarded-Host` the load balancer passes through can still make links point at `attacker.example.com` or `example.com:8443`. Report it when the load balancer passes the visitor's `X-Forwarded-Host` (or the app is reachable directly) and a subdomain of the app's host can be controlled by someone else (tenant subdomains, user content, a dangling DNS record), or when `TrustHosts` was removed or lists `"*"`; a port alone gives the attacker nothing unless they also control that port on the host
- **How to find it**:
  - `grep -rnE 'Proxies *=|ParseProxies|TrustHosts' --include='*.go' bootstrap` and `grep -rn LARAVEL_CLOUD .env* 2>/dev/null`. `"*"` (set by you or by Cloud) is a finding unless the load balancer replaces `X-Forwarded-For` and the app is reachable only through it (check the firewall or security group); a CIDR wider than the load balancer's own addresses is a finding when anything else runs in that range; no `Proxies` behind a load balancer is a finding when the app throttles guests or reads `r.IP()`
  - `grep -rnE 'r\.IP\(\)|Throttle|rate\.Attempt' --include='*.go' .` lists what trusts the address: guest throttles, login limits, IP allowlists, audit logs
  - Forwarded host: send `X-Forwarded-Host: attacker.<your host>` through the load balancer to a page that renders an absolute URL (a password reset email, `urls.To`); if the link changes, the header passes through
  - Prove it against the deployed app: send `X-Forwarded-For: 198.51.100.1` with each request to a throttled route and change the address each time; if the limit never trips, the header is trusted. On a staging copy, a route that returns `r.IP()` shows the value directly
- **Tested on go.laravel.com v0.1.0** (requests from the load balancer at `10.0.0.5`, which appended the visitor's real `203.0.113.7` to a forged `X-Forwarded-For`; limit 3 a minute): with the Incorrect `"*"`, `r.IP()` was each of the four forged addresses, all four requests got `200`, and a visitor reaching the app directly also chose their address. With the Correct list (`10.0.0.5`, `10.0.0.6`), `r.IP()` was `203.0.113.7`, the fourth request got `429`, another visitor behind the same load balancer still got `200`, a direct visitor's forged header was ignored, and a client at `10.0.9.9` got `10.0.9.9` both through the load balancer and directly. With `10.0.0.0/8`, that internal client chose its address both ways (`198.51.100.77`, `198.51.100.78`). With no proxies, `r.IP()` was `10.0.0.5` for every visitor and the other visitor got `429`. `X-Forwarded-Proto: https` from the load balancer gave the root `https://example.com` with `"*"`, the Correct list and the CIDR, and `http://example.com` with none. With the Correct list, `X-Forwarded-Host` through the load balancer made the root `https://attacker.example.com` and `https://example.com:8443` in `production` (`APP_URL=https://example.com`), while `evil.test` got `400` there and became the root in `testing`

## Incorrect

```go
package edge

import (
	laravel "go.laravel.com"
	"go.laravel.com/config"
	"go.laravel.com/middleware"
	"go.laravel.com/routing"
	"go.laravel.com/web"
)

func Middleware(m *laravel.Middleware, cfg *config.Config) {
	// ❌ Trusts every peer: anyone who reaches the app directly, and every visitor whose
	// X-Forwarded-For the load balancer appends to rather than replaces, picks their own address
	m.Proxies = []string{"*"}
}

// Guests are throttled by r.IP()
func Routes(route *routing.Router) {
	route.Post("/contact", Contact).Middleware(middleware.ThrottlePerMinute(3))
}

func Contact(r *web.Request) *web.Response {
	return web.JSON(map[string]string{"ip": r.IP()})
}
```

## Correct

```go
package edge

import (
	laravel "go.laravel.com"
	"go.laravel.com/config"
	"go.laravel.com/middleware"
	"go.laravel.com/routing"
	"go.laravel.com/web"
)

func Middleware(m *laravel.Middleware, cfg *config.Config) {
	// ✅ Only the load balancer's own addresses, not the private network it sits in;
	// r.IP() is then the address the load balancer itself received the request from
	m.Proxies = []string{"10.0.0.5", "10.0.0.6"}
}

// Guests are throttled by r.IP()
func Routes(route *routing.Router) {
	route.Post("/contact", Contact).Middleware(middleware.ThrottlePerMinute(3))
}

func Contact(r *web.Request) *web.Response {
	return web.JSON(map[string]string{"ip": r.IP()})
}
```

Both versions sit behind load balancers at `10.0.0.5` and `10.0.0.6` that append to `X-Forwarded-For`. Use your provider's published addresses; for a provider whose addresses change, `"*"` is safe only if it replaces the header and nothing else can reach the app. Configure the load balancer to overwrite `X-Forwarded-Host` (or drop it), and give `TrustHosts` an exact `Hosts` list when subdomains are not all yours.

## Why

- **The chain is read from the right**: with a list of networks, Laravel takes the last address in `X-Forwarded-For` that is not a trusted proxy, which is the one your load balancer added, provided the list holds nothing but your load balancers
- **Report the effect, not the setting**: name what the forged address defeats (the login throttle, an admin IP allowlist, the IP in an audit log), and grade by that

Reference: `<docs>/middleware.md` (Trusting proxies, Trusting hosts) · `<docs>/rate-limiting.md` (How requests are counted) · `<docs>/deployment.md` (Behind a load balancer) · `<docs>/urls.md` (Configuration) · Internal: `auth-throttle-login`, `access-signed-urls`
