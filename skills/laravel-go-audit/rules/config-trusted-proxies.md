---
title: Trust Only the Load Balancer's Addresses, and Prove What r.IP() Returns
impact: HIGH
impactDescription: Stops visitors choosing their own IP address to escape rate limits and fool IP checks, and stops every visitor sharing one limit
tags: laravel-go, audit, proxies, x-forwarded-for, rate-limiting, ip, hosts
---

## Trust Only the Load Balancer's Addresses, and Prove What r.IP() Returns

**Impact: HIGH (Stops visitors choosing their own IP address to escape rate limits and fool IP checks, and stops every visitor sharing one limit)**

## Why It Matters

- **Risk**: "Any client can send those headers, so Laravel ignores them unless the request came through a proxy you trust". `m.TrustedProxies = []string{"*"}` trusts whichever peer connects. Since v0.2.0, "The visitor's IP address is then the last one in `X-Forwarded-For` that isn't that proxy's own. Laravel ignores the addresses before it, since the visitor may have sent them." So behind one load balancer that adds the visitor's address, a forged `X-Forwarded-For` no longer changes `r.IP()`. `"*"` is still a finding in three cases:
  - **The app can be reached without the load balancer** (a public server address, an open port): the visitor is then the peer `"*"` trusts, so the last address in their own `X-Forwarded-For` becomes `r.IP()`, and their `X-Forwarded-Host` and `X-Forwarded-Proto` are believed too
  - **More than one proxy**: "If requests pass through more than one proxy, such as a CDN in front of your load balancer, `"*"` reports the CDN's address". Every visitor behind one CDN node shares one throttle count, and a login limit locks them out together
  - **An app still on 0.1.x**, where `"*"` trusted every hop and `r.IP()` was the first address in `X-Forwarded-For`, which the visitor chooses
- **Laravel Cloud**: "Unless you list proxies yourself, Laravel trusts the proxy that calls your application there, as `"*"` does"
- **A wide network is trusted too**: with a list, Laravel walks `X-Forwarded-For` from the right and skips every address in the list. Listing a whole private range such as `10.0.0.0/8` trusts every other machine in it: an internal client (another service, a compromised container) can put any address before its own and choose `r.IP()`. List the load balancer's own addresses or its dedicated subnet
- **Too narrow fails the other way**: "Without a trusted proxy, `r.IP()` returns your load balancer's address, and the URLs your application generates start with `http://`". "For guests, Laravel uses the client address reported by your trusted proxies", so every guest shares one throttle count, and a login limit locks everyone out at once
- **Scheme and host come from the same headers**: from a trusted peer, `X-Forwarded-Proto` sets the scheme and `X-Forwarded-Host` the host. `urls` functions build links from "the scheme and host that the request arrived with", and `Verify` in `urls/signed.go` checks a signed URL against the request's own scheme and host (read from the source, not tested here). In production `TrustHosts` answers `400` to a host that is not `APP_URL`'s host or one of its subdomains, but it accepts every subdomain by default and does not check the port. On Laravel Cloud, since v0.4.0, the default (no `Hosts` list) accepts every host Cloud routes to the app and checks only a request that carries `X-Forwarded-Host` (from `middleware/hosts.go`). So a visitor whose `X-Forwarded-Host` the load balancer passes through can still make links point at `attacker.example.com` or `example.com:8443`. The docs warn: "Some proxies set `X-Forwarded-For` themselves but pass `X-Forwarded-Host` along exactly as the visitor sent it, so a visitor could choose the host in the URLs your application generates." Since v0.6.0, `m.TrustedHeaders` lists the forwarded headers to believe, and "Laravel removes the forwarded headers you leave out from every request". Report it when the load balancer passes the visitor's `X-Forwarded-Host` (or the app is reachable directly), `m.TrustedHeaders` does not leave it out, and a subdomain of the app's host can be controlled by someone else (tenant subdomains, user content, a dangling DNS record), or when `TrustHosts` was removed or lists `"*"`; a port alone gives the attacker nothing unless they also control that port on the host
- **How to find it**:
  - `grep -rnE 'TrustedProxies|TrustedHeaders|Proxies *=|ParseProxies|TrustHosts' --include='*.go' bootstrap` (`m.Proxies` is the field's name before v0.6.0), `grep -n LARAVEL_CLOUD .env.example 2>/dev/null` (for production, ask the owner or read the Cloud environment settings) and `go list -m go.laravel.com`. `"*"` (set by you or by Cloud) is a finding when the app is reachable without the load balancer (check the firewall or security group), when a CDN or a second proxy sits in front, or on 0.1.x; a CIDR wider than the load balancer's own addresses is a finding when anything else runs in that range; no `TrustedProxies` behind a load balancer is a finding when the app throttles guests or reads `r.IP()`
  - `grep -rnE 'r\.IP\(\)|Throttle|rate\.Attempt' --include='*.go' .` lists what trusts the address: guest throttles, login limits, IP allowlists, audit logs
  - Forwarded host: send `X-Forwarded-Host: attacker.<your host>` through the load balancer to a page that renders an absolute URL (a password reset email, `urls.To`); if the link changes, the header passes through
  - Prove it against the deployed app: send `X-Forwarded-For: 198.51.100.1` with each request to a throttled route, through the load balancer and to the server's own address, and change the address each time; if the limit never trips, the header is trusted. On a staging copy, a route that returns `r.IP()` shows the value directly
- **Tested on go.laravel.com v0.7.0** (requests from the load balancer at `10.0.0.5`, which appended the visitor's real `203.0.113.7` to a forged `X-Forwarded-For`; limit 3 a minute): with the Incorrect `"*"`, `r.IP()` was `203.0.113.7` through the load balancer and the fourth request got `429`; a visitor reaching the app directly chose their address on each of four requests (all `200`) and made the root `https://attacker.example.com` with `X-Forwarded-Host`; behind a CDN at `192.0.2.10` (the load balancer's peer), `r.IP()` was the CDN's address for every visitor, and the fourth visitor got `429`. With the Correct list (`10.0.0.5`, `10.0.0.6`), `r.IP()` was `203.0.113.7`, the fourth request got `429`, another visitor behind the same load balancer still got `200`, four IPv6 visitors in one `/64` shared a count (the fourth got `429`) while a visitor in another `/64` got `200`, a direct visitor's forged header was ignored, a client at `10.0.9.9` got `10.0.9.9` both through the load balancer and directly, and with `TrustedHeaders` the visitor's `X-Forwarded-Host: attacker.example.com` was dropped while `X-Forwarded-Proto: https` still made the root `https://example.com`. With `10.0.0.0/8`, that internal client chose its address both ways (`198.51.100.77`, `198.51.100.78`). With no proxies, `r.IP()` was `10.0.0.5` for every visitor and the other visitor got `429`. `X-Forwarded-Proto: https` from the load balancer gave the root `https://example.com` with `"*"`, the Correct list and the CIDR, and `http://example.com` with none. With the same list and no `TrustedHeaders`, `X-Forwarded-Host` through the load balancer made the root `https://attacker.example.com` and `https://example.com:8443` in `production` (`APP_URL=https://example.com`), while `evil.test` got `400`. With `LARAVEL_CLOUD=true` in `production` and no `Hosts` list, a request for `my-app.laravel.cloud` got `200`, and `X-Forwarded-Host: evil.test` from the load balancer still got `400`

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
	// ❌ Trusts whichever peer connects: a visitor who reaches the server directly
	// picks their own address, and behind a CDN every visitor gets the CDN's address
	m.TrustedProxies = []string{"*"}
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
	m.TrustedProxies = []string{"10.0.0.5", "10.0.0.6"}
	// ✅ The load balancer sets these two itself; X-Forwarded-Host is dropped
	m.TrustedHeaders = []string{"X-Forwarded-For", "X-Forwarded-Proto"}
}

// Guests are throttled by r.IP()
func Routes(route *routing.Router) {
	route.Post("/contact", Contact).Middleware(middleware.ThrottlePerMinute(3))
}

func Contact(r *web.Request) *web.Response {
	return web.JSON(map[string]string{"ip": r.IP()})
}
```

Both versions sit behind load balancers at `10.0.0.5` and `10.0.0.6` that append to `X-Forwarded-For`, on a server whose own address can also be reached. Use your provider's published addresses; for a provider whose addresses change, `"*"` is safe on v0.2.0 and later only when it is the only proxy and nothing else can reach the app. `m.TrustedHeaders` leaves out `X-Forwarded-Host`, which this load balancer passes along as the visitor sent it; if your load balancer overwrites that header with its own value, you may trust it. Give `TrustHosts` an exact `Hosts` list when subdomains are not all yours.

## Why

- **The chain is read from the right**: with a list of networks, Laravel takes the last address in `X-Forwarded-For` that is not a trusted proxy, which is the one your load balancer added, provided the list holds nothing but your load balancers
- **Report the effect, not the setting**: name what the forged address defeats (the login throttle, an admin IP allowlist, the IP in an audit log), and grade by that

Reference: `<docs>/middleware.md` (Trusting proxies, Trusting hosts) · `<docs>/upgrade.md` (v0.6.0) · `<docs>/rate-limiting.md` (How requests are counted) · `<docs>/deployment.md` (Behind a load balancer) · `<docs>/urls.md` (Configuration) · Internal: `auth-throttle-login`, `access-signed-urls`
