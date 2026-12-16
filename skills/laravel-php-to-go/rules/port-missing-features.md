---
title: Know Which Laravel PHP Packages and Commands Have No Go Equivalent
impact: CRITICAL
impactDescription: Prevents a port planned around packages that do not exist, and hand-rolled code where Laravel for Go has a built-in package
tags: laravel-go, laravel-php, porting, packages, scout, socialite, horizon, sanctum, artisan
---

## Know Which Laravel PHP Packages and Commands Have No Go Equivalent

**Impact: CRITICAL (Prevents a port planned around packages that do not exist, and hand-rolled code where Laravel for Go has a built-in package)**

## In Laravel PHP

```php
// composer.json: laravel/scout, laravel/socialite, laravel/horizon, laravel/sanctum ...
use App\Models\Post;

Route::get('/posts/search', function (Request $request) {
    return Post::search($request->query('q'))
        ->where('published', true)
        ->take(15)
        ->get();
});
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| Scout | the `search` package (engines `database`, `meilisearch`, `typesense`, `turbopuffer`, `discard`) |
| Socialite | the `auth/social` package (Google, GitHub, Microsoft, and providers you add) |
| Pennant | the `feature` package |
| Reverb | Reverb (`reverb:start`), with Echo unchanged on the frontend |
| Bus chains and batches | `queue.NewChain`, `queue.NewBatch` |
| Blade | Go templates (`view-blade-to-templates`) |
| Livewire, Filament, Nova | none; Inertia pages (`view-inertia`) or templates |
| Sanctum, Passport | none; a request guard over hashed API tokens (`auth-api-tokens`) |
| Cashier | none; the provider's Go SDK or the HTTP client, wired in `services.New` |
| Horizon | none; `queue:work` options, `queue:failed`, `queue:retry`, `queue:pause` |
| Telescope, Pulse | none; OpenTelemetry tracing to an OTLP tool, and `LOG_LEVEL=debug` |
| Database notification channel | none; channels are email, SMS, Slack and package channels |
| Cache tags | none (the cache guide has no tags) |
| `ShouldBeUnique`, `uniqueId()`, `$uniqueFor` | `Unique: true` or `UniqueFor` in the job's `JobOptions`, and a `UniqueID() string` method (`async-jobs-and-queues`) |
| Laravel Precognition (`HandlePrecognitiveRequests`) | `Precognitive()` on a route or group (`http-form-requests`) |
| `php artisan tinker` | none; write a command |
| `php artisan down`, `up`, `PreventRequestsDuringMaintenance` | none; Laravel for Go removed maintenance mode: take the app offline at the load balancer or hosting platform |
| `migrate:rollback`, `down()` | none; migrations only run forward (`data-migrations`) |
| `make:model`, `make:controller`, `make:listener` ... | only `make:command`, `make:job`, `make:migration` |
| `php artisan event:list` | `laravel event:list` |
| `optimize`, `config:cache`, `route:cache`, `view:cache`, `storage:link` | none (`deploy-binary`) |

- **How absence was checked**: none of Horizon, Telescope, Livewire, Filament, Socialite, Scout, Cashier, Sanctum, Passport, Pennant, Pulse, Octane, Nova, Dusk, Sail or Tinker appears in the bundled `docs/*.md` of v0.4.0 (Reverb, Echo and Precognition do), and the commands come from the lab app's `list`. A later version may add some; check the docs of the version you install
- **Built-ins replace several packages**: "The `search` package can add full-text and semantic search to your models", and "The `auth/social` package lets your users log in with their Google, GitHub, or Microsoft accounts". Look for a built-in before writing your own, because the built-in already handles cases a quick port forgets
- **A hand-rolled search forgets the LIKE wildcards**: `%` and `_` in the reader's terms are wildcards in a `like` pattern. The `search` package's `database` engine escapes them, and its `text` tag "runs a case-insensitive substring `like` match (`%terms%`)". For a plain query without the `search` package, use `WhereContains`: "It treats `%` and `_` literally, so a search for `50%` won't match `500`"
- **The search setup**: tag the fields (`search:"text"` on `Title`, `search:"filterable"` on `Published`) and list the model: "List a zero value of each searchable model in `Searchable` inside `bootstrap/app.go`". Filters need the tag too: "a search can only filter or sort on fields that the index tracks"
- **Keep drafts out of the reload, not only the filter**: with Meilisearch, Typesense or Turbopuffer, `WhereEq("published", true)` is answered by the index, and Laravel then reads the rows for the keys the index returned. If the index missed a sync after a post was unpublished, the filter alone lets the draft through. Define `SearchIndexed` on the model (`return q.WhereEq("published", true)`): "Every search, sync, and import starts from the query it returns, so drafts never appear even without `WhereEq("published", true)`", and the reload goes through it too ("load returns the models with keys in their order, through SearchIndexed and With"
- **No maintenance mode**: "Laravel no longer has a maintenance mode." Laravel for Go removed the `down` and `up` commands, so a PHP deploy script that wraps the release in `php artisan down` and `up` has nothing to call. "To take an application offline during a deploy, use your load balancer or hosting platform instead."
- **Notifications have no database channel**: "Laravel delivers notifications over email, SMS, Slack, and package channels like Discord". A `$user->notifications` inbox becomes your own table and model
- **Unique jobs are built in**: set `Unique: true` in `JobOptions`, and Laravel ignores a dispatch "while an existing instance is waiting or running", as `ShouldBeUnique` did. Debounced jobs are different: they keep the latest dispatch (see `async-jobs-and-queues`)
- **Tested on go.laravel.com v0.4.0**: with published posts "1000 tips" and "100% cotton" and a draft "100% draft", a search for `100%` through the Incorrect handler returned "1000 tips" and "100% cotton"; the Correct handler returned only "100% cotton". Neither returned the draft. `WhereContains("title", "100%")` with `WhereEq("published", true)` returned only "100% cotton". With `models.Post` defining `SearchIndexed` and a stand-in engine registered as `SEARCH_ENGINE` that returned the keys of both a published post and a draft, the Correct handler returned the published post and not the draft. `tinker`, `storage:link`, `migrate:rollback`, `optimize`, `config:cache`, `route:cache`, `view:cache`, `down` and `up` each exited with code 2, with error output whose first line is ``unknown command `<name>` ``. The app's `list` showed `event:list` and, of the `make:` commands, only `make:command`, `make:job` and `make:migration`. No real Meilisearch, Typesense or Turbopuffer server was used

## Incorrect

```go
package posts

import (
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type PostSearch struct {
	Q string `json:"q"`
}

// ❌ Scout rebuilt by hand: the reader's % and _ are LIKE wildcards, so "100%" matches "1000 tips"
func Index(r *web.Request) *web.Response {
	params, err := r.Query[PostSearch]()
	if err != nil {
		return web.Fail(err)
	}

	posts, err := model.Query[models.Post]().
		WhereLike("title", "%"+params.Q+"%", false).
		WhereEq("published", true).
		Limit(15).
		Get(r)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(posts)
}
```

## Correct

```go
package posts

import (
	"go.laravel.com/search"
	"go.laravel.com/web"

	"app/models"
)

type PostSearch struct {
	Q string `json:"q"`
}

// ✅ The search package replaces Scout; models.Post tags Title `search:"text"` and Published
// `search:"filterable"`, and bootstrap lists models.Post{} in Searchable
func Index(r *web.Request) *web.Response {
	params, err := r.Query[PostSearch]()
	if err != nil {
		return web.Fail(err)
	}

	posts, err := search.Query[models.Post](params.Q).
		WhereEq("published", true).
		Limit(15).
		Get(r)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(posts)
}
```

In the lab, `models.Post` also defines `SearchIndexed` returning `q.WhereEq("published", true)`. With that method, moving to Meilisearch, Typesense or Turbopuffer later changes `SEARCH_ENGINE` and the index commands, not this handler.

Reference: `<docs>/search.md` (Configuration, Search tags, Database, Searching) · `<docs>/queries.md` (Comparing columns and values) · `<docs>/queues.md` (Unique jobs) · `<docs>/validation.md` (Live validation with Precognition) · `<docs>/social-login.md` (Introduction) · `<docs>/notifications.md` (Introduction) · `<docs>/migrations.md` · `<docs>/upgrade.md` (Maintenance mode has been removed) · Internal: `port-plan`, `async-jobs-and-queues`, `auth-api-tokens`, `data-migrations`, `view-blade-to-templates`, `view-inertia`, `deploy-binary`
