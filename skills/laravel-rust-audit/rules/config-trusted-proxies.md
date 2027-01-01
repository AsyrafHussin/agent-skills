---
title: Trust Every Proxy in Front of the App, and Nothing Else
impact: HIGH
impactDescription: Keeps request.ip() and HTTPS detection honest, so rate limits and logs see the real client
tags: laravel-rust, audit, configuration, proxies, x-forwarded-for, rate-limiting
---

## Trust Every Proxy in Front of the App, and Nothing Else

**Impact: HIGH (Keeps request.ip() and HTTPS detection honest, so rate limits and logs see the real client)**

## Why It Matters

- **Too little trust**: Behind a load balancer with no `trust_proxies`, `request.ip()` is the load balancer's address, and so is `request.ip_network()`. Every rate limit keyed by the client's address becomes one shared counter: an attacker's failures lock everyone out, and per-client limits stop meaning anything
- **`"*"` trusts the calling proxy only (0.2.0 and later)**: With `trust_proxies(["*"])`, "The client's IP address is then the one that proxy saw, the last address in `X-Forwarded-For` that isn't the proxy's own. Addresses before it may have come from the client, so Laravel ignores them." Behind one load balancer that appends the address it saw, a client can no longer pick its own IP. On 0.1.x, `"*"` took the first address, which the client controls, so check the version in `Cargo.lock` first: there, `"*"` is a finding whenever the load balancer keeps the client's `X-Forwarded-For`
- **What still goes wrong with `"*"`**:
  - **More than one proxy**: "If requests pass through more than one proxy, such as a CDN in front of your load balancer, `"*"` reports the address of the proxy before the last one." Every client then shares the CDN's address, the same shared counter as too little trust
  - **The origin is reachable directly**: whoever connects is "the proxy", so a client that skips the load balancer sends its own `X-Forwarded-For` and picks its IP. It also sets `X-Forwarded-Host` and `X-Forwarded-Proto`
  - **A proxy that passes the client's header on without adding the address it saw**: the last address is then the client's own
- **Laravel Cloud**: "Unless you list proxies yourself, Laravel trusts the proxy that calls your application there, as `"*"` does", so no configuration is needed there
- **How to find it**: Grep `src/app.rs` for `trust_proxies`, and read the version from `Cargo.lock`. How many proxies sit in front of the app, whether each appends the address it saw, and whether the origin can be reached around them are outside the repo: **Needs validation** unless you can see the infrastructure config

## Incorrect

```rust
use laravel::Application;
use laravel::foundation::ApplicationBuilder;

// ❌ A CDN in front of the load balancer: "*" trusts only the load balancer,
// so every request seems to come from a CDN server
pub fn configure() -> ApplicationBuilder {
    Application::configure().with_middleware(|middleware, _| {
        middleware.trust_proxies(["*"]);
    })
}
```

Tested on laravel-rust 0.7.0 with `"*"`: a request from the load balancer with `X-Forwarded-For: 203.0.113.7, 192.0.2.10` (client, then CDN) reported `192.0.2.10`. A request sent straight to the app with `X-Forwarded-For: 6.6.6.6` reported `6.6.6.6`. With one load balancer, `6.6.6.6, 203.0.113.7` reported `203.0.113.7`: the address the client wrote itself was ignored. An IPv6 client address from the load balancer, `2001:db8:1:2:3:4:5:6`, gave `request.ip_network()` the value `2001:db8:1:2::/64`, the network the login throttle and guest limits count by.

## Correct

```rust
use laravel::Application;
use laravel::foundation::ApplicationBuilder;

// ✅ Every proxy in the path: the load balancers' subnet and the CDN's published ranges
pub fn configure() -> ApplicationBuilder {
    Application::configure().with_middleware(|middleware, _| {
        middleware.trust_proxies(["10.0.1.0/28", "192.0.2.0/24"]);
    })
}
```

The same CDN request reported `203.0.113.7`, and a request sent straight to the app from outside the list reported its own address, with its `X-Forwarded-*` headers dropped.

## Why

- **Real client IPs**: Rate limits, login throttles and logs count the client, not a proxy
- **No IP spoofing**: With a list, Laravel reads `X-Forwarded-For` from the right and skips trusted addresses, so the client IP is the one the first proxy saw. That holds only if each proxy appends the real peer, and if the list covers the proxies alone: any other host inside it, such as another service on a broad range like the docs' `10.0.0.0/8`, can send its own headers
- **Host and scheme still come from the header**: "By default, Laravel believes every `X-Forwarded-*` header that a trusted proxy sends, including `X-Forwarded-Host`, which replaces the request's host." "Some proxies set `X-Forwarded-For` themselves but pass `X-Forwarded-Host` along exactly as the client sent it", and absolute URLs such as password reset links are built from that host. `TrustHosts` still refuses a host outside `APP_URL` and its subdomains, so the risk is real when it was removed or widened (`config-cors-and-global-middleware`). Since 0.6.0, `middleware.trust_forwarded_headers(["X-Forwarded-For", "X-Forwarded-Proto"])` accepts only the headers the proxy sets, and "Laravel removes the forwarded headers you leave out from every request". Tested on laravel-rust 0.7.0 with `"*"`: `X-Forwarded-Host: evil.localhost` from the proxy, with `APP_URL=http://localhost:8000`, put `http://evil.localhost/reset-password/...` in the reset email; with `trust_forwarded_headers(["X-Forwarded-For", "X-Forwarded-Proto"])` the link kept the request's own host and `request.ip()` still read `X-Forwarded-For`. Which headers the proxy overwrites is outside the repo: **Needs validation**, as is whether the origin can be reached without going through the load balancer
- **Idle connections (0.3.0 and later)**: the server closes a connection idle for 75 seconds. Behind a proxy, the docs say to "keep `SERVER_IDLE_TIMEOUT` above the proxy's upstream idle timeout so the proxy does not reuse a closing connection"; the proxy's timeout is outside the repo, so a missing setting is **Needs validation**, graded as availability, not security
- **Not a finding on 0.2.0 and later**: `"*"` behind a single load balancer that appends the client's address and is the only way in. Laravel Cloud without a list is the same case
- **Pair with**: `auth-throttle-login`. Its built-in key, and guest limits, use the client network: "Laravel counts attempts by IPv4 address or IPv6 `/64` network" (0.5.0 and later), as `request.ip_network()` returns it from the address your trusted proxies report

Reference: `<docs>/middleware.md` (Trusting proxies, Trusting hosts) · `<docs>/requests.md` · `<docs>/authentication.md` (Throttling login attempts) · Internal: `auth-throttle-login`
