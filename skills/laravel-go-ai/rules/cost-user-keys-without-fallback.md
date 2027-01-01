---
title: Run a User's Own Key as a Runtime Provider, With No Fallback to the App's Key
impact: HIGH
impactDescription: Prevents the app paying for users' traffic when their key fails, and user keys stored or logged in plain text
tags: laravel-go, ai, byok, providers, failover, secrets
---

## Run a User's Own Key as a Runtime Provider, With No Fallback to the App's Key

**Impact: HIGH (Prevents the app paying for users' traffic when their key fails, and user keys stored or logged in plain text)**

## Why It Matters

- **Use a runtime target per request**: "If your application lets tenants bring their own API keys (BYOK) or routes requests to per-user endpoints, build a provider target at runtime instead of reading from environment variables". Never write a user's key into the environment or the shared config, which every request reads
- **Failover moves to the next target on the errors a user's key hits most**: "Laravel tries each provider in order when an attempt fails with a rate limit (`*ai.RateLimitedError`), overload (`*ai.OverloadedError`), exhausted credits (`*ai.InsufficientCreditsError`), timeout, or `5xx` server error." A configured provider after the user's key is the app's account
- **Failover between the user's own keys is fine**, with model tiers (`ai.Balanced`) rather than vendor model IDs, so each provider picks its own model. Since v0.7.0 every provider in the chain receives the options set with `Option`, so "put an option that only one of them accepts under that provider's name" (the upgrade guide; not tested here)
- **Store the key encrypted and keep it out of logs**: a `crypt.Encrypted[string]` field with `json:"-"`, and never the key in a log line or an error message
- **Tested on go.laravel.com v0.7.0** (`TestCostUserKeysWithoutFallback`): with the user's `anthropic` key rate limited, the Incorrect handler answered `200` from the app's `openai` provider; the Correct handler answered `429` and sent nothing to any other provider; a user without a key got `422`

## Incorrect

```go
package byok

import (
	"go.laravel.com/ai"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type DraftInput struct {
	Topic string `json:"topic"`
}

func (f *DraftInput) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Topic, rule.Required, rule.Max(500)))
}

// ❌ When the user's key is rate limited or out of credit, the app's own
// OpenAI key answers, and the app pays for the user's traffic
func Draft(r *web.Request) *web.Response {
	in, err := r.Validate[DraftInput]()
	if err != nil {
		return web.Fail(err)
	}
	user := models.CurrentUser(r)
	key, err := model.Query[models.ProviderKey]().
		WhereEq("user_id", user.ID).
		WhereEq("provider", "anthropic").
		First(r)
	if err != nil {
		return web.Fail(err)
	}
	res, err := ai.Prompt("Draft a short post about: "+in.Topic).
		Failover(
			ai.Anthropic(key.APIKey.Value).WithModel(ai.Balanced),
			ai.Provider("openai").WithModel(ai.Balanced),
		).
		Run(r)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"draft": res.Text})
}
```

## Correct

```go
package byok

import (
	"errors"
	"net/http"

	"go.laravel.com/ai"
	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type DraftInput struct {
	Topic string `json:"topic"`
}

func (f *DraftInput) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Topic, rule.Required, rule.Max(500)))
}

// ✅ Only the user's own key is used; when it fails, the user is told
func Draft(r *web.Request) *web.Response {
	in, err := r.Validate[DraftInput]()
	if err != nil {
		return web.Fail(err)
	}
	user := models.CurrentUser(r)
	key, err := model.Query[models.ProviderKey]().
		WhereEq("user_id", user.ID).
		WhereEq("provider", "anthropic").
		First(r)
	if db.IsNotFound(err) {
		return web.Abortf(http.StatusUnprocessableEntity, "Add your Anthropic API key in settings first.")
	}
	if err != nil {
		return web.Fail(err)
	}
	res, err := ai.Prompt("Draft a short post about: " + in.Topic).
		Provider(ai.Anthropic(key.APIKey.Value).WithModel(ai.Balanced)).
		Run(r)
	var limited *ai.RateLimitedError
	var noCredit *ai.InsufficientCreditsError
	if errors.As(err, &limited) || errors.As(err, &noCredit) {
		return web.Abortf(http.StatusTooManyRequests, "Your Anthropic key is rate limited or out of credit.")
	}
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"draft": res.Text})
}
```

The route sits behind `auth.Authenticate`, so `models.CurrentUser(r)` is never nil here.

`models.ProviderKey` stores `APIKey` as `crypt.Encrypted[string]` with `json:"-"`, in a `text` column.

## Why

- **The user's plan is the user's limit**: when their key is out of credit, they should know, not get a free answer on yours
- **One request, one key**: a runtime target lives for the call, so nothing carries one user's key into another's request

Reference: `<docs>/ai.md` (Providers and failover, Runtime providers and user keys) · `<docs>/encryption.md` (Encrypting model columns) · `<docs>/upgrade.md` (v0.7.0) · Internal: `cost-bound-the-loop`
