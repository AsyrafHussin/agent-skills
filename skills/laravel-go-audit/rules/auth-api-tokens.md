---
title: Store API Tokens as Hashes and Look Them Up by Hash
impact: HIGH
impactDescription: Prevents a leaked database or backup from becoming a set of working API tokens
tags: laravel-go, audit, authentication, api-tokens, request-guard
---

## Store API Tokens as Hashes and Look Them Up by Hash

**Impact: HIGH (Prevents a leaked database or backup from becoming a set of working API tokens)**

## Why It Matters

- **Risk**: Laravel for Go has no token system; an API authenticates with a request guard the app writes and passes to `auth.Via`. The docs: "Store a hash of each API token rather than the API token itself, so a leaked database doesn't leak working tokens." and "A SHA-256 hash is enough for a long random token, and unlike a bcrypt hash, the database can look a row up by it."
- **Impact**: Anyone who can read the token column (a backup, a support tool, an SQL injection elsewhere) can act as every user through the API
- **How to find it**: `grep -rnE 'auth\.Via\(|BearerToken\(\)|Header\.Get\("(Authorization|X-Api-Key)"\)' --include=*.go .` and read each guard and the code that issues tokens:
  - The column must hold `sha256` of the token, and the guard must hash before it looks up
  - Tokens must come from `crypto/rand` (such as `rand.Text()`), not `math/rand`, a timestamp or an ID
  - Expiry, abilities and revocation are the app's own columns, since none are built in; check they exist when the API depends on them
  - A single shared key from config compared with `==` in Go should use `crypto/subtle`'s `ConstantTimeCompare`
  - Fallback guards (since v0.4.0): `auth.Via(a).Or(b)` "tries the guards in order and uses the first user found", so the weakest guard in the chain decides; check every one. `.Optional()` lets guests through with `r.User` returning `nil`, so each handler on such a route must handle a guest before it reads the user's fields or writes. `.OrSession()` also accepts the session cookie; the docs put it on `web` routes, where "`ValidateCSRFToken` runs before route middleware", so cookie requests keep their CSRF check
  - A throttle on these routes goes after `auth.Via`: "Because a request guard logs the user in inside `auth.Via`, put the throttle after `auth.Via`, so the throttle can identify the user rather than falling back to their IP address"
- **Tested on go.laravel.com v0.4.0** (SQLite): with the Incorrect guard, the value read from `users.api_token` worked as a bearer token (`200`). With the Correct guard, the column held a 64-character hex hash, and sending that value got `401`. With both, the issued token got `200` with the user's ID, and no token or a wrong token got `401`; after a second `Issue`, the first token got `401`. A route with `auth.Via(<Correct guard>).Or(<Incorrect guard>)` accepted the raw value in `users.api_token` (`200`), and one with `.Optional()` let a guest reach the handler with `r.User` returning `nil`

## Incorrect

```go
package apitokens

import (
	"context"
	"crypto/rand"

	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

// ❌ The column holds the token itself: anyone who reads the users table can use it
func Issue(ctx context.Context, user *models.User) (string, error) {
	token := rand.Text()
	if err := model.Update(ctx, user, db.Values{"api_token": token}); err != nil {
		return "", err
	}

	return token, nil
}

func User(r *web.Request) (*models.User, error) {
	token := r.BearerToken()
	if token == "" {
		return nil, nil
	}

	user, err := model.Query[models.User]().Where("api_token", "=", token).First(r)

	return auth.Found(&user, err)
}
```

## Correct

```go
package apitokens

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"encoding/hex"

	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

func digest(token string) string {
	sum := sha256.Sum256([]byte(token))

	return hex.EncodeToString(sum[:])
}

// ✅ The column holds a SHA-256 hash; the token is shown to the user once
func Issue(ctx context.Context, user *models.User) (string, error) {
	token := rand.Text()
	if err := model.Update(ctx, user, db.Values{"api_token": digest(token)}); err != nil {
		return "", err
	}

	return token, nil
}

func User(r *web.Request) (*models.User, error) {
	token := r.BearerToken()
	if token == "" {
		return nil, nil
	}

	user, err := model.Query[models.User]().Where("api_token", "=", digest(token)).First(r)

	return auth.Found(&user, err)
}
```

## Why

- **The database holds only hashes**, so a copy of it gives no working token
- **The lookup compares hashes in the database**, so the guard has no string comparison in Go to time
- **The token is returned once from `Issue`**; issuing a new one replaces the old hash, which revokes the old token

Reference: `<docs>/authentication.md` (Stateless authentication, Fallback guards, Optional authentication) · `<docs>/rate-limiting.md` (How requests are counted) · Internal: `auth-throttle-login`, `input-raw-sql`
