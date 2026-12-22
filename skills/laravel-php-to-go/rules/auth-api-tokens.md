---
title: Replace Sanctum With a Request Guard That Reads Its Tokens
impact: HIGH
impactDescription: Stops every existing API token being rejected after the port, and SPA calls that lose their session on /api routes
tags: laravel-go, laravel-php, porting, sanctum, api-tokens, request-guard, spa
---

## Replace Sanctum With a Request Guard That Reads Its Tokens

**Impact: HIGH (Stops every existing API token being rejected after the port, and SPA calls that lose their session on /api routes)**

## In Laravel PHP

```php
// Issuing a token: the client receives "<id>|<plaintext>"
$token = $user->createToken('cli', ['posts:read'])->plainTextToken;

// routes/api.php
Route::middleware(['auth:sanctum', 'ability:posts:read'])->get('/me', fn (Request $request) => [
    'id' => $request->user()->id,
]);

// config/sanctum.php
'expiration' => 60 * 24 * 7, // minutes since created_at

// bootstrap/app.php: the first-party SPA calls /api routes with its session cookie
->withMiddleware(function (Middleware $middleware) {
    $middleware->statefulApi();
})
```

## What Changes

| Laravel PHP (Sanctum) | Laravel for Go |
|---|---|
| `auth:sanctum` on API routes | `route.Middleware(auth.Via(apitokens.Guard("posts:read")))` with a guard you write |
| The `personal_access_tokens` table | a model over the same table, read by your guard |
| `$request->user()` under Sanctum | `r.User[models.User]()` returns the guard's user |
| `$user->createToken(...)` | no helper: store a SHA-256 hash of a long random token yourself |
| `tokenCan()`, the `ability` middleware | no helper: the guard below reads the `abilities` column |
| `'expiration'` in `config/sanctum.php` | a constant in the guard, compared with `created_at` |
| `Sanctum::actingAs($user)` in tests | `client.ActingAs(&user)`, which skips the guard |
| `statefulApi()` for a first-party SPA | put the SPA's JSON routes in `routes/web.go` behind `auth.Authenticate{}` |
| `auth:sanctum` on a route that both token clients and the SPA call | `auth.Via(apitokens.Guard("posts:read")).OrSession()` on a route in `routes/web.go` |

- **A guard is a function**: "A request guard is a function that inspects the incoming request and returns the matching user, or `nil` when the request can't be authenticated." `auth.Via` runs it on each request; a `nil` user gets a `401`
- **Sanctum's token format**: the client holds `<id>|<plaintext>`, and the `token` column holds the SHA-256 of the plaintext part only. The guard in the docs hashes the whole bearer value, so pointed at a Sanctum table it rejects every token. Split on `|`, find the row by ID, and compare the hash in constant time
- **Check what Sanctum checked**: reject a row whose `expires_at` has passed, and a row older than the `expiration` minutes in `config/sanctum.php` even when its `expires_at` is null. Check `tokenable_type` (`App\Models\User` unless the PHP app used a morph map), so a token issued to another model with the same ID does not log in a user
- **Abilities are dropped unless you port them**: nothing in the framework reads the `abilities` column. A guard that skips it lets a token restricted to `posts:write` call every route that `ability:posts:read` protected in PHP. The guard below takes the one ability its routes need and answers `403` without it, as Sanctum's ability middleware did. For `abilities:a,b` (all of them) or `ability:a,b` (any of them), extend `tokenCan` to match
- **No session on `/api`**: "A request guard needs no session, so it works on routes in the `api` group." `auth.Via` alone never reads a session cookie, so a SPA that relied on Sanctum's stateful mode gets `401` there. Its JSON routes belong in `routes/web.go`, where the session and CSRF protection already run. To accept a token or the session on one `web` route, chain `.OrSession()`; the docs warn that "on `web` routes, `ValidateCSRFToken` runs before route middleware, so state-changing (`POST`, `PUT`, `PATCH`, `DELETE`) requests from non-browser token clients need CSRF handling or a separate stateless `api` route"
- **Not ported**: the guard does not update `last_used_at`
- **Tested on go.laravel.com v0.5.0**: with a row stored as Sanctum stores it, the Incorrect guard answered `401`. The Correct guard, on a route needing `posts:read`, answered `200` with the user's ID for a token with `["posts:read"]` and for one with `["*"]`, and `403` for one with only `["posts:write"]`. It answered `401` for `<id>|wrong`, for `abc|x` and `99999999999999999999|x`, for the plaintext without its ID, for a token whose `tokenable_type` was `App\Models\Admin`, for a row whose `expires_at` had passed, and for a row whose `created_at` was older than `Expiration`, and for a token without the ability whose user had been deleted. A browser logged in through the session got `401` from the `auth.Via` route and `200` from the same `Me` handler registered in the `web` group. A client given `ActingAs` and no token got `200` from the `auth.Via` route. On a `web` route behind `auth.Via(apitokens.Guard("posts:read")).OrSession()`, a `GET` answered `200` with the token and no session, `200` with a session and no token, and `401` with neither

## Incorrect

The guard from the docs, pointed at the PHP app's Sanctum table:

```go
package apitokens

import (
	"crypto/sha256"
	"encoding/hex"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

// User is the guard from the docs, pointed at the PHP app's Sanctum table.
func User(r *web.Request) (*models.User, error) {
	token := r.BearerToken()
	if token == "" {
		return nil, nil
	}
	sum := sha256.Sum256([]byte(token)) // hashes "5|plaintext" as a whole

	row, err := model.Query[models.PersonalAccessToken]().
		Where("token", "=", hex.EncodeToString(sum[:])).
		First(r)
	found, err := auth.Found(&row, err)
	if err != nil || found == nil {
		return nil, err
	}

	user, err := model.Find[models.User](r, row.TokenableID)

	return auth.Found(&user, err)
}

// Me answers GET /api/me.
func Me(r *web.Request) *web.Response {
	return web.JSON(map[string]int64{"id": r.User[models.User]().ID})
}
```

## Correct

```go
package apitokens

import (
	"crypto/sha256"
	"crypto/subtle"
	"encoding/hex"
	"encoding/json"
	"net/http"
	"slices"
	"strings"
	"time"

	"go.laravel.com/auth"
	"go.laravel.com/date"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

// Expiration is the 'expiration' minutes from the PHP app's
// config/sanctum.php: a token older than this is refused even when its
// expires_at is null. Set it to 0 if the PHP app had no expiration.
const Expiration = 7 * 24 * time.Hour

// Guard returns a request guard for the "<id>|<plaintext>" tokens that
// Sanctum issued. The row's token column holds the SHA-256 of the plaintext
// part only. The token must also hold ability (or "*"), as Sanctum's
// ability middleware required. last_used_at is not updated.
func Guard(ability string) func(r *web.Request) (*models.User, error) {
	return func(r *web.Request) (*models.User, error) {
		id, plain, ok := strings.Cut(r.BearerToken(), "|")
		if !ok || plain == "" {
			return nil, nil
		}

		// Find parses the ID, so a malformed one is "not found", not a 500
		row, err := model.Query[models.PersonalAccessToken]().
			WhereEq("tokenable_type", `App\Models\User`).
			Find(r, id)
		found, err := auth.Found(&row, err)
		if err != nil || found == nil {
			return nil, err
		}

		now := date.Now(r)
		if row.ExpiresAt != nil && !row.ExpiresAt.After(now) {
			return nil, nil
		}
		if Expiration > 0 && !row.CreatedAt.Add(Expiration).After(now) {
			return nil, nil
		}

		sum := sha256.Sum256([]byte(plain))
		if subtle.ConstantTimeCompare([]byte(row.Token), []byte(hex.EncodeToString(sum[:]))) != 1 {
			return nil, nil
		}

		user, err := model.Find[models.User](r, row.TokenableID)
		owner, err := auth.Found(&user, err)
		if err != nil || owner == nil {
			return nil, err
		}

		if !tokenCan(row, ability) {
			return nil, web.Errorf(http.StatusForbidden, "Invalid ability provided.")
		}

		return owner, nil
	}
}

// tokenCan reads the abilities column, a JSON list such as ["*"].
func tokenCan(row models.PersonalAccessToken, ability string) bool {
	var abilities []string
	if row.Abilities == nil || json.Unmarshal([]byte(*row.Abilities), &abilities) != nil {
		return false
	}

	return slices.Contains(abilities, "*") || slices.Contains(abilities, ability)
}

// Me answers GET /api/me, and GET /spa/me in routes/web.go.
func Me(r *web.Request) *web.Response {
	return web.JSON(map[string]int64{"id": r.User[models.User]().ID})
}
```

The model over Sanctum's table, in `models/personal_access_token.go`:

```go
package models

import "time"

// PersonalAccessToken is a row of the table Sanctum created in the PHP app.
type PersonalAccessToken struct {
	ID            int64      `json:"id"`
	TokenableType string     `json:"tokenable_type"`
	TokenableID   int64      `json:"tokenable_id"`
	Name          string     `json:"name"`
	Token         string     `json:"-"`
	Abilities     *string    `json:"abilities"`
	LastUsedAt    *time.Time `json:"last_used_at"`
	ExpiresAt     *time.Time `json:"expires_at"`
	CreatedAt     time.Time  `json:"created_at"`
	UpdatedAt     time.Time  `json:"updated_at"`
}
```

Register the same `Me` handler twice: in `routes/api.go` behind `auth.Via(apitokens.Guard("posts:read"))` for token clients, and in `routes/web.go` behind `auth.Authenticate{}` for the SPA, whose session cookie Sanctum's stateful mode accepted on `/api` routes.

Reference: `<docs>/authentication.md` (Stateless authentication, Fallback guards, Protecting routes, Testing) · `<docs>/routing.md` (The default route files) · `<docs>/csrf.md` (JavaScript and Inertia) · Internal: `auth-login-and-guards`, `data-models`, `data-polymorphic-types`
