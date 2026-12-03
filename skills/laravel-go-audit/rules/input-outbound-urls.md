---
title: Fetch User-Supplied URLs Only Through a Client That Refuses Internal Addresses
impact: CRITICAL
impactDescription: Prevents server-side request forgery against internal services and cloud metadata
tags: laravel-go, audit, ssrf, http-client, webhooks
---

## Fetch User-Supplied URLs Only Through a Client That Refuses Internal Addresses

**Impact: CRITICAL (Prevents server-side request forgery against internal services and cloud metadata)**

## Why It Matters

- **Risk**: The HTTP client sends the request to whatever URL it is given, and by default follows up to 10 redirects. It has no list of blocked addresses, and `rule.URL` checks the URL's form, not where it points. A webhook URL, an avatar or import URL, or a link preview taken from a user can point at `127.0.0.1`, a private network or `169.254.169.254`. Building a URL from input has its own hole: "Don't build a URL from user input with `fmt.Sprintf`, because a value such as `../admin` changes the path you request."
- **Impact**: The server reads internal admin pages, services that trust the private network, and cloud metadata credentials, and shows the attacker the body, the status, or the time it took
- **How to find it**: `grep -rnE 'httpclient\.|\.(Get|Post|Put|Patch|Delete|Head|Send)\(r,' --include=*.go .` (and the dedicated clients in `services`). Report each call whose URL, or host part of it, comes from the request or from a column a user wrote (webhook endpoints), unless the client refuses internal addresses at connect time as below. Also report `{+name}` placeholders and `fmt.Sprintf` URLs fed by input
- **Tested on go.laravel.com v0.1.0**: against the Incorrect handler, the URL of a test server on `127.0.0.1` returned `200` with that server's body, and so did the URL of a second server that redirects to it. Against the Correct handler, URLs on `127.0.0.1`, `localhost`, `[::1]`, `[::ffff:127.0.0.1]`, `0.0.0.0`, `0.1.2.3`, `10.0.0.5`, `169.254.169.254`, `198.18.0.1`, `192.0.0.1`, `240.0.0.1`, NAT64 `[64:ff9b::7f00:1]` and `[64:ff9b::a9fe:a9fe]`, 6to4 `[2002:a00:5::1]`, Teredo `[2001:0:a00:5::1]`, `[fec0::1]`, IPv4-compatible `[::7f00:1]` and `[::127.0.0.1]`, and SIIT `[::ffff:0:7f00:1]` each returned `422` "That address can't be previewed." The lab had no public address, so a public URL and a public redirect to an internal address were not tested

## Incorrect

```go
package previews

import (
	"go.laravel.com/httpclient"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"
)

type PreviewForm struct {
	URL string `json:"url"`
}

func (f *PreviewForm) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.URL, rule.Required, rule.URL),
	)
}

// ❌ The server fetches any URL the user sends, including 127.0.0.1 and 169.254.169.254
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[PreviewForm]()
	if err != nil {
		return web.Fail(err)
	}

	res, err := httpclient.Get(r, form.URL)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]any{"status": res.Status, "body": res.Text()})
}
```

## Correct

```go
package previews

import (
	"errors"
	"net"
	"net/http"
	"net/netip"
	"syscall"
	"time"

	"go.laravel.com/httpclient"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"
)

var errBlocked = errors.New("previews: the address is not public")

// Ranges that pass IsGlobalUnicast but are not public, or that carry an IPv4
// address inside an IPv6 one (NAT64, 6to4, Teredo)
var special = []netip.Prefix{
	netip.MustParsePrefix("::/96"),
	netip.MustParsePrefix("::ffff:0:0:0/96"),
	netip.MustParsePrefix("0.0.0.0/8"),
	netip.MustParsePrefix("100.64.0.0/10"),
	netip.MustParsePrefix("192.0.0.0/24"),
	netip.MustParsePrefix("192.0.2.0/24"),
	netip.MustParsePrefix("198.18.0.0/15"),
	netip.MustParsePrefix("198.51.100.0/24"),
	netip.MustParsePrefix("203.0.113.0/24"),
	netip.MustParsePrefix("240.0.0.0/4"),
	netip.MustParsePrefix("64:ff9b::/96"),
	netip.MustParsePrefix("64:ff9b:1::/48"),
	netip.MustParsePrefix("100::/64"),
	netip.MustParsePrefix("2001::/32"),
	netip.MustParsePrefix("2001:db8::/32"),
	netip.MustParsePrefix("2002::/16"),
	netip.MustParsePrefix("fec0::/10"),
}

// publicOnly runs for every connection, after DNS and on each redirect.
func publicOnly(_, address string, _ syscall.RawConn) error {
	host, _, err := net.SplitHostPort(address)
	if err != nil {
		return err
	}
	ip, err := netip.ParseAddr(host)
	if err != nil {
		return err
	}
	ip = ip.Unmap()
	if !ip.IsGlobalUnicast() || ip.IsPrivate() {
		return errBlocked
	}
	for _, prefix := range special {
		if prefix.Contains(ip) {
			return errBlocked
		}
	}

	return nil
}

// No Proxy field: a proxy would make the dial go to the proxy, not the target
var client = httpclient.Transport(&http.Transport{
	DialContext: (&net.Dialer{Timeout: 5 * time.Second, Control: publicOnly}).DialContext,
}).Timeout(10 * time.Second)

type PreviewForm struct {
	URL string `json:"url"`
}

func (f *PreviewForm) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.URL, rule.Required, rule.URL),
	)
}

// ✅ Every connection, redirects included, must go to a public unicast address
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[PreviewForm]()
	if err != nil {
		return web.Fail(err)
	}

	res, err := client.Get(r, form.URL)
	if errors.Is(err, errBlocked) {
		return web.Abortf(http.StatusUnprocessableEntity, "That address can't be previewed.")
	}
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]any{"status": res.Status, "body": res.Text()})
}
```

## Why

- **A positive check plus exclusions**: `IsGlobalUnicast` drops loopback, link-local, multicast and unspecified addresses, `IsPrivate` drops the private ranges, and `special` drops the shared, benchmark, documentation and reserved IPv4 ranges and the IPv6 ranges that wrap an IPv4 address (IPv4-compatible, SIIT, NAT64, 6to4, Teredo), which on a NAT64 network reach internal IPv4 hosts. Add your own networks if they use public addresses
- **The check runs on the IP address being dialed**, after DNS, so a name that resolves to an internal address (`localhost` above) is refused. Go's `http.Transport` dials again for each redirect, so redirects go through the same check
- **A check of the URL text is not enough**: a name you do not control can resolve to any address, and can change between your check and the request
- **The transport has no `Proxy`**: with a proxy, the dial goes to the proxy, and the check would see the proxy's address
- **Build the client once**: "Because a client with its own transport keeps its own connections, don't build one inside each handler." A package variable or a field in your services both work
- **Narrower still**: when the feature only needs a few hosts (a payment provider, Slack), allow-list those hosts

Reference: `<docs>/http-client.md` (Transport options, Dedicated clients, URL parameters) · Internal: `audit-prove-with-tests`, `laravel-go-best-practices`
