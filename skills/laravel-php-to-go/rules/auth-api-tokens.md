---
title: Replace Sanctum With the Built-In Personal Access Tokens
impact: HIGH
impactDescription: Stops a token table that never gets created, API routes that forget their abilities, and SPA calls that lose their session on /api routes
tags: laravel-go, laravel-php, porting, sanctum, api-tokens, personal-access-tokens, scopes, spa
---

## Replace Sanctum With the Built-In Personal Access Tokens

**Impact: HIGH (Stops a token table that never gets created, API routes that forget their abilities, and SPA calls that lose their session on /api routes)**

## In Laravel PHP

```php
// database/migrations/2019_12_14_000001_create_personal_access_tokens_table.php (Sanctum 4)
Schema::create('personal_access_tokens', function (Blueprint $table) {
    $table->id();
    $table->morphs('tokenable');
    $table->text('name');
    $table->string('token', 64)->unique();
    $table->text('abilities')->nullable();
    $table->timestamp('last_used_at')->nullable();
    $table->timestamp('expires_at')->nullable()->index();
    $table->timestamps();
});

// Issuing a token: the client receives "<id>|<plaintext>"
$token = $request->user()->createToken($request->name, ['posts:read'])->plainTextToken;

// routes/api.php
Route::middleware('auth:sanctum')->group(function () {
    Route::get('/posts', [PostController::class, 'index'])->middleware('abilities:posts:read');
    Route::post('/posts', [PostController::class, 'store'])->middleware('ability:posts:write,posts:admin');
    Route::delete('/tokens/current', fn (Request $request) => $request->user()->currentAccessToken()->delete());
});

// config/sanctum.php
'expiration' => 60 * 24 * 7, // minutes

// bootstrap/app.php: the first-party SPA calls /api routes with its session cookie
->withMiddleware(function (Middleware $middleware) {
    $middleware->statefulApi();
})
```

## What Changes

| Laravel PHP (Sanctum) | Laravel for Go |
|---|---|
| `composer require laravel/sanctum`, `HasApiTokens` on `User` | `m.Tokens = true` in `bootstrap/app.go`; nothing on the model |
| Sanctum's `personal_access_tokens` migration | `auth.CreateTokensTable` in a new migration; the table has the same name and other columns |
| `auth:sanctum` on API routes | `auth.Authenticate{}` on routes in `routes/api.go` |
| `$user->createToken($name, $abilities)->plainTextToken` | `auth.CreateToken(r, user, name, auth.WithScopes(...))`, then `token.PlainText()` |
| `abilities:a,b` (all), `ability:a,b` (any) middleware | `auth.RequireScopes("a", "b")`, `auth.RequireAnyScope("a", "b")` |
| `$request->user()->tokenCan('x')` | `auth.TokenCan(r, "x")`, or `auth.TokenCanFor(ctx, user, "x")` in a policy |
| `'expiration'` in `config/sanctum.php`, `expiresAt` on `createToken` | `auth.ExpiresIn(d)` on each `CreateToken` |
| `currentAccessToken()->delete()`, `$user->tokens()->delete()` | `auth.CurrentToken(r).Revoke(r)`, `auth.RevokeAllTokens(r, user)` |
| `$user->tokens`, `$user->tokens()->find($id)` | `auth.Tokens(r, user)`, `auth.FindToken(r, user, id)` (`nil, nil` for another user's token) |
| `sanctum:prune-expired` | `auth:prune-tokens` |
| `Sanctum::$personalAccessTokenModel`, `tokenable` on other models | none: tokens belong to the one user type in `auth.Session` |
| `statefulApi()` for a first-party SPA | `m.StatefulAPI = true` |
| `Sanctum::actingAs($user, ['posts:read'])` | `client.ActingAs(&user).WithScopes("posts:read")` |

- **Built in since v0.6.0**: "Laravel provides built-in personal access tokens and cookie-based session authentication for authenticating routes in `routes/api.go`". Set `m.Tokens = true` next to `m.Web.Append(auth.Session[models.User]{})`; "Tokens automatically reuse your existing database connection and user provider"
- **Existing tokens do not carry over**: Sanctum gives the client `<id>|<plaintext>` and stores a SHA-256 of the plaintext next to `tokenable_type`, `tokenable_id` and `abilities`. Go issues its own format and stores `user_id` and `scopes`, so the built-in guard answers `401` to every Sanctum token. Ask API clients to create new tokens at the switch
- **The table name clashes**: both tables are `personal_access_tokens`. Registered under the PHP migration's name, as `data-migrations` advises for other tables, `auth.CreateTokensTable` never runs on the PHP database, and the first `auth.CreateToken` fails on Sanctum's columns. Give the replacement a new name and drop Sanctum's table first. Renaming the old table instead keeps its index names, and the new `expires_at` index then clashes with Sanctum's
- **Scopes are abilities with another name**: a token has every scope unless you pass `auth.WithScopes`, and `"*"` grants every scope, as in Sanctum. "An empty list grants none." Routes without `RequireScopes` or `RequireAnyScope` accept a token of any scope, so port each `abilities:` and `ability:` middleware. For a session request, "`auth.TokenCanFor(ctx, user, ...)` always returns `true`", as Sanctum's `tokenCan` did for the SPA
- **Expiry is per token**: there is no global setting like Sanctum's `expiration`. "Tokens work until you revoke them, even if the user changes or resets their password", so pass `auth.ExpiresIn` on every `CreateToken` that should expire. An expired token gets `401` with `WWW-Authenticate: Bearer error="invalid_token"`
- **Create tokens from the browser session**: the docs "register a `POST` route in `routes/web.go` so creating a token requires a browser session". `auth.CreateToken` itself does not ask how the request was authenticated, so a token-creating route in `routes/api.go` lets a token limited to `posts:read` create one with every scope. A bearer token does not log the user in on `web` routes
- **The SPA**: "To allow your frontend's session cookies to authenticate requests to `routes/api.go`, set `m.StatefulAPI` to `true`". Without it, a browser session gets `401` on `/api` routes. "On API routes, Laravel ignores session cookies whenever the request includes an `Authorization` header"
- **Your own guards still work, but alone**: a route with `auth.Via(...)` uses only the guards you chained, and the built-in token is not tried there. Keep custom guards for credentials the built-in tokens do not cover
- **Mobile logins** use `auth.Validate`, which "enforces the same five-attempts-per-minute rate limit as `Attempt`", then `auth.CreateToken`; check the second factor first (`auth-two-factor-and-confirmation`)
- **Tested on go.laravel.com v0.7.0** (SQLite): on a database holding Sanctum 4's table under its PHP migration name, the Incorrect list migrated nothing and `auth.CreateToken` failed with `table personal_access_tokens has no column named scopes`. A migration that renamed Sanctum's table and then called `auth.CreateTokensTable` failed with `index personal_access_tokens_expires_at_index already exists`. With the Correct list, the migration ran there and on an empty database, a Sanctum token `1|<plaintext>` got `401`, and a new token got `200`. A `posts:read` token got `200` from `GET /api/posts` and `403` from `POST /api/posts` with `WWW-Authenticate: Bearer error="insufficient_scope", scope="posts:write posts:admin"`; tokens with no `WithScopes`, with `"*"` and with `posts:admin` created posts; a token with `WithScopes()` got `403` from both routes, and still revoked itself through `DELETE /api/tokens/current`, after which it got `401`. `ActingAs(&user).WithScopes("posts:read")` got `403` from `POST /api/posts`. The Correct `Create` stored a token that expired 168 hours after it was created, answered `422` for the scope `"*"` and for an empty list, and the token kept working after the user's password hash changed; after `Expiration` plus a minute it got `401` with `WWW-Authenticate: Bearer error="invalid_token", scope="posts:read"`. A `posts:read` token posted to a token-creating route in `routes/api.go` got a token with every scope, which created a post; the same token got `401` from the Correct `/settings/tokens`. A browser logged in through the session got `401` from an `/api` route behind `auth.Authenticate` without `m.StatefulAPI` and `200` with it, and `401` there when it also sent an invalid bearer token. A valid token got `401` from a route behind `auth.Via` with a guard of its own

## Incorrect

```go
package migrations

import (
	"go.laravel.com/auth"
	"go.laravel.com/db"
)

// ❌ The PHP migration's name, kept as data-migrations advises: migrate treats it as
// run, so Sanctum's table stays and auth.CreateToken fails on its columns
var Tokens = []db.Migration{
	{Name: "2019_12_14_000001_create_personal_access_tokens_table", Run: auth.CreateTokensTable},
}
```

## Correct

`Tokens` is appended to `migrations.All`:

```go
package migrations

import (
	"context"

	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/schema"
)

// ✅ A new migration drops Sanctum's table, whose tokens Go can't read, and creates
// Laravel's own. It runs on the PHP database and on a fresh one alike
func replaceSanctumTokens(ctx context.Context) error {
	if err := schema.DropIfExists(ctx, "personal_access_tokens"); err != nil {
		return err
	}

	return auth.CreateTokensTable(ctx)
}

var Tokens = []db.Migration{
	{Name: "2027_01_04_000000_replace_sanctum_tokens", Run: replaceSanctumTokens},
}
```

The routes and handlers, with `m.Tokens = true` in `bootstrap/app.go`:

```go
package apitokens

import (
	"net/http"
	"time"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

// Expiration is the 'expiration' minutes from config/sanctum.php. Go has no global
// setting, so every token gets it when it is created.
const Expiration = 7 * 24 * time.Hour

// API is called from routes.API. auth:sanctum becomes auth.Authenticate (with m.Tokens
// set in bootstrap/app.go), abilities:x becomes RequireScopes, and ability:x,y RequireAnyScope.
func API(route *routing.Router) {
	route.Middleware(auth.Authenticate{}).Group(func(route *routing.Router) {
		route.Get("/posts", Index).Middleware(auth.RequireScopes("posts:read"))
		route.Post("/posts", Store).Middleware(auth.RequireAnyScope("posts:write", "posts:admin"))
		route.Delete("/tokens/current", Logout)
	})
}

// Web is called from routes.Web: only a browser session creates tokens, so a
// token limited to posts:read can't create one with more scopes. RequirePassword
// stops a stolen session cookie from minting a token that outlives a password reset.
func Web(route *routing.Router) {
	route.Middleware(auth.Authenticate{}).Post("/settings/tokens", Create).Middleware(auth.RequirePassword{})
}

type CreateToken struct {
	Name   string   `json:"name"`
	Scopes []string `json:"scopes"`
}

func (CreateToken) Authorize(r *web.Request) error {
	return auth.Authenticated(r)
}

func (f *CreateToken) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Name, rule.Required, rule.Max(255)),
		rule.Field(&f.Scopes, rule.Required, rule.Min(1),
			rule.Each(rule.Required, rule.Distinct, rule.In("posts:read", "posts:write"))),
	)
}

// Create replaces $user->createToken($name, $abilities)->plainTextToken.
func Create(r *web.Request) *web.Response {
	form, err := r.Validate[CreateToken]()
	if err != nil {
		return web.Fail(err)
	}

	token, err := auth.CreateToken(r, models.CurrentUser(r), form.Name,
		auth.WithScopes(form.Scopes...),
		auth.ExpiresIn(Expiration),
	)
	if err != nil {
		return web.Fail(err)
	}

	return web.Created(map[string]string{"token": token.PlainText()})
}

func Index(r *web.Request) *web.Response {
	posts, err := model.Query[models.Post]().WhereEq("user_id", models.CurrentUser(r).ID).Get(r)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(posts)
}

type StorePost struct {
	Title string `json:"title"`
}

func (f *StorePost) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Title, rule.Required, rule.Max(255)))
}

func Store(r *web.Request) *web.Response {
	form, err := r.Validate[StorePost]()
	if err != nil {
		return web.Fail(err)
	}

	post := models.Post{UserID: models.CurrentUser(r).ID, Title: form.Title}
	if err := model.Create(r, &post); err != nil {
		return web.Fail(err)
	}

	return web.Created(post)
}

// Logout replaces $request->user()->currentAccessToken()->delete().
func Logout(r *web.Request) *web.Response {
	token := auth.CurrentToken(r)
	if token == nil {
		return web.Abort(http.StatusUnauthorized)
	}

	if err := token.Revoke(r); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

Reference: `<docs>/api-authentication.md` (Getting started, The tokens table, Issuing tokens, Token scopes, Token expiration, Protecting routes, Checking scopes, Revoking tokens, Pruning expired tokens, Authenticating single-page apps, Testing) · `<docs>/authentication.md` (Stateless authentication, Fallback guards) · `<docs>/migrations.md` · Internal: `data-migrations`, `auth-login-and-guards`, `auth-two-factor-and-confirmation`, `auth-policies`
