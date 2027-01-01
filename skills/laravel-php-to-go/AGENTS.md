# Laravel PHP to Laravel for Go - Complete Guide

**Version:** 1.5.0
**Laravel for Go:** 0.7.x (tested 0.7.0)
**Laravel PHP:** 13.x
**Go:** 1.27+
**Organization:** AsyrafHussin
**Date:** January 2027

## Overview

Port a Laravel PHP (Laravel 13) application, or Laravel PHP habits, to Laravel for Go (the `go.laravel.com` module). Contains 33 rules across 9 categories. Each rule maps the PHP concepts to their Go equivalents, lists the PHP features with no equivalent and what replaces them, and shows the PHP habit that compiles in Go but behaves differently, with the version to write. Every Go example is a file of a test app that compiles against `go.laravel.com` v0.7.0, and each "Tested" note records what a test there asserted; claims that rest on the docs say so.

Laravel for Go is in beta: check APIs against the docs bundled with the installed version (`go list -m -f '{{.Dir}}/docs' go.laravel.com` prints their path). To move an app to a newer release, use the `upgrading-laravel-go` skill a new app ships in `.agents/skills/`; it applies the breaking changes in the release's `docs/upgrade.md` (`docs/upgrading.md` explains how it works). For code with no PHP original use `laravel-go-best-practices`; for tests use `laravel-go-testing`.

## Categories

This guide is organized into 9 categories:

1. **Porting Method** (CRITICAL) — Porting against the bundled docs, registries instead of discovery, features with no equivalent
2. **Data** (CRITICAL) — Models, defaults, writes, queries, relationships, morph types, soft deletes, observers, transactions, migrations, factories and seeders
3. **HTTP** (HIGH) — Routes and handlers, form requests, typed input, responses and errors, middleware and sessions
4. **Authentication and Authorization** (HIGH) — Logins and guards, Sanctum tokens, Fortify two-factor login and password confirmation, policies, passwords and verification
5. **Application Services** (HIGH) — Config, env and services; cache, storage, HTTP client, processes; commands, logging, time
6. **Background Work** (HIGH) — Jobs, events, listeners, the schedule, mail, notifications, broadcasting
7. **Tests** (HIGH) — Pest and PHPUnit to go test
8. **Deployment** (HIGH) — One binary, workers, the scheduler
9. **Views** (MEDIUM) — Blade to Go templates, Inertia props

### References

- [Laravel for Go](https://laravel.com/go)
- [Laravel for Go documentation](https://laravel.com/go/docs)
- [laravel/go skeleton](https://github.com/laravel/go)
- [laravel/go-framework](https://github.com/laravel/go-framework)
- [Laravel 13 documentation](https://laravel.com/docs/13.x)


---

## Port Feature by Feature, Against the Bundled Docs, and List Everything

**Impact: CRITICAL (Prevents ported listeners that never run, APIs guessed from Laravel PHP, and a port with no test to say when a feature works)**

## In Laravel PHP

```php
// app/Listeners/SendReceipt.php: found by listener discovery, registered nowhere
class SendReceipt
{
    public function handle(OrderPlaced $event): void
    {
        $order = Order::findOrFail($event->orderId);
        Mail::to($order->email)->send(new OrderReceipt($order));
    }
}

// app/Jobs/ShipOrder.php: any ShouldQueue class can be dispatched
ShipOrder::dispatch($order->id);

// app/Console/Commands/PrunePosts.php: picked up from the directory
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `composer create-project`, then move files across | `laravel new example-app`, choose Go; run it with `laravel dev` (server, queue worker and Vite) |
| Laravel docs on laravel.com | the Markdown guides inside the installed `go.laravel.com` module (`<docs>/documentation.md` is the index) |
| Classes in `app/` loaded by Composer | Go packages under the module `app` (`app/models`, `app/billing`), one package per concern |
| Listener discovery in `app/Listeners` | `listeners.All`, with `laravel.Listen(fn)` for each listener |
| Any `ShouldQueue` class can be dispatched | a value of each job type in `jobs.All` (`laravel make:job` adds it) |
| Commands discovered in `app/Console/Commands` | `commands.All` (`laravel make:command` adds it) |
| Service providers | `bootstrap.Options` and `services.New` (see `app-config-env-services`) |
| `php artisan <cmd>` | `laravel <cmd>` locally, the built binary in production (`./app <cmd>`) |
| `composer require vendor/package` | `go get` |

- **Start from the starter, not from the PHP tree**: create the app with `laravel new` and port into it. The docs say "Your application's Go module is always named `app`, whatever you call your project, so imports of your own packages start with `app/`"
- **Read the docs of the installed version, not Laravel PHP's**: "the `go.laravel.com` module bundles the complete Markdown guides for the exact version your application depends on". `go list -m -f '{{.Dir}}/docs' go.laravel.com` prints their path. Many names match Laravel PHP and behave differently (the other rules of this skill list them)
- **Nothing is discovered**: "Laravel doesn't look through your directories, so it runs only the code that `bootstrap.Options` lists." A job, a listener, a command and a feature flag each need listing; a mailable or a policy does not, because your own code calls it
- **A forgotten job fails, a forgotten listener is silent**: "If you forget to list a job, dispatching it returns an error that tells you to add it. If you forget to list a listener, though, Laravel never calls the listener, and nothing warns you." A ported `app/Listeners` folder can be dead code that compiles
- **Port one feature at a time, end to end**: the migration, the model, the handler, its jobs and listeners, and its Pest test as a Go feature test (see `test-pest-to-go-test`). Register each job, listener and command in the same change, and port the next feature when the test passes
- **Check what has no equivalent before you start** (`port-missing-features`), so a package such as Passport or Horizon does not surprise you halfway through
- **Tested on go.laravel.com v0.7.0**: with the Incorrect `listeners.All`, `event.Dispatch` of `OrderPlaced` returned `nil` and `mailtest` recorded 0 receipts; with the Correct one, 1 receipt. Dispatching a job type that `jobs.All` does not list returned `queue: struct { OrderID int64 } isn't a job the application knows: add struct { OrderID int64 }{} to laravel.Options.Jobs`

## Incorrect

```go
package listeners

import (
	"context"

	laravel "go.laravel.com"
	"go.laravel.com/mail"
	"go.laravel.com/model"

	"app/events"
	"app/mails"
	"app/models"
)

// Ported from app/Listeners/SendReceipt.php
func SendReceipt(ctx context.Context, e events.OrderPlaced) error {
	order, err := model.Find[models.Order](ctx, e.OrderID)
	if err != nil {
		return err
	}
	return mail.To(mail.Addr(order.Email)).Send(ctx, mails.OrderReceipt{Order: order})
}

// ❌ Nothing is discovered: SendReceipt is not listed, so it never runs, and nothing warns you
var All = []laravel.Listener{}
```

## Correct

```go
package listeners

import (
	"context"

	laravel "go.laravel.com"
	"go.laravel.com/mail"
	"go.laravel.com/model"

	"app/events"
	"app/mails"
	"app/models"
)

// Ported from app/Listeners/SendReceipt.php
func SendReceipt(ctx context.Context, e events.OrderPlaced) error {
	order, err := model.Find[models.Order](ctx, e.OrderID)
	if err != nil {
		return err
	}
	return mail.To(mail.Addr(order.Email)).Send(ctx, mails.OrderReceipt{Order: order})
}

// ✅ Listed in the same change that ports it; bootstrap passes All to laravel.Options.Listeners
var All = []laravel.Listener{
	laravel.Listen(SendReceipt),
}
```

`app/events`, `app/mails` and `app/models` are the app's own packages: `events.OrderPlaced` has `OrderID` and `Email` fields, and `mails.OrderReceipt` is a mailable with an `Order` field.

Reference: `<docs>/structure.md` (Adding your own packages, Events and listeners, Jobs) · `<docs>/events.md` (Registering listeners) · `<docs>/installation.md` (Creating your application) · `<docs>/development.md` (Version-matched framework documentation) · Internal: `port-missing-features`, `test-pest-to-go-test`, `app-config-env-services`, `async-jobs-and-queues`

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
| Laravel's AI SDK (`laravel/ai`) | the `ai` package (`go.laravel.com/ai`): prompts, agents with tools, streaming, embeddings, images, audio and classification |
| `__()`, `trans_choice()`, `lang/*.php` and `lang/*.json` files | `lang.Get(ctx, ...)`, `lang.Choice(ctx, ...)`, `__` and `transChoice` in templates; translations in `lang/*.json` keyed by the English text, registered with the `Translations` option; a plural entry is an object of plural forms (`one`, `other`...) under the English plural string |
| Reverb | Reverb (`reverb:start`), with Echo unchanged on the frontend |
| Bus chains and batches | `queue.NewChain`, `queue.NewBatch` |
| Blade | Go templates (`view-blade-to-templates`) |
| Livewire, Filament, Nova | none; Inertia pages (`view-inertia`) or templates |
| Sanctum personal access tokens and SPA cookies | built in: `m.Tokens`, `auth.CreateToken`, `m.StatefulAPI` (`auth-api-tokens`) |
| Fortify's two-factor login and `password.confirm` | built in: `auth.Attempt` asks for the code, `auth.RequirePassword` (`auth-two-factor-and-confirmation`) |
| Passport (OAuth2 server) | none |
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

- **How absence was checked**: none of Horizon, Telescope, Livewire, Filament, Socialite, Scout, Cashier, Sanctum, Fortify, Passport, Pennant, Pulse, Octane, Dusk, Sail or Tinker appears in the bundled `docs/*.md` of v0.7.0, where Nova is only Amazon's embedding model (Reverb, Echo and Precognition do appear). Sanctum and Fortify are not named, but v0.6.0 built in what apps used them for: personal access tokens, two-factor authentication and password confirmation. The commands come from the lab app's `list`. A later version may add some; check the docs of the version you install
- **Built-ins replace several packages**: "The `search` package can add full-text and semantic search to your models", and "The `auth/social` package lets your users log in with their Google, GitHub, or Microsoft accounts". Look for a built-in before writing your own, because the built-in already handles cases a quick port forgets. Semantic search needs no embedder of your own: "Laravel generates embeddings automatically using the AI SDK with your configured `AI_EMBEDDINGS_PROVIDER` and the dimensions returned by `SearchEmbeddingDimensions`"
- **A hand-rolled search forgets the LIKE wildcards**: `%` and `_` in the reader's terms are wildcards in a `like` pattern. The `search` package's `database` engine escapes them, and its `text` tag "runs a case-insensitive substring `like` match (`%terms%`)". For a plain query without the `search` package, use `WhereContains`: "It treats `%` and `_` literally, so a search for `50%` won't match `500`"
- **The search setup**: tag the fields (`search:"text"` on `Title`, `search:"filterable"` on `Published`) and list the model: "List a zero value of each searchable model in `Searchable` inside `bootstrap/app.go`". Filters need the tag too: "a search can only filter or sort on fields that the index tracks"
- **Keep drafts out of the reload, not only the filter**: with Meilisearch, Typesense or Turbopuffer, `WhereEq("published", true)` is answered by the index, and Laravel then reads the rows for the keys the index returned. If the index missed a sync after a post was unpublished, the filter alone lets the draft through. Define `SearchIndexed` on the model (`return q.WhereEq("published", true)`): "Every search, sync, and import starts from the query it returns, so drafts never appear even without `WhereEq("published", true)`", and the reload goes through it too ("load returns the models with keys in their order, through SearchIndexed and With"
- **No maintenance mode**: "Laravel no longer has a maintenance mode." Laravel for Go removed the `down` and `up` commands, so a PHP deploy script that wraps the release in `php artisan down` and `up` has nothing to call. "To take an application offline during a deploy, use your load balancer or hosting platform instead."
- **Translations are keyed by their English text**: "Use the exact English string as the key (including any placeholders and punctuation) and the translated string as the value". A PHP short key such as `__('messages.welcome')` from `lang/en/messages.php` becomes the English sentence it stood for, in the code and in each `lang/*.json`. For Laravel's own messages, such as validation errors and failed logins, run `laravel lang:publish es`. PHP plural entries do not carry over: an entry keyed `:count comment|:count comments` with a value such as `{1} :count comentario|[2,*] :count comentarios` is ignored without an error, and `lang.Choice` falls back to the English text. "In your language's JSON file, define an entry keyed by the English plural string whose value is an object containing each plural form required by that language", such as `{":count comments": {"one": ":count comentario", "other": ":count comentarios"}}`
- **Notifications have no database channel**: "Laravel delivers notifications over email, SMS, Slack, and package channels like Discord". A `$user->notifications` inbox becomes your own table and model
- **Unique jobs are built in**: set `Unique: true` in `JobOptions`, and Laravel ignores a dispatch "while an existing instance is waiting or running", as `ShouldBeUnique` did. Debounced jobs are different: they keep the latest dispatch (see `async-jobs-and-queues`)
- **Tested on go.laravel.com v0.7.0**: with published posts "1000 tips" and "100% cotton" and a draft "100% draft", a search for `100%` through the Incorrect handler returned "1000 tips" and "100% cotton"; the Correct handler returned only "100% cotton". Neither returned the draft. `WhereContains("title", "100%")` with `WhereEq("published", true)` returned only "100% cotton". With `models.Post` defining `SearchIndexed` and a stand-in engine registered as `SEARCH_ENGINE` that returned the keys of both a published post and a draft, the Correct handler returned the published post and not the draft. `tinker`, `storage:link`, `migrate:rollback`, `optimize`, `config:cache`, `route:cache`, `view:cache`, `down` and `up` each exited with code 2, with error output whose first line is ``unknown command `<name>` ``. The app's `list` showed `event:list` and, of the `make:` commands, only `make:command`, `make:job` and `make:migration`. With a `lang/es.json` given as `Translations` and the locale set to `es`, `lang.Get` and `lang.Choice` returned the Spanish text, and a text with no entry came back as written. With the PHP plural entry above in `lang/es.json`, `lang.Choice(ctx, 3, ":count comment", ":count comments")` returned `3 comments` and no error. No real Meilisearch, Typesense or Turbopuffer server was used, and the AI SDK rows rest on the docs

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

Reference: `<docs>/search.md` (Configuration, Search tags, Database, Searching, Registering an embedder) · `<docs>/ai.md` (Introduction) · `<docs>/localization.md` (Configuration, Writing translations, Translating text, Plurals, Translating in templates, Translating Laravel's messages) · `<docs>/queries.md` (Comparing columns and values) · `<docs>/queues.md` (Unique jobs) · `<docs>/validation.md` (Live validation with Precognition) · `<docs>/social-login.md` (Introduction) · `<docs>/notifications.md` (Introduction) · `<docs>/migrations.md` · `<docs>/upgrade.md` (Maintenance mode has been removed) · Internal: `port-plan`, `async-jobs-and-queues`, `auth-api-tokens`, `data-migrations`, `view-blade-to-templates`, `view-inertia`, `deploy-binary`

---

## Port Eloquent Models to Plain Structs, Casts to Field Types

**Impact: CRITICAL (Avoids JSON that silently loses $appends fields, writes to columns that do not exist, and rows from the PHP app that fail to load)**

## In Laravel PHP

```php
class Post extends Model
{
    protected $hidden = ['internal_note'];

    protected $appends = ['excerpt'];

    protected function casts(): array
    {
        return [
            'published' => 'boolean',
            'published_at' => 'datetime',
            'meta' => 'array',
        ];
    }

    protected function excerpt(): Attribute
    {
        return Attribute::get(fn () => Str::limit($this->title, 10));
    }
}

class SocialAccount extends Model
{
    // column github_id
}

Route::get('/posts/{post}', fn (Post $post) => $post); // JSON with "excerpt"

$post->published_at->format('Y-m-d');
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `class Post extends Model` | a plain struct in `models/` with an `ID` field and one field per column; embed `model.Model` to track which relationships were loaded (`data-relationships`) |
| `class User extends Authenticatable implements MustVerifyEmail` | `models.User` with value-receiver methods: `AuthIdentifier`, `AuthPassword`, `AuthRememberToken` (`auth.Authenticatable`), and `HasVerifiedEmail`, `EmailForVerification` (`auth.MustVerifyEmail`) |
| `$table = 'members'` | `func (Person) TableName() string` |
| attribute `github_id` | field `GitHubID` maps to `git_hub_id`; tag `db:"github_id"` |
| `$primaryKey = 'post_id'` | the key is always the field named `ID`; map it to the column with `db:"post_id"` |
| `$keyType`, `$incrementing`, `HasUuids`, `HasUlids` | the `ID` field's type: `int64`, `uuid.UUID`, or `string` tagged `db:",uuid"` / `db:",ulid"` |
| `$timestamps` | declare `CreatedAt` and `UpdatedAt`, or leave them out |
| `'boolean'`, `'integer'`, `'float'`, `'decimal:2'` | `bool`, `int64`, `float64`, `numeric.Decimal` |
| `'datetime'`, `'date'` | `time.Time`, `date.Date` |
| `'array'`, `'json'`, a custom cast class | `db.JSON[T]`, or a type with `driver.Valuer` and `sql.Scanner` |
| `'encrypted'` | `crypt.Encrypted[T]` |
| a nullable column | a pointer field such as `*string` or `*time.Time` |
| `$hidden` | `json:"-"` |
| `$appends`, accessors, `$visible`, API resources | a response struct returned with `web.JSON` |
| mutators (`Attribute::set`) | a `Creating` or `Updating` hook (`data-observers-to-hooks`) |
| `->format('Y-m-d')` | `.Format(time.DateOnly)`; Go layouts are written as the date `2006-01-02` |

- **A method is never serialized**: `json.Marshal` reads fields, not methods, so a ported accessor vanishes from the JSON with no error. "When an endpoint needs a different JSON shape than your model, define a dedicated response struct and return it with `web.JSON`". Embedding the model keeps every field
- **The excerpt matches `Str::limit` for most titles**: both trim the characters in PHP `rtrim`'s default set (space, tab, newline, carriage return, NUL, vertical tab) at the cut before adding `...`. `Str::limit` measures display width, where this method counts characters, so titles with wide characters (such as CJK) still give a different excerpt
- **Column names come from field names in snake case**: the docs' own example is that "`GitHubToken` is `git_hub_token`". Go initialisms (`ID`, `URL`, `GitHub`) often differ from the PHP column. Tag the field with the column the PHP app created
- **NULL needs a pointer**: `table.Timestamps()` in both frameworks makes nullable columns, and PHP rows written with `DB::table()->insert()` or `$timestamps = false` may hold NULL. A `time.Time` field cannot read them; use `*time.Time` for any column that is NULL in the existing data
- **The user type implements interfaces, not field names**: "Authentication no longer reads your user type's `ID`, `Password`, `RememberToken`, `Email`, and `EmailVerifiedAt` fields by name." A new app's `models.User` already has the three `auth.Authenticatable` methods; a user type written during the port needs them too. "Keep the value receivers. A pointer receiver doesn't satisfy the interface." The methods do not rename columns: the built-in user provider, `auth.ModelUsers`, still finds a login by `email` (its `Username` field names another column) and writes the `password`, `remember_token` and `email_verified_at` columns, per its source comments
- **Dates are `time.Time`**: "A layout is the date January 2, 2006 at 3:04:05 PM, written the way you'd like your date to look". A Carbon format string is not an error in Go: it is printed as literal text. "Laravel has no application-wide timezone setting": store UTC and convert with `In`. For `now()` and the test clock, see `app-console-logging-time`
- **Default table names follow English plurals, as in PHP**: since v0.6.0, "Laravel has new rules for forming English plurals and singulars", so `Feedback` reads `feedback` and `Medium` reads `media`, where v0.5 read `feedbacks` and `mediums`. Check each model's table against the PHP database anyway, and add `TableName` where it differs
- **Decimals are compared with methods**: "`numeric.Decimal` no longer supports `==`", so `order.Total == refund.Total`, or `==` on a struct with a `Decimal` field, does not compile; PHP's `bccomp` or `==` on two `decimal:2` strings becomes `order.Total.Equal(refund.Total)` or `Cmp`
- **No equivalent**: accessors, mutators, `$appends`, `$visible`, `makeHidden()`, `$with`, `$touches`, `$connection` on the model, `$perPage`, and dirty tracking (`isDirty`, `getOriginal`)
- **Tested on go.laravel.com v0.7.0** (PostgreSQL 18): the Incorrect handler's JSON had no `excerpt` path; the Correct one had `excerpt` = `"A long pos..."` and still had `title`, `Excerpt()` of `"Ten chars here"` was `"Ten chars..."`, and a no-break space at the cut was kept. `model.Create` with an untagged `GitHubID` failed with `column "git_hub_id" of relation "social_accounts" does not exist`; with `db:"github_id"` the row was stored. A row inserted without timestamps failed `model.Find` into `CreatedAt time.Time` with `unsupported Scan, storing driver.Value type <nil> into type *time.Time`, and loaded with `*time.Time` as `nil`. `Format("Y-m-d")` returned `"Y-m-d"`; `Format(time.DateOnly)` returned `"2029-06-01"`. A user type whose `Auth*` methods have pointer receivers, passed to `auth.Session`, stopped the build with `User does not satisfy auth.Authenticatable (method AuthIdentifier has pointer receiver)`. `str.Plural` gave `feedback`, `media`, `travel` and `people` for `feedback`, `medium`, `travel` and `person`. `==` on two structs with a `numeric.Decimal` field failed `go vet` with `invalid operation` and `cannot be compared`, and `Equal` compiled

## Incorrect

```go
package incorrect

import (
	"strings"
	"time"

	"go.laravel.com/model"
	"go.laravel.com/web"
)

type Post struct {
	ID          int64      `json:"id"`
	UserID      int64      `json:"user_id"`
	Title       string     `json:"title"`
	Body        *string    `json:"body"`
	Votes       int64      `json:"votes" db:",default"`
	Status      string     `json:"status" db:",default"`
	Published   bool       `json:"published" db:",default"`
	PublishedAt *time.Time `json:"published_at"`
	CreatedAt   time.Time  `json:"created_at"`
	UpdatedAt   time.Time  `json:"updated_at"`
}

// ❌ The getExcerptAttribute accessor ported as a method: json.Marshal never calls it
func (p Post) Excerpt() string {
	runes := []rune(p.Title)
	if len(runes) <= 10 {
		return p.Title
	}

	return strings.TrimRight(string(runes[:10]), " \t\n\r\x00\x0B") + "..." // PHP rtrim's default set
}

func Show(r *web.Request) *web.Response {
	post, err := model.Query[Post]().WhereEq("published", true).FromRoute(r, "post")
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(post) // ❌ no "excerpt" key, so the page that read it shows nothing
}

type SocialAccount struct {
	ID        int64     `json:"id"`
	UserID    int64     `json:"user_id"`
	GitHubID  int64     `json:"github_id"` // ❌ the column name is git_hub_id, not github_id
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}
```

## Correct

```go
package correct

import (
	"strings"
	"time"

	"go.laravel.com/model"
	"go.laravel.com/web"
)

type Post struct {
	ID          int64      `json:"id"`
	UserID      int64      `json:"user_id"`
	Title       string     `json:"title"`
	Body        *string    `json:"body"`
	Votes       int64      `json:"votes" db:",default"`
	Status      string     `json:"status" db:",default"`
	Published   bool       `json:"published" db:",default"`
	PublishedAt *time.Time `json:"published_at"`
	CreatedAt   time.Time  `json:"created_at"`
	UpdatedAt   time.Time  `json:"updated_at"`
}

func (p Post) Excerpt() string {
	runes := []rune(p.Title)
	if len(runes) <= 10 {
		return p.Title
	}

	return strings.TrimRight(string(runes[:10]), " \t\n\r\x00\x0B") + "..." // PHP rtrim's default set
}

// ✅ The response struct carries what $appends added; the embedded Post keeps every field
type PostResponse struct {
	Post
	Excerpt string `json:"excerpt"`
}

func Show(r *web.Request) *web.Response {
	post, err := model.Query[Post]().WhereEq("published", true).FromRoute(r, "post")
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(PostResponse{Post: post, Excerpt: post.Excerpt()})
}

type SocialAccount struct {
	ID        int64     `json:"id"`
	UserID    int64     `json:"user_id"`
	GitHubID  int64     `json:"github_id" db:"github_id"` // ✅ the column the PHP app created
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}
```

Reference: `<docs>/models.md` (Table and column names, Defining fields, Timestamps, Serializing models) · `<docs>/time.md` (Formatting dates, Timezones, Storing dates) · `<docs>/authentication.md` (Your user type) · `<docs>/upgrade.md` (Some table names and route parameters have changed, Decimals can't be compared with `==`) · Internal: `data-fillable-and-defaults`, `data-observers-to-hooks`, `app-console-logging-time`

---

## Replace $fillable With Form Structs, and Write false to Defaulted Columns Through Pointers

**Impact: CRITICAL (Prevents clients setting columns that $fillable kept out, and an explicit false or 0 being stored as the column default)**

## In Laravel PHP

```php
// Migration: $table->boolean('locked')->default(false); $table->boolean('active')->default(true);
class Product extends Model
{
    protected $fillable = ['name', 'active'];
}

class StoreProductRequest extends FormRequest
{
    public function authorize(): bool
    {
        return $this->user()->is_admin;
    }

    public function rules(): array
    {
        return ['name' => ['required', 'max:255'], 'active' => ['boolean']];
    }
}

public function store(StoreProductRequest $request)
{
    // {"name": "Old lamp", "active": false, "locked": true} stores active = false, locked = false
    return Product::create($request->all());
}
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `$fillable`, `$guarded` | a form struct holding only the fields a client may send, copied into the model |
| `Model::create($request->validated())` | `r.Validate[StoreProduct]()`, then `model.Create` with a model built from the form |
| a column default in the migration | the same default, plus `db:",default"` on the field |
| `$attributes = ['status' => 'draft']` | a database default, or a `Creating` hook that sets the field |
| writing `false`, `0` or `''` to a defaulted column | a pointer field: `nil` uses the default, a pointer to `false` writes `false` |
| `$request->only([...])` into `update()` | `validation.Sometimes[T]` fields passed in `db.Values` (`http-form-requests`) |

- **There is no mass-assignment guard**: `r.Bind` and `r.Validate` fill the exported fields they can reach by their `json` name, so a column field with a normal `json` tag, such as `is_admin` or `locked`, comes from the client. Fields tagged `json:"-"` are skipped, and a shallower field hides an embedded one with the same name. "Never validate request input directly into a model struct, as that would allow clients to populate sensitive columns such as `votes` or `is_admin`". The form struct is your `$fillable`
- **`db:",default"` cannot tell false from missing**: with the tag, `model.Create` leaves a zero field out of the `INSERT`, so the database default is stored. "Because Go cannot distinguish an explicit zero value from an omitted field, use a pointer when you need to write a zero value to a defaulted column". A PHP `create(['active' => false])` ported to a plain `bool` with the tag stores `true`
- **Without the tag, the zero value is written**: a `status` column with default `'draft'` gets `""`. Tag every column that has a default and that the code may leave unset
- **No equivalent**: `$fillable`, `$guarded`, `MassAssignmentException`, `$attributes`, `fill()`, `forceFill()`, `unguard()`
- **Tested on go.laravel.com v0.7.0**: posting `{"name":"Old lamp","active":false,"locked":true}` as an admin to the Incorrect handler stored `active: true, locked: true`. The Correct handler stored `active: false, locked: false`, stored `active: true` when the body left `active` out, and returned 403 for a user who is not an admin

## Incorrect

```go
package incorrect

import (
	"context"
	"time"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type Product struct {
	ID        int64     `json:"id"`
	Name      string    `json:"name"`
	Stock     int64     `json:"stock" db:",default"`
	Locked    bool      `json:"locked" db:",default"`
	Active    bool      `json:"active" db:",default"` // ❌ false is the zero value, so the default (true) is written
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}

// ManageProducts lets admins change the catalogue.
func ManageProducts(_ context.Context, user *models.User) error {
	return auth.Allow(user.IsAdmin)
}

func Store(r *web.Request) *web.Response {
	if err := auth.Authorize(r, ManageProducts); err != nil {
		return web.Fail(err)
	}

	// ❌ No $fillable in Go: binding into the model takes every field the client sends, locked included
	product, err := r.Bind[Product]()
	if err != nil {
		return web.Fail(err)
	}

	if err := model.Create(r, &product); err != nil {
		return web.Fail(err)
	}

	return web.JSON(product)
}
```

## Correct

```go
package correct

import (
	"context"
	"time"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type Product struct {
	ID        int64     `json:"id"`
	Name      string    `json:"name"`
	Stock     int64     `json:"stock" db:",default"`
	Locked    bool      `json:"locked" db:",default"`
	Active    *bool     `json:"active" db:",default"` // ✅ nil uses the default, a pointer to false writes false
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}

// ✅ The form struct plays the part of $fillable: only these fields come from the client
type StoreProduct struct {
	Name   string `json:"name"`
	Active *bool  `json:"active"`
}

func (f *StoreProduct) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Name, rule.Required, rule.Max(255)))
}

// ManageProducts lets admins change the catalogue.
func ManageProducts(_ context.Context, user *models.User) error {
	return auth.Allow(user.IsAdmin)
}

func Store(r *web.Request) *web.Response {
	if err := auth.Authorize(r, ManageProducts); err != nil {
		return web.Fail(err)
	}

	form, err := r.Validate[StoreProduct]()
	if err != nil {
		return web.Fail(err)
	}

	product := Product{Name: form.Name, Active: form.Active}
	if err := model.Create(r, &product); err != nil {
		return web.Fail(err)
	}

	return web.JSON(product)
}
```

Reference: `<docs>/models.md` (Database defaults, Taking values from a form, Updating only the fields a request sends) · Internal: `data-models`, `data-writes`, `http-form-requests`

---

## Port save() to model.Update or model.Create, Not model.Save

**Impact: CRITICAL (Prevents lost updates from writing every column of a stale copy, and inserts that never happen)**

## In Laravel PHP

```php
// UPDATE posts SET title = ?, updated_at = ? (only the dirty columns)
$post->title = $title;
$post->save();

// INSERT: save() on a new model creates it
$post = new Post(['user_id' => $user->id, 'title' => $title]);
$post->save();

$post->increment('votes');

$tag = Tag::firstOrCreate(['name' => $name]);
Flight::upsert($rows, uniqueBy: ['departure', 'destination'], update: ['price']);
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `Post::create([...])`, `new Post(...)` then `save()` | `model.Create(ctx, &post)` |
| `$post->update([...])` | `model.Update(ctx, &post, db.Values{...})` |
| set attributes, then `$post->save()` | `model.Update` with the changed columns |
| `$post->increment('votes')`, `decrement` | `model.Increment(ctx, &post, "votes", 1)`, `model.Decrement` |
| `Post::where(...)->update([...])` | `model.Query[T]()...Update(ctx, db.Values{...})` (no hooks or events, as in PHP) |
| `firstOrCreate`, `updateOrCreate`, `wasRecentlyCreated` | `model.FirstOrCreate[T](ctx, lookup, values)`, `model.UpdateOrCreate[T](ctx, lookup, values)`, which also return a `created bool`; `lookup` must not be empty |
| `DB::table(...)->updateOrInsert(...)` | `UpdateOrInsert`, with lookup attributes or a `Where` condition |
| `Post::insert($rows)`, `upsert` | `model.InsertMany`, `model.Upsert` (no hooks, events or IDs) |
| `$post->delete()`, `Post::destroy($ids)` | `model.Delete`, `model.Destroy[T](ctx, ids...)` |
| `$post->refresh()`, `fresh()`, `replicate()` | `model.Refresh`, `model.Fresh`, `model.Replicate` then `model.Create` |
| `saveQuietly()`, `withoutEvents()` | `event.Muted(ctx)` (hooks still run) |

- **`save()` writes the dirty columns; `model.Save` writes all of them**: "`model.Save` writes every column except `id` and `created_at`, refreshes `updated_at`, and reloads the stored row". A copy loaded before another request's change writes the old values back. "`model.Update` writes only the columns you specify along with `updated_at`"
- **`save()` inserts a new model; `model.Save` does not**: "`Save` only updates existing rows and returns an error if the model has a zero ID; use `model.Create` for new records"
- **Counters change in SQL**: "To atomically adjust a numeric counter (like a post's vote count) without lost updates under concurrency, use `model.Increment` or `model.Decrement`"
- **Find-or-create needs a lookup**: `FirstOrCreate` and `UpdateOrCreate` with empty lookup attributes return an error and write nothing, and so does `UpdateOrInsert` on a query without lookup attributes or a `Where` condition, which would otherwise update every row. Use `model.Create` when there is nothing to look up
- **`model.Update` skips unchanged values**: it compares each value with the struct, not the row, and skips the query, the `Updating` hook and the `Updated` event when nothing changed
- **Upserts on MySQL no longer update another row**: PHP's `upsert()` on MySQL runs `on duplicate key update`, which updates whichever row a unique index matches. Since v0.6.0, "If a row passed to `Upsert` conflicts with an existing row on a unique index other than the columns you named, the upsert now fails with a unique violation" on MySQL and MariaDB (from the upgrade guide; not run here, as the lab has no MySQL)
- **No equivalent**: dirty tracking (`isDirty`, `getOriginal`, `wasChanged`), `push()`, `touch()`, `saveOrFail()`. The `model.Updated` event carries `e.Changes` instead (`data-observers-to-hooks`)
- **Tested on go.laravel.com v0.7.0**: two copies of a post were loaded, the second got `model.Increment(.., "votes", 5)`, then the first was renamed. With `model.Save` the row ended with `votes: 0`; with `model.Update` it kept `votes: 5`. `model.Save` on a new post returned `model: Save writes a Post that exists, but this one's ID is zero: insert it with model.Create` and the table stayed empty; `model.Create` inserted it. `model.FirstOrCreate[models.Tag](ctx, db.Values{}, ...)` returned `model: FirstOrCreate needs at least one lookup attribute: use model.Create to insert without a lookup`, and `UpdateOrCreate` the same message for itself; with `db.Values{"name": "go"}` the first call created the tag and the second returned it with `created` false. `db.Table("tags").UpdateOrInsert(ctx, db.Values{}, ...)` returned `db: UpdateOrInsert needs at least one lookup attribute or Where condition: use Insert to insert without a lookup` and inserted nothing

## Incorrect

```go
package incorrect

import (
	"context"

	"go.laravel.com/model"

	"app/models"
)

func Rename(ctx context.Context, post *models.Post, title string) error {
	post.Title = title

	return model.Save(ctx, post) // ❌ writes every column from this copy, an old votes value included
}

func Publish(ctx context.Context, userID int64, title string) (models.Post, error) {
	post := models.Post{UserID: userID, Title: title}

	err := model.Save(ctx, &post) // ❌ Save never inserts: an error for a zero ID

	return post, err
}
```

## Correct

```go
package correct

import (
	"context"

	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

func Rename(ctx context.Context, post *models.Post, title string) error {
	return model.Update(ctx, post, db.Values{"title": title}) // ✅ writes title and updated_at only
}

func Publish(ctx context.Context, userID int64, title string) (models.Post, error) {
	post := models.Post{UserID: userID, Title: title}

	err := model.Create(ctx, &post) // ✅ inserts and fills the ID, timestamps and defaults

	return post, err
}
```

Reference: `<docs>/models.md` (Creating models, Updating models, Saving every column, Incrementing a column, Finding or creating models, Which writes run hooks and events) · `<docs>/upgrade.md` (Behavioral changes and optional cleanups) · Internal: `data-fillable-and-defaults`, `data-observers-to-hooks`, `data-transactions`

---

## Handle Empty Results and Returned Paginators Where PHP Gave null or Mutated in Place

**Impact: CRITICAL (Prevents whole pages turning into 404s or 500s when a query finds nothing, and page links that drop the active filters)**

## In Laravel PHP

```php
public function dashboard(Request $request)
{
    $posts = $request->user()->posts();

    return [
        'latest' => $posts->clone()->latest()->first(), // null when the user has no posts
        'average' => $posts->clone()->avg('votes'),     // null when the user has no posts
    ];
}

public function index(Request $request)
{
    $posts = $request->user()->posts()
        ->when($request->filled('status'), fn ($q) => $q->where('status', $request->query('status')))
        ->orderBy('id')
        ->paginate(2);

    $posts->withQueryString(); // changes $posts in place

    return $posts;
}
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `Post::query()`, `Post::where(...)` | `model.Query[models.Post]()...` (an immutable builder) |
| `->get()` (a Collection) | `.Get(ctx)`, a `[]T` |
| `find($id)` returning `null` | `model.Find[T](ctx, id)` returning `*db.NotFoundError`; check `db.IsNotFound(err)` |
| `first()` returning `null`, `firstOrFail()` | `.First(ctx)`, which returns `*db.NotFoundError` |
| `avg`, `min`, `max` returning `null` | `.Avg[*float64]`, `.Min[*int64]`, `.Max[*int64]` |
| `sum`, `count`, `exists`, `pluck`, `value` | `.Sum[T]`, `.Count`, `.Exists`, `.Pluck[T]`, `.Value[T]` |
| `where(fn ($q) => ...)` | `.WhereGroup(func(q *model.Builder[T]) *model.Builder[T] {...})` |
| `when($cond, fn)` | `.When(cond, fn)`; for one clause, `WhereEqIf(cond, column, value)` or `WhereContainsIf` |
| local scope `scopePopular($q)` | a plain function applied with `.Scope(models.Popular)` |
| `latest()`, `oldest()` | `.Latest()`, `.Oldest()` (`created_at` by default, as in PHP; pass another column as `Latest("published_at")`) |
| `chunkById`, `lazyById`, `cursor` | `.ChunkByID`, `.LazyByID`, `.Cursor` |
| `DB::select`, `DB::table` | `db.Select[T]`, `db.Table("posts")` |
| `paginate(15)` | `.Paginate(r, r.Page(15))` |
| `->withQueryString()`, `->appends()`, `->withPath()` | the same methods, each returning a new paginator |
| `->through(fn)` | `.Map(fn)` |

- **No row is an error, not `null`**: "To retrieve the first model matching a query, call `First` (returning `*db.NotFoundError` when no row matches)". `web.Fail` turns it into a 404 for the whole page. Where PHP code went on with `null`, check `db.IsNotFound(err)` and use a nil pointer
- **Aggregates on no rows**: "Because SQL returns `NULL` for `Avg`, `Min`, and `Max` on an empty set, request a pointer type (`*float64` or `*int64`) when the query may match zero rows". `Sum` returns `0`
- **Paginator methods return a copy**: "`WithQueryString`, `Appends`, and `WithPath` each return a new paginator and leave the paginator you called them on unchanged". In PHP, `withQueryString()` changes the paginator, so the statement form works there; in Go its result must be returned
- **Builders do not change in place either**: "Model queries are immutable values: each clause returns a new builder without modifying the original", so a base query can be reused, as `posts` is below
- **Bad query input is dropped, not used**: for optional fields, "Laravel drops the bad parameter and keeps the field's zero value". `?status[]=published` does not fit the `string` field, so `Status` stays empty and the filter is off; in PHP `filled()` counts an array as filled, so the filter stayed on. The owner condition still applies. Add `rule.Required` in `Rules()` when such input must fail (a 400)
- **A misspelled column panics** when the query is built and lists the model's columns; PHP fails in SQL at run time
- **No equivalent**: Collections and their methods (use slices and the `slices` and `maps` packages), `firstOr`, `findOr`, dynamic `whereEmail(...)`, builder macros, and `Model::all()`
- **Tested on go.laravel.com v0.7.0**: for a user with no posts, the Incorrect dashboard returned 404 and the Correct one returned 200 with `latest` and `average` both `null`; `Avg[float64]` on no rows failed with `converting NULL to float64`, and `Avg[*float64]` returned `nil` with no error. With no `status`, both handlers counted all 4 of the user's posts, and so did the Correct handler for `?status[]=published`. With `?status=published`, 3 published rows and 2 per page, the Incorrect `next_page_url` was `http://example.com/port/i/list?page=2` and the Correct one `http://example.com/port/c/list?status=published&page=2`. With an older post whose ID was the larger one, `Latest()` returned the newer post and `Oldest()` the older one

## Incorrect

```go
package incorrect

import (
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

func Dashboard(r *web.Request) *web.Response {
	user := r.User[models.User]()
	posts := model.Query[models.Post]().WhereEq("user_id", user.ID)

	latest, err := posts.Latest().First(r)
	if err != nil {
		return web.Fail(err) // ❌ no posts yet: *db.NotFoundError, so the whole page is a 404
	}

	average, err := posts.Avg[float64](r, "votes") // ❌ NULL on no rows does not fit a float64
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]any{"latest": latest, "average": average})
}

type Filters struct {
	Status string `json:"status"`
}

func Index(r *web.Request) *web.Response {
	filters, err := r.Query[Filters]()
	if err != nil {
		return web.Fail(err)
	}

	user := r.User[models.User]()
	posts, err := model.Query[models.Post]().
		WhereEq("user_id", user.ID).
		When(filters.Status != "", func(q *model.Builder[models.Post]) *model.Builder[models.Post] {
			return q.WhereEq("status", filters.Status)
		}).
		OrderBy("id").
		Paginate(r, r.Page(2))
	if err != nil {
		return web.Fail(err)
	}

	posts.WithQueryString() // ❌ returns a new paginator; posts is unchanged

	return web.JSON(posts)
}
```

## Correct

```go
package correct

import (
	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

func Dashboard(r *web.Request) *web.Response {
	user := r.User[models.User]()
	posts := model.Query[models.Post]().WhereEq("user_id", user.ID)

	// ✅ A missing row is a nil post, as PHP's first() gave null
	var latest *models.Post
	post, err := posts.Latest().First(r)
	switch {
	case err == nil:
		latest = &post
	case !db.IsNotFound(err):
		return web.Fail(err)
	}

	average, err := posts.Avg[*float64](r, "votes") // ✅ nil when there are no rows
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]any{"latest": latest, "average": average})
}

type Filters struct {
	Status string `json:"status"`
}

func Index(r *web.Request) *web.Response {
	filters, err := r.Query[Filters]()
	if err != nil {
		return web.Fail(err)
	}

	user := r.User[models.User]()
	posts, err := model.Query[models.Post]().
		WhereEq("user_id", user.ID).
		When(filters.Status != "", func(q *model.Builder[models.Post]) *model.Builder[models.Post] {
			return q.WhereEq("status", filters.Status)
		}).
		OrderBy("id").
		Paginate(r, r.Page(2))
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(posts.WithQueryString()) // ✅ send the paginator it returns
}
```

The routes sit behind `auth.Authenticate{}`, so `r.User` is never nil here.

Reference: `<docs>/models.md` (Retrieving models, Filtering models, Aggregates, Scopes) · `<docs>/queries.md` (Conditional clauses) · `<docs>/pagination.md` (Paginator methods, Customizing pagination URLs) · `<docs>/requests.md` (Query string input) · Internal: `data-relationships`, `data-soft-deletes-and-scopes`, `http-input`

---

## Load Every Relationship Up Front, Because Nothing Lazy-Loads

**Impact: CRITICAL (Prevents nil-pointer 500s and pages that silently show no related rows where PHP lazy-loaded them)**

## In Laravel PHP

```php
class Post extends Model
{
    public function user(): BelongsTo
    {
        return $this->belongsTo(User::class);
    }

    public function comments(): HasMany
    {
        return $this->hasMany(Comment::class);
    }
}

Route::get('/posts/{post}', function (Post $post) {
    abort_unless($post->published, 404);

    return [
        'author' => $post->user->name,          // lazy-loads the user
        'comments' => $post->comments->count(), // lazy-loads the comments
    ];
});

Post::withCount('comments')->get(); // adds comments_count on the fly
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `hasOne`, `hasMany`, `belongsTo`, `belongsToMany` methods | fields tagged `model:"has_one"`, `has_many`, `belongs_to`, `belongs_to_many` (a pointer for one, a slice for many) |
| `hasMany(Post::class, 'author_email', 'email')` | `model:"has_many,foreign_key=author_email,local_key=email"` |
| `belongsToMany(Role::class, 'role_user')` | `model:"belongs_to_many,table=role_user"` |
| `latestOfMany()`, `hasManyThrough` | `model:"has_one,of_many=latest"`, `model:"has_many_through,through=..."` |
| `$post->user` (lazy) | `.With("user")` on the query, `model.Load`, or `model.LoadMissing` |
| `with('comments.user')`, `with(['posts' => fn ($q) => ...])` | `.With("comments.user")`, `.WithWhere("posts", fn)` |
| `has('posts')->with('posts')`, `withWhereHas('posts', fn)` | `.WithRequired("posts")`, `.WithRequiredWhere("posts", fn)` |
| `$post->relationLoaded('editor')` | `post.RelationLoaded("editor")`, on a model that embeds `model.Model` |
| `withCount('comments')`, `withSum`, `withExists` | the same names, each filling a declared field such as `CommentsCount *int` tagged `model:"count"` |
| `has('posts')`, `whereHas('posts', fn)`, `doesntHave`, `whereDoesntHave` | `.Has`, `.HasWhere`, `.DoesntHave`, `.DoesntHaveWhere` |
| `$user->posts()->where(...)->get()` | `model.Related[models.Post](&user).Where...Get(ctx)`; add the name (`&user, "posts"`) when `User` has more than one relationship to `Post` |
| `$post->comments()->create([...])` | `model.CreateRelated(ctx, &post, &comment)`, with an optional name last |
| `attach`, `detach` with models | `model.Attach(ctx, &post, tags...)`, `model.Detach(ctx, &post, tags...)` |
| `attach`, `detach` with IDs, `sync`, `toggle` | `model.AttachTo(ctx, &post, "tags", ids...)`, `model.DetachFrom`, `model.Sync`, `model.Toggle` (the name comes first) |
| `->pivot->level` | a join-row model |
| scoped bindings for `/users/{user}/posts/{post}` | `model.Related[models.Post](&user).FromRoute(r)` |

- **No lazy loading**: "Reading a relationship field never runs a query behind the scenes." Every `$model->relation` in the PHP code must become a `With(...)` on the query that loaded the model, or a `model.Load` call
- **The two failure modes differ**: an unloaded `belongs_to` or `has_one` is a nil pointer, so reading through it panics and the request is a 500. "Ranging over a `has_many` relationship that wasn't loaded doesn't panic, but finds no models", so a page shows no comments rather than failing
- **Filtered eager loads keep every parent**: "`WithWhere` keeps every user, even if none of their posts match." PHP's `with(['posts' => fn])` behaves the same. For `withWhereHas`, which also drops the parents without a match, use `WithRequiredWhere`
- **A `Limit` inside the filter is per parent, as in PHP**: PHP 11's `with(['posts' => fn ($q) => $q->limit(3)])` gives each user up to three posts. In Go, "A `Limit` or `Offset` applies to each user's posts, not to all the posts together", and since v0.6.0 the same holds in `HasWhere`, `DoesntHaveWhere`, `HasCountWhere`, `WithRequiredWhere` and `WithCountWhere`; before, such a limit applied once across every parent
- **A nil field can mean two things**: with `model.Model` embedded, "A nil `post.Editor` alone can't tell you whether the post has no editor or your query didn't load the relationship"; `post.RelationLoaded("editor")` tells them apart without a query. A plain struct has no such record
- **Counts need a field**: PHP adds `comments_count` to any model; in Go `WithCount("comments")` panics unless the model declares `CommentsCount` tagged `model:"count"`
- **No equivalent**: lazy loading and `preventLazyLoading`, `$with` default eager loads, `$touches`, `chaperone()`, `withDefault()` (check the pointer for nil), and writes through `hasManyThrough`
- **Tested on go.laravel.com v0.7.0**: for a published post with one comment, the Incorrect handler returned 500; the Correct one returned `comments: 1` and the author's name. A post loaded with `model.Find` had `Comments == nil`. `WithCount("comments")` on a model with no count field panicked with ``model: Post's comments has no count field: add CommentsCount *int `json:"comments_count,omitzero" model:"count"` ``. With one user who has a published post and a draft, one with only a draft, and one with no posts, `WithWhere("posts", published)` returned all 3 users with 1, 0 and 0 posts, `WithRequired("posts")` the first two with 2 and 1, and `WithRequiredWhere("posts", published)` only the first with 1. `model.Related[models.Post](&user)`, `model.CreateRelated(ctx, &post, &comment)` and `model.Attach(ctx, &post, tag)` worked without a relationship name. On a post type that embeds `model.Model`, `RelationLoaded("user")` was false after `model.Find` and true after `With("user")`. With two users who each have a published post, `HasWhere("posts", ...)` with `WhereEq("published", true).Limit(1)` returned both, and `WithWhere("posts", ...)` with `Latest("id").Limit(1)` gave each user with posts one post

## Incorrect

```go
package incorrect

import (
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

func Show(r *web.Request) *web.Response {
	post, err := model.Query[models.Post]().WhereEq("published", true).FromRoute(r, "post")
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]any{
		"comments": len(post.Comments), // ❌ never loaded: always 0
		"author":   post.User.Name,     // ❌ never loaded: a nil pointer panic, so a 500
	})
}
```

## Correct

```go
package correct

import (
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

func Show(r *web.Request) *web.Response {
	post, err := model.Query[models.Post]().
		With("user", "comments"). // ✅ load what PHP loaded lazily
		WhereEq("published", true).
		FromRoute(r, "post")
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]any{
		"comments": len(post.Comments),
		"author":   post.User.Name,
	})
}
```

`models.Post` declares `User *User` tagged `model:"belongs_to"` and `Comments []Comment` tagged `model:"has_many"`.

Reference: `<docs>/model-relationships.md` (Introduction, Declaring relationships, Eager loading, Constraining eager loads, Counting related models, Reading loaded relationships, Checking whether a relationship is loaded, Attaching and syncing join rows) · `<docs>/models.md` (Nested models) · `<docs>/upgrade.md` (Behavioral changes and optional cleanups) · Internal: `data-queries-and-pagination`, `data-polymorphic-types`, `auth-policies`

---

## Keep the Morph Type Names the PHP App Stored

**Impact: CRITICAL (Prevents polymorphic relationships that find none of the existing rows, and new rows the PHP app cannot read)**

## In Laravel PHP

```php
// Migration: $table->morphs('notable');
class Note extends Model
{
    public function notable(): MorphTo
    {
        return $this->morphTo();
    }
}

class Post extends Model
{
    public function notes(): MorphMany
    {
        return $this->morphMany(Note::class, 'notable');
    }
}

// No Relation::enforceMorphMap(), so notable_type holds 'App\Models\Post'
$post->notes()->create(['body' => 'Checked']);
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `$table->morphs('notable')` | `table.Morphs("notable")` (also `UUIDMorphs`, `ULIDMorphs` and the `Nullable` forms) |
| `morphTo()` | an interface field tagged `model:"morph_to"`; each parent implements the interface's unexported method |
| `morphMany(Note::class, 'notable')`, `morphOne` | `model:"morph_many,name=notable"`, `model:"morph_one,name=..."` |
| `morphToMany`, `morphedByMany` | `model:"morph_to_many,name=..."`, `model:"morphed_by_many,name=..."` |
| class name in `notable_type` (no morph map) | the model's morph name: snake case of the Go type name, or what `MorphName()` returns |
| `Relation::enforceMorphMap(['post' => Post::class])` | nothing to add when the keys are the snake-case type names; `MorphName()` for any other key |
| the morph map's list of classes | `Morphs: []any{models.Post{}, ...}` in `bootstrap/app.go`, which `morph_to` reads need |
| `$note->notable` | a type switch on the loaded interface value |

- **The default names differ**: without a morph map, PHP stores the class name, such as `App\Models\Post`. In Go, "By default, a model's morph name is its type's name in snake case", so a Go `Post` reads and writes `post`
- **A mismatch is silent**: `morph_many` and `morph_one` "read only the rows whose type column holds the parent's morph name", so every row the PHP app wrote is skipped with no error, and rows Go writes carry a name the PHP app does not know
- **Keep the stored name**: "To keep a name that rows already hold (for example, after you rename `Clip` to `Video`), give the model a `MorphName` method". Return the exact string in the PHP app's `*_type` column. If the PHP app used `enforceMorphMap` with keys such as `post`, the Go default may already match; compare them with the data
- **`morph_to` needs the list**: "If a row's type column holds a name that no model in `Morphs` uses, reading that row fails with an error"
- **Tested on go.laravel.com v0.7.0**: with a `notes` row whose `notable_type` is `App\Models\Post`, the Incorrect `PostNotes` returned 0 notes and `model.MorphName` gave `"post"`; the Correct one returned the note, and `model.CreateRelated` wrote `notable_type = App\Models\Post`. A `morph_to` read of the PHP rows was not run

## Incorrect

```go
package incorrect

import (
	"context"
	"time"

	"go.laravel.com/model"
)

// Notable is a model that notes attach to.
type Notable interface{ notable() }

type Note struct {
	ID          int64     `json:"id"`
	Body        string    `json:"body"`
	NotableType string    `json:"notable_type"`
	NotableID   int64     `json:"notable_id"`
	CreatedAt   time.Time `json:"created_at"`
	UpdatedAt   time.Time `json:"updated_at"`

	Notable Notable `json:"notable,omitzero" model:"morph_to"`
}

type Post struct {
	ID          int64      `json:"id"`
	UserID      int64      `json:"user_id"`
	Title       string     `json:"title"`
	Body        *string    `json:"body"`
	Votes       int64      `json:"votes" db:",default"`
	Status      string     `json:"status" db:",default"`
	Published   bool       `json:"published" db:",default"`
	PublishedAt *time.Time `json:"published_at"`
	CreatedAt   time.Time  `json:"created_at"`
	UpdatedAt   time.Time  `json:"updated_at"`

	Notes []Note `json:"notes,omitzero" model:"morph_many,name=notable"`
}

func (*Post) notable() {}

// ❌ With no MorphName, the relationship reads rows whose notable_type is post,
// but the PHP app stored App\Models\Post
func PostNotes(ctx context.Context, post *Post) ([]Note, error) {
	return model.Related[Note](post, "notes").OrderBy("id").Get(ctx)
}
```

## Correct

```go
package correct

import (
	"context"
	"time"

	"go.laravel.com/model"
)

// Notable is a model that notes attach to.
type Notable interface{ notable() }

type Note struct {
	ID          int64     `json:"id"`
	Body        string    `json:"body"`
	NotableType string    `json:"notable_type"`
	NotableID   int64     `json:"notable_id"`
	CreatedAt   time.Time `json:"created_at"`
	UpdatedAt   time.Time `json:"updated_at"`

	Notable Notable `json:"notable,omitzero" model:"morph_to"`
}

type Post struct {
	ID          int64      `json:"id"`
	UserID      int64      `json:"user_id"`
	Title       string     `json:"title"`
	Body        *string    `json:"body"`
	Votes       int64      `json:"votes" db:",default"`
	Status      string     `json:"status" db:",default"`
	Published   bool       `json:"published" db:",default"`
	PublishedAt *time.Time `json:"published_at"`
	CreatedAt   time.Time  `json:"created_at"`
	UpdatedAt   time.Time  `json:"updated_at"`

	Notes []Note `json:"notes,omitzero" model:"morph_many,name=notable"`
}

func (*Post) notable() {}

// PostNotes reads a post's notes in ID order
func PostNotes(ctx context.Context, post *Post) ([]Note, error) {
	return model.Related[Note](post, "notes").OrderBy("id").Get(ctx)
}

// ✅ MorphName keeps the name that the PHP app stored, since it had no morph map
func (Post) MorphName() string { return `App\Models\Post` }
```

Reference: `<docs>/model-relationships.md` (Polymorphic relationships, Declaring polymorphic relationships, Writing polymorphic relationships, Many-to-many polymorphic relationships) · Internal: `data-relationships`, `data-migrations`

---

## Write Soft Deletes and Global Scopes as Explicit Scopes

**Impact: CRITICAL (Prevents real deletes of rows the PHP app only trashed, and trashed or out-of-scope rows reappearing in queries and route bindings)**

## In Laravel PHP

```php
// Migration: $table->softDeletes();
class Document extends Model
{
    use SoftDeletes;
}

Route::middleware('auth')->group(function () {
    Route::get('/documents/{document}', function (Request $request, Document $document) {
        abort_unless($document->user_id === $request->user()->id, 404);

        return $document; // a trashed document is a 404 here
    });

    Route::delete('/documents/{document}', function (Request $request, Document $document) {
        abort_unless($document->user_id === $request->user()->id, 404);

        $document->delete(); // sets deleted_at

        return response()->noContent();
    });
});
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `$table->softDeletes()`, `dropSoftDeletes()` | `table.SoftDeletes()`, `DropSoftDeletes()` (the column only) |
| `use SoftDeletes` | a `DeletedAt *time.Time` field and a scope you write |
| `$document->delete()` | `model.Update(ctx, &document, db.Values{"deleted_at": date.Now(ctx)})` |
| the automatic `whereNull('deleted_at')` | `.Scope(WithoutTrashed)` on every query, route lookups included |
| `withTrashed()`, `onlyTrashed()` | leave the scope off; `.WhereNotNull("deleted_at")` |
| `restore()` | `model.Update(ctx, &document, db.Values{"deleted_at": nil})` |
| `forceDelete()` | `model.Delete` |
| a relationship that hides trashed rows | a filtered relationship: `model:"has_many,scope=WithoutTrashed"` with a method on the related model |
| `addGlobalScope`, `#[ScopedBy]`, `booted()` | no global scopes: a scope function applied where it is needed |
| `Prunable` (calls `pruning()`, then deletes each model) | a scheduled command that walks the matching rows with `LazyByID`, runs the cleanup and `model.Delete` for each one, so `Deleting` hooks and `Deleted` events run |
| `MassPrunable` (deletes in batches, 1,000 by default or the limit `prunable()` sets, until none are left, no model events) | a scheduled command that repeats: `Pluck[int64]` up to the batch size of matching IDs with `Limit`, then `Delete` on a query with the same pruning conditions inside `WhereGroup` (so an `OrWhere` among them cannot widen the delete) plus `WhereIn("id", ids)`, so a row that stopped qualifying is kept, until no IDs come back. A delete query with `Limit` returns an error in Go, and query deletes skip hooks and events |

- **`SoftDeletes` has no Go counterpart**: the docs list `SoftDeletes()` only as a column ("A nullable `deleted_at` timestamp"), and the `model` package has no soft-delete handling. A port compiles, because the column is still there, but `model.Delete` removes the row and every query and `model.FromRoute` still returns trashed rows
- **Scopes are plain functions you apply**: "Scopes let you encapsulate reusable query constraints as plain functions alongside your model and apply them with `Scope`". Nothing applies them for you, so a global scope becomes a call on every query that needs it
- **Route lookups take the scope too**: `model.FromRoute` loads by key only. To keep PHP's 404 for a trashed row, look it up through a query, which returns `404` "for records that don't match the query"
- **Events change too**: setting `deleted_at` with `model.Update` runs the `Updating` hook and the `Updated` event, not `Deleting` or `Deleted` (`data-observers-to-hooks`)
- **No equivalent**: `restoring`, `restored`, `trashed` and `forceDeleting` events, `withoutGlobalScope(...)`, and factory `trashed()`
- **Tested on go.laravel.com v0.7.0**: the owner's `DELETE` on the Incorrect route returned 204 and the row was gone; on the Correct route it returned 204 and the row stayed with `deleted_at` set, and another user's `DELETE` returned 404. Afterwards a `GET` for the trashed document returned 200 with `title: B` on the Incorrect route and 404 on the Correct one. For the `MassPrunable` port, `Delete` on a query with `Limit` returned an error that begins "db: an update or delete can't have joins, groups, an order, or a limit" and suggests a `WhereIn("id", subquery)`; the `Pluck[int64]` and `Delete` loop with a batch size of 2 removed the 4 matching rows in 2 batches and kept the other

## Incorrect

```go
package incorrect

import (
	"time"

	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

// The migration still calls table.SoftDeletes(), so the column is there
type Document struct {
	ID        int64      `json:"id"`
	UserID    int64      `json:"user_id"`
	Title     string     `json:"title"`
	CreatedAt time.Time  `json:"created_at"`
	UpdatedAt time.Time  `json:"updated_at"`
	DeletedAt *time.Time `json:"deleted_at"`
}

func Show(r *web.Request) *web.Response {
	user := r.User[models.User]()
	document, err := model.Query[Document]().WhereEq("user_id", user.ID).FromRoute(r, "document")
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(document) // ❌ a trashed document is still found
}

func Destroy(r *web.Request) *web.Response {
	user := r.User[models.User]()
	document, err := model.Query[Document]().WhereEq("user_id", user.ID).FromRoute(r, "document")
	if err != nil {
		return web.Fail(err)
	}

	if err := model.Delete(r, &document); err != nil { // ❌ DELETE FROM documents: the row is gone
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Correct

```go
package correct

import (
	"time"

	"go.laravel.com/date"
	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type Document struct {
	ID        int64      `json:"id"`
	UserID    int64      `json:"user_id"`
	Title     string     `json:"title"`
	CreatedAt time.Time  `json:"created_at"`
	UpdatedAt time.Time  `json:"updated_at"`
	DeletedAt *time.Time `json:"deleted_at"`
}

// ✅ WithoutTrashed replaces the SoftDeletes global scope; apply it to every query
func WithoutTrashed(q *model.Builder[Document]) *model.Builder[Document] {
	return q.WhereNull("deleted_at")
}

func Show(r *web.Request) *web.Response {
	user := r.User[models.User]()
	document, err := model.Query[Document]().Scope(WithoutTrashed).WhereEq("user_id", user.ID).FromRoute(r, "document")
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(document)
}

func Destroy(r *web.Request) *web.Response {
	user := r.User[models.User]()
	document, err := model.Query[Document]().Scope(WithoutTrashed).WhereEq("user_id", user.ID).FromRoute(r, "document")
	if err != nil {
		return web.Fail(err)
	}

	// ✅ Set deleted_at, as PHP's delete() did
	if err := model.Update(r, &document, db.Values{"deleted_at": date.Now(r)}); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

Both routes sit behind `auth.Authenticate{}`, and the `user_id` condition keeps each user to their own documents.

Reference: `<docs>/models.md` (Scopes, Customizing the key, Updating models, Deleting models) · `<docs>/schema.md` (Column types) · `<docs>/model-relationships.md` (Filtered relationships) · Internal: `data-queries-and-pagination`, `data-observers-to-hooks`, `async-events-and-scheduling`

---

## Port Observers That Guard a Write to Hooks, Not Model Event Listeners

**Impact: CRITICAL (Prevents checks that no longer roll the write back, because model event listeners in a transaction run after the commit)**

## In Laravel PHP

```php
#[ObservedBy([OrderObserver::class])]
class Order extends Model
{
    protected $fillable = ['user_id', 'email', 'total'];
}

class OrderObserver
{
    public function created(Order $order): void
    {
        if (str_ends_with(strtolower($order->email), '@blocked.test')) {
            throw new BlockedDomainException;
        }
    }
}

// The observer runs inside the transaction, so the exception rolls the order back
DB::transaction(fn () => Order::create([
    'user_id' => $user->id,
    'email' => $email,
    'total' => $total,
]));
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `creating`, `updating`, `deleting` (return `false` to cancel) | pointer-receiver methods `Creating(ctx) error`, `Updating(ctx, values db.Values) error`, `Deleting(ctx) error`; return an error to stop the write |
| `saving` | implement both `Creating` and `Updating` |
| `$model->isDirty('title')` in `updating` | read the incoming value from `values` |
| mutators that change values on save | a hook that sets the field (`Creating`) or the entry in `values` (`Updating`) |
| `created`, `updated`, `deleted` observers | listeners for `model.Created[M]`, `model.Updated[M]`, `model.Deleted[M]` in `listeners.All` |
| `$afterCommit`, `ShouldHandleEventsAfterCommit` | the default for every model event dispatched in a transaction |
| an observer that must run in the transaction | a hook, or a listener registered with `laravel.ListenAtDispatch` |
| `$order->wasChanged('email')`, `getOriginal()` in `updated` | `e.Changed("email")` and `e.Changes` on `model.Updated` |
| `Model::withoutEvents()`, `saveQuietly()` | `event.Muted(ctx)` (hooks still run) |
| events on query `update()` and `delete()` | none, as in PHP |

- **Listeners wait for the commit**: "Inside a transaction, listeners wait until the transaction commits and are skipped if it rolls back". A `created` observer that threw inside `DB::transaction` undid the insert in PHP. Ported as a listener, its error comes after the commit: "If a held listener fails after the commit, the order is already saved, so `db.Transaction` reports the listener's error and returns `nil`". A listener registered with `laravel.ListenAtDispatch` is the exception: "Its error fails `Dispatch`, and returning that error from the transaction's function rolls the transaction back"
- **Hooks run before the write, in its transaction**: "Hooks run inside the same transaction as the write". An error from `Creating`, `Updating` or `Deleting` stops the write and is returned as it is, so `errors.Is` matches it
- **`Updating` sees the old model**: "During `Updating`, the model still holds its previous values while `values` contains the incoming changes"
- **Hooks and events skip bulk writes**: `model.Upsert`, `model.InsertMany` and `Update` or `Delete` on a query run neither, as PHP's query `update()` and `delete()` fire no model events
- **No equivalent**: `retrieved`, `saved`, `replicating`, `restoring`, `restored`, `trashed`, `forceDeleting` and `forceDeleted` events, `#[ObservedBy]`, and `$dispatchesEvents` (dispatch your own event from the code that writes)
- **Tested on go.laravel.com v0.7.0**: the Incorrect `PlaceOrder` for `bad@blocked.test` returned `nil`, the order stayed in the table, and the test's `AssertReported(ErrBlockedDomain)` passed. The Correct `PlaceOrder` returned an error matching `errors.Is(err, ErrBlockedDomain)` for both `evil@blocked.test` and `evil@BLOCKED.TEST`, and neither order was stored

## Incorrect

```go
package incorrect

import (
	"context"
	"errors"
	"strings"
	"time"

	"go.laravel.com/db"
	"go.laravel.com/model"
)

var ErrBlockedDomain = errors.New("orders from this domain are blocked")

type Order struct {
	ID        int64     `json:"id"`
	UserID    int64     `json:"user_id"`
	Email     string    `json:"email"`
	Total     int64     `json:"total"`
	Status    string    `json:"status" db:",default"`
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}

// ❌ OrderObserver::created ported as a model.Created listener, registered in listeners.All
func RejectBlockedDomain(ctx context.Context, e model.Created[Order]) error {
	if strings.HasSuffix(strings.ToLower(e.Model.Email), "@blocked.test") {
		return ErrBlockedDomain
	}

	return nil
}

func PlaceOrder(ctx context.Context, userID int64, email string, total int64) error {
	return db.Transaction(ctx, func(ctx context.Context) error {
		order := Order{UserID: userID, Email: email, Total: total}

		return model.Create(ctx, &order) // ❌ the listener runs after the commit, too late to undo it
	})
}
```

## Correct

```go
package correct

import (
	"context"
	"errors"
	"strings"
	"time"

	"go.laravel.com/db"
	"go.laravel.com/model"
)

var ErrBlockedDomain = errors.New("orders from this domain are blocked")

type Order struct {
	ID        int64     `json:"id"`
	UserID    int64     `json:"user_id"`
	Email     string    `json:"email"`
	Total     int64     `json:"total"`
	Status    string    `json:"status" db:",default"`
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}

// ✅ Creating runs in the insert's transaction, and its error stops the insert
func (o *Order) Creating(ctx context.Context) error {
	if strings.HasSuffix(strings.ToLower(o.Email), "@blocked.test") {
		return ErrBlockedDomain
	}

	return nil
}

func PlaceOrder(ctx context.Context, userID int64, email string, total int64) error {
	return db.Transaction(ctx, func(ctx context.Context) error {
		order := Order{UserID: userID, Email: email, Total: total}

		return model.Create(ctx, &order)
	})
}
```

Keep `created` listeners for side effects that should wait for the commit, such as a welcome email.

Reference: `<docs>/models.md` (Hooks, Events, Muting events, Which writes run hooks and events) · `<docs>/events.md` (Database transactions, Running listeners in the transaction) · Internal: `data-transactions`, `data-writes`, `async-events-and-scheduling`

---

## Pass the Transaction's ctx to Every Call Inside db.Transaction

**Impact: CRITICAL (Prevents writes that run outside the transaction, which wait on SQLite's lock, fail in tests, or survive a rollback)**

## In Laravel PHP

```php
DB::transaction(function () use ($user, $product) {
    $product = Product::lockForUpdate()->findOrFail($product->id);
    if ($product->stock < 1) {
        throw new OutOfStockException;
    }

    Order::create(['user_id' => $user->id, 'email' => $user->email, 'total' => 100]);

    $product->decrement('stock');
});

$order = DB::transaction(fn () => Order::create($attributes), attempts: 5);

DB::afterCommit(fn () => Mail::to($user)->send(new OrderPlaced($order)));
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `DB::transaction(fn () => ...)` | `db.Transaction(ctx, func(ctx context.Context) error {...})` |
| `DB::transaction(fn () => $order)` returning a value | `db.TransactionValue(ctx, func(ctx context.Context) (T, error) {...})` |
| `DB::transaction($fn, attempts: 5)` | `db.TransactionWithAttempts(ctx, 5, fn)` |
| `DB::beginTransaction()`, `commit()`, `rollBack()` | `db.Transaction`; managing one yourself is in the docs' Managing a transaction yourself |
| a nested `DB::transaction` (a savepoint) | a nested `db.Transaction`, also a savepoint |
| `DB::afterCommit(fn)`, `$afterCommit` on jobs and listeners | `db.AfterCommit(ctx, fn)`; jobs, broadcasts and events dispatched with the transaction's `ctx` wait for the commit, except listeners registered with `laravel.ListenAtDispatch` and events whose `AtDispatch()` returns `true` |
| `lockForUpdate()`, `sharedLock()` | `.LockForUpdate()`, `.SharedLock()`, run with the transaction's `ctx` (they do nothing on SQLite, which has one writer at a time) |
| `DB::connection('reporting')->transaction(...)` | `db.Transaction(db.Connection(ctx, "reporting"), ...)` |
| a write that must survive a rollback | `db.Outside(ctx)` |

- **The transaction lives in the context, not the connection**: in PHP every query in the closure uses the same connection, so it joins. In Go, "The function receives a context that's in the transaction, and every query you run with it joins the transaction". A call given `r` or the outer `ctx` does not join: "Any call that passes `r` instead of `ctx` runs outside the transaction and will not roll back on error"
- **What the outside write does depends on the database**: on SQLite, "which lets one transaction write at a time", it waits for the transaction's lock and fails. Inside a test's `RefreshDatabase` transaction it fails with `db.ErrSavepointOpen`. On PostgreSQL and MySQL the docs' rule above applies: the write commits on its own and stays after a rollback. PostgreSQL 18 showed it (below); MySQL rests on the docs
- **Hand results out after the commit**: `db.TransactionValue` returns the function's value only when it committed, so the caller's struct is not updated when the transaction fails. Called inside another transaction, it only releases a savepoint: the caller's struct then reflects the savepoint, and an outer rollback can still undo the write
- **Call, check, then return**: `return stored, model.Decrement(ctx, &stored, ...)` leaves the order of reading `stored` and running the call unspecified in Go, so call `Decrement` in its own statement first
- **Name the callback's parameter `ctx`**: it shadows the outer one, so the outer context cannot be used by mistake inside the function
- **Errors come back unchanged**: "`Transaction` returns the function's error as it is", so a `*db.NotFoundError` inside still becomes a 404 and `errors.Is(err, ErrOutOfStock)` matches. If the rollback itself fails, the source returns `errors.Join(err, rollbackErr)`: `errors.Is` and `errors.As` still find the function's error, but `err ==` no longer matches
- **Side effects wait for the commit**: events, jobs and broadcasts dispatched with the transaction's `ctx` are held until it commits, so a failing listener cannot undo the write. Two things run at once instead: a listener registered with `laravel.ListenAtDispatch`, and every listener of an event whose `AtDispatch()` method returns `true`. Their errors fail `Dispatch`, and returning that error from the function rolls the transaction back (`data-observers-to-hooks`)
- **A dropped connection is retried once, as in PHP**: Laravel PHP reconnects and reruns a query whose connection was lost when no transaction is open (`Connection::handleQueryException` in Laravel 13.46). Since v0.5.0, Go does the same: "If Laravel loses the connection while running a query, it reconnects and tries the query once more. This applies to both reads and writes. Laravel skips the retry inside transactions and once the driver starts returning rows." The risk is the same too: "If the database commits a write before the connection drops, the retry can apply it twice." Give a write that must happen once a unique key with a unique index, and write it so a repeat is a no-op: `InsertOrIgnore`, or `model.FirstOrCreate` with the user in the lookup, so the existing row is only ever loaded for the same user. Both also work inside a transaction; catching `db.IsUniqueViolation(err)` yourself works only outside one, because PostgreSQL aborts a transaction after the violation. A test in the `laravel-go-database` lab that dropped the connection right after a committed insert got a second row without a unique index, the unique violation with one, and no retry inside `db.Transaction`; the rest rests on the docs
- **Tested on go.laravel.com v0.7.0**: on a SQLite file opened outside any test transaction, the Incorrect `Checkout` returned an error with `db.FailureOf(err) == db.LockTimeout` containing `database is locked (5) (SQLITE_BUSY)` after at least 4 seconds, no order was stored and the stock stayed at 3; the Correct one returned `nil`, stored one order and left the stock at 2, and at stock 0 returned `ErrOutOfStock` with no new order and the stock still 0. Inside the test client's transaction, the Incorrect `Checkout` returned an error matching `db.ErrSavepointOpen`, the Correct one set the caller's `Stock` to 2 on success, and at stock 0 returned `ErrOutOfStock`, left the stored stock at 0 and left the caller's struct as it was. On PostgreSQL 18 with no test transaction, when the stock change failed (a lab database trigger refused it) and rolled the transaction back, the Incorrect `Checkout` left the order it had created with the outer `ctx` in the table (1 order, stock still 3), and the Correct one added none; on success both stored the order and decremented the stock. A failed commit was not forced

## Incorrect

```go
package incorrect

import (
	"context"
	"errors"

	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

var ErrOutOfStock = errors.New("the product is out of stock")

func Checkout(ctx context.Context, user models.User, product *models.Product) error {
	stored, err := db.TransactionValue(ctx, func(tx context.Context) (models.Product, error) {
		stored, err := model.Query[models.Product]().LockForUpdate().Find(tx, product.ID)
		if err != nil {
			return stored, err
		}
		if stored.Stock < 1 {
			return stored, ErrOutOfStock
		}

		order := models.Order{UserID: user.ID, Email: user.Email, Total: 100}
		if err := model.Create(ctx, &order); err != nil { // ❌ ctx is the outer context, not the transaction
			return stored, err
		}

		if err := model.Decrement(tx, &stored, "stock", 1); err != nil {
			return stored, err
		}

		return stored, nil
	})
	if err != nil {
		return err
	}

	*product = stored // only after db.TransactionValue returns nil (an outer rollback can still undo the row, not this struct)

	return nil
}
```

## Correct

```go
package correct

import (
	"context"
	"errors"

	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

var ErrOutOfStock = errors.New("the product is out of stock")

func Checkout(ctx context.Context, user models.User, product *models.Product) error {
	stored, err := db.TransactionValue(ctx, func(ctx context.Context) (models.Product, error) {
		stored, err := model.Query[models.Product]().LockForUpdate().Find(ctx, product.ID)
		if err != nil {
			return stored, err
		}
		if stored.Stock < 1 {
			return stored, ErrOutOfStock
		}

		// ✅ Every call takes the callback's ctx, so the order and the stock change commit together
		order := models.Order{UserID: user.ID, Email: user.Email, Total: 100}
		if err := model.Create(ctx, &order); err != nil {
			return stored, err
		}

		if err := model.Decrement(ctx, &stored, "stock", 1); err != nil {
			return stored, err
		}

		return stored, nil
	})
	if err != nil {
		return err
	}

	*product = stored // only after db.TransactionValue returns nil (an outer rollback can still undo the row, not this struct)

	return nil
}
```

In a handler the outer context is `r`: `db.Transaction(r, func(ctx context.Context) error {...})`, and nothing inside the function should use `r` for a query.

Reference: `<docs>/database.md` (Transactions, Handling deadlocks, Handling errors, Work after the commit, Managing a transaction yourself) · `<docs>/models.md` (Models in transactions) · `<docs>/queries.md` (Inserts, Pessimistic locking) · Internal: `data-observers-to-hooks`, `data-writes`, `async-jobs-and-queues`, `test-pest-to-go-test`

---

## Keep the PHP Migration Names, and Write Forward-Only Migrations Listed in migrations.All

**Impact: CRITICAL (Prevents migrate failing on tables the PHP app already created, migrations that never run, and reliance on rollbacks that do not exist)**

## In Laravel PHP

```php
// database/migrations/2024_05_01_000000_create_posts_table.php
return new class extends Migration
{
    public function up(): void
    {
        Schema::create('posts', function (Blueprint $table) {
            $table->id();
            $table->foreignId('user_id')->constrained()->cascadeOnDelete();
            $table->string('title', 100);
            $table->timestamps();
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('posts');
    }
};

// php artisan migrate --force, php artisan migrate:rollback
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| a migration class with `up()` | a function `func createPostsTable(ctx context.Context) error` |
| `down()`, `migrate:rollback`, `migrate:reset`, `migrate:refresh` | none: write a new migration that undoes the change |
| files found in `database/migrations` | entries in `All` in `database/migrations/migrations.go` (`make:migration` adds them) |
| the file name as the migration's identity | the entry's `Name` |
| the `migrations` table (`id`, `migration`, `batch`) | the same table and columns |
| `Schema::create`, `Schema::table`, `Schema::dropIfExists` | `schema.Create`, `schema.Alter`, `schema.DropIfExists` |
| `$table->string('title', 100)` | `table.String("title").Length(100)` |
| `foreignId('user_id')->constrained()->cascadeOnDelete()` | `table.ForeignID("user_id").Constrained().CascadeOnDelete()` |
| `->change()` (restate every modifier) | `.Change()`, with the same rule |
| `$withinTransaction = false` | `NoTransaction: true` on the entry |
| `php artisan migrate --force`, `migrate:fresh --seed`, `migrate:status` | `./app migrate --force`, `laravel migrate:fresh --seed`, `laravel migrate:status` |

- **The PHP database already has a `migrations` table**: "Laravel records each migration it runs in a `migrations` table, so the `migrate` command runs only the ones that a database hasn't seen", and Go uses the same table and columns. Give each ported migration the PHP file's name without `.php`, and `migrate` treats it as run. Under a new name it runs again on the live database and fails on the table that is already there
- **Names are identities**: "an edited migration won't run again, and a renamed migration will run a second time". `migrate` runs entries in name order, so the PHP timestamps keep their order
- **The starter's own migrations do not match the PHP skeleton's names**: a new v0.7.0 app lists `0001_01_01_000000_create_users_table`, `0001_01_01_000001_create_sessions_table`, `0001_01_01_000002_create_cache_table` and `0001_01_01_000003_create_jobs_table`. The PHP skeleton creates `sessions` inside its users migration and names the other two `0001_01_01_000001_create_cache_table` and `0001_01_01_000002_create_jobs_table`. On a database the PHP skeleton migrated, `migrate` skips the users entry and runs the sessions entry, which fails on the `sessions` table that is already there. Before the first `migrate`, give the entries the PHP names: have the users entry also call `session.CreateTable`, as the PHP users migration also created `sessions`, and rename the cache and jobs entries. The tables are not the same either: Go's `queue.CreateTables` also makes `job_batch_jobs`, which the PHP jobs migration does not. Compare each table and add a new migration for what is missing
- **`Constrained` guesses the table from the column**: since v0.6.0 it uses the new plural rules, as PHP's `constrained()` does, so `ForeignID("medium_id").Constrained()` references `media`. When the PHP table has another name, name it with `References`, as the upgrade guide does: `table.ForeignID("feedback_id").References("feedbacks")`
- **Forward only**: "Migrations only run forward: there's no `down` function or rollback command". Drop the `down()` methods when porting, and plan a new migration for any undo
- **`migrate:fresh` drops every table and its rows**: run it only on a local or test database, never on the database the PHP app still uses
- **Every migration must be listed**: "Go can't discover the functions in a directory at run time", so a file missing from `All` never runs; `migrate:status` warns about it
- **Rows PHP migrations no longer cover**: rows in `migrations` that no Go entry lists show as `ran, not registered` in `migrate:status`. When the app has a schema dump, `migrate:status` leaves those migrations out of the table it prints (the rows stay in the database) and counts them on its "migrations are squashed into the schema dump" line instead (rests on the docs and `migrate.go`; not run here)
- **MySQL DDL is not transactional in either framework**: keep each table change in its own migration
- **Tested on go.laravel.com v0.7.0**: on a SQLite file holding a PHP-style `migrations` table with `2024_05_01_000000_create_posts_table` in batch 1 and its `posts` table, `db.Migrator.Migrate` with the Incorrect list failed with ``migration `2026_12_03_000000_create_posts_table` failed: SQL logic error: table "posts" already exists``; with the Correct list it ran 0 migrations and returned no error. On a fresh SQLite file, the Correct list ran 1 migration, the stored `posts` schema contained `"user_id" integer not null` and `foreign key ("user_id") references "users" ("id") on delete cascade`, and `posts_user_id_index` existed. SQLite writes `varchar` without a length, so `Length(100)` was not checked. On a fresh PostgreSQL 18 database the Correct list also created `posts_user_id_index`. On a PostgreSQL table with rows, after a failed build left an invalid `posts_user_id_index`, the create failed on the taken name; `drop index concurrently posts_user_id_index` and the create again left a valid index. On a SQLite file with the PHP skeleton's `migrations` rows and tables, the starter's four entries failed with ``migration `0001_01_01_000001_create_sessions_table` failed: SQL logic error: table "sessions" already exists``; under the three PHP names, with `session.CreateTable` called from the users entry, they ran 0 migrations there, and on an empty database ran 3 and created `users`, `sessions`, `cache`, `cache_locks`, `jobs`, `job_batches`, `job_batch_jobs` and `failed_jobs`. `ForeignID("medium_id").Constrained()` created a foreign key to `media`

## Incorrect

```go
package incorrect

import (
	"context"

	"go.laravel.com/db"
	"go.laravel.com/schema"
)

var All = []db.Migration{
	// ❌ A new name for 2024_05_01_000000_create_posts_table.php, which this database already ran
	{Name: "2026_12_03_000000_create_posts_table", Run: createPostsTable},
}

func createPostsTable(ctx context.Context) error {
	return schema.Create(ctx, "posts", func(table *schema.Blueprint) {
		table.ID()
		table.ForeignID("user_id").Constrained().CascadeOnDelete()
		table.String("title").Length(100)
		table.Timestamps()

		table.Index("user_id")
	})
}
```

## Correct

```go
package correct

import (
	"context"

	"go.laravel.com/db"
	"go.laravel.com/schema"
)

var All = []db.Migration{
	// ✅ The PHP file's name without .php, so the shared migrations table already lists it
	{Name: "2024_05_01_000000_create_posts_table", Run: createPostsTable},
}

func createPostsTable(ctx context.Context) error {
	return schema.Create(ctx, "posts", func(table *schema.Blueprint) {
		table.ID()
		table.ForeignID("user_id").Constrained().CascadeOnDelete()
		table.String("title").Length(100)
		table.Timestamps()

		table.Index("user_id")
	})
}
```

The function still runs on every new database, such as a test database or `migrate:fresh`, so its schema must match what the PHP migration created, plus the `user_id` index that PHP's `foreignId()->constrained()` does not add on PostgreSQL. It does not run on the existing PHP database: there, run `create index concurrently posts_user_id_index on posts (user_id)` outside `migrate` (for example in `psql`), and if it fails, run `drop index concurrently posts_user_id_index` and then the create again.

Reference: `<docs>/session.md` (The database session table) · `<docs>/upgrade.md` (Some table names and route parameters have changed) · `<docs>/migrations.md` (Introduction, Migration structure, Changing a migration that has run, Checking which migrations have run, Registering migrations, Running migrations in production) · `<docs>/schema.md` (Creating tables, Changing columns, Foreign keys) · Internal: `data-factories-seeders`, `deploy-binary`, `port-plan`, `laravel-go-database`

---

## Port Factories to factory.New Values and Seeders to Named Entries That Mute Events

**Impact: HIGH (Avoids seeders that fire welcome emails and other listeners for every seeded row, and factory habits that have no Go form)**

## In Laravel PHP

```php
class PostFactory extends Factory
{
    public function definition(): array
    {
        return ['user_id' => User::factory(), 'title' => fake()->sentence()];
    }

    public function published(): static
    {
        return $this->state(fn () => ['published_at' => now()]);
    }
}

class DemoSeeder extends Seeder
{
    use WithoutModelEvents;

    public function run(): void
    {
        User::factory()->count(3)->create();
    }
}

Post::factory()->count(3)->published()->for($user)->create();
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `class PostFactory extends Factory` with `definition()` | `var Post = factory.New(func(fake *factory.Faker) models.Post {...})` in `database/factories` |
| `'user_id' => User::factory()` | `.For(User)` at the end of the factory (`.For(User, "user")` when `Post` has several parent relationships to `User`) |
| a state method `published()` | a function applied with `.State(factories.Published)` |
| `fake()->sentence()`, `fake()->unique()->safeEmail()` | `fake.Sentence()`, `fake.Unique()...` (check the docs' Fake data table) |
| `->count(3)->create()` in a test | `client.CreateMany(3, factories.Post)` |
| `->count(3)->create()` in a seeder | `factories.Post.CreateMany(ctx, 3)` |
| `->create(['name' => 'Taylor'])` | an override: `func(u *models.User) { u.Name = "Taylor" }` |
| `->make()`, `->sequence(...)`, `->recycle($users)` | `Make`, `.Sequence(...)`, `.Recycle(users)` |
| `->for($user)`, `->has(Post::factory()->count(3))` | `.For(user)`, `.Has(3, factories.Post)`; a relationship name, when needed, goes last |
| `afterCreating(fn)` | `.AfterCreating(fn)` |
| `HasFactory`, `Post::factory()` | no trait: use the package variable `factories.Post` |
| a `Seeder` class with `run()` | `laravel.Seeder{Name: "demo-users", Run: demoUsers}` in `seeders.All` |
| `$this->call(UserSeeder::class)` | `laravel.CallSeeder(ctx, "users")` |
| `use WithoutModelEvents` | `WithoutEvents: true` on the entry, or `event.Muted(ctx)` |
| `php artisan db:seed --class=DemoSeeder` | `laravel db:seed demo-users` |

- **Events fire unless you mute them**: "Factories dispatch model events for every model they create, so a listener might send a welcome email to each seeded user". A PHP seeder with `use WithoutModelEvents` ported without its Go counterpart runs every `model.Created` listener. "Set `WithoutEvents: true` on a seeder in `database/seeders/seeders.go` to mute model events for the whole seeder". Hooks still run
- **A seeder runs at most once per run**: "Each seeder runs at most once per `db:seed` run, even when `All` lists it and other seeders call it too". For work that must repeat with different arguments, write a plain function that takes `ctx` and call it
- **One transaction for the run**: "Laravel wraps each `db:seed` run in a single transaction", so a failing seeder rolls back everything the run wrote, except on MySQL after a statement that changes a table
- **Overriding the foreign key works**: an override that sets `UserID` skips the factory's own `For(User)`, as in PHP. `.For(user)` also fills `post.User`
- **No equivalent**: `HasFactory`, `newFactory()`, `configure()`, `->raw()`, and seeder classes found by name; each seeder is an entry in `All`
- **Tested on go.laravel.com v0.7.0**: with a `model.Created[models.User]` listener counting welcome emails, seeding `demo-users` (the Incorrect entry) sent 3 and `demo-users-muted` (the Correct entry) sent 0; 6 users were stored either way. A seeder that called `laravel.CallSeeder(ctx, "counted")` twice ran `counted` once. `CreateMany(ctx, 3, ...)` with an override setting `UserID`, and `.For(user).CreateMany(ctx, 3)`, each created 3 posts and no extra user, and the `.For` posts had `User` filled. `factories.User.Has(2, factories.Post)` created a user with 2 posts

## Incorrect

```go
package incorrect

import (
	"context"

	laravel "go.laravel.com"

	"app/database/factories"
)

var Seeders = []laravel.Seeder{
	{Name: "demo-users", Run: demoUsers}, // ❌ WithoutModelEvents was dropped, so model events fire
}

func demoUsers(ctx context.Context) error {
	_, err := factories.User.CreateMany(ctx, 3)

	return err
}
```

## Correct

```go
package correct

import (
	"context"

	laravel "go.laravel.com"

	"app/database/factories"
)

var Seeders = []laravel.Seeder{
	{Name: "demo-users-muted", Run: demoUsers, WithoutEvents: true}, // ✅ use WithoutModelEvents
}

func demoUsers(ctx context.Context) error {
	_, err := factories.User.CreateMany(ctx, 3)

	return err
}
```

The lab appends these entries to `seeders.All`; in an app they are written in `All` directly.

Reference: `<docs>/factories.md` (Parents in a factory, Factory states, Creating models with factories, Using factories in seeders, Overriding columns, Belongs to) · `<docs>/seeding.md` (Introduction, Calling other seeders, Muting model events, Running seeders) · Internal: `data-observers-to-hooks`, `data-migrations`, `test-pest-to-go-test`

---

## Port Routes and Controllers, Scoping Nested Records Yourself

**Impact: HIGH (Stops a nested URL from showing another user's record, and route links that fail at runtime)**

## In Laravel PHP

```php
// routes/web.php
Route::resource('users.posts', UserPostController::class)->only(['show'])->scoped();
Route::get('/posts/{post}/link', [PostController::class, 'link']);

// UserPostController: the scoped binding answers 404 for another user's post
public function show(User $user, Post $post): Post
{
    Gate::authorize('view', $post); // drafts only for their author

    return $post;
}

// PostController
public function link(Post $post): array
{
    Gate::authorize('view', $post);

    return ['url' => route('users.posts.show', [$post->user_id, $post])];
}
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `routes/web.php`, `routes/api.php` | `func Web(route *routing.Router, cfg *config.Config)` and `API` in `routes/`; the `/api` prefix is added for you |
| Controller class with methods | a package under `handlers/` with `func(r *web.Request) *web.Response` functions |
| `Route::get/post/put/patch/delete` | `route.Get/Post/Put/Patch/Delete` |
| `->name('posts.show')` | `.Name("posts.show")` |
| `Route::resource('photos', ...)`, `->only([...])` | `route.Resource("photos", routing.Resource{Index: ..., Show: ...})`, set only the fields you need |
| `Route::resource('users.posts', ...)` | `route.Prefix("/users/{user}").Name("users.").Resource("posts", ...)` |
| `Route::prefix/middleware/name/group` | `route.Prefix/Middleware/Name/Group` |
| `->where('id', '[0-9]+')` | `.Where("id", routing.Number)` |
| `{path}` with `->where('path', '.*')` | `{path...}` |
| Implicit binding `Post $post` | `model.FromRoute[models.Post](r)`, which reads `{post}` from the type's name (404 when missing); pass the name for another one, as in `(r, "article")` |
| `->scoped()`, `scopeBindings()` | `model.Related[models.Post](&user).FromRoute(r)` |
| `route('users.posts.show', [$user, $post])` | `urls.Route(r, "users.posts.show", &user, &post)`, which returns `(string, error)`; models match parameters by type name, in either order |
| `route('users.posts.show', [$post->user_id, $post])` | `urls.Route(r, "users.posts.show", "user", post.UserID, "post", &post)`: on a route with several parameters, an ID needs its name |
| `redirect()->route('posts.show', $post)` | `web.RedirectRoute("posts.show", &post)` |
| `$request->route('post')` | `r.PathValue("post")` |
| `php artisan route:list` | `laravel route:list` |
| `Route::fallback(...)` in `routes/web.php` | `route.Fallback(...)`, which handles only `GET` and `HEAD` |
| a JSON `Route::fallback` in `routes/api.php` | none needed when the app registers API routes, as new apps do: unknown paths under `/api` get a JSON `404` |

- **Nothing is injected**: a handler gets only the request. Each record comes from a call such as `model.FromRoute`, and a handler that never calls it never sees a 404 for a missing ID
- **No equivalent of `->scoped()`**: a nested route does not tie the child to the parent. The docs say "In a nested route like `/users/{user}/posts/{post}`, find the post through its user, so one user's post never shows under another user's URL." `model.Related` does that, and returns a 404 for a post of another user. It needs the relationship on the parent: `Posts []Post` tagged `model:"has_many"` on `models.User`; without it the request panics into a `500`
- **On a route with several parameters, positional values work only for models**: `urls.Route` and `web.RedirectRoute` take `params ...any`, so PHP's positional list compiles. "Laravel matches each model to the parameter with its snake-case name", so models alone work in any order, and a route with one parameter takes its value alone. Anything else fails only when the request runs: "Use explicit names when you pass IDs, when the parameter names differ from the model names, or when two parameters take the same model type." An ID without its name gives `can't match int64 to a route parameter; name the parameters explicitly`, and pairs with a value missing give "give the parameters as names and values in pairs, or as one urls.Params"
- **Visibility is still yours**: scoping the post to the user in the URL does not hide a draft, since anyone can type the author's ID. Public reads check a guest-capable ability such as `policies.ViewPost` from `auth-policies`
- **Route order does not matter**: "When several routes match a path, Laravel chooses the most specific route, not the first one you registered." Drop the PHP habit of registering `/users/create` before `/users/{user}`. Two routes that are equally specific stop the app from starting
- **Fallbacks and API errors**: "A fallback handles `GET` and `HEAD` requests. Any other request to an unknown path, such as a form posted to a page that doesn't exist, gets a `404` without running the fallback or its middleware." When the app registers API routes, as new apps do, an API fallback that returns JSON is not needed: "Laravel already answers unknown paths under `/api` with a JSON `404`". A wrong method on an `/api` route gets a JSON `405`; an unmatched `OPTIONS` request gets `200` with an `Allow` header
- **Resource parameters and constraints now follow PHP**: since v0.6.0 resource parameters use the new singular rules, so `route.Resource("media", ...)` names its parameter `{medium}`, as PHP does (v0.5 named it `{media}`). And "When a value doesn't fit a route's `Where` constraint, Laravel now tries your other routes, public files, and fallback before it responds with a `404`", as a PHP `->where()` did
- **Route cache**: no route cache command is documented. Routes are Go code registered when the app starts
- **Tested on go.laravel.com v0.7.0**: with Bob's published post, Alice's URL through `model.FromRoute` alone answered `200` with Bob's `user_id`; through `model.Related` it answered `404`, and Bob's URL answered `200`. Bob's draft answered `404` to a guest and to Alice and `200` to Bob. With Bob's ID 2 and the post's ID 1, the Incorrect link answered `500` with `urls: route "users.posts.show": can't match int64 to a route parameter; name the parameters explicitly`; `urls.Route` with `&post, &bob` (models in reverse order) built the same path as the Correct link, `"user", post.UserID, &post` failed with the pairs message, and a route with one parameter built its URL from the post's ID alone; the Correct link returned `http://example.com/r1/good/users/2/posts/1`, and a request to that path answered `200` with the post. With a user type that has no relationship fields, `model.Related` answered `500` with `model: <type> has no relationship "posts": it has none, so tag a field such as model:"has_many"`. `model.FromRoute[models.User](r)` and `model.Related[models.Post](&user).FromRoute(r)`, with no names, answered `404` under another user's URL and `200` under the author's. A `route.Fallback` under `/v2` ran for `GET` and `HEAD` to an unknown path; a `POST` to an unknown path, inside `/v2` or not, answered `404` without running it. With no API fallback, `GET /api/missing` and `POST /api/missing` answered `404` with `application/json` and `{"message":"Not Found"}`, and `POST /api/version` (a `GET` route) answered `405` with `{"message":"Method Not Allowed"}` and `Allow: GET, HEAD`; `OPTIONS /api/version` answered `200` with `Allow: GET, HEAD`. `route.Resource("media", ...)` served `/media/7` with the parameter `medium`, and with `Where("id", routing.Number)` on `/items/{id}`, `/items/abc` reached the fallback

## Incorrect

The nested record is found by ID alone, and the link passes PHP's positional parameters:

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/urls"
	"go.laravel.com/web"

	"app/models"
	"app/policies"
)

// Show answers GET /users/{user}/posts/{post}.
// PHP: Route::resource('users.posts', UserPostController::class)->scoped();
func Show(r *web.Request) *web.Response {
	if _, err := model.FromRoute[models.User](r, "user"); err != nil {
		return web.Fail(err)
	}

	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Authorize(r, policies.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	return web.JSON(post)
}

// Link answers GET /posts/{post}/link.
// PHP: return ['url' => route('users.posts.show', [$post->user_id, $post])];
func Link(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Authorize(r, policies.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	link, err := urls.Route(r, "users.posts.show", post.UserID, &post)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"url": link})
}
```

## Correct

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/urls"
	"go.laravel.com/web"

	"app/models"
	"app/policies"
)

// Show answers GET /users/{user}/posts/{post}.
func Show(r *web.Request) *web.Response {
	user, err := model.FromRoute[models.User](r, "user")
	if err != nil {
		return web.Fail(err)
	}

	post, err := model.Related[models.Post](&user, "posts").FromRoute(r, "post")
	if err != nil {
		return web.Fail(err) // 404 when the post isn't this user's
	}

	if err := auth.Authorize(r, policies.ViewPost(&post)); err != nil {
		return web.Fail(err) // 404 for someone else's draft
	}

	return web.JSON(post)
}

// Link answers GET /posts/{post}/link with the post's URL under its author.
func Link(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Authorize(r, policies.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	link, err := urls.Route(r, "users.posts.show", "user", post.UserID, "post", &post)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"url": link})
}
```

In `routes/web.go`, register the nested resource with `route.Prefix("/users/{user}").Name("users.").Resource("posts", routing.Resource{Show: posts.Show})`, which names it `users.posts.show`; the `Show` handler above does the scoping. `policies.ViewPost` is in `auth-policies`.

Reference: `<docs>/routing.md` (Models in route parameters, Named routes, Resource routes, Nested resources, Fallback routes, Listing your routes) · `<docs>/models.md` (Nested models) · `<docs>/upgrade.md` (Some table names and route parameters have changed, Behavioral changes and optional cleanups) · Internal: `auth-policies`, `http-responses-errors`

---

## Port Form Requests to Input Structs, Authorizing Before the Input Exists

**Impact: HIGH (Stops an Authorize method that reads empty fields, and input that is never validated)**

## In Laravel PHP

```php
class UpdatePostRequest extends FormRequest
{
    public function authorize(): bool
    {
        return $this->user()->can('update', Post::findOrFail($this->input('post_id')));
    }

    public function rules(): array
    {
        return [
            'post_id' => ['required', 'integer'],
            'title' => ['required', 'string', 'max:255'],
        ];
    }
}

// PostController: the request is validated before update() runs
public function update(UpdatePostRequest $request): Post
{
    $post = Post::findOrFail($request->validated('post_id'));
    $post->update(['title' => $request->validated('title')]);

    return $post;
}
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `class StorePost extends FormRequest` | a struct with `json` tags and a `Rules` method |
| Type-hinting the request (validates on injection) | `form, err := r.Validate[StorePost]()`, then `return web.Fail(err)` |
| `rules(): array` | `func (f *StorePost) Rules() validation.Rules` with `validation.For(f, rule.Field(&f.Title, ...))` |
| `rules()` that reads the user or the route | `func (f *StorePost) Rules(r *web.Request) (validation.Rules, error)` |
| a rule that needs a record the handler loaded | rules passed inline: `r.ValidateInto(&form, rule.Field(&form.Name, ...))` |
| `authorize(): bool` | `func (StorePost) Authorize(r *web.Request) error`, returning `auth.Authorize(r, ...)`, `auth.Authenticated(r)` or `auth.Allow(bool)` |
| `$request->validated()` | the returned struct; copy each field into the model yourself |
| `prepareForValidation()` lowercasing | a `transform:"lowercase"` tag |
| `nullable` | a pointer field |
| `bail` | `rule.Bail` |
| `$errorBag` | `r.ValidateIn[StorePost]("bag")`, or `r.ValidateIntoBag("bag", &form, ...)` |
| `HandlePrecognitiveRequests` (Laravel Precognition) | `.Precognitive()` on the route or group; the handler returns `web.Fail(err)` when `r.Validate` fails |
| `after()` hooks | return `web.Invalid(field, message)` from the handler after validating |

- **Validation is a call**: nothing runs because of a type in a handler's signature. A handler that never calls `r.Validate` validates nothing, and `r.Bind` decodes the body without rules and without `Authorize`
- **`Authorize` runs first**: "`Validate` calls `Authorize` first, before it binds the input, and calls `Rules` once the input is bound." In PHP, `authorize()` can read `$this->input(...)`; in Go every field is still its zero value inside `Authorize`. Take the record from the route with `model.FromRoute`, or authorize in the handler after `r.Validate`
- **The struct is the allow-list**: every `json`-tagged field is filled from the body, whether it has a rule or not. Leave out the fields a client must not set, and copy the allowed ones into the model by name
- **Precognition stops at the error check**: "Even when those fields pass, `r.Validate` returns a non-nil sentinel error during a live check so your handler stops before saving anything to the database." A handler that ignores the error, or writes before `r.Validate`, runs its side effects on every live check
- **Tested on go.laravel.com v0.7.0**: the post's owner sent the post's ID as `post_id` with a new title to the Incorrect handler and got `404` with the message "db: no row in posts matched the query"; the title stayed "Original". With the Correct form the owner got `200` and the new title, and another user got `403`. A handler that loaded a post and passed `rule.Field(&form.Title, rule.Required, rule.Max(255), rule.NotIn(post.Title))` to `r.ValidateInto` answered `422` on `title` for the post's own title and `200` for a new one. On a route with `.Precognitive()`, a live check of `title` answered `204` with `Precognition-Success: true`, an empty title answered `422`, and neither ran the code after `r.Validate`; a normal submission did

## Incorrect

`Authorize` reads a field that is bound only after it returns:

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
	"app/policies"
)

// UpdatePost ports a FormRequest whose authorize() reads the input:
//
//	public function authorize(): bool
//	{
//	    return $this->user()->can('update', Post::findOrFail($this->input('post_id')));
//	}
type UpdatePost struct {
	PostID int64  `json:"post_id"`
	Title  string `json:"title"`
}

func (f *UpdatePost) Authorize(r *web.Request) error {
	post, err := model.Find[models.Post](r, f.PostID) // f.PostID is still 0 here
	if err != nil {
		return err
	}

	return auth.Authorize(r, policies.UpdatePost(&post))
}

func (f *UpdatePost) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.PostID, rule.Required),
		rule.Field(&f.Title, rule.Required, rule.Max(255)),
	)
}

// Update answers PUT /posts.
func Update(r *web.Request) *web.Response {
	form, err := r.Validate[UpdatePost]()
	if err != nil {
		return web.Fail(err)
	}

	post, err := model.Find[models.Post](r, form.PostID)
	if err != nil {
		return web.Fail(err)
	}

	if err := model.Update(r, &post, db.Values{"title": form.Title}); err != nil {
		return web.Fail(err)
	}

	return web.JSON(post)
}
```

## Correct

The post comes from the route, which `Authorize` can read; as with PHP's `$post->update()`, the write then goes by primary key:

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
	"app/policies"
)

// UpdatePost reads the record from the route, which Authorize can see,
// because Authorize runs before the body is bound.
type UpdatePost struct {
	Title string `json:"title"`
}

func (UpdatePost) Authorize(r *web.Request) error {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return err
	}

	return auth.Authorize(r, policies.UpdatePost(&post))
}

func (f *UpdatePost) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Title, rule.Required, rule.Max(255)),
	)
}

// Update answers PUT /posts/{post}.
func Update(r *web.Request) *web.Response {
	form, err := r.Validate[UpdatePost]()
	if err != nil {
		return web.Fail(err)
	}

	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := model.Update(r, &post, db.Values{"title": form.Title}); err != nil {
		return web.Fail(err)
	}

	return web.JSON(post)
}
```

The policy, in `policies/post.go`:

```go
package policies

import (
	"context"

	"go.laravel.com/auth"

	"app/models"
)

func UpdatePost(post *models.Post) auth.Ability[models.User] {
	return func(_ context.Context, user *models.User) error {
		return auth.Allow(user.ID == post.UserID)
	}
}

func DeletePost(post *models.Post) auth.Ability[models.User] {
	return func(_ context.Context, user *models.User) error {
		return auth.Allow(user.ID == post.UserID)
	}
}

// ViewPost lets anyone see a published post and only its author see a draft.
// Everyone else gets a 404, as if the draft did not exist.
func ViewPost(post *models.Post) auth.GuestAbility[models.User] {
	return func(_ context.Context, user *models.User) error {
		if post.Published || user != nil && user.ID == post.UserID {
			return nil
		}

		return auth.DenyAsNotFound()
	}
}
```

Reference: `<docs>/validation.md` (Handling the request, Live validation with Precognition, Authorization and rules from the request, Authorizing the request, Authorizing with a policy, Adding rules from the request, Adding rules in the handler, Transforming input fields) · `<docs>/authorization.md` (Authorizing a form) · Internal: `http-input`, `auth-policies`, `data-fillable-and-defaults`

---

## Read Input Through Typed Structs, With Body and Query String Apart

**Impact: HIGH (Stops JSON fields read as empty, query parameters that never reach validation, and invalid filters that fail silently)**

## In Laravel PHP

```php
public function store(Request $request): JsonResponse
{
    $title = $request->input('title'); // query string or body, form or JSON

    abort_if(blank($title), 422, 'The title field is required.');

    return response()->json(['title' => $title], 201);
}

public function index(Request $request): array
{
    // ?page=abc and ?page=0 fall back to page 1
    return ['page' => max(1, $request->integer('page', 1))];
}
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `$request->input('title')`, `->string()`, `->integer()`, `->boolean()` | a typed field on a struct read with `r.Validate[T]()` or `r.Bind[T]()` |
| `$request->only([...])`, `->all()` | the struct lists the fields; `r.Bind[map[string]any]()` decodes an untyped body when you need one |
| `$request->query('page')` | `r.Query[T]()` or `r.QueryInto(&filters)` |
| `$request->getContent()` | `io.ReadAll(r.Body)` |
| `old('email')` in a controller | `r.Session().OldInput("email")` |
| `$request->cookie('theme')` | `r.CookieValue("theme")` |
| `$request->bearerToken()` | `r.BearerToken()` |
| `TrimStrings`, `ConvertEmptyStringsToNull` | `middleware.TrimStrings` and `middleware.ConvertEmptyStrings`, both global by default |

- **No merged input bag**: PHP's `input()` reads the query string and the body together. In Go, `r.Validate` and `r.Bind` read only the body (JSON, URL-encoded or multipart), "so your handler only sees what it asks for and query string parameters can't bleed into form or JSON bodies." `r.Query` and `r.QueryInto` read only the query string
- **`r.FormValue` is not `input()`**: it is the standard library method on the embedded `*http.Request`. It reads a form body but not a JSON body. The docs say to "prefer `r.Validate` and the input methods above to `r.FormValue` and to decoding `r.Body` yourself."
- **Query filters are lenient**: "`r.Query` and `r.QueryInto` are lenient for optional fields." A bad optional value such as `?page=abc` or `?page=0` (which fails `rule.Min(1)`) is dropped and the field keeps its starting value, so the Correct `Index` gives page `1` as the PHP `max(1, ...)` above does. They differ on `?page=3.5`: PHP's `integer()` casts it to `3`, while Go drops it and keeps `1`. If the PHP app instead ran `$request->validate(['page' => ['integer', 'min:1']])`, which rejects those values (a `422` for a JSON request, a redirect back for a browser), the lenient Go version changes that behaviour. To reject them, make the field required: a field required by `rule.Required` or by a conditional presence rule fails the request, and then with a `400`, not a `422`
- **Tested on go.laravel.com v0.7.0**: the `r.FormValue` handler answered `422` with the message "The title field is required." to the JSON body `{"title":"Hello"}` and `201` to the same field as a form body. The Correct `Store` answered `201` to both. A POST with `title` only in the query string and `{}` as the body answered `422`. `?page=abc`, `?page=0` and `?page=3.5` gave `{"page":1}`; `?page=3` gave `{"page":3}`. With `page` required by `rule.Required`, `?page=abc` and `?page=0` answered `400`

## Incorrect

```go
package posts

import (
	"strconv"

	"go.laravel.com/web"
)

// Store answers POST /posts.
// PHP: $title = $request->input('title');
func Store(r *web.Request) *web.Response {
	title := r.FormValue("title")
	if title == "" {
		return web.Invalid("title", "The title field is required.")
	}

	return web.Created(map[string]string{"title": title})
}

// Index answers GET /posts.
// PHP: $page = $request->integer('page', 1);
func Index(r *web.Request) *web.Response {
	page, err := strconv.Atoi(r.FormValue("page"))
	if err != nil {
		page = 1
	}

	return web.JSON(map[string]int{"page": page})
}
```

## Correct

```go
package posts

import (
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"
)

type StorePost struct {
	Title string `json:"title"`
}

func (f *StorePost) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Title, rule.Required, rule.Max(255)),
	)
}

// Store answers POST /posts. r.Validate reads JSON, form and multipart bodies.
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[StorePost]()
	if err != nil {
		return web.Fail(err)
	}

	return web.Created(map[string]string{"title": form.Title})
}

type PostFilters struct {
	Page int `json:"page"`
}

func (f *PostFilters) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Page, rule.Min(1)),
	)
}

// Index answers GET /posts. r.QueryInto reads only the query string.
func Index(r *web.Request) *web.Response {
	filters := PostFilters{Page: 1}
	if err := r.QueryInto(&filters); err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]int{"page": filters.Page})
}
```

Reference: `<docs>/requests.md` (Retrieving input, Query string input, The raw body and JSON, Old input, Cookies) · `<docs>/handlers.md` (Reading the request) · `<docs>/middleware.md` (Laravel's default middleware) · Internal: `http-form-requests`, `http-middleware-session`

---

## Return Every Abort, and Keep the JSON Shape API Clients Read

**Impact: HIGH (Stops a 403 check that lets the request carry on, and API responses that change shape or expose columns)**

## In Laravel PHP

```php
public function destroy(Request $request, Post $post): Response
{
    abort_if($post->user_id !== $request->user()->id, 403);

    $post->delete();

    return response()->noContent();
}

public function show(Post $post): PostResource
{
    Gate::authorize('view', $post);

    return new PostResource($post); // {"data": {"id": 1, "title": "..."}}
}
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `return 'text'` | `web.Text(...)` |
| `response()->json($data)`, returning an array or a model | `web.JSON(v)` |
| `response()->json($x, 201)`, `response()->noContent()` | `web.Created(v)`, `web.NoContent()` |
| `->header()`, a status code | `.WithHeader(key, value)`, `.WithStatus(code)` |
| `view('about', [...])` | `web.View("about", data)` |
| `redirect('/x')`, `back()`, `to_route()` | `web.Redirect`, `web.Back`, `web.RedirectRoute` |
| `->with()`, `->withErrors()`, `->withInput()` | `.With(...)`, `.WithErrors(...)`, `.WithInput()` |
| `redirect()->intended()` | `auth.RedirectIntended(path)`, `auth.RedirectIntendedRoute(name)` |
| `abort(403)`, `abort(409, 'msg')` | `return web.Abort(http.StatusForbidden)`, `return web.Abortf(http.StatusConflict, "...")` |
| `abort` in a service class | `return web.Errorf(status, ...)`; the handler passes it to `web.Fail` |
| Exception with a `render()` method | an error type with `Respond(r *web.Request) *web.Response` |
| `report($e)` and carry on | `r.Report(err)` |
| `->withExceptions(...)` in `bootstrap/app.php` | `Errors: web.Errors{...}` in `bootstrap/app.go` |
| `ValidationException::withMessages([...])` | `web.Invalid(field, message)` |
| `resources/views/errors/404.blade.php` | `resources/views/errors/404.html` |
| `Route::fallback(...)` | `route.Fallback(...)`, for `GET` and `HEAD` only; `/api` needs none when the app registers API routes, as new apps do |
| `JsonResource` | a struct with `json` tags passed to `web.JSON` |

- **No exceptions**: `abort()` throws, so nothing after it runs. In Go, "`web.Abort` and `web.Abortf` return a response, so only a handler or a middleware can return them." A bare `web.Abort(...)` statement builds the response and drops it, and the handler carries on. It compiles and `go vet` passes. The same goes for a `web.Fail(err)` without `return`
- **Code below the handler returns an error**: "Code below the handler returns an `error` instead." Use `web.Errorf` there, as a service class used `abort`
- **No resource wrapping**: by default, `JsonResource` wraps the outermost record in `data`, unless the PHP app called `JsonResource::withoutWrapping()`. `web.JSON(post)` sends the model's fields at the top level, every one without `json:"-"`, including columns such as `user_id`. To keep existing API clients working, build the shape the PHP app actually sent as a struct: with `data` as below, or without it if wrapping was turned off
- **Unknown paths**: "A fallback handles `GET` and `HEAD` requests." Any other method to a path with no route gets a `404` without running the fallback or the `web` middleware. When the app registers API routes, as new apps do, "You don't need to write an API fallback yourself: Laravel already answers unknown paths under `/api` with a JSON `404`." A route that exists but not for the request's method answers `405`; an unmatched `OPTIONS` request gets `200` with an `Allow` header (`http-routes-and-handlers`)
- **Tested on go.laravel.com v0.7.0**: another user's `DELETE` on the Incorrect handler answered `204` and the post was deleted; the Correct handler answered `403` and the post stayed. `web.JSON(post)` had `id` and `user_id` at the top level and no `data`; the Correct `Show` had `data.id` and no `data.user_id`, and answered `404` for a draft to a guest and to another user, and `200` to its author. A cross-site `POST` to an unknown web path answered `404` without an `X-CSRF-Error` header; `GET /api/no-such-thing` answered `404` with a JSON body (with and without `Accept: application/json`), and a `POST` to a `GET`-only `/api` route answered `405` with `{"message":"Method Not Allowed"}`

## Incorrect

```go
package posts

import (
	"net/http"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
	"app/policies"
)

// Destroy answers DELETE /posts/{post}.
// PHP: abort_if($post->user_id !== $request->user()->id, 403);
func Destroy(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if post.UserID != models.CurrentUser(r).ID {
		web.Abort(http.StatusForbidden) // builds a response and throws it away
	}

	if err := model.Delete(r, &post); err != nil {
		web.Fail(err)
	}

	return web.NoContent()
}

// Show answers GET /posts/{post}.
// PHP: return new PostResource($post);
func Show(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Authorize(r, policies.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	return web.JSON(post)
}
```

## Correct

```go
package posts

import (
	"net/http"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
	"app/policies"
)

// Destroy answers DELETE /posts/{post}.
func Destroy(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if post.UserID != models.CurrentUser(r).ID {
		return web.Abort(http.StatusForbidden)
	}

	if err := model.Delete(r, &post); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

// PostResource is what PostResource::toArray() returned.
type PostResource struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}

// Show answers GET /posts/{post} with the shape that API clients of the PHP
// app already read: the resource wrapped in "data".
func Show(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Authorize(r, policies.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]PostResource{
		"data": {ID: post.ID, Title: post.Title},
	})
}
```

`Destroy` sits behind `auth.Authenticate{}` in `routes/web.go`, so `models.CurrentUser(r)` is never nil there; `Show` is public.

Reference: `<docs>/errors.md` (HTTP errors, Errors that build their own response, Reporting and carrying on, Customizing the error handler, Error pages) · `<docs>/routing.md` (Fallback routes) · `<docs>/responses.md` (Text and JSON, Created and no content, Redirects, Redirecting with flashed session data, Redirecting to the intended page) · Internal: `auth-policies`, `http-routes-and-handlers`

---

## Port Middleware as Values, and Read the Session With Value[T]

**Impact: HIGH (Stops session values that silently reset because a type assertion fails, and middleware registered by alias strings that do not exist)**

## In Laravel PHP

```php
// bootstrap/app.php
->withMiddleware(function (Middleware $middleware) {
    $middleware->alias(['subscribed' => EnsureUserIsSubscribed::class]);
    $middleware->validateCsrfTokens(except: ['stripe/*']);
})

// routes/web.php
Route::get('/billing', BillingController::class)->middleware('subscribed');

// A controller: an int stored in the session comes back as an int
public function show(): array
{
    $visits = session('visits', 0) + 1;
    session(['visits' => $visits]);

    return ['visits' => $visits];
}
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `handle($request, Closure $next)` | `Handle(r *web.Request, next web.Next) *web.Response`, or `web.MiddlewareFunc(fn)` |
| Code after `$next($request)` | code after `next(r)` |
| `terminate()` | `r.AfterResponse(func() {...})`, which runs once the response has been sent |
| `app()->terminating(fn)` | `laravel.OnFinish(ctx, fn)`, which also runs in commands and jobs, but for a request runs before the response is sent |
| `$middleware->append(...)` | `m.Global.Append(...)` in `bootstrap/app.go` |
| `$middleware->web(append: ...)`, `->api(...)` | `m.Web.Append(...)`, `m.API.Append(...)` |
| `$middleware->alias([...])`, `->middleware('subscribed')` | no aliases: `route.Middleware(billing.Subscribed{})` |
| Middleware parameters `role:admin` | fields on the middleware struct |
| `->withoutMiddleware(...)` | `.Without(...)` |
| `validateCsrfTokens(except: [...])` | `m.Replace(middleware.ValidateCSRFToken{Except: ...})` |
| `@csrf` | `{{csrfField}}` |
| `TokenMismatchException`, the `419` "Page Expired" response | a `403` with an `X-CSRF-Error: token-mismatch` header; match `middleware.ErrCSRFTokenMismatch` with `errors.Is` |
| `session('k')`, `session('k', $default)`, `session(['k' => $v])` | `r.Session().Value[T]("k")`, `r.Session().ValueOr("k", def)`, `r.Session().Put("k", v)` |
| `->pull()`, `->forget()`, `->flush()`, `->has()` | `Pull[T]`, `Forget`, `Flush`, `Has` |
| `->flash()`, `->reflash()`, `->keep()`, `->now()` | `Flash`, `Reflash`, `Keep`, `Now` |
| `->regenerate()`, `->invalidate()` | `Regenerate()`, `Invalidate()` |
| `cookie('theme', 'dark', $minutes)` | `cookie.New("theme", "dark", 30*24*time.Hour)` |

- **Middleware are values**: there are no alias strings to register. You pass the middleware value itself, and settings become struct fields, so a typo is a compile error rather than a missing alias
- **The session holds JSON**: PHP sessions keep PHP types. Here "The session stores its data as JSON." `Value[T]` converts to the type you name. `ValueOr` returns its default when the value is missing, as `session('visits', 0)` does, and takes its type from that default. `Get` returns what JSON decoded: "A number you stored as an `int` comes back from `Get` as a `float64`, and a struct comes back as a `map[string]any`". A type assertion such as `.(int)` then fails, and with the `, ok` form ignored it reads as zero every time
- **Flash data needs a session**: `With`, `WithError`, `WithErrors` and `WithInput` on a redirect write to the session. By default only the `web` group runs `StartSession`; the `api` group is empty. On a route without a session, `With` logs a warning and drops the value instead of failing
- **A CSRF failure is a `403`, not a `419`**: "If the token is missing or doesn't match, the middleware rejects the request with a `403` response carrying an `X-CSRF-Error: token-mismatch` header." Frontend code that checked for status `419` checks that header instead. An Inertia app that sent `419`s back to the form matches `middleware.ErrCSRFTokenMismatch` with `errors.Is` in `Errors.Render`, so other `403` responses, such as authorization denials, still render as usual
- **Cleanup after the response**: "Register the cleanup with `r.AfterResponse`, and Laravel runs it once the response has been flushed". `laravel.OnFinish` callbacks run in registration order, "even if the handler returns an error", and "For HTTP requests, finish callbacks run before the response is sent"
- **Tested on go.laravel.com v0.7.0**: three requests from one browser to the Incorrect handler returned visits `[1 1 1]`; the Correct handler returned `[1 2 3]`. A cross-site `POST` without a token to a `web` route answered `403` with `X-CSRF-Error: token-mismatch` and the error `middleware.ErrCSRFTokenMismatch`, as a form (the test also matched the error), and as JSON (status and header checked); the same `POST` with the test client's default `Sec-Fetch-Site: same-origin` answered `204`. With an `Errors.Render` that matched the error with `errors.Is`, the cross-site `POST` with `X-Inertia` answered `303`, and without it still `403`. In one handler that registered both, the `laravel.OnFinish` callback ran after the handler returned and before the `r.AfterResponse` one

## Incorrect

```go
package visits

import "go.laravel.com/web"

// Show answers GET /visits.
// PHP: $visits = session('visits', 0) + 1; session(['visits' => $visits]);
func Show(r *web.Request) *web.Response {
	visits, _ := r.Session().Get("visits").(int)
	visits++
	r.Session().Put("visits", visits)

	return web.JSON(map[string]int{"visits": visits})
}
```

## Correct

```go
package visits

import "go.laravel.com/web"

// Show answers GET /visits.
func Show(r *web.Request) *web.Response {
	visits := r.Session().ValueOr("visits", 0) + 1
	r.Session().Put("visits", visits)

	return web.JSON(map[string]int{"visits": visits})
}
```

Reference: `<docs>/context.md` (Finish callbacks, Running work after the response) · `<docs>/middleware.md` (Defining middleware, Registering middleware, Assigning middleware to routes, Middleware with settings, Excluding middleware) · `<docs>/session.md` (Retrieving data, Storing data, Flash data) · `<docs>/csrf.md` (How Laravel protects your application, Excluding URIs from protection) · `<docs>/inertia.md` (Expired pages) · `<docs>/cookies.md` (Sending cookies) · `<docs>/responses.md` (Redirecting with flashed session data) · Internal: `http-input`, `auth-login-and-guards`

---

## Port Logins to One Session Guard, and Pass the User Where There Is No Request

**Impact: HIGH (Stops commands, jobs and scheduled tasks that panic on auth()->user(), logins ported to an API that has no session, and login throttles counted twice or per path)**

## In Laravel PHP

```php
// Called from a controller and from an Artisan command
class PublishPost
{
    public function handle(Post $post): void
    {
        Log::info('Post published.', ['by' => auth()->user()?->id]); // null in the command

        $post->update(['published' => true]);
    }
}

// LoginController; Breeze's LoginRequest allows 5 failed attempts per email and IP
public function store(LoginRequest $request): RedirectResponse
{
    $request->ensureIsNotRateLimited();

    if (! Auth::attempt($request->only('email', 'password'), $request->boolean('remember'))) {
        RateLimiter::hit($request->throttleKey());

        throw ValidationException::withMessages(['email' => __('auth.failed')]);
    }

    RateLimiter::clear($request->throttleKey());
    $request->session()->regenerate();

    return redirect()->intended(route('dashboard'));
}
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| Guards and providers in `config/auth.php` | `auth.Session[models.User]{}` in the `web` group; one user type per app |
| `User extends Authenticatable` | `models.User` with `AuthIdentifier`, `AuthPassword` and `AuthRememberToken` methods (`auth.Authenticatable`) |
| A custom user provider | a type embedding `auth.ModelUsers[models.User]`; one written from scratch also needs `FindByEmail`, which password resets call |
| `Auth::attempt($credentials, $remember)` (returns a bool) | `auth.Attempt(r, email, password, remember)` (returns an error) |
| Breeze's `ensureIsNotRateLimited()`, `RateLimiter::hit` and `::clear` around `Auth::attempt` | nothing: `auth.Attempt` and `auth.Validate` throttle the login themselves; `auth.AttemptThrottled(..., rate.PerMinute(n))` only to change the limit |
| `$request->session()->regenerate()` after login | done by `Attempt` |
| `Auth::login($user, $remember)` | `auth.Login(r, &user, remember)`, or `auth.LoginWithTwoFactor` when the user may have two-factor authentication (`auth-two-factor-and-confirmation`) |
| `Auth::logout()`, `invalidate()`, `regenerateToken()` | `auth.Logout(r)`, or `auth.LogoutCurrentDevice(r)` to keep the user's remember cookies on other devices |
| the remember cookie's lifetime (`'remember'` minutes on the guard in `config/auth.php`) | `auth.Session[models.User]{RememberFor: 30 * 24 * time.Hour}` |
| `Auth::user()`, `$request->user()` | `r.User[models.User]()` in a handler, `models.CurrentUser(ctx)` below it |
| `Auth::check()`, `Auth::id()` | `auth.Check(ctx)`, `auth.ID(ctx)` (a string) |
| `auth` and `guest` middleware | `auth.Authenticate{}`, `auth.RedirectIfAuthenticated{}` |
| `auth:sanctum` on a route that both token clients and the SPA call | `auth.Authenticate{}` in `routes/api.go`, with `m.Tokens` and `m.StatefulAPI` (`auth-api-tokens`) |
| `redirect()->intended(route('dashboard'))` | `auth.RedirectIntendedRoute("dashboard")` |
| `Illuminate\Auth\Events\Login`, `Failed`, `Lockout`, `Logout`, `PasswordReset` | `auth.LoggedIn[models.User]`, `auth.LoginFailed[models.User]`, `auth.LoginThrottled`, `auth.LoggedOut[models.User]`, `auth.PasswordReset[models.User]`, listed in `listeners.All` |
| `Auth::setUser($user)` in a job | `auth.WithUser(ctx, &user)` |

- **One guard**: "An application has one `auth.Session` middleware, for one user type." An `admin` guard on its own table has no equivalent; "For roles such as administrators, store the role on your `User` model and check it in an ability." API tokens are built in (`auth-api-tokens`), and a request guard of your own covers other credentials
- **The user type implements `auth.Authenticatable`**: the docs describe the user as a model that implements `auth.Authenticatable`, whose methods return the user's ID, the password's hash and the remember token. The starter's `models.User` has them; a user type written by hand during the port needs them too. "Keep the value receivers. A pointer receiver doesn't satisfy the interface." Without them the build fails where the type is passed to `auth.Session`, `auth.Via` or `ActingAs`
- **No user is a panic, not null**: in PHP, `auth()->user()` is `null` in an Artisan command or a queued job. In Go, "A queued job, a command, and a scheduled task have no logged-in user, so `auth.User` panics there." `models.CurrentUser` wraps `auth.User`, so a nil check after it never runs. `r.User` panics the same way on a route with no session and no guard. Pass the user as an argument, or attach one with `auth.WithUser`
- **`Attempt` returns an error**: "When the email or password is wrong, `Attempt` returns a validation error." Pass it to `web.Fail`; there is no `ValidationException` to throw. For a user with two-factor authentication it returns `auth.ErrTwoFactorRequired` and keeps them a guest (`auth-two-factor-and-confirmation`)
- **Logins need a session**: "When a custom guard authenticates a stateless request, `Login`, `Attempt`, `Logout`, `LogoutCurrentDevice`, and `UpdatePassword` return an error." The same holds on a `web` route: when a request guard finds the user, these calls fail with an error such as `auth: Logout needs a session, but this request uses a request guard or auth.WithUser instead of auth.Session` even though `auth.Session` ran, and `.OrSession()` uses the session only when no request guard found a user
- **The login is throttled for you**: since v0.6.0, "`auth.Attempt` and `auth.Validate` allow five attempts per minute for each login from the same client network". Drop Breeze's `RateLimiter` calls: the upgrade guide says "If you count attempts yourself with `rate.Attempt`, remove that code." It differs from Breeze in four ways. "Laravel counts each attempt before checking the password and clears the count when the password matches", where Breeze counted only failures, so concurrent requests cannot slip past the limit. The limit is a token bucket, not Breeze's 60-second window that starts at the first failure: "a client may use its whole allowance in a burst, and then gets attempts back steadily over time", so one more attempt comes back every 12 seconds. Breeze keyed the count on the email and the full IP address, while "Laravel counts attempts by IPv4 address or IPv6 `/64` network". And Breeze's lockout was a `422` validation error, where "JSON clients receive the same message with a `429` status", so an API client that looked for `422` needs to handle `429`. Like Breeze's key, "The limit ignores case, accents, and surrounding whitespace in the email address or username"
- **`AttemptThrottled` changes the limit, and each limit has its own count**: "To change the limit on your login form, call `auth.AttemptThrottled`". A source comment adds "Different limits count attempts separately", so a web login with `rate.PerMinute(3)` and a mobile token login through `auth.Validate` (five) give a guesser eight attempts a minute for one account. Use one limit for every path that checks a password
- **Auth events are typed and listed**: Breeze's `Login`, `Failed` and `Lockout` listeners become listeners for `auth.LoggedIn[models.User]`, `auth.LoginFailed[models.User]` and `auth.LoginThrottled` in `listeners.All`. "Laravel reports listener errors without interrupting authentication". `Registered` is the exception: "Your application decides when a user has registered", so your sign-up handler dispatches it
- **Tested on go.laravel.com v0.7.0**: both versions published from a handler for the post's author; the Correct handler answered `403` to another user and left the post unpublished. From a command, the Incorrect version failed with an error containing "panic: auth: ctx has no authentication for models.User" and "a queued job, a command, and a scheduled task have no logged-in user, so pass one with auth.WithUser(ctx, &user)"; the Correct version succeeded and set `published` to true. `r.User` on an `api` route with no guard answered `500` with an error containing "panic: web: GET /api/feed has no authentication for models.User". The login handler logged in a user stored as `Mixed.Case@Example.com` who typed that exact spelling. After 5 wrong passwords sent as JSON, 3 of them with the email in capitals, a sixth attempt with the right password answered `429` with "Too many login attempts. Please try again in 12 seconds." on `email` and left the client a guest; 11 seconds later the right password was still refused, and 13 seconds after the sixth attempt it logged in. A form post over the limit was redirected back with an error on `email`. After 5 wrong passwords from `2001:db8:1:2::10`, the right password from `2001:db8:1:2:ffff::99` (the same `/64`) got `429` and stayed a guest, and from `2001:db8:1:3::10` logged in; after 5 from `203.0.113.10`, that address was refused and `203.0.113.11` logged in. Listeners recorded `LoggedIn` for a good login, `LoginFailed` for each of 5 wrong passwords, and `LoginThrottled` for each refused attempt. With one route calling `auth.AttemptThrottled` with `rate.PerMinute(3)` and another calling `auth.Validate`, 20 wrong passwords for one account, alternating between them, reached the password check 8 times. On a `web` route behind `auth.Via(...).OrSession()`, `auth.Logout` returned that error for a token request and succeeded for a session. A checked `remember` box set a remember cookie. The `RememberFor`, `LogoutCurrentDevice`, `.Or`, `.Optional`, `LoggedOut` and `PasswordReset` rows rest on the docs. A user type with `ID`, `Password` and `RememberToken` fields but no methods, and one with the three methods on pointer receivers, each failed `go vet` where it was passed to `auth.Session` (`User does not satisfy auth.Authenticatable`, with `missing method AuthIdentifier` and `method AuthIdentifier has pointer receiver`)

## Incorrect

`Publish` reads the logged-in user from the context, as the PHP class read `auth()->user()`:

```go
package publishing

import (
	"context"
	"log/slog"

	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

// Publish is called from a handler and from a console command.
// PHP: Log::info('Post published.', ['by' => auth()->user()?->id]);
func Publish(ctx context.Context, post *models.Post) error {
	var by int64
	if user := models.CurrentUser(ctx); user != nil { // panics in a command
		by = user.ID
	}
	slog.InfoContext(ctx, "Post published.", "post", post.ID, "by", by)

	return model.Update(ctx, post, db.Values{"published": true})
}
```

## Correct

`Publish` takes the user it acts for; a command passes `nil`:

```go
package publishing

import (
	"context"
	"log/slog"

	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

// Publish takes the user it acts for, or nil when no one is logged in, such
// as from a console command.
func Publish(ctx context.Context, by *models.User, post *models.Post) error {
	var byID int64
	if by != nil {
		byID = by.ID
	}
	slog.InfoContext(ctx, "Post published.", "post", post.ID, "by", byID)

	return model.Update(ctx, post, db.Values{"published": true})
}
```

The handler checks that the user may change the post, then passes `models.CurrentUser(r)`:

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
	"app/policies"
	publishing "app/publishing/good"
)

// Publish answers POST /posts/{post}/publish.
func Publish(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Authorize(r, policies.UpdatePost(&post)); err != nil {
		return web.Fail(err)
	}

	if err := publishing.Publish(r, models.CurrentUser(r), &post); err != nil {
		return web.Fail(err)
	}

	return web.JSON(post)
}
```

A login handler. Breeze's `RateLimiter` calls have no counterpart, because `auth.Attempt` counts the attempts:

```go
package login

import (
	"go.laravel.com/auth"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type Login struct {
	Email    string `json:"email"`
	Password string `json:"password"`
	Remember bool   `json:"remember"`
}

func (f *Login) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Email, rule.Required, rule.Email),
		rule.Field(&f.Password, rule.Required),
	)
}

// Store answers POST /login. auth.Attempt allows 5 attempts a minute for each
// email address and IPv4 address or IPv6 /64 network, then one more every 12
// seconds, and answers a JSON client that is over the limit with a 429.
// Breeze's LoginRequest counted only failures, in a 60-second window from the
// first one, for each email address and IP address.
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Login]()
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Attempt(r, form.Email, form.Password, form.Remember); err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]int64{"id": r.User[models.User]().ID})
}
```

Reference: `<docs>/authentication.md` (Your user type, The session middleware, Attempting a login, Throttling login attempts, Logging in a user you already have, Retrieving the logged-in user, Protecting routes, Logging out, Logging out the current device, Stateless authentication, Fallback guards, Events, Event payloads and listener behavior) · `<docs>/responses.md` (Redirecting to the intended page) · `<docs>/rate-limiting.md` (How requests are counted) · `<docs>/upgrade.md` (Behavioral changes and optional cleanups) · Internal: `auth-api-tokens`, `auth-two-factor-and-confirmation`, `auth-policies`, `async-jobs-and-queues`, `app-console-logging-time`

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

---

## Port Fortify's Two-Factor Login and password.confirm to the Built-In Flows

**Impact: HIGH (Stops custom logins that skip the second factor, users whose Fortify two-factor setup silently stops applying, and confirm-password routes open to unlimited guessing)**

## In Laravel PHP

```php
// app/Providers/FortifyServiceProvider.php: Fortify still asks for the code after this
Fortify::authenticateUsing(function (Request $request) {
    $user = User::where('email', $request->email)->first();

    if ($user && $user->suspended_at === null && Hash::check($request->password, $user->password)) {
        return $user;
    }
});

// app/Models/User.php: Fortify stores two_factor_secret, two_factor_recovery_codes
// and two_factor_confirmed_at on the users table
class User extends Authenticatable
{
    use TwoFactorAuthenticatable;
}

// routes/web.php
Route::get('/settings/security', [SecurityController::class, 'show'])
    ->middleware(['auth', 'password.confirm']);
```

## What Changes

| Laravel PHP (Fortify) | Laravel for Go |
|---|---|
| `TwoFactorAuthenticatable`, the `two_factor_secret`, `two_factor_recovery_codes` and `two_factor_confirmed_at` columns | one nullable `two_factor` text column, a `TwoFactor *crypt.Encrypted[auth.TwoFactorCredentials]` field tagged `json:"-"`, and `TwoFactorAccount` and `TwoFactorCredentials` methods (value receivers) |
| Fortify's login pipeline sending enrolled users to `two-factor.login` | `auth.Attempt` returns `auth.ErrTwoFactorRequired`; `web.Fail` redirects to the route named `two-factor.challenge`, or answers JSON with `{"two_factor": true}` |
| `TwoFactorAuthenticatedSessionController` | a `GET` route named `two-factor.challenge` that checks `auth.ChallengedUser`, and a `POST` that calls `auth.CompleteTwoFactorChallenge` |
| `Fortify::authenticateUsing(...)` | `auth.Validate`, your own checks, then `auth.LoginWithTwoFactor` |
| `POST /user/two-factor-authentication`, `/user/confirmed-two-factor-authentication` | `auth.EnableTwoFactor`, `auth.ConfirmTwoFactor` |
| `/user/two-factor-qr-code`, `/user/two-factor-secret-key` | `auth.PendingTwoFactorSetup`, then `QRCodeSVG()` and `Secret()` |
| `POST /user/two-factor-recovery-codes`, `DELETE /user/two-factor-authentication` | `auth.RegenerateRecoveryCodes`, `auth.DisableTwoFactor` |
| The `password.confirm` middleware (`password_timeout`, three hours by default) | `auth.RequirePassword{}` (three hours), or `auth.RequirePassword{Within: 15 * time.Minute}` |
| `ConfirmablePasswordController`, `password.confirm` route name | a handler that calls `auth.ConfirmPassword`, on a route with the same name |
| `Auth::logoutOtherDevices($password)` | `auth.LogoutOtherDevices(r, password)` |

- **Built in since v0.6.0**: "Laravel generates the QR code users scan to pair their authenticator app and verifies both time-based and recovery codes. Your application provides a settings page where users manage their authenticator and a challenge page where they enter a code to finish logging in." Your login handler stays the same: "When a user has enabled two-factor authentication, `auth.Attempt` starts a pending challenge and returns `auth.ErrTwoFactorRequired` while keeping the user a guest until they enter a valid code"
- **A custom login skips the code unless you ask for it**: Fortify applied its two-factor step after `authenticateUsing`. In Go, "Calling `auth.Login` directly signs the user in immediately", so `auth.Validate` followed by `auth.Login` lets an enrolled user in with the password alone. Call `auth.LoginWithTwoFactor` instead, in a login of your own and after a password reset ("pass the user that `ResetPassword` returns to `auth.LoginWithTwoFactor`"). A mobile login that issues a token has no session, so it calls `auth.VerifyTwoFactor(r, user, form.Code)` before `auth.CreateToken`, as the API guide shows
- **Fortify's secrets do not carry over**: Go reads only its own `two_factor` column, in its own format, and the docs have no import from Fortify's columns. A user who confirmed two-factor authentication in the PHP app has `auth.HasTwoFactor` false in Go and signs in with the password alone. Before the switch, list them (`two_factor_confirmed_at` is not null), tell them, and ask them to set it up again; decide what to do for accounts that must not be reachable with a password alone until they have
- **The user type needs a challenge page**: once `models.User` implements `auth.TwoFactorAuthenticatable`, an app without a route named `two-factor.challenge` does not start. Codes have their own limit: "Laravel limits each account to five code attempts per minute, even if the user starts a new login", and "Each code may only be used once"
- **A pending challenge is not a failure**: "If your handler inspects non-nil errors to log or count failed sign-ins, check `errors.Is(err, auth.ErrTwoFactorRequired)` so a pending challenge isn't treated as a failed login"
- **`RequirePassword` is `password.confirm`**: "If a signed-in user hasn't confirmed their password in the last three hours, Laravel redirects them to the route named `password.confirm`. Requests expecting JSON receive a `423` response instead." Keep the confirmation form outside the protected group. `auth.ConfirmPassword` does not count wrong passwords, so throttle its `POST` route, as the docs do with `middleware.ThrottlePerMinute(5)`. In tests, `client.ActingAs(&user).PasswordConfirmed()` skips the form
- **Protect the two-factor settings**: the docs suggest `auth.RequirePassword` on the settings routes, because a stolen session could otherwise turn off two-factor authentication or read the recovery codes
- **Tested on go.laravel.com v0.7.0**: for a user with two-factor authentication, the Incorrect login redirected to `/dashboard` and the session was signed in with the password alone. With the Correct login, a form post redirected to `/two-factor-challenge` and the session stayed a guest, a JSON post got exactly `{"two_factor": true}`, a wrong code got `422` with "The provided two-factor authentication code was invalid." and a right code signed the user in; a user without two-factor authentication was signed in at once, and a suspended user got `422` with "These credentials do not match our records." and stayed a guest. With `models.User` implementing `auth.TwoFactorAuthenticatable` and no route named `two-factor.challenge`, the app did not start, with an error saying Laravel "needs a route named" `two-factor.challenge` "to show the two-factor challenge form". Behind `RequirePassword`, a guest got `401`, a JSON `DELETE /settings/two-factor` got `423` and left two-factor authentication on, and after `PasswordConfirmed()` it turned it off. Without the throttle, 20 wrong passwords to `auth.ConfirmPassword` each got `422` and the right one then confirmed; with `middleware.ThrottlePerMinute(5)`, the sixth attempt got `429` even with the right password. The Fortify rows (no import of Fortify's columns, the QR code and recovery code calls) rest on the docs

## Incorrect

```go
package login

import (
	"go.laravel.com/auth"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type Login struct {
	Email    string `json:"email" transform:"lowercase"`
	Password string `json:"password"`
	Remember bool   `json:"remember"`
}

func (f *Login) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Email, rule.Required, rule.Email),
		rule.Field(&f.Password, rule.Required),
	)
}

// Store ports Fortify::authenticateUsing, which refused suspended users.
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Login]()
	if err != nil {
		return web.Fail(err)
	}

	user, err := auth.Validate[models.User](r, form.Email, form.Password)
	if err != nil {
		return web.Fail(err)
	}
	if user == nil || user.SuspendedAt != nil {
		return web.Invalid("email", "These credentials do not match our records.")
	}

	// ❌ Signs the user in at once: Fortify asked for the code here, Go does not
	if err := auth.Login(r, user, form.Remember); err != nil {
		return web.Fail(err)
	}

	return auth.RedirectIntended("/dashboard")
}
```

## Correct

```go
package login

import (
	"go.laravel.com/auth"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type Login struct {
	Email    string `json:"email" transform:"lowercase"`
	Password string `json:"password"`
	Remember bool   `json:"remember"`
}

func (f *Login) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Email, rule.Required, rule.Email),
		rule.Field(&f.Password, rule.Required),
	)
}

// Store ports Fortify::authenticateUsing, which refused suspended users.
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Login]()
	if err != nil {
		return web.Fail(err)
	}

	user, err := auth.Validate[models.User](r, form.Email, form.Password)
	if err != nil {
		return web.Fail(err)
	}
	if user == nil || user.SuspendedAt != nil {
		return web.Invalid("email", "These credentials do not match our records.")
	}

	// ✅ Signs in a user without two-factor authentication; asks everyone else for a code
	if err := auth.LoginWithTwoFactor(r, user, form.Remember); err != nil {
		return web.Fail(err)
	}

	return auth.RedirectIntended("/dashboard")
}
```

The routes, in `routes/web.go`:

```go
package security

import (
	"go.laravel.com/auth"
	"go.laravel.com/inertia"
	"go.laravel.com/middleware"
	"go.laravel.com/routing"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

func Routes(route *routing.Router) {
	// Fortify's two-factor.login page, under the name Laravel for Go redirects to
	route.Middleware(auth.RedirectIfAuthenticated{}).Group(func(route *routing.Router) {
		route.Get("/two-factor-challenge", ShowChallenge).Name("two-factor.challenge")
		route.Post("/two-factor-challenge", Challenge)
	})

	// password.confirm: outside the protected group, and throttled, since
	// auth.ConfirmPassword does not count wrong passwords
	route.Middleware(auth.Authenticate{}).Group(func(route *routing.Router) {
		route.Get("/confirm-password", ShowConfirm).Name("password.confirm")
		route.Post("/confirm-password", Confirm).Middleware(middleware.ThrottlePerMinute(5))
	})

	// Fortify's /user/two-factor-* routes, behind RequirePassword as password.confirm was
	route.Middleware(auth.RequirePassword{}).Group(func(route *routing.Router) {
		route.Post("/settings/two-factor", Enable)
		route.Post("/settings/two-factor/confirm", ConfirmSetup)
		route.Delete("/settings/two-factor", Disable)
	})
}

type Code struct {
	Code string `json:"code"`
}

func (f *Code) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Code, rule.Required))
}

func ShowChallenge(r *web.Request) *web.Response {
	user, err := auth.ChallengedUser[models.User](r)
	if err != nil {
		return web.Fail(err)
	}
	if user == nil {
		return web.RedirectRoute("login")
	}

	return inertia.Render("Auth/TwoFactorChallenge", inertia.Props{})
}

func Challenge(r *web.Request) *web.Response {
	form, err := r.Validate[Code]()
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.CompleteTwoFactorChallenge(r, form.Code); err != nil {
		return web.Fail(err)
	}

	return auth.RedirectIntended("/dashboard")
}

func ShowConfirm(r *web.Request) *web.Response {
	return inertia.Render("Auth/ConfirmPassword", inertia.Props{})
}

type ConfirmPassword struct {
	Password string `json:"password"`
}

func (ConfirmPassword) Authorize(r *web.Request) error {
	return auth.Authenticated(r)
}

func (f *ConfirmPassword) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Password, rule.Required))
}

func Confirm(r *web.Request) *web.Response {
	form, err := r.Validate[ConfirmPassword]()
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.ConfirmPassword(r, form.Password); err != nil {
		return web.Fail(err)
	}

	return auth.RedirectIntended("/dashboard")
}

func Enable(r *web.Request) *web.Response {
	if err := auth.EnableTwoFactor(r); err != nil {
		return web.Fail(err)
	}

	return web.Back()
}

func ConfirmSetup(r *web.Request) *web.Response {
	form, err := r.Validate[Code]()
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.ConfirmTwoFactor(r, form.Code); err != nil {
		return web.Fail(err)
	}

	return web.Back()
}

func Disable(r *web.Request) *web.Response {
	if err := auth.DisableTwoFactor(r); err != nil {
		return web.Fail(err)
	}

	return web.Back()
}
```

Reference: `<docs>/two-factor-authentication.md` (Introduction, Setting up, Challenging users at login, Managing two-factor authentication, Testing) · `<docs>/authentication.md` (Naming pages, Handling a failed login yourself, Password confirmation, Logging out other devices) · `<docs>/passwords.md` (Logging the user in after a reset) · `<docs>/api-authentication.md` (Authenticating mobile apps) · Internal: `auth-login-and-guards`, `auth-api-tokens`, `auth-passwords-verification`, `data-models`

---

## Port Policies to Ability Functions, and Return Every Denial

**Impact: CRITICAL (Stops another user's record being changed because an authorization check was called but its result dropped)**

## In Laravel PHP

```php
class PostPolicy
{
    public function update(User $user, Post $post): bool
    {
        return $user->id === $post->user_id;
    }
}

// PostController: authorize() throws, so a denied user never reaches the update
public function update(UpdatePostRequest $request, Post $post): Post
{
    Gate::authorize('update', $post);

    $post->update($request->validated());

    return $post;
}
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `PostPolicy::update(User $user, Post $post): bool` | `func UpdatePost(post *models.Post) auth.Ability[models.User]` in a `policies` package |
| Policy registration or discovery | none: import `policies` and call the function |
| `Gate::define('view-admin', ...)` | an ability function that takes no record |
| `Response::deny('msg')`, `denyAsNotFound()`, `denyWithStatus(...)` | `auth.Deny(msg)`, `auth.DenyAsNotFound()`, `auth.DenyWithStatus(code)` |
| `?User $user` for guests | `auth.GuestAbility[models.User]`, which receives `nil` for a guest |
| `Gate::before` for administrators | a wrapper such as `orAdmin(ability)` around each ability |
| `Gate::authorize('update', $post)`, `$this->authorize(...)` | `if err := auth.Authorize(r, policies.UpdatePost(&post)); err != nil { return web.Fail(err) }` |
| `Gate::allows(...)`, `$user->can(...)` | `ok, err := auth.Can(r, policies.UpdatePost(&post))` |
| `Gate::forUser($user)->allows(...)` | `auth.Allows(r, &user, ...)`, `auth.AuthorizeFor(r, &user, ...)` |
| FormRequest `authorize()` | a form `Authorize` method returning `auth.Authorize(...)` |
| `@can('update', $post)` | `{{if can (updatePost .Post)}}`, with the policy added to `ViewFuncs` |

- **No exceptions**: `Gate::authorize` throws `AuthorizationException`. "`auth.Authorize` returns `nil` when the user may act and the denial otherwise", and nothing happens unless you return it. Called as a statement, it compiles, passes `go vet`, and enforces nothing
- **Nothing to register**: "There's nothing to register: you import the `policies` package wherever you check an ability." A policy class becomes a file of functions, one per ability
- **No `can:` route middleware**: there is no `can:update,post` middleware and no `authorizeResource()`. Check in the handler, or in the form's `Authorize`, as `http-form-requests` shows
- **No global `Gate::before`**: wrap each ability. "Because Laravel denies guests before an `auth.Ability` runs, `orAdmin` never receives a `nil` user." A `GuestAbility` needs its own wrapper that checks for `nil`
- **Public pages need a guest ability**: an `auth.Ability` denies guests before it runs, so a page that guests may see checks an `auth.GuestAbility` such as `ViewPost` below. It returns `auth.DenyAsNotFound()`, so a stranger gets a `404` for a draft, as a scoped PHP query would have
- **Tested on go.laravel.com v0.7.0**: another user's `PUT` to the Incorrect handler answered `200` and the title in the database became "Hijacked". The Correct handler answered `403` and the title stayed

## Incorrect

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
	"app/policies"
)

type UpdatePost struct {
	Title string `json:"title"`
}

func (f *UpdatePost) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Title, rule.Required, rule.Max(255)))
}

// Update answers PUT /posts/{post}.
// PHP: Gate::authorize('update', $post);
func Update(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	auth.Authorize(r, policies.UpdatePost(&post)) // the denial is dropped

	form, err := r.Validate[UpdatePost]()
	if err != nil {
		return web.Fail(err)
	}

	if err := model.Update(r, &post, db.Values{"title": form.Title}); err != nil {
		return web.Fail(err)
	}

	return web.JSON(post)
}
```

## Correct

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
	"app/policies"
)

type UpdatePost struct {
	Title string `json:"title"`
}

func (f *UpdatePost) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Title, rule.Required, rule.Max(255)))
}

// Update answers PUT /posts/{post}.
func Update(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Authorize(r, policies.UpdatePost(&post)); err != nil {
		return web.Fail(err)
	}

	form, err := r.Validate[UpdatePost]()
	if err != nil {
		return web.Fail(err)
	}

	if err := model.Update(r, &post, db.Values{"title": form.Title}); err != nil {
		return web.Fail(err)
	}

	return web.JSON(post)
}
```

The policy, in `policies/post.go`:

```go
package policies

import (
	"context"

	"go.laravel.com/auth"

	"app/models"
)

func UpdatePost(post *models.Post) auth.Ability[models.User] {
	return func(_ context.Context, user *models.User) error {
		return auth.Allow(user.ID == post.UserID)
	}
}

func DeletePost(post *models.Post) auth.Ability[models.User] {
	return func(_ context.Context, user *models.User) error {
		return auth.Allow(user.ID == post.UserID)
	}
}

// ViewPost lets anyone see a published post and only its author see a draft.
// Everyone else gets a 404, as if the draft did not exist.
func ViewPost(post *models.Post) auth.GuestAbility[models.User] {
	return func(_ context.Context, user *models.User) error {
		if post.Published || user != nil && user.ID == post.UserID {
			return nil
		}

		return auth.DenyAsNotFound()
	}
}
```

Reference: `<docs>/authorization.md` (Writing policies, Policy responses, Guests, Allowing administrators everything, Checking abilities, Authorizing a form, In views) · `<docs>/templates.md` (Users and abilities) · Internal: `http-form-requests`, `http-responses-errors`, `view-blade-to-templates`

---

## Change Passwords With auth.UpdatePassword, and Check Which Hashes Carry Over

**Impact: HIGH (Stops a password change that logs the user out of the device they are using, Argon2 users locked out after the switch, and reset or verification flows that never start)**

## In Laravel PHP

```php
// Breeze's PasswordController
public function update(Request $request): RedirectResponse
{
    $validated = $request->validateWithBag('updatePassword', [
        'current_password' => ['required', 'current_password'],
        'password' => ['required', Password::defaults(), 'confirmed'],
    ]);

    $request->user()->update(['password' => Hash::make($validated['password'])]);

    return back();
}
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `Hash::make`, `Hash::check`, `Hash::needsRehash` | `hash.Make(ctx, password)`, `hash.Check(password, hashed)`, `hash.NeedsRehash(ctx, hashed)` |
| `BCRYPT_ROUNDS` | `BCRYPT_ROUNDS` |
| `Password::defaults(fn () => Password::min(8)->mixedCase())` in a service provider | `Password: rule.Password.Min(8).MixedCase()` on `laravel.Options` |
| `Password::defaults()`, `confirmed` on a field | `rule.Password, hash.Password, rule.Confirmed` |
| `->letters()`, `->mixedCase()`, `->numbers()`, `->symbols()`, `->max()` | `Letters()`, `MixedCase()`, `Numbers()`, `Symbols()`, `Max(n)` |
| `->uncompromised()` | no equivalent: the port loses the check unless you write a rule of your own |
| `current_password` rule | `auth.CurrentPassword` (not throttled, as in Breeze's password form) |
| `$user->update(['password' => Hash::make(...)])` | `auth.UpdatePassword(r, form.Password)` |
| `Auth::logoutOtherDevices($password)` | `auth.LogoutOtherDevices(r, password)`, which checks the password and keeps the current session signed in |
| The `password.confirm` middleware | `auth.RequirePassword{}` (`auth-two-factor-and-confirmation`) |
| `Password::sendResetLink(...)` | `auth.SendResetLink[models.User](r, email)`; `models.User` needs a `MailAddress` method |
| `Password::reset(...)` | `auth.ResetPassword[models.User](r, email, token, password)`; a user provider written from scratch needs `FindByEmail` |
| The `password.reset` route with `{token}` | the same name and parameter |
| `User implements MustVerifyEmail` | `HasVerifiedEmail` and `EmailForVerification` methods on `models.User` (`auth.MustVerifyEmail`) |
| The `Registered` event sending the first link | call `auth.SendVerificationLink(r, &user)` after sign-up and return its error; `models.User` needs a `MailAddress` method |
| `PasswordReset`, `Verified` events | `auth.PasswordReset[models.User]`, `auth.EmailVerified[models.User]`, listened for in `listeners.All` |
| `verification.notice`, `verification.verify` | the same names; the verify handler calls `auth.VerifyEmail[models.User](r)` |
| `throttle:6,1` on the verify and resend routes | `middleware.ThrottlePerMinute(6).WithBucket("verification-verify")`, and a separate `WithBucket("verification-resend")` |
| `verified` middleware | `auth.RequireVerifiedEmail{}` after `auth.Authenticate{}` |
| `$user->hasVerifiedEmail()` | `user.HasVerifiedEmail()` |

- **Bcrypt hashes keep working, Argon2 hashes do not**: the `hash` package comment says `Make` produces `$2y$` bcrypt hashes and `Check` verifies `$2y$`, `$2a$` and `$2b$` hashes, which is what Laravel PHP stores with its default `bcrypt` driver. `auth.Attempt` rehashes a bcrypt password on login when its cost differs from `BCRYPT_ROUNDS`. If the PHP app used the `argon` or `argon2id` driver, `Check` returns false for those hashes, so those users cannot log in until they reset their password; check `config/hashing.php` and the stored prefixes before the switch
- **Port the password policy, not the number 8**: `rule.Password` is `Password::defaults()`: it requires 8 characters unless `laravel.Options.Password` sets the app's own rules. Copy what the PHP app passed to `Password::defaults(...)` there. `rule.Password` has no `Uncompromised` method, so if the PHP policy called `->uncompromised()`, the port stops rejecting leaked passwords unless you add your own rule for it
- **`LogoutOtherDevices` does not count wrong passwords**: like `auth.CurrentPassword` and `auth.ConfirmPassword`, it checks the password without the login limit, so put `middleware.ThrottlePerMinute` on its route. Like a password change, it leaves personal access tokens working
- **A password change logs out other devices**: changing a password logs the user out of every other session and remember-me cookie, including one an attacker is using, and this happens whenever the stored hash changes, even from a command. Writing the hash with `model.Update` logs out the current device too, because only `auth.UpdatePassword` gives the current session the new fingerprint
- **`hash.Password` is not `rule.Max(72)`**: bcrypt reads 72 bytes, and `hash.Password` counts bytes where `rule.Max` counts characters
- **Reset tokens live in the cache**: "Laravel keeps reset tokens in your default cache store." The Go side does not read the PHP `password_reset_tokens` table, so expect reset links the PHP app sent before the switch to stop working (inferred from where the tokens are kept, not tested). When no user has the email, `SendResetLink` sends nothing and returns `nil`
- **Verification goes through methods**: to port verification, implement `auth.MustVerifyEmail` (`HasVerifiedEmail` and `EmailForVerification`) on `models.User`, on top of `auth.Authenticatable`. The starter's `models.User` does not have these methods. `auth.VerifyEmail` accepts only a type with both, so without them the build fails. "`auth.RequireVerifiedEmail` is the exception: it checks for `auth.MustVerifyEmail` when a logged-in user reaches it, and panics if the type lacks it."
- **Links need `MailAddress`**: verification emails go "to the address that your `User` model's `MailAddress` method returns", and reset emails need the same method. The starter's `models.User` lacks it: without `func (u User) MailAddress() mail.Address`, calls to `auth.SendVerificationLink` and `auth.SendResetLink` do not compile. Both queue the email, so a queue worker sends it
- **No `Registered` listener sends the first verification link**: `auth.Registered[models.User]` exists, but "Your registration handler dispatches this event after creating an account", and nothing in the framework listens for it. Call `auth.SendVerificationLink` in the sign-up handler
- **Docs only, not tested**: the reset, verification-link and event mappings above come from the docs; the lab did not send a reset link or verify an email
- **Tested on go.laravel.com v0.7.0**: a user whose row held a `$2y$10$` hash made by PHP's `password_hash` logged in through `auth.Attempt`, and the stored hash became `$2y$04$` (the test's `BCRYPT_ROUNDS=4`). A user whose row held an `$argon2id$` hash of the same password, made by PHP's `password_hash`, got `422` with "These credentials do not match our records." on `email` and stayed a guest. After a password change from one of two logged-in browsers, the Incorrect handler left both with `401` on their next request; with the Correct handler the change answered `204`, the changing browser stayed logged in, and the other got `401`. With the two methods added to `models.User`, a JSON request from an unverified user to a route behind `auth.RequireVerifiedEmail{}` answered `403`, and from a verified user `204`. A user type without the two methods failed `go vet` at an `auth.VerifyEmail` call with `User does not satisfy auth.MustVerifyEmail`; one with them but no `MailAddress` failed at `auth.SendVerificationLink` and at `auth.SendResetLink` with `missing method MailAddress`, and compiled once `MailAddress` was added. From one of two logged-in browsers, 20 wrong passwords to `auth.LogoutOtherDevices` each got `422` and the other browser stayed logged in; the right password answered `204`, the first browser stayed logged in and the other got `401`

## Incorrect

```go
package password

import (
	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/hash"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type UpdatePassword struct {
	CurrentPassword string `json:"current_password"`
	Password        string `json:"password"`
}

func (f *UpdatePassword) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.CurrentPassword, rule.Required, auth.CurrentPassword),
		rule.Field(&f.Password, rule.Required, rule.Password, hash.Password, rule.Confirmed),
	)
}

// Update answers PUT /password.
// PHP (Breeze): $request->user()->update(['password' => Hash::make($validated['password'])]);
func Update(r *web.Request) *web.Response {
	form, err := r.Validate[UpdatePassword]()
	if err != nil {
		return web.Fail(err)
	}

	hashed, err := hash.Make(r, form.Password)
	if err != nil {
		return web.Fail(err)
	}

	if err := model.Update(r, models.CurrentUser(r), db.Values{"password": hashed}); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Correct

```go
package password

import (
	"go.laravel.com/auth"
	"go.laravel.com/hash"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"
)

type UpdatePassword struct {
	CurrentPassword string `json:"current_password"`
	Password        string `json:"password"`
}

func (f *UpdatePassword) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.CurrentPassword, rule.Required, auth.CurrentPassword),
		rule.Field(&f.Password, rule.Required, rule.Password, hash.Password, rule.Confirmed),
	)
}

// Update answers PUT /password.
func Update(r *web.Request) *web.Response {
	form, err := r.Validate[UpdatePassword]()
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.UpdatePassword(r, form.Password); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

Reference: `<docs>/validation.md` (Passwords, Current password) · `<docs>/hashing.md` (Hashing passwords, Password length, Verifying that a password matches a hash, Determining if a password needs to be rehashed) · `<docs>/authentication.md` (Finding users yourself, Logging out other devices, Changing a password, Events) · `<docs>/passwords.md` (Preparing your application, Routing, Sending reset links, Resetting the password) · `<docs>/verification.md` (Setting up verification, Sending verification links, Verifying the email, Requiring a verified email) · Internal: `auth-login-and-guards`, `app-cache-storage-http`

---

## Port env(), config() and the Container to Typed Config and services.New

**Impact: HIGH (Prevents settings that tests cannot change, apps that refuse to start on a fresh clone, and framework calls that panic without the application's context)**

## In Laravel PHP

```php
// config/services.php
'stripe' => ['key' => env('STRIPE_KEY')],

// app/Providers/AppServiceProvider.php
$this->app->singleton(StripeClient::class, fn () => new StripeClient(config('services.stripe.key')));

// routes/web.php: Route::post('/orders/{order}/pay', [PaymentController::class, 'store'])->middleware('auth');
public function store(Request $request, Order $order)
{
    abort_unless($order->user_id === $request->user()->id, 404);

    Http::withToken(config('services.stripe.key'))
        ->asForm()
        ->post('https://api.stripe.com/v1/payment_intents', ['amount' => $order->total, 'currency' => 'usd'])
        ->throw();

    return back();
}

// tests/Feature/PaymentTest.php
config(['services.stripe.key' => 'sk_test_123']);
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `.env` and `env('X', 'default')` in `config/*.php` | Laravel reads `.env`; your own settings use `env.String`, `env.Int`, `env.Bool`, `env.List`, `env.Value`, `env.Require` in `services.New` (`env.String("X", "default")`; without a fallback, `""`, `0` or `false`) |
| `config('app.name')` | `config.From(ctx).App.Name` (a typed struct) |
| `config(['key' => 'value'])` at runtime | none: the config is shared by every request, so treat it as read-only |
| `config/services.php` | fields on `services.Services` |
| Service providers, `singleton`, `bind` | `services.New`, called once at startup; read with `services.From(ctx)` |
| Facades (`Cache::`, `Http::`, `Storage::`) | package functions that take a context first: `cache.Get(r, ...)`, `httpclient.Get(r, ...)` |
| `config([...])` or `$this->instance()` in a test | `laraveltest.Env` passed to `tests.New`, or a field set on `services.From(client.Context())` |
| `php artisan config:cache` | none; settings are read once when the app starts |

- **Typed config**: "Laravel gives your code its settings as a typed `config.Config` struct, so a misspelled setting fails to compile instead of quietly reading an empty value"
- **Read your own settings in `services.New`, not with `os.Getenv`**: tests don't copy `.env` into the process, and `laraveltest.Env` changes only the test's own application, so `os.Getenv` never sees it. A test could set the process variable with `t.Setenv`, but that changes it for the whole test binary, and Go refuses `t.Setenv` in a test that calls `t.Parallel`. In production `os.Getenv` would see `.env` ("Laravel also copies the `.env` file's variables into the process's environment, so a library that calls `os.Getenv` (like a payment provider's SDK) sees them too"), so the bug shows up in tests
- **Read secrets without failing at startup**: "Read a secret such as `STRIPE_KEY` with `env.String("STRIPE_KEY")` and return an error naming the variable when the code that needs it finds it empty. Laravel builds your services for every command, so failing in `services.New` would prevent `key:generate` from running on a fresh clone with no `.env` file yet." Keep `env.Require` for settings without which nothing can run
- **One instance, shared**: "Every HTTP request, queued job, listener, and console command shares the same `*services.Services` instance that `services.New` built." "Never store per-request values, such as the logged-in user or a request's locale, in fields on a service struct"
- **No global container**: there is no `app()` or facade to reach from anywhere. Pass the request `r` in a handler and the `ctx` your job, listener or command received. `context.Background()` carries no application, and functions such as `cache.Put` and `httpclient.Get` panic when given it
- **A constructor may return a pointer**: since v0.6.0, "If your constructor returns a pointer or an interface, Laravel now stores it as returned instead of a pointer to it. Read it with the type the constructor returns." The starter's `services.New` returns a `Services` value and `services.From` reads `*Services`; a constructor ported to return `*Services` is read with `laravel.ServicesOf[*Services]` too, never `**Services`
- **No auto-wiring**: construct each dependency in `services.New` and pass it into the next constructor; the compiler checks the arguments
- **No equivalent**: runtime `config([...])` writes, contextual binding, and constructor injection
- **Tested on go.laravel.com v0.7.0**: with `laraveltest.Env{"STRIPE_KEY": "override-stripe-key"}` (and a different key in `.env`), the Incorrect `os.Getenv` handler answered the order's owner with 500 and the error `payments: STRIPE_KEY is not set`, and sent nothing. The Correct handler answered a guest with 401 and another user with 404, sending nothing, and for the owner sent exactly one request, with `Authorization: Bearer override-stripe-key` and `amount` `2000`, and reported no error. With `t.Setenv("STRIPE_KEY", ...)`, the Incorrect handler did send the request. With `STRIPE_KEY` empty, the app built and the Correct handler answered 500 with the same error. Two requests and `client.Context()` got the same `*Services`. A constructor that returned `*Services` was read back with `laravel.ServicesOf[*Services]`, the same pointer each time. `cache.Put(context.Background(), ...)` panicked with "cache.Put needs the application's context, but ctx doesn't carry it: pass the request, the ctx that your job, listener, or command received, or client.Context() in a test, not context.Background() or t.Context()", and `httpclient.Get` with the same message

## Incorrect

```go
package payments

import (
	"errors"
	"net/url"
	"os"
	"strconv"

	"go.laravel.com/auth"
	"go.laravel.com/httpclient"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

// Pay creates a Stripe PaymentIntent for the logged-in user's own order:
// a guest gets 401, another user's order 404
func Pay(r *web.Request) *web.Response {
	user := models.CurrentUser(r)
	if user == nil {
		return web.Fail(auth.ErrUnauthenticated)
	}
	id, err := r.PathInt("order")
	if err != nil {
		return web.Fail(err)
	}
	order, err := model.Query[models.Order]().WhereEq("id", id).WhereEq("user_id", user.ID).First(r)
	if err != nil {
		return web.Fail(err)
	}

	// ❌ env('STRIPE_KEY') ported as os.Getenv: laraveltest.Env never reaches it
	key := os.Getenv("STRIPE_KEY")
	if key == "" {
		return web.Fail(errors.New("payments: STRIPE_KEY is not set"))
	}

	_, err = httpclient.Token(key).
		Form(url.Values{"amount": {strconv.FormatInt(order.Total, 10)}, "currency": {"usd"}}).
		EnsureSuccessful().
		Post(r, "https://api.stripe.com/v1/payment_intents")
	if err != nil {
		return web.Fail(err)
	}

	return web.Back()
}
```

## Correct

```go
package services

import (
	"context"

	laravel "go.laravel.com"
	"go.laravel.com/config"
)

type Services struct {
	StripeKey string
}

// ✅ Read once at startup through Laravel's env. A missing key reads as "", so commands such as
// key:generate still work on a fresh clone; the code that uses the key checks it
func New(env *config.Env, app *laravel.App) Services {
	return Services{StripeKey: env.String("STRIPE_KEY")}
}

func From(ctx context.Context) *Services {
	return laravel.ServicesOf[*Services](ctx)
}
```

```go
package payments

import (
	"errors"
	"net/url"
	"strconv"

	"go.laravel.com/auth"
	"go.laravel.com/httpclient"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
	"app/services"
)

// Pay creates a Stripe PaymentIntent for the logged-in user's own order:
// a guest gets 401, another user's order 404
func Pay(r *web.Request) *web.Response {
	user := models.CurrentUser(r)
	if user == nil {
		return web.Fail(auth.ErrUnauthenticated)
	}
	id, err := r.PathInt("order")
	if err != nil {
		return web.Fail(err)
	}
	order, err := model.Query[models.Order]().WhereEq("id", id).WhereEq("user_id", user.ID).First(r)
	if err != nil {
		return web.Fail(err)
	}

	// ✅ The key services.New read through Laravel's env when the app started
	key := services.From(r).StripeKey
	if key == "" {
		return web.Fail(errors.New("payments: STRIPE_KEY is not set"))
	}

	_, err = httpclient.Token(key).
		Form(url.Values{"amount": {strconv.FormatInt(order.Total, 10)}, "currency": {"usd"}}).
		EnsureSuccessful().
		Post(r, "https://api.stripe.com/v1/payment_intents")
	if err != nil {
		return web.Fail(err)
	}

	return web.Back()
}
```

The route is `route.Post("/orders/{order}/pay", payments.Pay)` in `routes/web.go`; the handler itself turns away guests and other users' orders, so it stays safe on any route. `bootstrap/app.go` registers the constructor with `Services: laravel.BuildServices(services.New)`. When the integration grows, move it to a client type of its own (a `billing.Client`) and build that in `services.New` instead of a bare string.

Reference: `<docs>/configuration.md` (Introduction, Environment configuration, Reading environment variables, Your own settings, Configuration in tests) · `<docs>/services.md` (Building your services, Shared state and concurrency, Testing with services) · `<docs>/context.md` (Introduction) · `<docs>/upgrade.md` (`laravel.BuildServices` stores pointers as they are) · Internal: `app-cache-storage-http`, `test-pest-to-go-test`, `port-plan`

---

## Port Cache, Storage, Http and Process Calls Knowing What Each Stores and Runs

**Impact: HIGH (Prevents cached models that lose their hidden fields on every hit, commands that never start, and failed HTTP calls treated as success)**

## In Laravel PHP

```php
$user = Cache::remember("user:{$email}", 3600, fn () => User::where('email', $email)->first());
$ok = Hash::check($password, $user->password);

Storage::disk('s3')->put('reports/monthly.csv', $csv);

$rates = Http::retry(3, 100)->timeout(5)->get('https://api.example.com/rates')->throw()->json();

$kernel = trim(Process::run('uname -s')->throw()->output());
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `Cache::get/put/remember/forget/flush` | `cache.Get[T]`, `cache.Put`, `cache.Remember`, `cache.Forget`, `cache.Flush`, each with `ctx` first |
| `Cache::flexible` | `cache.Flexible` |
| `Cache::lock(...)` | `cache.Lock(...)` |
| `Cache::store('redis')` | `cache.Use("redis")` |
| default store `database` (Laravel 11+) | `memory` when `CACHE_STORE` is unset; the starter's `.env` sets `database` |
| `Storage::put()` / `Storage::disk('s3')->put()` | `storage.Put(ctx, ...)` / `storage.Use("s3").Put(ctx, ...)` |
| `Storage::get()` | `storage.Get` (refuses files over 8 MiB) |
| `Storage::temporaryUrl()` | `storage.TemporaryURL(ctx, path, d)` |
| `Storage::fake('public')` | `laraveltest.FakeDisk("public")` |
| `php artisan storage:link` | none needed: the `public` disk is served at `/storage` by a route named `storage.public` |
| `Http::get/post` | `httpclient.Get/Post(ctx, url)` |
| `->throw()` (4xx and 5xx) | `EnsureSuccessful()` (anything outside 2xx, 3xx included) |
| `->retry(3, 100)` | `Retry(3, 100*time.Millisecond)` |
| `->timeout(5)` | `Timeout(5*time.Second)` |
| `Http::pool` | `task.Run` |
| `Http::fake()`, `preventStrayRequests()` | `httpclienttest.New(client)`, `PreventStrayRequests()` |
| `Process::run('uname -s')` | `process.Run(ctx, "uname", "-s")`; `process.Shell` for a shell line |
| `Process::fake()` | `processtest.New(client)` |

- **The cache stores JSON**: "Values are stored as JSON, so you may store anything that `encoding/json` can encode, and read it back as any type it decodes into." A model field tagged `json:"-"` (the password hash, the remember token) and every unexported field are dropped. A cached `models.User` works on the first call (a miss, straight from the database) and has an empty `Password` on every later call (a hit). Cache small structs made for the purpose, and read secrets from the database
- **No cache tags**: the cache guide has no tags. Use key prefixes you can forget one by one, or `cache.Use` for a separate store
- **The default store differs**: `memory` "In each process's memory, for as long as the process runs. Laravel uses it when `CACHE_STORE` isn't set." Locks and `queue:restart` need a shared store (see `deploy-binary`)
- **No shell in `process.Run`**: "No shell runs in between, so the program receives each argument exactly as you wrote it." A PHP command string such as `'uname -s'` becomes one program name. Pass the program and each argument separately; use `process.Shell` only for pipes, redirects or globs, and never with user input in the line
- **A 4xx or 5xx is not an error**, as in PHP without `throw()`: "A 4xx or 5xx response isn't an error by itself." Call `EnsureSuccessful`, which is stricter than `throw()`: it "returns a [*StatusError] wrapping r if the status code is outside the 2xx range", so a `304 Not Modified` (or a redirect the client was told not to follow) is an error in Go and not in PHP. Default timeouts: "a request waits up to 30 seconds for its whole response, and up to 10 seconds to connect"
- **Facades become package functions with a context**: pass `r` in a handler and the received `ctx` elsewhere (see `app-config-env-services`)
- **Tested on go.laravel.com v0.7.0**: the Incorrect `Check` returned `true` on the cache miss and `false` on the cache hit for the right password; the Correct one returned `true` twice, and the cached profile held the user's ID and name. The Incorrect `Kernel` failed with a `*process.StartError` that matched `exec.ErrNotFound` and contained `exec: "uname -s": executable file not found in $PATH`; the Correct one returned `Darwin` on macOS (the test compares with `Darwin` or `Linux` for the OS it runs on) without an error. A faked `304` came back from `httpclient.Get` with no error, and from `httpclient.EnsureSuccessful().Get` as a `*httpclient.StatusError`. `route:list` showed `GET|HEAD|PUT  /storage/{path...}` named `storage.public`, and a file put on the `public` disk at `lab/hello.txt` was served at `/storage/lab/hello.txt`. The other storage rows and the other HTTP client rows rest on the docs; no lab test ran them for this rule

## Incorrect

```go
package login

import (
	"context"
	"time"

	"go.laravel.com/cache"
	"go.laravel.com/hash"
	"go.laravel.com/model"

	"app/models"
)

func Check(ctx context.Context, email, password string) (bool, error) {
	// ❌ Cache::remember of a whole model: the cache keeps JSON, and Password is `json:"-"`,
	// so every cache hit has an empty hash and the check fails
	user, err := cache.Remember(ctx, "user:"+email, time.Hour, func(ctx context.Context) (models.User, error) {
		return model.Query[models.User]().WhereEq("email", email).First(ctx)
	})
	if err != nil {
		return false, err
	}
	return hash.Check(password, user.Password), nil
}
```

```go
package system

import (
	"context"
	"strings"

	"go.laravel.com/process"
)

func Kernel(ctx context.Context) (string, error) {
	// ❌ Process::run('uname -s'): no shell splits the line, so "uname -s" is the program's name
	res, err := process.EnsureSuccessful().Run(ctx, "uname -s")
	if err != nil {
		return "", err
	}
	return strings.TrimSpace(res.Output), nil
}
```

## Correct

```go
package login

import (
	"context"
	"time"

	"go.laravel.com/cache"
	"go.laravel.com/hash"
	"go.laravel.com/model"

	"app/models"
)

// Profile is what the cache keeps: exported fields that survive JSON, and no secrets
type Profile struct {
	ID   int64  `json:"id"`
	Name string `json:"name"`
}

func CachedProfile(ctx context.Context, email string) (Profile, error) {
	return cache.Remember(ctx, "profile:"+email, time.Hour, func(ctx context.Context) (Profile, error) {
		user, err := model.Query[models.User]().WhereEq("email", email).First(ctx)
		return Profile{ID: user.ID, Name: user.Name}, err
	})
}

// ✅ The password hash is read from the database every time
func Check(ctx context.Context, email, password string) (bool, error) {
	user, err := model.Query[models.User]().WhereEq("email", email).First(ctx)
	if err != nil {
		return false, err
	}
	return hash.Check(password, user.Password), nil
}
```

```go
package system

import (
	"context"
	"strings"

	"go.laravel.com/process"
)

func Kernel(ctx context.Context) (string, error) {
	// ✅ The program, then each argument
	res, err := process.EnsureSuccessful().Run(ctx, "uname", "-s")
	if err != nil {
		return "", err
	}
	return strings.TrimSpace(res.Output), nil
}
```

The starter's `models.User` tags `Password` with `json:"-"`. A real login also needs throttling and the session work in `auth-login-and-guards`; this example shows only the cache.

Reference: `<docs>/cache.md` (Configuration, Retrieve and store, Storing items, Using several stores) · `<docs>/processes.md` (Running processes, Shell commands) · `<docs>/filesystem.md` (The public disk, Obtaining disk instances, Retrieving files, Temporary URLs, Testing) · `<docs>/http-client.md` (Timeouts, Retries, Error handling, Testing) · Internal: `app-config-env-services`, `auth-login-and-guards`, `deploy-binary`

---

## Port now(), Log:: and Artisan Commands to date.Now, slog with ctx and Command Types

**Impact: HIGH (Prevents time checks that tests cannot move, log lines without their request or job tags, and local times read as UTC)**

## In Laravel PHP

```php
// app/Models/User.php
public function trialExpired(): bool
{
    return now()->greaterThan($this->created_at->addDays(30));
}

// tests/Feature/TrialTest.php
$this->travel(31)->days();
expect($user->trialExpired())->toBeTrue();

// app/Console/Commands/PrunePosts.php
protected $signature = 'posts:prune {--days=30}';

public function handle(): int
{
    Log::info('Pruning drafts', ['days' => $this->option('days')]);
    $this->info('Done.');
    return self::SUCCESS;
}
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `now()`, `Carbon::now()` | `date.Now(ctx)` |
| `today()` | `date.Today(ctx)`, or `date.TodayIn(ctx, loc)` |
| `config('app.timezone')` | none; the server's location, usually UTC; convert with `t.In(loc)` |
| `->format('Y-m-d')` | `t.Format(time.DateOnly)` (Go layouts, not PHP letters) |
| `addMonthNoOverflow()` | `date.AddMonths` |
| `diffForHumans()` | `date.ForHumans(ctx, t)` |
| `$this->travel(5)->days()`, `Carbon::setTestNow()` | `client.Travel(5*24*time.Hour)`, `client.TravelTo(t)`, `client.Freeze()`, `client.TravelBack()` |
| `protected $signature = 'posts:prune {--days=30}'` | `Name()` returns `"posts:prune"`; `Flags(*flag.FlagSet)` declares `--days`; arguments in `c.Args`, described by `Arguments()` |
| `handle(): int` | `Run(ctx, c) error`; `return console.Exit(3)` for a status of your own |
| `$this->info()`, `->table()`, `->ask()` | `c.Info`, `c.Table`, `c.Ask(ctx, ...)` |
| `implements Isolatable`, `--isolated` | an `Isolation(args []string) console.Isolation` method; Laravel adds `--isolated` (`Always: true` takes the lock on every run) |
| Laravel Prompts `search()` | `c.Search(ctx, label, fn)`; `laraveltest.AnswerSearch` in tests |
| `ConfirmableTrait`, `$this->confirmToProceed()` | `c.ConfirmToProceed(ctx, force)` |
| `$this->artisan('posts:prune --days=90')` | `client.Command("posts:prune --days=90")` |
| `Log::info('msg', ['order' => $id])` | `slog.InfoContext(ctx, "msg", "order", id)` |
| `Log::withContext([...])` | `log.With(ctx, key, value)` |
| `LOG_CHANNEL=stack`, `slack`, `papertrail` ... | `stderr` (default), `stdout`, `daily`; others through your own `slog.Handler` |
| `report($e)` | `r.Report(err)` in a handler, `laravel.Report(ctx, err)` elsewhere |

- **Read the time from the context**: "Always read the time with `date.Now`, not the standard library's `time.Now`, so your tests can move the clock." Carbon's `now()` follows `travel()`; `time.Now()` does not follow `client.Travel`, so a trial check written with it can't be tested and reads as never expired
- **No application timezone**: "Laravel has no application-wide timezone setting. `date.Now` returns the time in the server's location, which is usually UTC." A PHP app whose `config/app.php` sets `'timezone'` to a local zone gets local times from `now()`; in Go, calculate and store in UTC and convert for display. The scheduler is UTC too (`async-events-and-scheduling`)
- **Months stop at the month's end**: "When the new month is too short for the day, they stop at its last day, so a monthly subscription that started on January 31 renews on February 28. `AddDate` would overflow into March instead"
- **Log with the context**: "A message logged without a context (with `slog.Info`, for example) doesn't carry it, so always use the functions whose names end in `Context`." Pass `r` in a handler and the received `ctx` elsewhere, and give values as key and value pairs, not interpolated into the message
- **Commands are types listed in `commands.All`** (`port-plan`), and `make:command` adds them. There is no signature string; `Flags` uses the standard `flag` package
- **Isolation needs a shared cache**: with `--isolated`, the command takes a lock in the default cache store, and a run that finds it held prints `The [posts:prune] command is already running.` and exits `0` (or the code given as `--isolated=12`). "The `memory` store only coordinates runs within a single process"
- **No equivalent**: an app timezone, log channels other than `stderr`, `stdout` and `daily` without a handler of your own, and Symfony-style signature strings
- **Tested on go.laravel.com v0.7.0**: after `client.Travel(31 * 24 * time.Hour)` on a user created at the start, the Incorrect `Expired` returned `false` and the Correct one `true`. A command that logged one line with `slog.Info` and one with `slog.InfoContext`, run from the built app with `LOG_FORMAT=json`, so `laravel.Run` had set the app's log handler as the default logger, wrote a line with `"without context"` and no `"command"` field, and one with `"with context"` that contained `"command":"lab:log"`. A command with an `Isolation` method, run with `--isolated` while another run held the lock, printed `The [posts:prune] command is already running.` and exited 0, exited 12 with `--isolated=12`, and ran when called without the flag. The other console mapping rows rest on the docs; no lab test ran them for this rule

## Incorrect

```go
package trial

import (
	"time"

	"app/models"
)

// ❌ now() ported as time.Now(): the test clock (client.Travel) doesn't move it
func Expired(user models.User) bool {
	return time.Now().After(user.CreatedAt.AddDate(0, 0, 30))
}
```

## Correct

```go
package trial

import (
	"context"

	"go.laravel.com/date"

	"app/models"
)

// ✅ The application's clock, which client.Travel and TravelTo move in tests
func Expired(ctx context.Context, user models.User) bool {
	return date.Now(ctx).After(user.CreatedAt.AddDate(0, 0, 30))
}
```

A handler calls `trial.Expired(r, *user)`, and a job or command passes the `ctx` it received. The `ctx` argument is what lets the test's clock reach the code.

Reference: `<docs>/time.md` (The current time, Timezones, Date arithmetic, Testing) · `<docs>/logging.md` (Channels, Writing log messages, Adding context, Errors and panics) · `<docs>/console.md` (Writing commands, Arguments and options, Isolatable commands, Exit status, Writing output, Searching, Testing commands) · `<docs>/testing.md` (Time travel) · Internal: `async-events-and-scheduling`, `port-plan`, `test-pest-to-go-test`

---

## Port Jobs to Structs Whose Exported Fields Carry Everything the Worker Needs

**Impact: HIGH (Prevents jobs that run with a zero ID and succeed, jobs dropped silently when their model is gone, and retries that never happen)**

## In Laravel PHP

```php
class ShipOrder implements ShouldQueue
{
    use Queueable;

    public $tries = 3;
    public $backoff = [10, 60];

    public function __construct(public bool $express, private int $orderId) {}

    public function handle(): void
    {
        Order::whereKey($this->orderId)->update(['status' => 'shipped']);
    }
}

ShipOrder::dispatch(true, $order->id)->onQueue('shipping')->delay(now()->addMinutes(10));
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `class X implements ShouldQueue` with `handle()` | a struct with `Handle(ctx context.Context) error`, listed in `jobs.All` |
| constructor properties of any visibility | exported fields, stored as JSON; `json:"-"` leaves one out |
| `SerializesModels` | a model field tagged `queue:"model"` (stores the ID, reads the row again) |
| `$deleteWhenMissingModels = true` | the default |
| a missing model fails the job (PHP default) | `FailWhenMissingModels: true` |
| `$tries`, `$backoff`, `$timeout`, `retryUntil()` | `JobOptions()` returning `queue.Options{Tries, Backoff, Timeout, RetryFor, MaxErrors}` |
| `failed(Throwable $e)` | `Failed(ctx context.Context, err error) error` |
| `$this->release(30)`, `delete()`, `fail()` | `return queue.Release(30*time.Second)`, `queue.Delete()`, `queue.Fail(err)` |
| `X::dispatch(...)` | `queue.Dispatch(ctx, X{...})` |
| `->onQueue()`, `->onConnection()`, `->delay()` | `queue.OnQueue(...)`, `queue.OnConnection(...)`, `queue.Delay(d)` or `queue.DelayUntil(t)`, then `.Dispatch` |
| `->afterCommit()` | the default when you dispatch with the transaction's `ctx` |
| `dispatch_sync()` | `queue.DispatchSync` |
| `Bus::chain`, `Bus::batch` | `queue.NewChain`, `queue.NewBatch` |
| `ShouldBeUnique`, `uniqueId()`, `$uniqueFor` | `queue.Options{Unique: true}` or `UniqueFor: time.Hour` in `JobOptions`, and a `UniqueID() string` method |
| the class name stored in the payload | the type's package path; `JobName()` keeps a stable name |

- **Only exported fields reach the worker**: "Because the queue stores a job's exported fields as JSON until a worker runs it, a job should carry plain data or models rather than database connections or open files." PHP's `serialize()` keeps private properties; Go drops unexported fields without an error, so a job with an exported `Express` and an unexported `orderID` runs with `orderID` 0 and succeeds. A struct whose fields are all unexported fails at dispatch instead; an empty struct (`struct{}`, no fields at all) is fine
- **Models are read again, relationships are not**: "Relationships aren't stored, so load any relationships `Handle` needs". PHP's `SerializesModels` reloads the relationships that were loaded at dispatch
- **A missing model deletes the job**: "If a model's row no longer exists when the job runs, the worker deletes the job without running it." On PHP the default is to fail the job. Set `FailWhenMissingModels` when a missing row means something went wrong
- **One attempt by default**: "By default, a job that returns an error or panics is attempted once and not retried." Port `$tries` and `$backoff` to `JobOptions`, not to worker flags (`deploy-binary`)
- **A timeout cancels, it does not kill**: On PHP, when the PCNTL extension is available, the worker process is killed by default when `$timeout` runs out. In Go, "When a job exceeds its `Timeout`, the worker ends the attempt's `ctx` and fails the attempt with a `*queue.TimeoutError`. Go can't stop a goroutine from outside, so pass `ctx` to the queries and requests your job makes, and they stop when the context ends." Code that ignores `ctx` keeps running, and its side effects can overlap the retry
- **Name jobs that may be renamed**: "If you rename or move the type, jobs already sitting on the queue have no type to run." Add `JobName` before the first deploy
- **Transactions**: "Laravel waits until the outermost transaction commits before pushing the job onto the queue, and discards it if the transaction rolls back." `DispatchSync` is the exception: it "runs immediately even inside an open database transaction"
- **Unique jobs keep the first dispatch**: with `Unique: true`, "While `UpdateSearchIndex` is queued or running, Laravel silently ignores additional dispatches across all connections and queues", as `ShouldBeUnique` did. The lock lives in the cache: "all dispatchers and workers must share the same default cache store (like `database` or `redis`)". Jobs in batches and direct `DispatchSync` calls skip the check. To keep the latest dispatch instead, use a debounced job. A skipped dispatch "now returns an empty `queue.JobID`", where PHP's `dispatch()` returned a `PendingDispatch` either way, so check for `""` before storing the ID
- **Optional methods must be callable**: PHP finds `$tries` or `backoff()` on the object. In Go, an optional method such as `JobOptions` on a pointer receiver, with the job registered by value, stops the app from starting (since v0.6.0; before, the queue ignored it), and a chain's `Catch` callback needs a `Catch` method of its own, or `Dispatch` "returns an error and queues nothing"
- **No equivalent**: `ShouldBeUniqueUntilProcessing` (the docs release the lock "once the job finishes or fails permanently", not when it starts), and private state carried by serialization
- **Tested on go.laravel.com v0.7.0** (database queue, `queue:work --stop-when-empty` run through `client.Command`): the Incorrect `ShipOrder` left its order `pending` and the Correct one set it `shipped`; both left `jobs` and `failed_jobs` empty, so the Incorrect run counted as a success. A struct with one unexported field failed at dispatch with an error that begins `queue: the job` and `couldn't be encoded`, and ends `Go struct has no exported fields`; an empty struct dispatched and was stored in `jobs`. A `queue:"model"` job whose user row was deleted before the worker ran never ran `Handle` and left `failed_jobs` empty. A user dispatched with 1 loaded post reached `Handle` with 0 posts. A job with `Unique: true` dispatched twice left 1 row in `jobs`, and could be dispatched again after the worker ran it; with `UniqueFor` and `UniqueID`, dispatches for records 1, 1 and 2 left 2 rows. The second `Unique` dispatch returned an empty `JobID` and no error. A job whose `JobOptions` has a pointer receiver, registered by value, stopped the app with an error saying the method "has a pointer receiver, so the queue would ignore it". A chain whose `Catch` callback had no `Catch` method returned "has no Catch method" from `Dispatch` and left `jobs` empty. `FailWhenMissingModels` and `JobName` rest on the docs

## Incorrect

```go
package jobs

import (
	"context"

	"go.laravel.com/db"
)

// ❌ public function __construct(public bool $express, private int $orderId) ported field by field:
// the queue stores only exported fields, so the worker sees orderID as 0
type ShipOrder struct {
	Express bool
	orderID int64
}

func NewShipOrder(orderID int64, express bool) ShipOrder {
	return ShipOrder{Express: express, orderID: orderID}
}

func (j ShipOrder) Handle(ctx context.Context) error {
	_, err := db.Table("orders").WhereEq("id", j.orderID).Update(ctx, db.Values{"status": "shipped"})
	return err
}
```

## Correct

```go
package jobs

import (
	"context"
	"time"

	"go.laravel.com/db"
	"go.laravel.com/queue"
)

// ✅ Every value the worker needs is an exported field
type ShipOrder struct {
	Express bool  `json:"express"`
	OrderID int64 `json:"order_id"`
}

// JobOptions replaces $tries and $backoff
func (ShipOrder) JobOptions() queue.Options {
	return queue.Options{Tries: 3, Backoff: []time.Duration{10 * time.Second, time.Minute}}
}

// JobName keeps queued jobs runnable if the type is renamed or moved
func (ShipOrder) JobName() string { return "orders.ship" }

func (j ShipOrder) Handle(ctx context.Context) error {
	_, err := db.Table("orders").WhereEq("id", j.OrderID).Update(ctx, db.Values{"status": "shipped"})
	return err
}
```

List `jobs.ShipOrder{}` in `jobs.All`, and dispatch with `queue.OnQueue("shipping").Delay(10*time.Minute).Dispatch(r, jobs.ShipOrder{OrderID: order.ID, Express: true})`.

Reference: `<docs>/queues.md` (Creating jobs, Models in jobs, Job names, Database transactions, Synchronous dispatching, Unique jobs, Unique ID and lock duration, Retries and timeouts, Handling failures, Job chains, Job batches, Debounced jobs) · `<docs>/upgrade.md` (Chain callbacks need a `Catch` method, Laravel rejects optional methods it can't call, Behavioral changes and optional cleanups) · Internal: `port-plan`, `deploy-binary`, `async-mail-notifications-broadcasting`, `data-transactions`

---

## Port Listeners Knowing They Wait for the Commit, and Write the Schedule in UTC

**Impact: HIGH (Prevents orders that stay saved when a listener in the transaction fails, and scheduled tasks that run hours off)**

## In Laravel PHP

```php
// A sync listener runs inside the transaction; its exception rolls the order back
class ReserveStock
{
    public function handle(OrderPlaced $event): void
    {
        throw new OutOfStockException();
    }
}

DB::transaction(function () use ($user) {
    $order = Order::create(['user_id' => $user->id, 'email' => $user->email, 'total' => 100]);
    OrderPlaced::dispatch($order->id, $order->email);
});

// routes/console.php, with 'timezone' => 'Asia/Kuala_Lumpur' in config/app.php
Schedule::call(fn () => Report::sendMorning())->name('morning-report')->dailyAt('08:00');
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `OrderPlaced::dispatch(...)`, `event(new OrderPlaced(...))` | `event.Dispatch(ctx, events.OrderPlaced{...})` |
| listener class with `handle(OrderPlaced $e)` | `func(ctx context.Context, e events.OrderPlaced) error`, listed in `listeners.All` |
| listener discovery, `Event::listen` | `laravel.Listen(fn)` in `listeners.All` |
| sync listener inside `DB::transaction` (runs at once) | held until the commit; `laravel.ListenAtDispatch` for one listener, or an `AtDispatch() bool` method on the event for all its listeners, to run at once |
| `ShouldHandleEventsAfterCommit` | the default inside a transaction |
| `ShouldQueue` listener | `laravel.ListenQueued(fn)` with a function that builds a job from the event |
| `Event::fake()` | `eventtest.New(client)` |
| `Event::hasListeners(OrderPlaced::class)` | `event.HasListeners[events.OrderPlaced](ctx)` |
| `php artisan event:list` | `laravel event:list`, in the order the listeners run |
| `Schedule::command('x')->dailyAt('08:00')` | `s.Command("x").DailyAt("08:00")` in `commands.Schedule` |
| `Schedule::call(fn)` | `s.Call("name", fn)` (the name is required) |
| `Schedule::job(new X)` | `s.Job(jobs.X{})` |
| `->timezone('Asia/Kuala_Lumpur')`, `config('app.timezone')` | none; write the time in UTC |
| `->withoutOverlapping()`, `->onOneServer()` | `WithoutOverlapping()`, `OnOneRunner()`, with a shared cache store |
| `* * * * * php artisan schedule:run` | `* * * * * cd /path/to/your-app && ./app schedule:run` |

- **Listeners wait for the commit**: "Events dispatched inside a database transaction wait until the outermost transaction commits before running their listeners." On PHP a plain listener runs at once, inside the transaction. Most listeners (receipts, notifications) are better off waiting, which is why the Go default is this way round
- **Two ways to run at dispatch**: `laravel.ListenAtDispatch` for one listener, and for a whole event, "give the event an `AtDispatch` method that returns `true`". With `ListenAtDispatch`, the event's other listeners still wait for the commit; with `AtDispatch()` returning true, all of them run at dispatch
- **A failing held listener does not roll back**: "If a held listener fails after the commit, the order is already saved, so `db.Transaction` reports the listener's error and returns `nil`." A listener that must succeed or fail with the transaction needs `laravel.ListenAtDispatch`: "Some listeners must take part in the transaction itself, like one that reserves stock and should succeed or roll back alongside the order"
- **Dispatch with the transaction's `ctx`**: "A context from outside the function (like a handler's `r`) isn't in the transaction, so its dispatch runs the listeners at once, before the commit"
- **Outside a transaction, a failure stops the rest of your listeners**: "If a listener returns an error, the event's remaining listeners don't run, and `Dispatch` returns that error". Inside a transaction, a held listener's error is reported after the commit instead, and `Dispatch` and `db.Transaction` return `nil` (see above). In tests, `laraveltest.RefreshDatabase` wraps each test in a transaction that counts as committed (a source comment in `db/tx.go`: "Test harnesses such as laraveltest.RefreshDatabase use AsCommitted so code under test sees its own post-commit hooks"), so a direct `event.Dispatch(client.Context(), ...)` runs the listener at once and `Dispatch` returns its error, as outside a transaction (the order can differ: `ListenAtDispatch` listeners still run first, unless the event's `AtDispatch()` returns true). Code that opens its own `db.Transaction` still holds the listener until that transaction ends. Your own listeners have no way to opt out in v0.7.0: the framework's `event.Listener` has a `ContinueOnError` option (a source comment in `event/event.go`: "ContinueOnError returns a copy of l whose error does not stop later listeners from running"), which the framework's broadcasting and search-sync listeners use, but `laravel.Options.Listeners` takes `laravel.Listener` values, which an `event.Listener` is not. To keep one listener's failure from stopping the others, report the error with `laravel.Report` and return `nil`
- **The schedule is UTC**: "The scheduler evaluates cron expressions, days of the week, and time windows in UTC." There is no timezone option in the scheduler and no application timezone (`app-console-logging-time`), so convert each local time. For a zone with daylight saving, a fixed UTC time moves by an hour twice a year
- **Locks need a shared store**: `WithoutOverlapping` "holds a lock in your cache while the task runs", and "The `memory` store keeps the lock inside one process, where the next minute's `schedule:run` can't see it"
- **No equivalent**: listener discovery (`port-plan`), schedule timezones
- **Tested on go.laravel.com v0.7.0**: with the Incorrect `Listen`, `Place` returned `nil`, 1 order was saved, and `AssertReported(ErrOutOfStock)` passed; with the Correct `ListenAtDispatch`, `Place` returned an error matching `ErrOutOfStock` and 0 orders were saved. With the clock at 2030-03-04 08:00:05 in Asia/Kuala_Lumpur, `schedule:run` ran nothing for `DailyAt("08:00")` and ran the report once for `DailyAt("00:00")`; at 16:00:05 Kuala Lumpur time, `DailyAt("08:00")` ran once. A direct `event.Dispatch(client.Context(), ...)` in a test, with the Incorrect `Listen` listener, returned an error matching `ErrOutOfStock`, and `event.HasListeners[events.OrderPlaced]` returned true. An `event.Listener` with `ContinueOnError()` in a `[]laravel.Listener` failed to compile (`event.Listener does not implement laravel.Listener`). Daylight saving zones and `OnOneRunner` across servers were not tested

## Incorrect

```go
package orders

import (
	"context"
	"errors"

	laravel "go.laravel.com"
	"go.laravel.com/db"
	"go.laravel.com/event"
	"go.laravel.com/model"

	"app/events"
	"app/models"
)

var ErrOutOfStock = errors.New("out of stock")

// ReserveStock stands for a stock check that finds nothing left
func ReserveStock(ctx context.Context, e events.OrderPlaced) error {
	return ErrOutOfStock
}

var Listeners = []laravel.Listener{
	// ❌ Listen: inside a transaction, Laravel holds the listener until the commit, so the order
	// is already saved when it fails, and db.Transaction returns nil
	laravel.Listen(ReserveStock),
}

func Place(ctx context.Context, userID int64, email string) error {
	return db.Transaction(ctx, func(ctx context.Context) error {
		order := models.Order{UserID: userID, Email: email, Total: 100}
		if err := model.Create(ctx, &order); err != nil {
			return err
		}
		return event.Dispatch(ctx, events.OrderPlaced{OrderID: order.ID, Email: email})
	})
}
```

```go
package schedule

import (
	"context"

	"go.laravel.com/schedule"
)

func Schedule(report func(ctx context.Context) error) func(context.Context, *schedule.Schedule) {
	return func(ctx context.Context, s *schedule.Schedule) {
		// ❌ Meant as 08:00 in Kuala Lumpur, as with app.timezone or ->timezone() on PHP;
		// the scheduler reads it as 08:00 UTC, which is 16:00 there
		s.Call("morning-report", report).DailyAt("08:00")
	}
}
```

## Correct

```go
package orders

import (
	"context"
	"errors"

	laravel "go.laravel.com"
	"go.laravel.com/db"
	"go.laravel.com/event"
	"go.laravel.com/model"

	"app/events"
	"app/models"
)

var ErrOutOfStock = errors.New("out of stock")

// ReserveStock stands for a stock check that finds nothing left
func ReserveStock(ctx context.Context, e events.OrderPlaced) error {
	return ErrOutOfStock
}

var Listeners = []laravel.Listener{
	// ✅ ListenAtDispatch: runs inside the transaction, and its error rolls the order back
	laravel.ListenAtDispatch(ReserveStock),
}

func Place(ctx context.Context, userID int64, email string) error {
	return db.Transaction(ctx, func(ctx context.Context) error {
		order := models.Order{UserID: userID, Email: email, Total: 100}
		if err := model.Create(ctx, &order); err != nil {
			return err
		}
		return event.Dispatch(ctx, events.OrderPlaced{OrderID: order.ID, Email: email})
	})
}
```

```go
package schedule

import (
	"context"

	"go.laravel.com/schedule"
)

func Schedule(report func(ctx context.Context) error) func(context.Context, *schedule.Schedule) {
	return func(ctx context.Context, s *schedule.Schedule) {
		// ✅ Written in UTC: 08:00 in Kuala Lumpur (UTC+8, no daylight saving) is 00:00 UTC
		s.Call("morning-report", report).DailyAt("00:00")
	}
}
```

The listeners go into `listeners.All` like any other (`port-plan`). In an app, the schedule is the `Schedule` function in `commands/schedule.go`; this one takes the report function so it can be tested on its own. `laravel schedule:list` shows each task's next run.

Reference: `<docs>/events.md` (Registering listeners, Listing listeners, Dispatching events, Failures, Queued listeners, Database transactions, Running listeners in the transaction, Testing events) · `<docs>/scheduling.md` (Defining schedules, Running the scheduler, Frequencies and constraints, Preventing overlap, Running on one runner) · Internal: `port-plan`, `app-console-logging-time`, `data-transactions`, `async-jobs-and-queues`

---

## Port Queued Mail Knowing It Is Rendered When Queued, Not When Sent

**Impact: HIGH (Prevents emails and notifications that show data as it was at queue time, and broadcasts that leak or drop fields)**

## In Laravel PHP

```php
class OrderStatus extends Mailable implements ShouldQueue
{
    use Queueable, SerializesModels;

    public function __construct(public Order $order) {}

    public function envelope(): Envelope
    {
        return new Envelope(subject: "Order #{$this->order->id}");
    }

    public function content(): Content
    {
        return new Content(text: 'mail.order-status');
    }
}

// Rendered by the worker, after SerializesModels has read the order again
Mail::to($order->email)->queue(new OrderStatus($order));
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `Mailable` with `envelope()` and `content()` | a type with `Build(ctx context.Context) mail.Message` (`Subject`, `View`, `Data`, `Text`) in the `mails` package |
| Blade or Markdown mail views | `resources/views/mails/*.html` with mail components |
| `Mail::to($u)->send(...)` | `mail.To(addr).Send(ctx, m)` (no retry) |
| `Mail::to($u)->queue(...)`, a `ShouldQueue` mailable | `mail.To(addr).Queue(ctx, m)` (rendered now; three tries) |
| `->later($when, ...)` | `mail.To(addr).Delay(d).Queue(ctx, m)` |
| `Mail::fake()`, `assertSent`, `assertQueued` | `mailtest.New(client)`, `AssertSent[T]`, `AssertQueued[T]` |
| `Notification` with `via()` and `toMail()`, `toVonage()`, `toSlack()` | a type with `Messages(ctx context.Context, notifiable) (notification.Messages, error)` |
| `route(...)`, `__(...)` inside a mailable or notification | `urls.Route(ctx, ...)`, `lang.Get(ctx, ...)` with the `ctx` that `Build` or `Messages` receives |
| `Mail::to($u)->locale('es')`, `HasLocalePreference` | `mail.To(&user).Locale("es")`, a `PreferredLocale() string` method on `models.User` |
| `routeNotificationForMail()` | `MailAddress()`, `SMSNumber()`, `SlackRoute()` on the notifiable |
| `$user->notify(...)`, `Notification::send(...)` | `notification.Send(ctx, n, &user)` or `notification.Queue(ctx, n, &user)` |
| `ShouldBroadcast` with `broadcastOn()` | `BroadcastOn() []broadcast.Channel` on any event |
| `ShouldBroadcastNow` | `BroadcastNow() bool` returning `true` |
| `broadcastWith()`, default public properties | the event's JSON encoding |
| Reverb and Echo | Reverb (`laravel reverb:start` locally), Echo unchanged |

- **Queued mail is rendered at queue time**: Laravel renders the email when you queue it. On PHP a queued mailable is serialized, the worker reads its models again, and it renders then. In Go, "The email's content is fixed when you queue it, so a delayed email shows the order as it was then. When an email must show data as of sending, dispatch a job of your own that loads the data and calls `Send`"
- **Keep the recipient from queue time**: `Mail::to($order->email)` fixed the address when the mailable was queued; only the mailable's models were read again. A job that reads the order again and mails `j.Order.Email` would send to an address changed in the meantime, so the Correct job stores the address in its own `To` field
- **`Send` does not retry**: "Laravel doesn't retry a failed send, so use `Send` in a command, or in a job that retries on its own". The job in the Correct example sets its own `Tries`
- **`ShouldQueue` on a mailable has no equivalent**: the call site chooses `Queue` or `Send`
- **`Build` and `Messages` receive the sender's `ctx`**: "Use the `ctx` that `Build` receives to read your configuration or build a URL", and for a notification, "Use its `ctx` to build URLs or read your configuration." It does not replace `SerializesModels`: "Load the models you need before you send the notification, and give the notification a field for each one, because a query in `Messages` runs again for every notifiable." Text is translated in the sender's language, in the recipient's when the recipient has a `PreferredLocale` method ("Give your `User` model a `PreferredLocale` method so Laravel automatically uses that locale whenever you send mail or a notification to that user"), or in the one you pass to `Locale`, so "translate your text inside the mailable's template, its `Build` method, or a notification's `Messages` method rather than in the handler that queues it"
- **Notifications are rendered at queue time too**: "`Queue` builds and renders every message right away", one job per notifiable and channel. There is no `database` channel (`port-missing-features`)
- **Broadcast payloads come from JSON**: "Laravel builds the broadcast payload from the event's JSON encoding, so the event's `json` tags decide what the browser receives." PHP sends public properties; Go sends exported fields, so tag a secret `json:"-"` as you would hide it from PHP's payload
- **Transactions**: mail, notifications and broadcasts queued with a transaction's `ctx` wait for the commit, and a rollback discards them. "`Send` doesn't wait for the commit, so queue the notifications you send inside a transaction"
- **Tested on go.laravel.com v0.7.0** (database queue, a mail transport that records what it delivers): the order's status changed from `pending` to `shipped`, and its email from `a@example.com` to `new@example.com`, after the email was queued and before the worker ran. The Incorrect `Queue` delivered one email, `Your order is pending.`; the Correct job delivered one email, `Your order is shipped.`; both went to `a@example.com`. A mailable whose `Build` called `urls.Route(ctx, "orders.show", m.OrderID)`, queued from a test, was delivered with `http://example.com/orders/7`. A mailable that translated its text with `lang.Get(ctx, ...)` in `Build`, queued three times, was delivered in English to a plain address, in Spanish to a recipient whose `PreferredLocale` returned `es` (no `Locale` call), and in French with `.Locale("fr")`. The notification and broadcasting rows rest on the docs; no lab test ran them for this rule

## Incorrect

Both versions send this mailable:

```go
package mails

import (
	"context"
	"fmt"

	"go.laravel.com/mail"

	"app/models"
)

type OrderStatus struct {
	Order models.Order
}

func (m OrderStatus) Build(ctx context.Context) mail.Message {
	return mail.Message{
		Subject: fmt.Sprintf("Order #%d", m.Order.ID),
		Text:    "Your order is " + m.Order.Status + ".",
	}
}
```

```go
package notify

import (
	"context"

	"go.laravel.com/mail"

	"app/mails"
	"app/models"
)

// ❌ Mail::to($order->email)->queue(new OrderStatus($order)): Queue renders the email now,
// so it shows the order as it is now, not as it is when the worker sends it
func OrderStatus(ctx context.Context, order models.Order) error {
	return mail.To(mail.Addr(order.Email)).Queue(ctx, mails.OrderStatus{Order: order})
}
```

## Correct

```go
package notify

import (
	"context"
	"time"

	"go.laravel.com/mail"
	"go.laravel.com/queue"

	"app/mails"
	"app/models"
)

// SendOrderStatus keeps the address the email was meant for when it was
// queued, as PHP's Mail::to($order->email) did, and reads the order again
// when the worker runs
type SendOrderStatus struct {
	To    string       `json:"to"`
	Order models.Order `queue:"model"`
}

func (SendOrderStatus) JobOptions() queue.Options {
	return queue.Options{Tries: 3, Backoff: []time.Duration{10 * time.Second, time.Minute}}
}

func (j SendOrderStatus) Handle(ctx context.Context) error {
	return mail.To(mail.Addr(j.To)).Send(ctx, mails.OrderStatus{Order: j.Order})
}

// ✅ The email shows the order as of sending, as a queued mailable did on PHP
func OrderStatus(ctx context.Context, order models.Order) error {
	_, err := queue.Dispatch(ctx, SendOrderStatus{To: order.Email, Order: order})
	return err
}
```

List `notify.SendOrderStatus{}` in `jobs.All` (`port-plan`). When the email should show the order as it was when the customer acted, such as a receipt, plain `Queue` is the right call.

Reference: `<docs>/mail.md` (Writing mailables, Sending mail, Queueing mail, Testing) · `<docs>/notifications.md` (Writing notifications, Notifiables, Sending notifications, Queueing notifications) · `<docs>/broadcasting.md` (Broadcasting events, The payload, Queues and transactions) · `<docs>/queues.md` (Models in jobs) · `<docs>/localization.md` (Queued jobs and emails, Writing in the recipient's language, User preferred locales) · Internal: `async-jobs-and-queues`, `port-plan`, `port-missing-features`, `test-pest-to-go-test`

---

## Port Pest Tests to go test, and Keep the Client ActingAs Returns

**Impact: HIGH (Prevents ported tests that send every request as a guest and pass whatever the page shows a logged-in user)**

## In Laravel PHP

```php
uses(RefreshDatabase::class);

test('the account page hides other users', function () {
    $user = User::factory()->create();
    $other = User::factory()->create();

    $this->actingAs($user);

    $this->get('/account')
        ->assertOk()
        ->assertSee($user->email)
        ->assertDontSee($other->email);
});
```

## What Changes

| Pest / PHPUnit | Go (`laraveltest`) |
|---|---|
| `uses(RefreshDatabase::class)` | `laraveltest.RefreshDatabase`, already in the app's `tests.New` |
| `test('...', fn)`, `it('...')` | `func TestX(t *testing.T)` in `tests/feature/*_test.go`, package `feature_test` |
| `$this->get('/')->assertOk()` | `client.Get("/").AssertOK()` |
| `$this->get(route('posts.show', $post))` | `client.GetRoute("posts.show", &post)` |
| `assertSeeText`, `assertDontSeeText`, `assertSeeTextInOrder` | `AssertSeeText`, `AssertDontSeeText`, `AssertSeeTextInOrder` |
| `$this->actingAs($user)` | `client.ActingAs(&user)`, which returns a new client |
| `User::factory()->create()` | `client.Create(factories.User)` |
| `assertDatabaseHas('posts', [...])` | `client.AssertDatabaseHas("posts", db.Values{...})` |
| `Post::find($id)`, `$post->refresh()` in a test | `client.Find[models.Post](id)`, `client.Refresh(&post)` |
| `Queue::fake()`, `Mail::fake()`, `Event::fake()`, `Http::fake()`, `Notification::fake()` | `queuetest.New(client)`, `mailtest.New(client)`, `eventtest.New(client)`, `httpclienttest.New(client)`, `notificationtest.New(client)` |
| `Storage::fake('public')` | `tests.New(t, laraveltest.FakeDisk("public"))` |
| `$this->travel(3)->days()` | `client.Travel(72 * time.Hour)` |
| `$this->artisan('x')->assertSuccessful()` | `client.Command("x").AssertSuccessful()` |
| `config([...])` in a test, `phpunit.xml` env | `tests.New(t, laraveltest.Env(map[string]string{...}))`; `tests/tests.go` and `.env.testing` for every test |
| `$this->instance(Foo::class, $mock)` | set a field on `services.From(client.Context())` |
| `php artisan test --parallel` | `t.Parallel()`; `go test ./...` runs packages at once |
| Mockery | none; a fake type behind an interface field, or an `httptest.Server` |

- **`ActingAs` returns a copy**: "To send a request as a user, create one with a factory and pass it to `ActingAs`, which returns a client whose requests are that user's" Pest's `$this->actingAs($user);` changes the test case for the rest of the test; `client.ActingAs(&user)` on a line of its own changes nothing, and `go vet` does not flag the unused result. Keep the returned client (`member := client.ActingAs(&user)`) and send every request through it
- **A guest request passes checks for absence**: `AssertDontSee` and other checks that something is missing are where the dropped `ActingAs` hides, because a guest's login redirect or `401` shows nothing either. Assert something only the user can see (`AssertOK().AssertSee(user.Email)`) in the same chain
- **Assertions don't stop the test**: "When an assertion fails, it reports the failure on the test, with what it expected and the response it got, and the test carries on." Return or call `t.FailNow()` yourself when later lines depend on an earlier result
- **Each `tests.New` is a new app**: "Each call to `tests.New` builds a new application that has its own services, clock, sessions, and configuration, so one test can't change what another sees"
- **One fake of each kind**: "An application holds one fake of each kind, so a second call to the same package's `New` for one client fails the test. Keep the fake that the first call returned"
- **Port the test before the feature** (`port-plan`): a ported Pest test that passes against the Go app is the check that the feature is done
- **Tested on go.laravel.com v0.7.0**: both test files below run in the lab under `go test ./...`. On `/account` behind `auth.Authenticate`, the Incorrect test passed, and a lab test sending the same statement form asserted that its request got `401` (the lab app has no `login` route, so guests get `401` instead of a redirect). The same statement form against a route that listed every user's email passed `AssertDontSee(other.Email)` with status `401`, while the kept client got `200` and saw the other user's email, so the Correct form catches that leak. The Correct test passed, which asserts `200`, the user's own email and not the other user's. `client.GetRoute` with a post visited its named route, `AssertSeeText("Fish & chips")` matched a body holding `Fish &amp; chips`, and `client.Refresh` read a vote that a request had added to a post loaded with `client.Find`. The fakes, factory and time rows rest on the docs; no lab test ran them for this rule

## Incorrect

```go
package feature_test

import (
	"testing"

	"app/database/factories"
	"app/tests"
)

func TestAccountPageHidesOtherUsers(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	other := client.Create(factories.User)

	// ❌ $this->actingAs($user); ported as a statement: ActingAs returns a new client and
	// leaves client a guest, so this passes whatever /account shows a logged-in user
	client.ActingAs(&user)
	client.Get("/account").AssertDontSee(other.Email)
}
```

## Correct

```go
package feature_test

import (
	"testing"

	"app/database/factories"
	"app/tests"
)

func TestAccountPageHidesOtherUsers(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	other := client.Create(factories.User)

	// ✅ Keep the client ActingAs returns, and send the requests through it
	member := client.ActingAs(&user)
	member.Get("/account").AssertOK().AssertSee(user.Email).AssertDontSee(other.Email)
}
```

`/account` is a route in `routes/web.go` behind `auth.Authenticate` that shows the logged-in user's name and email. Every client made from `client` shares its cookies; for a second visitor, use `client.NewBrowser()`.

Reference: `<docs>/testing.md` (Writing tests, Configuring your tests, Named routes, Acting as a user, Content assertions, Testing the database, Fakes, Replacing dependencies, Time travel) · `<docs>/authentication.md` (Protecting routes, Redirecting guests) · `<docs>/factories.md` · Internal: `port-plan`, `app-config-env-services`, `app-console-logging-time`, `auth-login-and-guards`

---

## Deploy One Binary, and Move Worker Flags onto the Jobs

**Impact: HIGH (Prevents a queue worker that exits on every start, deploy scripts that call artisan commands that do not exist, and workers left running the old build)**

## In Laravel PHP

```php
// deploy.sh, run on the server for each release
// php artisan down
// composer install --no-dev --optimize-autoloader
// php artisan migrate --force
// php artisan optimize          (config:cache, route:cache, view:cache)
// php artisan storage:link
// php artisan queue:restart
// php artisan up
//
// /etc/supervisor/conf.d/worker.conf
// command=php /srv/app/artisan queue:work --tries=3 --timeout=90 --backoff=10

class ImportFeed implements ShouldQueue
{
    public function __construct(public int $feedId) {}
    public function handle(): void { /* ... */ }
}
```

## What Changes

| Laravel PHP | Laravel for Go |
|---|---|
| `composer install --no-dev`, upload the source | `npm run build`, then `go build -o app .` (`GOOS=linux GOARCH=amd64` to cross-compile) |
| a release directory with `vendor/` | one binary (code, migrations, seeders and views built in) plus `public/`, `storage/` and, with SSR, `bootstrap/ssr/` |
| php-fpm behind nginx | `./app` under a process manager; `SERVER_HOST=0.0.0.0` in a container |
| `php artisan optimize`, `config:cache`, `route:cache`, `view:cache` | none; drop them from the deploy script |
| `php artisan storage:link` | none; the `public` disk is served at `/storage` (a route, `GET\|HEAD\|PUT /storage/{path...}` named `storage.public`) |
| `php artisan down`, `php artisan up` | none; take the app offline at the load balancer or hosting platform |
| `php artisan migrate --force` | `./app migrate --force` |
| `queue:work --tries=3 --timeout=90 --backoff=10` | `./app queue:work`; `Tries`, `Timeout` and `Backoff` in the job's `JobOptions` |
| `php artisan queue:restart` | `./app queue:restart`, with a shared cache store |
| `* * * * * php artisan schedule:run` | `* * * * * cd /path/to/app && ./app schedule:run`; `./app schedule:interrupt` after a deploy with sub-minute tasks |
| php-fpm graceful reload | `SERVER_SHUTDOWN_TIMEOUT` (20 seconds by default) a little below the process manager's kill timeout |
| nginx `client_body_timeout` for slow uploads | `SERVER_BODY_TIMEOUT` (60 seconds by default), in seconds |

- **Build once, copy the binary**: "Your application compiles to a single binary, with your migrations, seeders, and views built in." There is no autoloader or config cache to warm; deploying is "replace the binary and restart the process"
- **Worker flags moved to the job**: `queue:work` has `--queue`, `--concurrency`, `--sleep`, `--max-jobs`, `--max-time` and `--stop-when-empty`, and no `--tries`, `--timeout` or `--backoff`. An unknown flag makes the worker exit before it takes a job, so a supervisor restarts it in a loop and the queue never drains. Retries default to one attempt ("By default, a job that returns an error or panics is attempted once and not retried"), so each job that relied on `--tries` needs `JobOptions` (`async-jobs-and-queues`)
- **`Timeout` cancels the attempt instead of killing the worker**: On PHP, when the PCNTL extension is available, a job that runs past `--timeout` kills the worker process by default. In Go, "When a job exceeds its `Timeout`, the worker ends the attempt's `ctx` and fails the attempt with a `*queue.TimeoutError`. Go can't stop a goroutine from outside", so a job that ignores `ctx` keeps running past its timeout. Pass `ctx` to every query and request in `Handle`
- **Restart workers on every deploy**: "A worker runs the code it was built with, so restart your workers on every deploy, as you restart the server." `queue:restart` reaches the workers only through a shared store: "Restart signals are coordinated through your default cache store, so use a shared store like `database` or `redis`." With `memory` it warns and still exits 0, so a deploy script does not notice
- **No maintenance mode**: "Laravel no longer has a maintenance mode." Laravel for Go removed the `down` and `up` commands; "To take an application offline during a deploy, use your load balancer or hosting platform instead." Drop `down` and `up` from the deploy script: each now exits with status 2 as an unknown command
- **Slow request bodies are cut off**: the server "ends a request whose body stops arriving for 60 seconds". If clients upload large files over slow networks, raise `SERVER_BODY_TIMEOUT`
- **`ASSET_URL` carried over from the PHP `.env` now applies**: since v0.7.0, "If your environment sets `ASSET_URL`, your pages now load their built Vite assets from that URL." Upload `public/build` to that CDN as part of the deploy, or remove the variable (from the upgrade guide; not run here)
- **Settings are read at startup**: a changed `.env` or environment variable takes effect when the process restarts
- **Production environment**: set `APP_ENV=production`, `APP_DEBUG=false`, a production `APP_KEY` (`./app key:generate --show`), `APP_URL` and `DATABASE_URL`. "Always set `APP_DEBUG` to `false` in production"
- **Uploads**: "A local `storage/` directory belongs to one server, and many hosts erase it on every deploy." Use an S3-compatible or Cloud disk for files users upload
- **Tested on go.laravel.com v0.7.0**: with one `ImportFeed` job on the database queue, `queue:work --tries=3 --timeout=90 --stop-when-empty` exited with code 2 and an `unexpected argument` error naming `--tries`, and the job stayed in `jobs`; `queue:work --stop-when-empty` with the Correct job exited 0 and emptied `jobs`. `optimize`, `config:cache`, `route:cache`, `view:cache`, `storage:link`, `tinker`, `migrate:rollback`, `down` and `up` each exited with code 2, with error output whose first line is ``unknown command `<name>` ``. With `CACHE_STORE=memory`, `queue:restart` exited 0, and its whole error output was "Cache store `memory` only reaches this process. Set `CACHE_STORE` to a shared store, such as `database`." followed by `Restart signal sent.`. A file stored under `storage/app/public` was served at `/storage/<path>`, and `route:list` showed `GET|HEAD|PUT  /storage/{path...}  storage.public`. No server was started and no real deploy was run, so the build, shutdown, `SERVER_BODY_TIMEOUT` and `SERVER_HOST` rows rest on the docs

## Incorrect

```ini
# /etc/systemd/system/app-worker.service, with the flags of the PHP worker
[Service]
WorkingDirectory=/srv/app
# ❌ queue:work has no --tries, --timeout or --backoff: it exits with status 2 on every start
ExecStart=/srv/app/app queue:work --tries=3 --timeout=90 --backoff=10
Restart=always
```

## Correct

```go
package deploy

import (
	"context"
	"time"

	"go.laravel.com/queue"
)

type ImportFeed struct {
	FeedID int64 `json:"feed_id"`
}

// ✅ --tries=3 --timeout=90 --backoff=10 move from the worker's command line onto the job;
// the worker runs as plain `./app queue:work`
func (ImportFeed) JobOptions() queue.Options {
	return queue.Options{
		Tries:   3,
		Timeout: 90 * time.Second,
		Backoff: []time.Duration{10 * time.Second},
	}
}

func (j ImportFeed) Handle(ctx context.Context) error {
	return nil
}
```

```ini
# /etc/systemd/system/app-worker.service
[Service]
WorkingDirectory=/srv/app
ExecStart=/srv/app/app queue:work --concurrency=4
Restart=always
KillSignal=SIGTERM
# More than twice the longest job's Timeout, so a timed-out job can still run Failed
TimeoutStopSec=200
```

The deploy script becomes: build (`npm run build`, `go build -o app .`), copy the binary and `public/`, `./app migrate --force`, restart the server, `./app queue:restart`. `Handle` here stands for the import; give the job a real body and list it in `jobs.All`.

Reference: `<docs>/deployment.md` (Building for production, What goes on the server, Environment configuration, Running the server, Limiting connections, Stopping gracefully, Running migrations, Queue workers and the scheduler) · `<docs>/queues.md` (Retries and timeouts, Worker options, Running workers in production, Restarting workers) · `<docs>/filesystem.md` (The public disk) · `<docs>/upgrade.md` (Behavioral changes and optional cleanups) · Internal: `async-jobs-and-queues`, `port-missing-features`, `app-config-env-services`, `app-cache-storage-http`

---

## Port Blade Views to Go Templates, With Fallbacks for Null and Typed Data

**Impact: MEDIUM (Stops pages that print <nil> for a null column, and pages that fail with a 500 on a misspelled field Blade would have rendered as empty)**

## In Laravel PHP

```php
// PostController
public function show(Request $request, Post $post): View
{
    Gate::authorize('view', $post);

    return view('posts.show', ['post' => $post, 'website' => $request->query('website')]);
}

// resources/views/posts/show.blade.php: body is a nullable column
// <article>
//     <h1>{{ $post->title }}</h1>
//     <p class="body">{{ $post->body }}</p>
//     <a class="site" href="{{ $website }}">Website</a>
// </article>
```

## What Changes

| Blade | Go `html/template` view |
|---|---|
| `resources/views/posts/show.blade.php`, `view('posts.show', [...])` | `resources/views/posts/show.html`, `web.View("posts.show", data)` |
| `{{ $post->title }}` | `{{.Post.Title}}` |
| `{!! $html !!}` | pass a `template.HTML` from the handler |
| `{{ $bio ?? 'None' }}` | `{{.Bio \| default "None"}}` is a fallback for any empty value (`""`, `0`, `false`, nil). For a fallback on nil only, test the pointer: `{{if .Bio}}{{.Bio}}{{else}}None{{end}}` on a `*string` |
| `@if`, `@foreach`, `@forelse` | `{{if}}`, `{{range}}`, `{{range}}...{{else}}` |
| `@extends`, `@section`, `@yield` | `{{template "layout" .}}`, `{{define "content"}}`, `{{block}}` |
| `@include('posts.card', [...])` | `{{template "posts.card" (dict "Post" . "Compact" true)}}` |
| `<x-card>` components | views called with `dict` and `render` |
| `@csrf`, `@method('PUT')` | `{{csrfField}}`, `{{methodField "PUT"}}` |
| `@error('title')`, `old('title', $book->title)` | `{{with error "title"}}`, `{{old "title" .Book.Title}}` |
| `@auth`, `@guest`, `auth()->user()` | `{{if auth}}`, `{{if guest}}`, `{{with user}}` |
| `@can('update', $post)` | `{{if can (updatePost .Post)}}` |
| `session('status')` | `{{with session "status"}}` |
| `@vite(...)`, `route(...)` | `{{vite ...}}`, `{{route ...}}` |
| `{{-- comment --}}` | `{{/* comment */}}` |
| `View::share` | `return next(view.Share(r, key, value))` in middleware (it returns a copy of the request), read with `{{shared "key"}}` |

- **Views call only what they are given**: Blade compiles to PHP, so any PHP expression works in it. A Go view reads exported fields and calls the functions in its function map; add your own, such as policy functions, to `ViewFuncs`
- **A missing field is a 500**: Blade renders a misspelled model attribute as empty, unless `Model::preventAccessingMissingAttributes()` is on. "A view fails to render when it reads a field that its data doesn't have (like a misspelled `{{.Titel}}`)." Pass a struct per page, so the compiler checks what handlers send; with a `map[string]any`, "a misspelled key then renders nothing rather than failing"
- **Null is not empty**: Blade prints nothing for `null`. In Go, "A nil pointer that you display on its own renders as `<nil>`, so give a nullable column a fallback with `default`"
- **Escaping knows the context**: "A `javascript:` link that a user typed renders as `#ZgotmplZ`, which goes nowhere". Blade's `{{ }}` escapes HTML only; nothing to port, but do not rebuild Blade's behaviour with `template.HTML`
- **Tested on go.laravel.com v0.7.0**: with `body` NULL, the Incorrect view rendered `<p class="body">&lt;nil&gt;</p>`, and `?website=javascript:alert(1)` rendered `href="#ZgotmplZ"`. `{{.Post.Titel}}` answered `500` with an error containing `executing "port.typo" at <.Post.Titel>: can't evaluate field Titel`. The Correct view rendered `<p class="body">No body yet.</p>`, and answered `404` for a draft to a guest and `200` to its author

## Incorrect

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
	"app/policies"
)

// Show answers GET /posts/{post}.
// Blade: <p>{{ $post->body }}</p>, where body is a nullable column.
func Show(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Authorize(r, policies.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	return web.View("port.bad", map[string]any{"Post": post, "Website": r.URL.Query().Get("website")})
}

// Typo answers GET /posts/{post}/typo.
// Blade: {{ $post->titel }} renders nothing for a missing attribute.
func Typo(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Authorize(r, policies.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	return web.View("port.typo", map[string]any{"Post": post})
}
```

`resources/views/port/bad.html`:

```html
<article>
    <h1>{{.Post.Title}}</h1>
    <p class="body">{{.Post.Body}}</p>
    <a class="site" href="{{.Website}}">Website</a>
</article>
```

`resources/views/port/typo.html`:

```html
<h1>{{.Post.Titel}}</h1>
```

## Correct

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
	"app/policies"
)

type ShowPage struct {
	Post    models.Post
	Website string
}

// Show answers GET /posts/{post}.
func Show(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Authorize(r, policies.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	return web.View("port.good", ShowPage{Post: post, Website: r.URL.Query().Get("website")})
}
```

`resources/views/port/good.html`:

```html
<article>
    <h1>{{.Post.Title}}</h1>
    <p class="body">{{.Post.Body | default "No body yet."}}</p>
    <a class="site" href="{{.Website}}">Website</a>
</article>
```

Reference: `<docs>/views.md` (Creating and rendering views, Passing data to views, Sharing data with all views, Passing markup) · `<docs>/templates.md` (Escaping, Missing data, Layouts, Including views, Components, Forms and CSRF, Validation errors and old input, Users and abilities, Session data, Comments) · Internal: `view-inertia`, `auth-policies`

---

## Port Inertia Props by Behaviour, Not by Name

**Impact: MEDIUM (Stops a prop meant for partial reloads being queried and sent on every first visit)**

## In Laravel PHP

```php
public function show(Post $post): Response
{
    Gate::authorize('view', $post);

    return Inertia::render('Posts/Show', [
        'post' => $post,
        // Never on the first visit; only when a partial reload asks for it.
        'comments' => Inertia::lazy(fn () => $post->comments),
    ]);
}
```

## What Changes

| Laravel PHP (inertia-laravel) | Laravel for Go |
|---|---|
| `HandleInertiaRequests` middleware | `inertia.Middleware{Share: share}` in the `web` group, in `bootstrap/app.go` |
| `share()` | `func share(r *web.Request) (inertia.Props, error)` |
| `Inertia::share()` | `inertia.Share(r, key, value)` |
| `Inertia::render('Users/Show', [...])` | `inertia.Render("Users/Show", inertia.Props{...})` |
| `Route::inertia('/about', 'About')` | `route.Inertia("/about", "About")` |
| A closure prop `fn () => ...` | `inertia.Lazy(fn)`, or a plain `func(context.Context) (T, error)` |
| `Inertia::lazy(fn)`, `Inertia::optional(fn)` | `inertia.Optional(fn)` |
| `Inertia::defer(fn, 'group')` | `inertia.Defer(fn, "group")` |
| `Inertia::always`, `Inertia::merge`, `Inertia::deepMerge`, `Inertia::once`, `Inertia::scroll` | `inertia.Always`, `inertia.Merge`, `inertia.DeepMerge`, `inertia.Once`, `inertia.Scroll` |
| `'auth.user' => $request->user()` in `share()` | `"auth.user": models.CurrentUser(r)` |
| `->with('success', ...)` shared as a `flash` prop | `inertia.Flash(r, key, value)`, read from the page's own `flash` field (`usePage().flash`), not from `usePage().props.flash` |
| `Inertia::location($url)` | `inertia.Location(url)` |
| A `419` check in the exception handler that sends an expired Inertia form back | a `Render` function in `web.Errors` that matches `middleware.ErrCSRFTokenMismatch` with `errors.Is` (the status is `403`, not `419`) |
| `assertInertia(fn (Assert $page) => ...)` | `AssertInertia`, `AssertProp`, `AssertPropCount`, `AssertPropMissing`, `ReloadOnly` |

- **Same word, other meaning**: in inertia-laravel, `Inertia::lazy()` and `Inertia::optional()` leave the prop out of the first visit and send it only when a partial reload asks for it. Go's `inertia.Lazy` is the closure prop: "Evaluated only when the response includes the prop", and a first visit includes it. The Go name for the PHP behaviour is `inertia.Optional`: "Sent only when a partial reload explicitly requests it."
- **Shared props run before the handler**: "`Share` runs on every request before your handler." Wrap a shared value that the handler changes in `inertia.Lazy`, as a closure did in `share()`
- **Only behind `inertia.Middleware`**: new apps append it to the `web` group, so "Calling `inertia.Render` on a route outside the `web` group (for example, a route in `routes/api.go`) returns a server error." What it needs is the middleware, not the group
- **Flash moved**: `inertia.Flash` "delivers the value in the page's `flash` field rather than its props". If the PHP app shared session flash as a `flash` prop, change the frontend to read `usePage().flash`
- **An expired form is a `403`, not a `419`**: a failed CSRF check "receives a `403` `middleware.ErrCSRFTokenMismatch` error" with an `X-CSRF-Error: token-mismatch` header. Port PHP's `$response->getStatusCode() === 419` check to `errors.Is(err, middleware.ErrCSRFTokenMismatch)`, as the Expired pages section shows; a check on `403` alone would also send authorization denials back to the form. Frontend code that looked for `419` checks the header instead
- **Partial reloads run the handler too**: check access before building props, so a stranger's partial reload of `comments` on a draft gets the same `404` as the visit
- **Tested on go.laravel.com v0.7.0**: with one comment "Nice" on a published post, the `inertia.Lazy` page sent `comments` on the first visit (`comments.0.body` was "Nice"). The `inertia.Optional` page left `comments` out of the first visit, and a partial reload of `comments` returned it. For a draft, a guest got `404` on the visit, a guest and another user got `404` on a partial reload of `comments`, and the author got `200`. A cross-site `POST` without a token answered `403` with `X-CSRF-Error: token-mismatch`; with the guide's `renderError` as `Errors.Render`, the same `POST` as an Inertia visit answered `303` with `status` in the session, and a policy denial on an Inertia visit still answered `403`

## Incorrect

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/inertia"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
	"app/policies"
)

// Show answers GET /posts/{post}.
// PHP: 'comments' => Inertia::lazy(fn () => $post->comments) — sent only
// when a partial reload asks for it.
func Show(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Authorize(r, policies.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	comments := model.Query[models.Comment]().WhereEq("post_id", post.ID)

	return inertia.Render("Posts/Show", inertia.Props{
		"post":     post,
		"comments": inertia.Lazy(comments.Get),
	})
}
```

## Correct

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/inertia"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
	"app/policies"
)

// Show answers GET /posts/{post}.
func Show(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	if err := auth.Authorize(r, policies.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	comments := model.Query[models.Comment]().WhereEq("post_id", post.ID)

	return inertia.Render("Posts/Show", inertia.Props{
		"post":     post,
		"comments": inertia.Optional(comments.Get),
	})
}
```

Reference: `<docs>/inertia.md` (The Inertia middleware, Rendering pages, Deferred props, Load when visible, Lazy and other props, Shared data, Flash data, Redirects, Expired pages, Testing partial reloads) · `<docs>/csrf.md` (How Laravel protects your application) · Internal: `view-blade-to-templates`, `auth-policies`, `http-responses-errors`, `test-pest-to-go-test`
