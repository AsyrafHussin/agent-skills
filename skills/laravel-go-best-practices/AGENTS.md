# Laravel for Go Best Practices - Complete Guide

**Version:** 1.5.0
**Laravel for Go:** 0.7.x (tested 0.7.0)
**Go:** 1.27+
**Organization:** AsyrafHussin
**Date:** January 2027

## Overview

Best practices for apps built with Laravel for Go (the `go.laravel.com` module). Contains 44 rules across 7 categories. Each rule shows the common version, usually code that compiles but behaves wrongly, and the version to write. Every Go example compiles against `go.laravel.com` v0.7.0, and each "Tested on go.laravel.com v0.7.0" note records what a test on that version showed.

Laravel for Go is in beta: check APIs against the docs bundled with the installed version (`go list -m -f '{{.Dir}}/docs' go.laravel.com` prints their path). This guide complements the nine skills a new app ships in `.agents/skills/`; use their `upgrading-laravel-go` skill to move an app to a new release. For the React side of an Inertia app use `laravel-inertia-react`.

## Categories

This guide is organized into 7 categories:

1. **Data** (CRITICAL) — Updates, defaulted columns, hooks, transactions and the commit, eager loading, OrWhere groups, sorting, nullable columns, chunking, pagination
2. **Authorization** (CRITICAL) — Nested routes, form authorization, Exists rules, guest abilities, two-factor on every sign-in path, login, token scopes
3. **Architecture** (HIGH) — Settings in services.New, services without request state
4. **HTTP** (HIGH) — Partial updates, error statuses, response structs, shared props, middleware order, signed URLs, GET routes
5. **Runtime** (HIGH) — Work after the response, the HTTP client, the clock
6. **Background Work** (HIGH) — Retries, missing models, job names, listener errors, workflows, the scheduler
7. **Operations** (MEDIUM) — Debug mode, private files, the cache store, deployment, key rotation, paths, assets, logging

## Reviewing Laravel for Go Code

1. **Build, vet and test**: `go build ./...`, `go vet ./...`, `go test ./...` (and `go test -race ./...` where the environment allows). The compiler already rejects misspelled form fields in `rule.Field(&f.X, ..)`; it does not catch the mistakes below, which all compile
2. **Search for these patterns.** A match is a place to read, not a finding

| Search for | What to confirm | Rule |
|---|---|---|
| `model.Save(` | The struct was loaded in this request and every field is meant to be written; otherwise `model.Update` with the changed columns, `Increment` for counters | `data-update-not-save` |
| `db.Transaction(r,` and code inside the callback that uses `r` | Every call inside uses the callback's `ctx` (or `db.Outside(ctx)` on purpose) | `data-transactions-use-the-callback-ctx` |
| `.Send(` of mail or notifications, HTTP calls inside `db.Transaction` | `Queue`, `db.AfterCommit`, or a queued job | `data-side-effects-after-commit` |
| `model.Create`, `Increment`, `Delete`, conditional updates outside `db.Transaction` that must not repeat | A trusted key with a unique index and `InsertOrIgnore` or `model.FirstOrCreate` (user in the lookup); rows-affected 0 or not-found may be the request's own retried write | `data-side-effects-after-commit` |
| `OrWhere` after `model.Related`, a scope, or a `user_id`/team condition | The or-conditions are inside `WhereGroup` | `data-group-or-conditions` |
| `db:",default"` on non-pointer fields | The zero value never needs to be stored | `data-default-columns-need-pointers` |
| `.Update(` / `.Delete(` on `model.Query`, `model.Upsert`, `model.InsertMany` on models with hooks or listeners | Nothing in a hook or listener must run | `data-bulk-writes-skip-hooks` |
| Reads of relationship fields (`post.User.`, `range post.Comments`) | `With`/`Load` on that query; nil checks for nullable `belongs_to`; `RelationLoaded`, not `== nil`, to decide whether to load | `data-eager-load` |
| `OrderBy(` / `OrderByDirection(` with request input | An allow-list and `db.ParseDirection` | `data-sort-allowlist` |
| Plain fields (not pointers or NULL-scanning types such as `sql.NullString`) for `.Nullable()` columns; `Avg[`, `Min[`, `Max[` that can return NULL (no matching rows, or only NULL values), into a type that cannot hold NULL | Pointer or NULL-scanning types | `data-nullable-columns-and-aggregates` |
| `.Chunk(` with writes in the loop | `ChunkByID` | `data-chunk-by-id-when-writing` |
| `Paginate(`; `.Appends(` / `.WithQueryString(` on their own line | An order ending in a unique column; the returned paginator is used | `data-pagination-keep-filters` |
| Routes with two model parameters (`/{a}/.../{b}`) | The child is found through the parent with `model.Related(..).FromRoute` | `auth-scope-nested-routes` |
| `r.Bind[` / `BindInto(` | The type has no `Authorize` method, or the handler authorizes itself | `auth-validate-runs-authorize` |
| `model.Exists[` in rules, then writes by those IDs | The rule and the write are both limited to the user's rows | `auth-exists-is-not-ownership` |
| `auth.Ability` for pages guests can see; `CurrentUser(r).` on guest routes | `auth.GuestAbility` and nil checks | `auth-guest-abilities` |
| `auth.Login(` after a password reset or sign-up; `auth.Validate(` then `auth.CreateToken(` | Users with two-factor turned on go through `auth.LoginWithTwoFactor`, or `auth.VerifyTwoFactor` before a token | `auth-two-factor-on-every-login` |
| Login and sign-up forms; `auth.Attempt(`; `rate.Attempt(` or `rate.Hit(` around a login; `ThrottlePer...` without `WithBucket` | `transform:"lowercase"` on the email; no limit of your own keyed on the email; a bucket per sensitive route | `auth-login-email-and-throttle` |
| `auth.CreateToken(` without `WithScopes`; API routes that write without `auth.RequireScopes` or `auth.TokenCanFor` | Scopes from an allow-list, checked on each writing route | `auth-personal-access-token-scopes` |
| `os.Getenv(` | Read in `services.New` or config through `*config.Env` | `arch-env-through-services` |
| Fields on service structs that are set after `services.New` | Request values passed as arguments; shared state behind a mutex | `arch-services-hold-no-request-state` |
| `*string` fields in update forms copied into `db.Values` | `validation.Sometimes` when the client may leave fields out | `http-partial-updates` |
| `errors.New` / `fmt.Errorf` without `%w` for user mistakes returned to handlers | A `StatusCode` method or `web.Errorf` | `http-errors-with-status` |
| Models in `inertia.Props`, `web.JSON`, or `Share` (including models loaded with `With`) | A response struct | `http-responses-send-only-needed`, `http-inertia-shared-props` |
| `m.Web.Append` and `m.Global` with middleware that reads the user | Appended after `auth.Session` | `http-middleware-after-auth-session` |
| `ValidateSignature` routes whose handlers call `r.Bind` or `r.Validate` | Signed values come from `r.PathValue` or the query | `http-signed-urls-read-the-url` |
| `route.Get(` handlers that write or delete, signed routes included | `Post`, `Put`, `Patch` or `Delete`; for an emailed link, a GET page that posts back | `http-no-writes-on-get` |
| `go func` in handlers; closures given to `cache.Flexible` or `r.Background` that use `r` | `r.Background`/`task`, and the `ctx` they give | `run-background-not-go-func` |
| `httpclient.` calls without `EnsureSuccessful`; `.Retry(` on POST | Status checked; timeouts; a key the provider deduplicates | `run-http-client` |
| `time.Now(`; `==` on times read back; `.Format(` on stored times | `date.Now(ctx)`; `Equal`; `In(location)` | `run-time-and-clock` |
| Jobs without `JobOptions`; jobs that call `queue.Release` | `Tries`/`Backoff`, or `RetryFor` | `jobs-retries-are-opt-in` |
| `queue:"model"` fields on jobs that must not vanish | `FailWhenMissingModels` | `jobs-missing-models` |
| Workflow `Handle` methods: code outside `run.Do`/`run.Step`, `defer`, step names in loops | Side effects in steps; unique names | `jobs-workflow-replay` |
| `event.Dispatch(` whose error goes to `web.Fail`; `laravel.Listen` for mail or HTTP | `laravel.Report`; `laravel.ListenQueued` | `jobs-listener-errors` |
| Job types without `JobName`; `queue.Dispatch(ctx, &` | `JobName`; value dispatch | `jobs-stable-names` |
| `DailyAt`, `At`, `Between` in `commands/schedule.go`; one job type scheduled twice | UTC times; `Name` per task; a shared cache | `jobs-schedule-utc-names-and-locks` |
| `web.Abortf(500` / `web.Abort(5..` with error text; `Render` functions; `APP_DEBUG` in production | `web.Fail` with `%w`; `web.PublicMessage`; debug off | `ops-debug-and-error-messages` |
| `storage.Use("public")` for invoices, exports, documents | A private disk (`FILESYSTEM_DISK` not `public`) and an authorizing download handler | `ops-private-files` |
| Production `CACHE_STORE` | `database` or `redis` | `ops-shared-cache-store` |
| Deploy scripts, process-manager units, load balancer checks | Listen address, stop timeout, `migrate --force`, `queue:restart`, a readiness check | `ops-deploy-checklist` |
| Changes to `APP_KEY` | `APP_PREVIOUS_KEYS`, except for a leaked key | `ops-app-key-rotation` |
| `os.ReadFile("storage/`, `os.Open("public/` | `StoragePath` / `PublicPath` or the `storage` package | `ops-paths-from-base-path` |
| Build and deploy steps that copy `public/` | `npm run build` first; `public/hot` excluded; restart after a rebuild | `ops-frontend-assets` |
| `slog.Info(`, `log.Printf(`, `fmt.Sprintf` inside log messages | `slog.InfoContext(ctx, ..)` with fields; no secrets | `ops-logging-with-context` |

3. **Report each finding** with the file and line, what happens (with the status code or the data affected), the rule, and the fix from the rule's Correct example.

### References

- [Laravel for Go](https://laravel.com/go)
- [Laravel for Go documentation](https://laravel.com/go/docs)
- [laravel/go skeleton](https://github.com/laravel/go)
- [laravel/go-framework](https://github.com/laravel/go-framework)


---

## Update the Columns That Changed, Not the Whole Struct

**Impact: CRITICAL (Prevents writes that set every column the struct does not hold to NULL, 0 or false, and lost updates from stale copies)**

## Why It Matters

- **`Save` writes every column**: "`model.Save` writes every column except `id` and `created_at`, refreshes `updated_at`, and reloads the stored row". A struct built from a form, or from part of a row, overwrites every field it does not hold with its zero value. `db:",default"` does not help here: the default is used only when the row is created
- **A stale copy undoes other writes**: two requests load the same post, one adds votes, the other changes the title and calls `Save`, which writes the old vote count back. "To atomically adjust a numeric counter (like a post's vote count) without lost updates under concurrency, use `model.Increment` or `model.Decrement`"
- **`Update` writes only what you name**: "`model.Update` writes only the columns you specify along with `updated_at`, then reloads the updated fields onto the struct"
- **`Update` compares against the struct, not the row**: it "compares each value against the model's current field and skips the query, `Updating` hook, and `Updated` event when nothing changed". Writing a value from an old copy that already holds it does nothing and returns `nil`; reload the model first (or lock it, see `data-transactions-use-the-callback-ctx`) when it may have changed since it was read
- **Tested on go.laravel.com v0.7.0** (PostgreSQL 18): `Save` on a struct holding only the ID, owner and new title set `body` to NULL, `votes` to 0, `status` to `""` and `published` to false; `Save` on a copy loaded before another request's `Increment(.., 5)` put `votes` back to 0; `Update` with only `title` kept the other columns; another user's vote on a draft got `403`; through `Routes`, a guest's vote got `401` and the eleventh vote in a minute got `429`

## Incorrect

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type UpdatePost struct {
	Title string `json:"title"`
}

func (f *UpdatePost) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Title, rule.Required, rule.Max(255)))
}

// ❌ The new struct holds only three fields, so Save sets body, votes, status and
// published back to their zero values
func Update(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.UpdatePost(&post)); err != nil {
		return web.Fail(err)
	}
	form, err := r.Validate[UpdatePost]()
	if err != nil {
		return web.Fail(err)
	}

	changed := models.Post{ID: post.ID, UserID: post.UserID, Title: form.Title}
	if err := model.Save(r, &changed); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Correct

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/middleware"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type UpdatePost struct {
	Title string `json:"title"`
}

func (f *UpdatePost) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Title, rule.Required, rule.Max(255)))
}

// ✅ Only the title (and updated_at) is written
func Update(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.UpdatePost(&post)); err != nil {
		return web.Fail(err)
	}
	form, err := r.Validate[UpdatePost]()
	if err != nil {
		return web.Fail(err)
	}

	if err := model.Update(r, &post, db.Values{"title": form.Title}); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

// ✅ Counters change in SQL (votes = votes + 1), so concurrent votes are all kept; only posts
// the user may see take votes
func Vote(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}
	if err := model.Increment(r, &post, "votes", 1); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

// ✅ Only logged-in users vote, and not without limit
func Routes(route *routing.Router) {
	route.Post("/posts/{post}/vote", Vote).Middleware(auth.Authenticate{}, middleware.ThrottlePerMinute(10).WithBucket("votes"))
}
```

`models.ViewPost` is the app's copy of the `ViewPost` policy from `auth-guest-abilities`. `Increment` is atomic but not exactly once: after a dropped connection it can add twice (`data-side-effects-after-commit`), so a vote that must count once per user is a row with a unique (`user_id`, `post_id`) index.

## Why

- **A form changes only its own fields**: columns it does not send keep their values
- **Concurrent writers do not undo each other**: each request writes only its own columns, and counters change in SQL
- **Use `Save` only on a model you just loaded and changed in the same request**, when every column is meant to be written

Reference: `<docs>/models.md` (Updating models, Saving every column, Incrementing a column) · Internal: `http-partial-updates`, `data-transactions-use-the-callback-ctx`

---

## Inside db.Transaction, Pass the Callback's ctx to Every Call

**Impact: CRITICAL (Prevents writes that survive a rollback, and jobs and events that run for data that was never committed)**

## Why It Matters

- **The transaction lives in the callback's `ctx`, not in `r`**: "The function receives a context that's in the transaction, and every query you run with it joins the transaction". "Any call that passes `r` instead of `ctx` runs outside the transaction and will not roll back on error"
- **Jobs and events wait for the commit only with that `ctx`**: "When you dispatch a job inside a database transaction with the transaction's `ctx`, Laravel waits until the outermost transaction commits before pushing the job onto the queue, and discards it if the transaction rolls back". Dispatched with `r`, the job is pushed at once: a worker can run it before the row is visible, and it still runs when the transaction rolls back. Events are the same: "A context from outside the function (like a handler's `r`) isn't in the transaction, so its dispatch runs the listeners at once, before the commit"
- **Tests show the mistake differently from production**: the test already runs in a transaction, so the handler's transaction is a savepoint, and a query with the outer context fails with `db.ErrSavepointOpen` (a `500`) instead of writing outside the transaction. "Inside a nested `db.Transaction`, run queries with the `ctx` that the inner function receives, because a query with the outer function's `ctx` fails with the same error"
- **Read, check and write under a lock**: "When two concurrent requests read and update the same row, like an account balance, one write can silently overwrite the other. Inside a transaction, you can prevent race conditions with `LockForUpdate`". "SQLite doesn't support row-level locks, so both methods do nothing there", and SQLite allows one writer at a time
- **Tested on go.laravel.com v0.7.0** (PostgreSQL 18): under the test's transaction, the Incorrect handler's `model.Decrement` with `r` failed with `db.ErrSavepointOpen` (`500`), and with the `sync` queue a job dispatched with the outer context in a transaction that then rolled back ran once, while one dispatched with `ctx` did not run. With no test transaction, as production runs: when the order insert failed (a check constraint refused it) and the transaction rolled back, the Incorrect handler answered `500` and the stock it had decremented with `r` stayed at 0, while the Correct one left it at 1; a job dispatched with the outer context was already in the `jobs` table, seen from another connection, before the commit and stayed there after the rollback, while one dispatched with the transaction's `ctx` appeared only after a commit. On a SQLite file with no test transaction, the Incorrect handler's write with `r` waited for the transaction's own write lock, failed after 5 seconds with "database is locked", and left the stock, the orders and the jobs table unchanged. MySQL and MariaDB rest on the docs

## Incorrect

```go
package orders

import (
	"context"
	"net/http"

	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/queue"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/jobs"
	"app/models"
)

type PlaceOrder struct {
	ProductID int64 `json:"product_id"`
}

func (f *PlaceOrder) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.ProductID, rule.Required, model.Exists[models.Product]()))
}

// ❌ The stock change and the job use r, so they run outside the transaction: on MySQL, MariaDB
// and PostgreSQL the stock change is not undone on rollback and the job is pushed before the
// commit, even on rollback (on a SQLite file the stock change waits for the transaction's own
// write lock and fails with "database is locked"; an in-memory database has one connection,
// which the transaction holds, so the change waits for it; either way the handler never
// reaches the dispatch)
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[PlaceOrder]()
	if err != nil {
		return web.Fail(err)
	}
	user := models.CurrentUser(r) // the route is behind auth.Authenticate, so user is not nil

	err = db.Transaction(r, func(ctx context.Context) error {
		product, err := model.Find[models.Product](ctx, form.ProductID)
		if err != nil {
			return err
		}
		if product.Stock < 1 {
			return web.Errorf(http.StatusConflict, "This product is out of stock.")
		}
		if err := model.Decrement(r, &product, "stock", 1); err != nil {
			return err
		}
		order := models.Order{UserID: user.ID, Email: user.Email, Total: 1}
		if err := model.Create(ctx, &order); err != nil {
			return err
		}
		_, err = queue.Dispatch(r, jobs.NotifyWarehouse{OrderID: order.ID})
		return err
	})
	if err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Correct

```go
package orders

import (
	"context"
	"net/http"

	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/queue"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/jobs"
	"app/models"
)

type PlaceOrder struct {
	ProductID int64 `json:"product_id"`
}

func (f *PlaceOrder) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.ProductID, rule.Required, model.Exists[models.Product]()))
}

// ✅ Every call uses ctx: the writes commit or roll back together, the product row is locked
// while its stock is checked (on MySQL, MariaDB and PostgreSQL), and the job is pushed after
// the commit
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[PlaceOrder]()
	if err != nil {
		return web.Fail(err)
	}
	user := models.CurrentUser(r) // the route is behind auth.Authenticate, so user is not nil

	err = db.Transaction(r, func(ctx context.Context) error {
		product, err := model.Query[models.Product]().LockForUpdate().Find(ctx, form.ProductID)
		if err != nil {
			return err
		}
		if product.Stock < 1 {
			return web.Errorf(http.StatusConflict, "This product is out of stock.")
		}
		if err := model.Decrement(ctx, &product, "stock", 1); err != nil {
			return err
		}
		order := models.Order{UserID: user.ID, Email: user.Email, Total: 1}
		if err := model.Create(ctx, &order); err != nil {
			return err
		}
		_, err = queue.Dispatch(ctx, jobs.NotifyWarehouse{OrderID: order.ID})
		return err
	})
	if err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Why

- **One outcome for the data**: the stock change and the order commit or roll back together, and the job is pushed only after the commit, never for a rollback. Between the commit and the push the job is held in memory ("Held functions live in memory, so they are lost if the process stops before they run"), so work that must survive a crash in that moment needs a record written in the transaction
- **Name the inner variable `ctx`** so the outer `r` is the odd one out in review; any `r` inside the callback is a bug unless it is meant to escape the transaction, which `db.Outside(ctx)` says explicitly
- **Direct side effects (mail, HTTP calls) need more than the right `ctx`**: see `data-side-effects-after-commit`

Reference: `<docs>/database.md` (Transactions, Work after the commit) · `<docs>/models.md` (Models in transactions) · `<docs>/queues.md` (Database transactions) · `<docs>/events.md` (Database transactions) · `<docs>/queries.md` (Pessimistic locking) · Internal: `data-side-effects-after-commit`, `data-update-not-save`

---

## Hold Mail and Other Side Effects Until the Transaction Commits

**Impact: CRITICAL (Prevents receipts, charges and API calls for orders that were rolled back)**

## Why It Matters

- **A rollback undoes the database, not the outside world**: an email sent, a card charged or an API called inside `db.Transaction` stays done when a later step fails and the transaction rolls back
- **`mail.Send` does not wait, even with the transaction's `ctx`**: "`Queue` automatically waits for an active database transaction to commit before dispatching, whereas `Send` delivers immediately. If you call `Send` inside a transaction, wrap it in `db.AfterCommit`". Notifications are the same: "`Send` doesn't wait for the commit, so queue the notifications you send inside a transaction"
- **Your own calls do not wait either**: "Some work should happen only once the data it describes is committed (like emailing a receipt for an order). `db.AfterCommit` registers that work from anywhere inside a transaction". "If the transaction rolls back, Laravel discards it"
- **Retried transactions repeat them**: `TransactionWithAttempts` runs the function again on a deadlock. "Keep side effects that can't run twice (for example, sending an email) out of the function, and hold them until the commit with `AfterCommit` instead"
- **`AfterCommit` work lives in memory**: "Held functions live in memory, so they are lost if the process stops before they run. For durable follow-up work, dispatch a queued job instead". Queued mail is a job, and "A worker tries to send each queued email three times" (`MAIL_TRIES` and `MAIL_BACKOFF` change that)
- **A write outside a transaction can run twice**: since 0.5.0, "If Laravel loses the connection while running a query, it reconnects and tries the query once more. This applies to both reads and writes. Laravel skips the retry inside transactions and once the driver starts returning rows". "If the database commits a write before the connection drops, the retry can apply it twice": an insert stores a second row (or, with a unique index, fails with the unique violation although the write happened), `Increment` adds twice, a conditional update returns 0 rows, and `model.Delete` returns `*db.NotFoundError`. Give a write that must happen once a key the server trusts (a provider ID, or a client idempotency key that stays the same across attempts) with a unique index, and write it so a repeat does nothing: `InsertOrIgnore`, or `model.FirstOrCreate` with the user and the key in the lookup (both also work inside a transaction). Catching `db.IsUniqueViolation(err)` yourself works only outside a transaction, and never return a row found by the client's key alone. Inside a transaction nothing is retried, but a drop during `COMMIT` leaves the outcome unknown (`db.TransactionUnknown`) and discards jobs held for the commit, so a side effect that must not be lost also needs a scheduled task that finds changed rows without a sent mark
- **Tested on go.laravel.com v0.7.0** (PostgreSQL 18): for an out-of-stock product, the transaction rolled back after `Send` with the transaction's `ctx` had sent the receipt (recorded by the mail fake); in the same order of steps, `Queue` recorded nothing; for an in-stock product, `Queue` recorded the receipt once the transaction completed; a function held with `db.AfterCommit` did not run on rollback and ran once on commit. With no test transaction, an `UPDATE` whose server connection was ended mid-statement ran again on a new connection and was applied once (the server had not committed it), while the same `UPDATE` inside `db.Transaction` returned the lost-connection error

## Incorrect

```go
package store

import (
	"context"
	"net/http"

	"go.laravel.com/db"
	"go.laravel.com/mail"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/mails"
	"app/models"
)

var ErrOutOfStock = web.Errorf(http.StatusConflict, "This product is out of stock.")

// ❌ The receipt is delivered before the stock check; when the product is out of stock the
// order rolls back, but the customer already has a receipt for it
func PlaceOrder(ctx context.Context, customer models.User, productID int64) (models.Order, error) {
	order := models.Order{UserID: customer.ID, Email: customer.Email, Total: 100}
	err := db.Transaction(ctx, func(ctx context.Context) error {
		if err := model.Create(ctx, &order); err != nil {
			return err
		}
		if err := mail.To(mail.Addr(order.Email)).Send(ctx, mails.OrderReceipt{Order: order}); err != nil {
			return err
		}
		product, err := model.Query[models.Product]().LockForUpdate().Find(ctx, productID)
		if err != nil {
			return err
		}
		if product.Stock < 1 {
			return ErrOutOfStock
		}

		return model.Decrement(ctx, &product, "stock", 1)
	})

	return order, err
}
```

## Correct

```go
package store

import (
	"context"
	"net/http"

	"go.laravel.com/db"
	"go.laravel.com/mail"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/mails"
	"app/models"
)

var ErrOutOfStock = web.Errorf(http.StatusConflict, "This product is out of stock.")

// ✅ Queue with the transaction's ctx waits for the commit and is discarded on rollback,
// and the queue worker retries a failed delivery
func PlaceOrder(ctx context.Context, customer models.User, productID int64) (models.Order, error) {
	order := models.Order{UserID: customer.ID, Email: customer.Email, Total: 100}
	err := db.Transaction(ctx, func(ctx context.Context) error {
		if err := model.Create(ctx, &order); err != nil {
			return err
		}
		if err := mail.To(mail.Addr(order.Email)).Queue(ctx, mails.OrderReceipt{Order: order}); err != nil {
			return err
		}
		product, err := model.Query[models.Product]().LockForUpdate().Find(ctx, productID)
		if err != nil {
			return err
		}
		if product.Stock < 1 {
			return ErrOutOfStock
		}

		return model.Decrement(ctx, &product, "stock", 1)
	})

	return order, err
}
```

For a side effect that is not a job, an event or queued mail, such as a call to another service, hold it with `db.AfterCommit(ctx, func(ctx context.Context) error { .. })`, or dispatch a queued job that makes the call.

## Why

- **Customers hear only about orders that exist**
- **Retried**: queued mail is retried ("A worker tries to send each queued email three times"); your own jobs only when their `JobOptions` set `Tries` or `RetryFor` (`jobs-retries-are-opt-in`); `Send` and `AfterCommit` work are not retried
- **Between the commit and the push, the work is still in memory**: queued mail and jobs are pushed by the same after-commit mechanism, so a crash in that moment loses them. Work that must survive that moment needs a record written in the same transaction (an outbox row a job or command picks up)
- **Payments are a side effect too**: charge after the commit (a queued job with an idempotency key, `run-http-client`), not inside the transaction, and send the receipt from that job once the charge succeeds

Reference: `<docs>/database.md` (Handling errors, Handling deadlocks, Work after the commit) · `<docs>/mail.md` (Sending mail, Queueing mail, Sending in the background) · `<docs>/notifications.md` (Queueing notifications) · Internal: `data-transactions-use-the-callback-ctx`, `run-http-client`

---

## Group OrWhere Conditions on Scoped and Related Queries

**Impact: CRITICAL (Prevents a query scoped to one user from returning other users' rows)**

## Why It Matters

- **`OrWhere` is joined to everything before it**: "`Where(a).OrWhere(b).Where(c)` evaluates as `a or (b and c)`"
- **On a relationship query that includes its own condition**: "Laravel joins your conditions to the condition that keeps this user's posts with `and`. A condition that you add with `OrWhere` would be joined with `or` instead, and would match other users' posts too. To combine conditions with `or`, put them in a `WhereGroup`"
- **The same happens with any scope you add by hand**: `WhereEq("user_id", user.ID).WhereGt("votes", 100).OrWhereEq("title", "Hello")` reads `(user_id = ? and votes > 100) or title = 'Hello'`, so every user's post titled "Hello" comes back
- **Tested on go.laravel.com v0.7.0** (PostgreSQL 18): `model.Related[models.Post](&alice, "posts").WhereGt("votes", 100).OrWhereEq("title", "Hello")` returned Bob's post titled "Hello"; the same conditions inside `WhereGroup` returned only Alice's posts

## Incorrect

```go
package posts

import (
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type Highlight struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}

// ❌ "this user's posts AND votes > 100" OR "any post titled Hello": other users' posts leak
func Highlights(r *web.Request) *web.Response {
	user := models.CurrentUser(r) // the route is behind auth.Authenticate, so user is not nil

	posts, err := model.Related[models.Post](user, "posts").
		WhereGt("votes", 100).
		OrWhereEq("title", "Hello").
		Get(r)
	if err != nil {
		return web.Fail(err)
	}

	rows := make([]Highlight, 0, len(posts))
	for _, post := range posts {
		rows = append(rows, Highlight{ID: post.ID, Title: post.Title})
	}

	return web.JSON(rows)
}
```

## Correct

```go
package posts

import (
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type Highlight struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}

// ✅ The or-conditions are grouped, so the user scope applies to both
func Highlights(r *web.Request) *web.Response {
	user := models.CurrentUser(r) // the route is behind auth.Authenticate, so user is not nil

	posts, err := model.Related[models.Post](user, "posts").
		WhereGroup(func(q *model.Builder[models.Post]) *model.Builder[models.Post] {
			return q.WhereGt("votes", 100).OrWhereEq("title", "Hello")
		}).
		Get(r)
	if err != nil {
		return web.Fail(err)
	}

	rows := make([]Highlight, 0, len(posts))
	for _, post := range posts {
		rows = append(rows, Highlight{ID: post.ID, Title: post.Title})
	}

	return web.JSON(rows)
}
```

## Why

- **The tenant or owner condition holds for every row returned**
- **Review rule**: on any query that carries a scope (a relationship, a `user_id`, a team, a published flag), every `OrWhere` belongs inside a `WhereGroup`

Reference: `<docs>/queries.md` (Combining conditions) · `<docs>/model-relationships.md` (Querying related models) · Internal: `auth-scope-nested-routes`

---

## Use a Pointer for a Defaulted Column That Can Be Set to Its Zero Value

**Impact: HIGH (Prevents false, 0 and "" being silently replaced by the column's database default)**

## Why It Matters

- **`db:",default"` treats the zero value as "not set"**: "When a tagged field holds its zero value, `model.Create` omits the column from the `INSERT` so the database default applies"
- **So a user's `false` becomes `true`**: on a column that defaults to `true`, a form that unticks "active" creates an active row. The same happens to `0` on a column that defaults to `1`, and `""` on a column that defaults to `'draft'`
- **The docs' fix is a pointer**: "use a pointer when you need to write a zero value to a defaulted column (for example, `Active *bool` when `active` defaults to `true`): `nil` uses the database default, while a pointer to `false` writes `false`"
- **Only on create**: `model.Save` writes every column, zero values included (`data-update-not-save`)
- **Tested on go.laravel.com v0.7.0** (PostgreSQL 18): creating a product with `Active: false` on a column that defaults to `true` stored `true`; with `Active *bool` pointing to `false` it stored `false`

## Incorrect

```go
package models

import (
	"context"
	"time"

	"go.laravel.com/model"
)

// The migration has table.Boolean("active").Default(true)
type Product struct {
	model.Model

	ID        int64     `json:"id"`
	Name      string    `json:"name"`
	Active    bool      `json:"active" db:",default"`
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}

// ❌ active=false is the zero value, so the INSERT leaves the column out and the row is active
func CreateProduct(ctx context.Context, name string, active bool) (Product, error) {
	product := Product{Name: name, Active: active}
	err := model.Create(ctx, &product)

	return product, err
}
```

## Correct

```go
package models

import (
	"context"
	"time"

	"go.laravel.com/model"
)

// The migration has table.Boolean("active").Default(true)
type Product struct {
	model.Model

	ID        int64     `json:"id"`
	Name      string    `json:"name"`
	Active    *bool     `json:"active" db:",default"`
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}

// ✅ A pointer to false writes false; nil still uses the database default
func CreateProduct(ctx context.Context, name string, active bool) (Product, error) {
	product := Product{Name: name, Active: &active}
	err := model.Create(ctx, &product)

	return product, err
}
```

`model.Create` outside a transaction can insert twice after a dropped connection; see `data-side-effects-after-commit` for rows that must exist once.

## Why

- **The stored value is the one the user chose**, including `false`, `0` and `""`
- **Keep `db:",default"` on a plain field only when its zero value never needs to be stored**, such as a status that starts as the default and later changes through `model.Update`

Reference: `<docs>/models.md` (Database defaults) · Internal: `data-update-not-save`

---

## Know Which Writes Skip Hooks and Events

**Impact: HIGH (Prevents bulk writes that bypass the checks and side effects a model's hooks and listeners enforce)**

## Why It Matters

- **Hooks run only on model writes**: "Hooks and events run only for writes that operate on model instances. Bulk query writes, `model.Upsert`, and `model.InsertMany` modify rows directly in SQL without hydrating models, so they skip both"
- **So a rule kept in a hook is not a rule for every write**: an `Updating` hook that refuses changes to a locked product, or a listener on `Updated` that clears a cache, does not run for `model.Query[T]().Where(..).Update(..)`. Query deletes are the same: "Like query updates, query deletes skip hooks and events"
- **Model writes run them**: `model.Update`, `model.Save`, `model.Increment` and `model.Decrement` run `Updating` and `Updated`; `model.Destroy` "loads and deletes the matching rows in one transaction" and runs each model's `Deleting` hook and `Deleted` event
- **Tested on go.laravel.com v0.7.0** (PostgreSQL 18): a query `Update` renamed a locked product whose `Updating` hook refuses the change; `model.Update` on the same product returned the hook's error. With no test transaction, while another transaction held the product from the same `LockForUpdate().FindMany` read for 1.5 seconds, the Correct `RenameProducts` waited 1.5 seconds and finished only after that transaction committed; the same read without the lock returned in about 1 millisecond. MySQL and MariaDB rest on the docs

## Incorrect

```go
package models

import (
	"context"
	"errors"
	"time"

	"go.laravel.com/db"
	"go.laravel.com/model"
)

var ErrLocked = errors.New("the product is locked")

type Product struct {
	model.Model

	ID        int64     `json:"id"`
	Name      string    `json:"name"`
	Locked    bool      `json:"locked" db:",default"`
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}

func (p *Product) Updating(ctx context.Context, values db.Values) error {
	if p.Locked {
		return ErrLocked
	}
	return nil
}

// ❌ One UPDATE statement: the Updating hook never runs, so locked products are renamed too
func RenameProducts(ctx context.Context, ids []int64, name string) error {
	_, err := model.Query[Product]().WhereIn("id", ids).Update(ctx, db.Values{"name": name})

	return err
}
```

## Correct

```go
package models

import (
	"context"
	"errors"
	"time"

	"go.laravel.com/db"
	"go.laravel.com/model"
)

var ErrLocked = errors.New("the product is locked")

type Product struct {
	model.Model

	ID        int64     `json:"id"`
	Name      string    `json:"name"`
	Locked    bool      `json:"locked" db:",default"`
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}

func (p *Product) Updating(ctx context.Context, values db.Values) error {
	if p.Locked {
		return ErrLocked
	}
	return nil
}

// ✅ Each product is read under the transaction's lock (row locks on MySQL, MariaDB and
// PostgreSQL; SQLite allows one writer at a time) and updated as a model, so its hook runs on
// the current row; the transaction undoes every rename when one product refuses
func RenameProducts(ctx context.Context, ids []int64, name string) error {
	return db.Transaction(ctx, func(ctx context.Context) error {
		products, err := model.Query[Product]().LockForUpdate().FindMany(ctx, ids)
		if err != nil {
			return err
		}
		for i := range products {
			if err := model.Update(ctx, &products[i], db.Values{"name": name}); err != nil {
				return err
			}
		}

		return nil
	})
}
```

## Why

- **The model's own rules hold for every write that goes through it**
- **A bulk write is still right when no hook or listener must run**, such as a nightly cleanup. Then put the condition in the query itself (`WhereEq("locked", false)`), because nothing else checks it

Reference: `<docs>/models.md` (Hooks, Events, Which writes run hooks and events, Updating many rows, Deleting models)

---

## Load Every Relationship a Handler Reads with With

**Impact: HIGH (Prevents nil-pointer panics that return 500, and pages that silently show no related rows)**

## Why It Matters

- **Nothing loads a relationship for you**: "A relationship field isn't a database column, so a query leaves the field empty until you ask for the relationship", with `With`, `Load` or `LoadMissing`
- **Two ways it fails**: "Reading through a relationship that wasn't loaded, such as `post.User.Name` after a query without `With("user")`, panics with a nil pointer dereference. Ranging over a `has_many` relationship that wasn't loaded doesn't panic, but finds no models, so a page that forgets `With("comments")` shows no comments rather than failing"
- **A loaded relationship can still be nil**: "A nil `post.Editor` alone can't tell you whether the post has no editor or your query didn't load the relationship", so check a nullable `belongs_to` before reading through it. When the model embeds `model.Model`, `post.RelationLoaded("editor")` tells the two cases apart
- **Loading in a loop is the N+1 query**: one `model.Find` per row is one query per row; `With` loads each relationship for the whole list in one more query
- **Tested on go.laravel.com v0.7.0**: the Incorrect list returned `500` with the panic "invalid memory address or nil pointer dereference" from `post.User.Name`; a post loaded without `With("comments")` had a nil `Comments` slice although it had a comment; the Correct list returned the author's name and a count of 1. With `model.Model` embedded, a post with no editor had `RelationLoaded("editor")` false without `With("editor")` and true with it; after its `editor_id` was set, `model.LoadMissing` left `Editor` nil and `model.Load` loaded it

## Incorrect

```go
package posts

import (
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type PostRow struct {
	ID       int64  `json:"id"`
	Title    string `json:"title"`
	Author   string `json:"author"`
	Comments int    `json:"comments"`
}

// ❌ post.User is nil (panic, 500); and without that, post.Comments would be empty for every post
func Index(r *web.Request) *web.Response {
	posts, err := model.Query[models.Post]().WhereEq("published", true).OrderByDesc("id").Get(r)
	if err != nil {
		return web.Fail(err)
	}

	rows := make([]PostRow, 0, len(posts))
	for _, post := range posts {
		rows = append(rows, PostRow{ID: post.ID, Title: post.Title, Author: post.User.Name, Comments: len(post.Comments)})
	}

	return web.JSON(rows)
}
```

## Correct

```go
package posts

import (
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type PostRow struct {
	ID       int64  `json:"id"`
	Title    string `json:"title"`
	Author   string `json:"author"`
	Comments int    `json:"comments"`
}

// ✅ Both relationships are loaded for the whole list, in one query each
func Index(r *web.Request) *web.Response {
	posts, err := model.Query[models.Post]().With("user", "comments").WhereEq("published", true).OrderByDesc("id").Get(r)
	if err != nil {
		return web.Fail(err)
	}

	rows := make([]PostRow, 0, len(posts))
	for _, post := range posts {
		row := PostRow{ID: post.ID, Title: post.Title, Comments: len(post.Comments)}
		if post.User != nil {
			row.Author = post.User.Name
		}
		rows = append(rows, row)
	}

	return web.JSON(rows)
}
```

## Why

- **The list works with at most three queries** however many posts it shows
- **When only the number is needed, count instead of loading**: give the model a `CommentsCount *int` field tagged `model:"count"`, then `WithCount("comments")` fills it and leaves `Comments` nil ("Loading a count or an aggregate doesn't load the relationship")
- **For a model you already have**, use `model.LoadMissing`. With `model.Model` embedded, it also skips a relationship that was loaded and found nothing, even after the foreign key changes; use `model.Load` to read it again

Reference: `<docs>/model-relationships.md` (Eager loading, Counting related models, Loading into models you already have, Reading loaded relationships, Checking whether a relationship is loaded) · `<docs>/upgrade.md` (Embed `model.Model` to track loaded relationships)

---

## Allow-List Sort Columns and Parse the Direction

**Impact: HIGH (Prevents panics that return 500 on an unknown column, and sorting by columns users should not see)**

## Why It Matters

- **An unknown column panics**: "Laravel validates every column name against the model's schema when you build the query and panics immediately on a typo". With `?sort=` passed straight to `OrderBy`, any request with a made-up column of the model is a `500`, and the panic message lists every column of the model
- **A real column is not a safe column**: "passing untrusted request input as a column name can still expose columns users shouldn't be able to read or sort by". Sorting by a private column leaks its order (who is an admin, whose balance is highest)
- **The docs' rule**: "Because an unknown column panics, always validate user-supplied column names (such as sort parameters) against an allow-list before passing them to a query clause"
- **The direction has a parser**: "parse it with `db.ParseDirection` and pass it to `OrderByDirection`. It accepts `asc` and `desc` in any case, and anything else is an error that responds with a `400`"
- **Tested on go.laravel.com v0.7.0**: `OrderBy` with `?sort=password` on posts returned `500` (panic `model: Post has no column "password"`), and `?sort=user_id` was accepted; with the allow-list, `?sort=password` returned `200`, `?direction=up` returned `400` and `?direction=ASC` was accepted

## Incorrect

```go
package posts

import (
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type ListQuery struct {
	Sort string `json:"sort"`
}

type PostRow struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}

// ❌ Any column name from the URL reaches OrderBy: unknown ones panic, private ones are sortable
func Index(r *web.Request) *web.Response {
	q, err := r.Query[ListQuery]()
	if err != nil {
		return web.Fail(err)
	}

	posts, err := model.Query[models.Post]().WhereEq("published", true).OrderBy(q.Sort).OrderBy("id").Get(r)
	if err != nil {
		return web.Fail(err)
	}

	rows := make([]PostRow, 0, len(posts))
	for _, post := range posts {
		rows = append(rows, PostRow{ID: post.ID, Title: post.Title})
	}

	return web.JSON(rows)
}
```

## Correct

```go
package posts

import (
	"slices"

	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

var sortable = []string{"title", "votes", "created_at"}

type ListQuery struct {
	Sort      string `json:"sort"`
	Direction string `json:"direction"`
}

type PostRow struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}

// ✅ Only listed columns are used; a bad direction is a 400; id breaks ties
func Index(r *web.Request) *web.Response {
	q, err := r.Query[ListQuery]()
	if err != nil {
		return web.Fail(err)
	}

	column := "created_at"
	if slices.Contains(sortable, q.Sort) {
		column = q.Sort
	}
	direction := db.Desc
	if q.Direction != "" {
		if direction, err = db.ParseDirection(q.Direction); err != nil {
			return web.Fail(err)
		}
	}

	posts, err := model.Query[models.Post]().WhereEq("published", true).OrderByDirection(column, direction).OrderBy("id").Get(r)
	if err != nil {
		return web.Fail(err)
	}

	rows := make([]PostRow, 0, len(posts))
	for _, post := range posts {
		rows = append(rows, PostRow{ID: post.ID, Title: post.Title})
	}

	return web.JSON(rows)
}
```

## Why

- **No request can crash the page or sort by a hidden column**
- **The tie-breaker keeps the order stable** when many rows share a value, which pagination needs (`data-pagination-keep-filters`)

Reference: `<docs>/models.md` (Filtering models) · `<docs>/queries.md` (Select statements, Ordering, grouping, limit, and offset) · Internal: `data-pagination-keep-filters`

---

## Read Nullable Columns and Avg, Min and Max into Pointers

**Impact: HIGH (Prevents one NULL row failing a whole list, and averages that fail when nothing matches)**

## Why It Matters

- **One NULL fails the whole read**: "A `NULL` in a field that isn't a pointer returns an error". The read stops at the bad row and `Get` returns the error, so a list page that fails with it answers `500` because one row has an empty column. "When a column is `.Nullable()`, read it into a pointer to its type, such as `*string` or `*time.Time`"
- **Empty aggregates are NULL too**: "`Sum` returns `0` when no rows match. Because SQL returns `NULL` for `Avg`, `Min`, and `Max` on an empty set, request a pointer type (`*float64` or `*int64`) when the query may match zero rows". A new user's dashboard that averages their votes fails until they have a post
- **Tests often miss it**: factories usually fill every column, so the NULL appears first in production data
- **Tested on go.laravel.com v0.7.0**: a `Get` of posts into a struct with `Body string` failed with "converting NULL to string is unsupported" when one post had no body; `Avg[float64]` over no rows failed with "converting NULL to float64 is unsupported", and `Avg[*float64]` returned nil

## Incorrect

```go
package stats

import (
	"context"

	"go.laravel.com/model"
)

// posts.body is Nullable()
type Post struct {
	model.Model

	ID     int64  `json:"id"`
	UserID int64  `json:"user_id"`
	Title  string `json:"title"`
	Body   string `json:"body"`
	Votes  int64  `json:"votes"`
}

// ❌ One post without a body makes the whole query fail
func Posts(ctx context.Context, userID int64) ([]Post, error) {
	return model.Query[Post]().WhereEq("user_id", userID).OrderBy("id").Get(ctx)
}

// ❌ A user with no posts gets an error instead of "no average yet"
func AverageVotes(ctx context.Context, userID int64) (float64, error) {
	return model.Query[Post]().WhereEq("user_id", userID).Avg[float64](ctx, "votes")
}
```

## Correct

```go
package stats

import (
	"context"

	"go.laravel.com/model"
)

// posts.body is Nullable()
type Post struct {
	model.Model

	ID     int64   `json:"id"`
	UserID int64   `json:"user_id"`
	Title  string  `json:"title"`
	Body   *string `json:"body"`
	Votes  int64   `json:"votes"`
}

// ✅ A missing body is nil
func Posts(ctx context.Context, userID int64) ([]Post, error) {
	return model.Query[Post]().WhereEq("user_id", userID).OrderBy("id").Get(ctx)
}

// ✅ nil means "no posts yet"
func AverageVotes(ctx context.Context, userID int64) (*float64, error) {
	return model.Query[Post]().WhereEq("user_id", userID).Avg[*float64](ctx, "votes")
}
```

## Why

- **The struct matches the schema**: every `.Nullable()` column, and every `Avg`, `Min` and `Max` that can match nothing, is a pointer (or a type that scans NULL, such as `sql.NullString`), and the code decides what nil means
- **Review rule**: compare each model field with its migration; a `.Nullable()` column needs a pointer field or a type that scans NULL

Reference: `<docs>/database.md` (Mapping rows to structs) · `<docs>/schema.md` (Column types) · `<docs>/models.md` (Aggregates)

---

## Use ChunkByID When the Loop Changes the Rows It Pages Through

**Impact: HIGH (Prevents batch jobs that silently skip rows)**

## Why It Matters

- **`Chunk` pages with `OFFSET`**: "`Chunk` pages using the query's own `OrderBy` and `OFFSET`, which is useful for read-only passes in a custom order; avoid it when mutating or deleting rows that affect the query's filter or order"
- **What goes wrong**: a loop over drafts that publishes each one removes those rows from the filter, so the next page's `OFFSET` skips past rows that moved up. The job finishes without an error and leaves part of the work undone
- **`ChunkByID` pages by key**: it "walks the table in pages ordered by primary key, so you can safely update or delete rows while iterating"
- **Never `Get` a whole large table** in a job or command: chunk it, so memory stays bounded
- **Tested on go.laravel.com v0.7.0**: publishing 250 drafts in chunks of 100 with `Chunk` left 100 drafts unpublished; `ChunkByID` then published all of those 100

## Incorrect

```go
package jobs

import (
	"context"

	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

type PublishDrafts struct{}

// ❌ Each page removes rows from the filter, so OFFSET skips some of the rest
func (PublishDrafts) Handle(ctx context.Context) error {
	drafts := model.Query[models.Post]().WhereEq("status", "draft").OrderBy("id")
	for posts, err := range drafts.Chunk(ctx, 100) {
		if err != nil {
			return err
		}
		for i := range posts {
			if err := model.Update(ctx, &posts[i], db.Values{"status": "published", "published": true}); err != nil {
				return err
			}
		}
	}

	return nil
}
```

## Correct

```go
package jobs

import (
	"context"

	"go.laravel.com/db"
	"go.laravel.com/model"

	"app/models"
)

type PublishDrafts struct{}

// ✅ Pages continue after the last ID seen, so changed rows cannot shift the next page; the write
// repeats the draft condition, so a post withdrawn since its page was read is left alone
func (PublishDrafts) Handle(ctx context.Context) error {
	drafts := model.Query[models.Post]().WhereEq("status", "draft")
	for posts, err := range drafts.ChunkByID(ctx, 100) {
		if err != nil {
			return err
		}
		ids := make([]int64, 0, len(posts))
		for _, post := range posts {
			ids = append(ids, post.ID)
		}
		if _, err := model.Query[models.Post]().WhereIn("id", ids).WhereEq("status", "draft").
			Update(ctx, db.Values{"status": "published", "published": true}); err != nil {
			return err
		}
	}

	return nil
}
```

## Why

- **Every row that still matches when its page is read is processed once**; rows that become drafts behind the scan are picked up by the next run
- **The write repeats the condition**: a row withdrawn between the read and the write is not published. The query `Update` skips model hooks and events (`data-bulk-writes-skip-hooks`); when they must run, update each model inside a transaction that locks the page instead
- **When the whole table can change at once**, one query with no loop is simpler still: `model.Query[models.Post]().WhereEq("status", "draft").Update(ctx, db.Values{"status": "published", "published": true})`

Reference: `<docs>/models.md` (Chunking and streaming) · `<docs>/queries.md` (Chunking and streaming) · Internal: `data-bulk-writes-skip-hooks`

---

## Order Paginated Queries and Keep the Filters in the Page Links

**Impact: MEDIUM (Prevents "next page" links that drop the search or filter, and pages whose order changes from one request to the next)**

## Why It Matters

- **Page links keep only `page`**: "By default, pagination URLs start from the current request's URL and add only the `page` parameter ... The request's other query parameters are left out, so navigating to page 2 drops an active search or sort order". Here page 2 then runs with an empty `status`, a different query from page 1
- **The fix returns a new paginator**: "`WithQueryString`, `Appends`, and `WithPath` each return a new paginator and leave the paginator you called them on unchanged, so return or pass on the paginator they give back". Calling `posts.Appends(..)` on its own line does nothing
- **`Appends` keeps only what you name**; "`WithQueryString` keeps every parameter in the request, including ones your handler never reads"
- **Order the query**: "Always order the query, so each row lands on the same page from one request to the next". End the order with a unique column (`id`) so rows that share a value cannot swap pages
- **Send rows, not models**: `Map` "Returns a new paginator with each item on the current page replaced by what `fn` returns" (`http-responses-send-only-needed`)
- **Tested on go.laravel.com v0.7.0**: with `?status=published`, the `next_page_url` had no `status` parameter after a discarded `Appends` call, and kept `status=published` with the paginator `Appends` returned; the response held only `id` and `title` for each post

## Incorrect

```go
package posts

import (
	"net/url"

	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type Filters struct {
	Status string `json:"status"`
}

// ❌ The result of Appends is thrown away, so page 2 runs with an empty status; no order, so rows can move
func Index(r *web.Request) *web.Response {
	var f Filters
	if err := r.QueryInto(&f); err != nil {
		return web.Fail(err)
	}

	posts, err := model.Query[models.Post]().WhereEq("published", true).WhereEq("status", f.Status).Paginate(r, r.Page(15))
	if err != nil {
		return web.Fail(err)
	}
	posts.Appends(url.Values{"status": {f.Status}})

	return web.JSON(posts.Map(func(p models.Post) PostRow { return PostRow{ID: p.ID, Title: p.Title} }))
}

type PostRow struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}
```

## Correct

```go
package posts

import (
	"net/url"

	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type Filters struct {
	Status string `json:"status"`
}

// ✅ Ordered with a unique tie-breaker, and the returned paginator carries the filter
func Index(r *web.Request) *web.Response {
	var f Filters
	if err := r.QueryInto(&f); err != nil {
		return web.Fail(err)
	}

	posts, err := model.Query[models.Post]().WhereEq("published", true).WhereEq("status", f.Status).OrderByDesc("created_at").OrderByDesc("id").Paginate(r, r.Page(15))
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(posts.
		Appends(url.Values{"status": {f.Status}}).
		Map(func(p models.Post) PostRow { return PostRow{ID: p.ID, Title: p.Title} }))
}

type PostRow struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}
```

## Why

- **Page 2 is page 2 of the same list**, and only published posts are listed
- **The order is the same on every request** while the rows do not change, however many share a `created_at`; rows added or removed between requests can still shift across page boundaries (cursor pagination avoids that for feeds)

Reference: `<docs>/pagination.md` (Paginating query results, Paginator methods, Customizing pagination URLs) · Internal: `http-responses-send-only-needed`, `data-sort-allowlist`

---

## Find a Nested Route's Child Through Its Parent, Then Authorize It

**Impact: CRITICAL (Prevents /users/{user}/posts/{post} from serving another user's post with 200)**

## Why It Matters

- **`model.FromRoute` reads one parameter**: `model.FromRoute[models.Post](r, "post")` finds the post by its ID alone. The `{user}` in the same URL is not checked, so `/users/1/posts/<user 2's post>` returns user 2's post. Registering the routes under a prefix (`route.Prefix("/users/{user}")`) does not scope anything either
- **The docs' fix**: "In a nested route like `/users/{user}/posts/{post}`, find the post through its user, so one user's post never shows under another user's URL". "For nested routes such as `/users/{user}/posts/{post}`, resolve the child through the parent's relationship. A request for another user's post returns `404`". "This works across `belongs_to_many` relationships too (for example, `/teams/{team}/members/{user}`), matching only members of that team"
- **Scoping is not authorization**: it proves the post belongs to the user in the URL, not that the current visitor may see it. Check the policy too
- **Tested on go.laravel.com v0.7.0**: `/users/{alice}/posts/{bob's post}` returned `200` with Bob's post through `model.FromRoute[models.Post]`, and `404` through `model.Related[models.Post](&user, "posts").FromRoute`; Bob's own URL still returned `200`, and Bob's draft returned `403` to Alice through the policy

## Incorrect

```go
package userposts

import (
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type PostView struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}

// ❌ The {user} is loaded but never used to find the post: any post shows under any user
func Show(r *web.Request) *web.Response {
	if _, err := model.FromRoute[models.User](r, "user"); err != nil {
		return web.Fail(err)
	}
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(PostView{ID: post.ID, Title: post.Title})
}
```

## Correct

```go
package userposts

import (
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type PostView struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}

// ✅ The post is found through its user (404 otherwise), then the policy decides who may see it
func Show(r *web.Request) *web.Response {
	user, err := model.FromRoute[models.User](r, "user")
	if err != nil {
		return web.Fail(err)
	}
	post, err := model.Related[models.Post](&user, "posts").FromRoute(r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	return web.JSON(PostView{ID: post.ID, Title: post.Title})
}
```

`models.User` needs the relationship field `Posts []Post` with the tag `model:"has_many"`, and `models.ViewPost` is the app's copy of the `ViewPost` policy from `auth-guest-abilities`.

## Why

- **A URL can only reach the records under its parent**, and the policy still decides who sees them
- **Review rule**: every handler on a route with two or more model parameters finds the later ones through the earlier ones

Reference: `<docs>/routing.md` (Models in route parameters, Nested resources) · `<docs>/models.md` (Finding a model from a route, Nested models) · Internal: `auth-guest-abilities`, `data-group-or-conditions`

---

## A Form's Authorize Method Runs Only Through r.Validate

**Impact: CRITICAL (Prevents handlers that bind an authorized form and let any logged-in user change any record)**

## Why It Matters

- **A form may carry its own authorization**: "A form type can authorize the incoming request itself, so every handler that validates the form checks the same ability and doesn't need to call `auth.Authorize`". "`r.Validate` calls `Authorize` for the current user before it validates the input"
- **`r.Bind` does not**: `Bind` "decodes the request's body input ... into a new value of type T" and never calls `Authorize` (in the source, `BindInto` only binds). The docs offer `Bind` "When you don't need validation rules", so a handler switched from `Validate` to `Bind`, or written with `Bind` from the start, silently drops the check that lives on the form
- **Nothing warns you**: the form still compiles, the handler still works for the owner, and only a request from another user shows the hole
- **Tested on go.laravel.com v0.7.0**: with a form whose `Authorize` checks the update policy, a non-owner got `204` and changed the title through `r.Bind`, and `403` through `r.Validate`

## Incorrect

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

type RenamePost struct {
	Title string `json:"title"`
}

func (RenamePost) Authorize(r *web.Request) error {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return err
	}
	return auth.Authorize(r, models.UpdatePost(&post))
}

// ❌ Bind never calls Authorize: any logged-in user renames any post
func Update(r *web.Request) *web.Response {
	form, err := r.Bind[RenamePost]()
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

	return web.NoContent()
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
)

type RenamePost struct {
	Title string `json:"title"`
}

func (RenamePost) Authorize(r *web.Request) error {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return err
	}
	return auth.Authorize(r, models.UpdatePost(&post))
}

func (f *RenamePost) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Title, rule.Required, rule.Max(255)))
}

// ✅ Validate runs Authorize first, so a non-owner gets 403 before the input is read or anything is written
func Update(r *web.Request) *web.Response {
	form, err := r.Validate[RenamePost]()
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

	return web.NoContent()
}
```

## Why

- **The check on the form runs every time the form is used**
- **When a handler must use `r.Bind`** (no rules at all), call `auth.Authorize` in the handler, as the policy check is then the handler's job
- **Review rule**: search for `r.Bind[` and `BindInto(`; for each, confirm the type has no `Authorize` method, or that the handler authorizes itself

Reference: `<docs>/authorization.md` (Authorizing a form) · `<docs>/validation.md` (Authorization and rules from the request, Authorizing the request) · `<docs>/requests.md` (Retrieving input) · Internal: `auth-scope-nested-routes`

---

## model.Exists Proves a Row Exists, Not That the User Owns It

**Impact: CRITICAL (Prevents bulk actions on IDs that belong to other users or tenants)**

## Why It Matters

- **`Exists` checks the whole table**: "`model.Exists` checks that some row of a model's table has the submitted value (like the ID of a category the user picked)". Another user's post ID exists, so it passes
- **A handler that then acts on the IDs acts on other users' rows**: a bulk delete, archive or export with `rule.Each(model.Exists[models.Post]())` and `WhereIn("id", form.IDs)` works on any ID a client sends
- **Limit the rule to the user's rows**: "`Where` limits a `Unique` or `Exists` rule to the rows whose column holds a value". The user comes from the request, so use the `Rules(r *web.Request)` form ("When a condition needs a route parameter, build the rules from the request")
- **And limit the write**: the rule gives a clear `422`; the `user_id` condition on the query is what guarantees nothing else changes, even if the rule is edited later
- **Tested on go.laravel.com v0.7.0**: Alice's bulk delete with Bob's post ID returned `204` and deleted it with the plain `Exists` rule; with the scoped rule it returned `422` and Bob's post stayed

## Incorrect

```go
package bulkposts

import (
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type DestroyPosts struct {
	IDs []int64 `json:"ids"`
}

func (f *DestroyPosts) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.IDs, rule.Required, rule.Max(50), rule.Each(model.Exists[models.Post]())),
	)
}

// ❌ Any existing post ID passes, and the delete is not limited to the user's posts
func Destroy(r *web.Request) *web.Response {
	form, err := r.Validate[DestroyPosts]()
	if err != nil {
		return web.Fail(err)
	}
	if _, err := model.Query[models.Post]().WhereIn("id", form.IDs).Delete(r); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Correct

```go
package bulkposts

import (
	"go.laravel.com/model"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type DestroyPosts struct {
	IDs []int64 `json:"ids"`
}

func (f *DestroyPosts) Rules(r *web.Request) (validation.Rules, error) {
	user := models.CurrentUser(r)

	return validation.For(f,
		rule.Field(&f.IDs, rule.Required, rule.Max(50),
			rule.Each(model.Exists[models.Post]().Where("user_id", user.ID))),
	), nil
}

// ✅ Only the user's own IDs validate, and the delete is limited to the user's posts too
func Destroy(r *web.Request) *web.Response {
	form, err := r.Validate[DestroyPosts]()
	if err != nil {
		return web.Fail(err)
	}
	user := models.CurrentUser(r)
	if _, err := model.Query[models.Post]().WhereEq("user_id", user.ID).WhereIn("id", form.IDs).Delete(r); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

The route sits behind `auth.Authenticate`, so `models.CurrentUser(r)` is never nil here.

## Why

- **IDs from the client are claims, not facts**: the server decides which rows the user may touch
- **Validation is not authorization**: the `Exists` rule only tells the user which IDs are wrong; the query's own condition is the authorization

Reference: `<docs>/validation.md` (Database records, Filtering rows, Validating lists) · Internal: `auth-scope-nested-routes`, `data-bulk-writes-skip-hooks`

---

## Ask for the Two-Factor Code on Every Path That Signs a User In

**Impact: CRITICAL (Prevents password resets and token logins that sign in users who turned on two-factor authentication with the password alone)**

## Why It Matters

- **Only `auth.Attempt` asks for the code by itself**: "When a user has enabled two-factor authentication, `auth.Attempt` starts a pending challenge and returns `auth.ErrTwoFactorRequired` while keeping the user a guest until they enter a valid code". Every other path is yours to check
- **`auth.Login` skips the second factor**: "Calling `auth.Login` directly signs the user in immediately. If you sign a user in manually, such as in a password reset handler, use `auth.LoginWithTwoFactor(r, user, false)` to ask for a code when the user has enabled two-factor authentication". A password reset that ends in `auth.Login` lets anyone who can read the user's email sign in without the phone. Before 0.6.0, the docs' own reset example called `auth.Login`, so older apps copied it
- **`auth.Validate` checks the password only**: "Because `auth.Validate` only checks the email address and password, include an optional `Code` field when your application supports two-factor authentication". A mobile login that calls `auth.CreateToken` after `Validate` hands out a token that works until it is revoked ("Tokens work until you revoke them, even if the user changes or resets their password")
- **A pending challenge is not a failed login**: "If your handler inspects non-nil errors to log or count failed sign-ins, check `errors.Is(err, auth.ErrTwoFactorRequired)` so a pending challenge isn't treated as a failed login"
- **Tested on go.laravel.com v0.7.0**: for a user with confirmed two-factor authentication, the Incorrect reset signed the user in (the next request to `/dashboard` got `200`) and the Incorrect token login returned a token that read `/api/user`; the Correct reset redirected to `/two-factor-challenge` with the user still a guest, the Correct token login answered `{"two_factor": true}` without a code and `422` for a wrong code, and returned a token for the current code; a user without two-factor authentication was signed in by both

## Incorrect

```go
package accounts

import (
	"go.laravel.com/auth"
	"go.laravel.com/hash"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type NewPassword struct {
	Token    string `json:"token"`
	Email    string `json:"email" transform:"lowercase"`
	Password string `json:"password"`
}

func (f *NewPassword) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Token, rule.Required),
		rule.Field(&f.Email, rule.Required, rule.Email),
		rule.Field(&f.Password, rule.Required, rule.Min(8), hash.Password, rule.Confirmed),
	)
}

// ❌ auth.Login signs the user in without asking for the two-factor code
func ResetPassword(r *web.Request) *web.Response {
	form, err := r.Validate[NewPassword]()
	if err != nil {
		return web.Fail(err)
	}
	user, err := auth.ResetPassword[models.User](r, form.Email, form.Token, form.Password)
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Login(r, user, false); err != nil {
		return web.Fail(err)
	}

	return web.RedirectRoute("dashboard")
}

type TokenLogin struct {
	Email      string `json:"email" transform:"lowercase"`
	Password   string `json:"password"`
	DeviceName string `json:"device_name"`
}

func (f *TokenLogin) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Email, rule.Required, rule.Email),
		rule.Field(&f.Password, rule.Required),
		rule.Field(&f.DeviceName, rule.Required, rule.Max(255)),
	)
}

// ❌ The password alone buys a token that works until it is revoked
func IssueToken(r *web.Request) *web.Response {
	form, err := r.Validate[TokenLogin]()
	if err != nil {
		return web.Fail(err)
	}
	user, err := auth.Validate[models.User](r, form.Email, form.Password)
	if err != nil {
		return web.Fail(err)
	}
	if user == nil {
		return web.Invalid("email", "These credentials do not match our records.")
	}
	token, err := auth.CreateToken(r, user, form.DeviceName)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"token": token.PlainText()})
}
```

## Correct

```go
package accounts

import (
	"go.laravel.com/auth"
	"go.laravel.com/hash"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type NewPassword struct {
	Token    string `json:"token"`
	Email    string `json:"email" transform:"lowercase"`
	Password string `json:"password"`
}

func (f *NewPassword) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Token, rule.Required),
		rule.Field(&f.Email, rule.Required, rule.Email),
		rule.Field(&f.Password, rule.Required, rule.Min(8), hash.Password, rule.Confirmed),
	)
}

// ✅ A user with two-factor authentication is sent to the challenge page and stays a guest
func ResetPassword(r *web.Request) *web.Response {
	form, err := r.Validate[NewPassword]()
	if err != nil {
		return web.Fail(err)
	}
	user, err := auth.ResetPassword[models.User](r, form.Email, form.Token, form.Password)
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.LoginWithTwoFactor(r, user, false); err != nil {
		return web.Fail(err)
	}

	return web.RedirectRoute("dashboard")
}

type TokenLogin struct {
	Email      string `json:"email" transform:"lowercase"`
	Password   string `json:"password"`
	DeviceName string `json:"device_name"`
	Code       string `json:"code"`
}

func (f *TokenLogin) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Email, rule.Required, rule.Email),
		rule.Field(&f.Password, rule.Required),
		rule.Field(&f.DeviceName, rule.Required, rule.Max(255)),
	)
}

// ✅ The code is checked (and used up) before a token is created
func IssueToken(r *web.Request) *web.Response {
	form, err := r.Validate[TokenLogin]()
	if err != nil {
		return web.Fail(err)
	}
	user, err := auth.Validate[models.User](r, form.Email, form.Password)
	if err != nil {
		return web.Fail(err)
	}
	if user == nil {
		return web.Invalid("email", "These credentials do not match our records.")
	}
	if auth.HasTwoFactor(user) {
		if form.Code == "" {
			return web.JSON(map[string]bool{"two_factor": true})
		}
		if _, err := auth.VerifyTwoFactor(r, user, form.Code); err != nil {
			return web.Fail(err)
		}
	}
	token, err := auth.CreateToken(r, user, form.DeviceName)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"token": token.PlainText()})
}
```

`models.User` implements `auth.TwoFactorAuthenticatable` as the two-factor docs show, and the app names its challenge route `two-factor.challenge`. `IssueToken` sits in `routes/api.go` with `m.Tokens = true`; give its tokens scopes as `auth-personal-access-token-scopes` shows.

## Why

- **The second factor protects every way in**: the login form, a reset link, and a token for a phone
- **Keep `auth.Login` for the moment right after sign-up**, when the account has no second factor yet
- **Review rule**: search for `auth.Login(`, `auth.Validate[` and `auth.CreateToken(`; each path from a password (or a reset link) to a session or a token goes through `LoginWithTwoFactor` or `VerifyTwoFactor`

Reference: `<docs>/two-factor-authentication.md` (Challenging users at login) · `<docs>/passwords.md` (Logging the user in after a reset) · `<docs>/api-authentication.md` (Authenticating mobile apps, Token expiration) · `<docs>/authentication.md` (Handling a failed login yourself) · Internal: `auth-login-email-and-throttle`, `auth-personal-access-token-scopes`

---

## Use auth.GuestAbility for Policies Guests Can Pass

**Impact: HIGH (Prevents public pages that return 403 to guests, and nil-pointer panics from reading a guest's user)**

## Why It Matters

- **A plain ability never sees guests**: "By default, Laravel denies guests an `auth.Ability` without running it, so the ability always receives a user. To decide for guests yourself, return an `auth.GuestAbility` instead, which receives `nil` for a visitor who isn't logged in"
- **So a policy that opens published posts to everyone, written as an `auth.Ability`, never opens them to guests**: "A guest gets a `403` from `auth.Authorize` and `false` from `auth.Can`, unless the ability is a `GuestAbility`"
- **The other mistake panics**: on a route guests can reach, `models.CurrentUser(r)` is nil, so `models.CurrentUser(r).ID` in the handler (or `user.ID` in a `GuestAbility` that does not check for nil first) dereferences nil and answers `500`
- **Tested on go.laravel.com v0.7.0**: a guest got `403` on a published post with `auth.Ability`, and `200` with `auth.GuestAbility`; the same guest still got `403` on a draft; reading `models.CurrentUser(r).ID` for a guest returned `500` with a nil pointer panic

## Incorrect

```go
package publicposts

import (
	"context"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

// ❌ Guests are denied before this runs, so published posts are not public
func ViewPost(post *models.Post) auth.Ability[models.User] {
	return func(_ context.Context, user *models.User) error {
		return auth.Allow(post.Published || user.ID == post.UserID)
	}
}

type PostView struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}

func Show(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	return web.JSON(PostView{ID: post.ID, Title: post.Title})
}
```

## Correct

```go
package publicposts

import (
	"context"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

// ✅ Guests reach the ability as nil; published posts are open to everyone, drafts to their owner
func ViewPost(post *models.Post) auth.GuestAbility[models.User] {
	return func(_ context.Context, user *models.User) error {
		return auth.Allow(post.Published || user != nil && user.ID == post.UserID)
	}
}

type PostView struct {
	ID    int64  `json:"id"`
	Title string `json:"title"`
}

func Show(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	return web.JSON(PostView{ID: post.ID, Title: post.Title})
}
```

## Why

- **The policy matches the page**: guests are handled in one place, on purpose
- **Every `user` in a `GuestAbility` is checked for nil before use**, and handlers on guest-reachable routes check `models.CurrentUser(r)` for nil too
- **Wrappers differ**: "An `auth.GuestAbility` needs a wrapper of its own that checks for `nil` first"

Reference: `<docs>/authorization.md` (Writing policies, Guests, Checking abilities) · Internal: `auth-scope-nested-routes`

---

## Lowercase the Login Email, Keep the Built-In Login Throttle, and Give Route Throttles Their Own Bucket

**Impact: HIGH (Prevents logins that fail on capital letters, a hand-made login limit that lets anyone lock a user out, and login limits shared with every other route)**

## Why It Matters

- **Email comparison follows the database**: "On PostgreSQL and SQLite, text comparisons are case-sensitive, so `Taylor@example.com` and `taylor@example.com` don't match during sign-up or login. Adding `transform:"lowercase"` normalizes the email address before `model.Unique` and `auth.Attempt` run". Without it, a user who signed up in lower case cannot log in with a capital letter, and sign-up accepts the same address twice in different case
- **Logins are throttled for you since 0.6.0**: "To slow down password guessing, `auth.Attempt` and `auth.Validate` allow five attempts per minute for each login from the same client network. Laravel counts attempts by IPv4 address or IPv6 `/64` network. To change the limit on your login form, call `auth.AttemptThrottled`". "Laravel counts each attempt before checking the password and clears the count when the password matches. Once the user reaches the limit, Laravel sends them back to the form with a message on the login field telling them how many seconds to wait. JSON clients receive the same message with a `429` status"
- **Remove the limit you wrote yourself**: the upgrade guide says "If you count attempts yourself with `rate.Attempt`, remove that code". A hand-made key often leaves out the network: a key on the email alone lets anyone, from anywhere, send five wrong passwords and lock the real user out of their account for a minute. There is no option that turns the built-in limit off, so on review check that `AttemptThrottled`, where used, keeps a small limit
- **Same limit, same count**: route throttles are counted per client, not per route. "Routes with the same limit share each client's count ... To give a route a count of its own, chain `WithBucket` with a bucket name". A login throttle of 5 a minute without a bucket shares its count with every other route throttled at 5 a minute (password reset, resend verification), so one route's use locks the others. A route throttle with its own bucket still helps on the login route: the built-in limit counts per login, so it does not stop one client from trying many addresses. A route throttle counts a logged-in user by user ID and a guest by network: "For logged-in users, Laravel counts requests by user ID across devices and IP addresses". "Each IPv4 address gets its own limit. IPv6 addresses on the same `/64` network share a limit"
- **Several servers need a shared cache**: "If you run several servers, use a shared cache so they all enforce the same limit" (`ops-shared-cache-store`)
- **Tested on go.laravel.com v0.7.0** (PostgreSQL 18): a user stored as `taylor@example.com` got `422` logging in as `Taylor@Example.com` without the transform, and was logged in (`302`) with it; with a plain `auth.Attempt`, the sixth wrong password in a minute was sent back to the form with "Too many login attempts. Please try again in 12 seconds." on `email`, and a JSON login then got `429` with the same message; the limit is a token bucket ("a client may use its whole allowance in a burst, and then gets attempts back steadily over time"), so the right password was still refused 11 seconds later and logged in 13 seconds later; a successful login cleared the count; two IPv6 addresses in one `/64` shared one count, while another `/64` had a count of its own; after five wrong passwords from one address, the real user logged in from another address through `auth.Attempt`, and was refused through the hand-made limit keyed on the email; after five requests to `/forgot-password`, the first login attempt got `429` when both routes used `ThrottlePerMinute(5)`, and reached the login check (`422` for unknown credentials) when each had its own bucket

## Incorrect

```go
package sessions

import (
	"strings"

	"go.laravel.com/auth"
	"go.laravel.com/middleware"
	"go.laravel.com/rate"
	"go.laravel.com/routing"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"
)

// ❌ Taylor@Example.com does not match taylor@example.com on PostgreSQL and SQLite
type Login struct {
	Email    string `json:"email"`
	Password string `json:"password"`
}

func (f *Login) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Email, rule.Required, rule.Email),
		rule.Field(&f.Password, rule.Required),
	)
}

// ❌ A second limit keyed on the email alone: five wrong passwords from anywhere lock the
// real user out, on top of the limit auth.Attempt already applies
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Login]()
	if err != nil {
		return web.Fail(err)
	}
	key := "login:" + strings.ToLower(form.Email)
	if _, err := rate.Attempt(r, key, rate.PerMinute(5)); err != nil {
		return web.Fail(err)
	}
	if err := auth.Attempt(r, form.Email, form.Password, false); err != nil {
		return web.Fail(err)
	}
	if err := rate.Clear(r, key); err != nil {
		return web.Fail(err)
	}

	return auth.RedirectIntended("/")
}

// ❌ Both throttles count against one shared limit of 5 a minute
func Routes(route *routing.Router, resetLink web.Handler) {
	route.Post("/login", Store).Middleware(middleware.ThrottlePerMinute(5))
	route.Post("/forgot-password", resetLink).Middleware(middleware.ThrottlePerMinute(5))
}
```

## Correct

```go
package sessions

import (
	"go.laravel.com/auth"
	"go.laravel.com/middleware"
	"go.laravel.com/routing"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"
)

// ✅ The address is lowercased before validation and the login attempt
type Login struct {
	Email    string `json:"email" transform:"lowercase"`
	Password string `json:"password"`
}

func (f *Login) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Email, rule.Required, rule.Email),
		rule.Field(&f.Password, rule.Required),
	)
}

// ✅ auth.Attempt allows five attempts a minute for each login and client network (an IPv4
// address or an IPv6 /64), counted before the password check
func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Login]()
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Attempt(r, form.Email, form.Password, false); err != nil {
		return web.Fail(err)
	}

	return auth.RedirectIntended("/")
}

// ✅ Each route throttle counts on its own; the login route's limit also caps one client (a
// guest is counted by IPv4 address or IPv6 /64 network) trying many email addresses
func Routes(route *routing.Router, resetLink web.Handler) {
	route.Post("/login", Store).Middleware(middleware.ThrottlePerMinute(20).WithBucket("login"))
	route.Post("/forgot-password", resetLink).Middleware(middleware.ThrottlePerMinute(5).WithBucket("forgot-password"))
}
```

## Why

- **Users log in however they type their address**, and sign-up cannot create two accounts for one address
- **Password guessing is slowed per login and network**, so an attacker elsewhere cannot lock the real user out
- **The login route's own limit protects only the login**, and does not lock users out of other routes
- **`auth.AttemptThrottled` only changes the number**: use it for a stricter limit, such as `rate.PerMinute(3)`, not to loosen the limit for a client that complains
- **Use the same transform on the sign-up and password-reset forms**, so every form stores and compares the same text
- **Lowercase the existing rows first**: an account stored as `Taylor@example.com` can no longer log in once the form lowercases the input, so lowercase the stored emails first (and resolve any duplicates it reveals) before turning the transform on. Lowercase them in Go with `strings.ToLower`, the same function the transform uses: SQLite's `lower()` changes only ASCII letters

Reference: `<docs>/authentication.md` (Attempting a login, Throttling login attempts) · `<docs>/rate-limiting.md` (Throttling routes, Clearing attempts) · `<docs>/validation.md` (Transforming input fields) · `<docs>/upgrade.md` (v0.6.0) · Internal: `ops-shared-cache-store`, `auth-two-factor-on-every-login`

---

## Give Personal Access Tokens Scopes, and Check the Scope on Every Route That Writes

**Impact: HIGH (Prevents a read-only integration token from deleting data, and tokens that outlive a password change)**

## Why It Matters

- **A token can do everything by default**: "By default, a personal access token is granted every scope. If you want to restrict what a token is allowed to do, pass `auth.WithScopes(...)` when creating it"
- **A scope protects only the routes that check it**: "you can enforce them directly on your routes using the `auth.RequireScopes` middleware". A token made with `orders:read` passes every route that has `auth.Authenticate` and no scope check, so the read-only token a user gave a reporting tool can delete orders. "If the token lacks a required scope, Laravel returns a `403` response whose `WWW-Authenticate` header tells the client which scopes the route needs"
- **Scopes do not replace the policy**: "Scopes limit what a token can do on behalf of its owner, so you should still use a policy to verify the user's own permissions". "For requests authenticated by a browser session, `auth.TokenCanFor(ctx, user, ...)` always returns `true`, allowing the same policy to protect both your web UI and your API routes"
- **A password change does not end a token**: "Tokens work until you revoke them, even if the user changes or resets their password". `auth.LogoutOtherDevices` signs out browser sessions and "doesn't revoke personal access tokens". Give temporary integrations `auth.ExpiresIn`, and revoke with `auth.RevokeAllTokens` when an account may be compromised
- **Tested on go.laravel.com v0.7.0** (PostgreSQL 18): a token created without `WithScopes` passed `auth.TokenCan(r, "orders:delete")`; a token with only `orders:read` deleted an order (`204`) on the Incorrect route, and got `403` with `WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:delete"` on the Correct one while the order stayed; another user's token with `orders:delete` got `403` from the policy, and the owner's browser session passed the same policy (`204`); a token kept working after `auth.UpdatePassword` and got `401` after `auth.RevokeAllTokens`; a token made with `ExpiresIn(time.Hour)` got `401` after `client.Travel(2 * time.Hour)`

## Incorrect

```go
package apiorders

import (
	"context"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type CreateToken struct {
	Name string `json:"name"`
}

func (CreateToken) Authorize(r *web.Request) error { return auth.Authenticated(r) }

func (f *CreateToken) Rules() validation.Rules {
	return validation.For(f, rule.Field(&f.Name, rule.Required, rule.Max(255)))
}

// ❌ No scopes: the token may do anything its owner may do, until someone revokes it
func StoreToken(r *web.Request) *web.Response {
	form, err := r.Validate[CreateToken]()
	if err != nil {
		return web.Fail(err)
	}
	token, err := auth.CreateToken(r, models.CurrentUser(r), form.Name)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"token": token.PlainText()})
}

func DeleteOrder(order *models.Order) auth.Ability[models.User] {
	return func(_ context.Context, user *models.User) error {
		return auth.Allow(user.ID == order.UserID)
	}
}

func Destroy(r *web.Request) *web.Response {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, DeleteOrder(&order)); err != nil {
		return web.Fail(err)
	}
	if err := model.Delete(r, &order); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

// ❌ Only the read route checks a scope, so a read-only token can delete
func API(route *routing.Router) {
	route.Middleware(auth.Authenticate{}).Group(func(route *routing.Router) {
		route.Get("/orders", Index).Middleware(auth.RequireScopes("orders:read"))
		route.Delete("/orders/{order}", Destroy)
	})
}

func Index(r *web.Request) *web.Response { return web.NoContent() }
```

## Correct

```go
package apiorders

import (
	"context"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"

	"app/models"
)

type CreateToken struct {
	Name   string   `json:"name"`
	Scopes []string `json:"scopes"`
}

func (CreateToken) Authorize(r *web.Request) error { return auth.Authenticated(r) }

func (f *CreateToken) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Name, rule.Required, rule.Max(255)),
		rule.Field(&f.Scopes, rule.Required, rule.Min(1),
			rule.Each(rule.Required, rule.Distinct, rule.In("orders:read", "orders:delete"))),
	)
}

// ✅ The user picks the scopes from a fixed list; the token gets only those
func StoreToken(r *web.Request) *web.Response {
	form, err := r.Validate[CreateToken]()
	if err != nil {
		return web.Fail(err)
	}
	token, err := auth.CreateToken(r, models.CurrentUser(r), form.Name, auth.WithScopes(form.Scopes...))
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{"token": token.PlainText()})
}

func DeleteOrder(order *models.Order) auth.Ability[models.User] {
	return func(ctx context.Context, user *models.User) error {
		return auth.Allow(user.ID == order.UserID && auth.TokenCanFor(ctx, user, "orders:delete"))
	}
}

func Destroy(r *web.Request) *web.Response {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, DeleteOrder(&order)); err != nil {
		return web.Fail(err)
	}
	if err := model.Delete(r, &order); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

// ✅ Every route names the scope it needs, and the policy checks the owner and the scope
func API(route *routing.Router) {
	route.Middleware(auth.Authenticate{}).Group(func(route *routing.Router) {
		route.Get("/orders", Index).Middleware(auth.RequireScopes("orders:read"))
		route.Delete("/orders/{order}", Destroy).Middleware(auth.RequireScopes("orders:delete"))
	})
}

func Index(r *web.Request) *web.Response { return web.NoContent() }
```

`StoreToken` is a `POST` route in `routes/web.go` behind `auth.Authenticate` and `auth.RequirePassword{}`, so only a browser session that has just confirmed the password creates tokens (a stolen session cookie alone cannot mint a token that outlives a password reset); `API` runs in `routes/api.go` with `m.Tokens = true`. A real `Index` lists only the user's own orders.

## Why

- **A token can do only what its user chose**, and every route that writes says which scope it needs
- **The same policy serves the web UI and the API**: a session passes `TokenCanFor`, a token needs the scope
- **Revoke on compromise**: after a reset because of a suspected break-in, call `auth.RevokeAllTokens(r, user)` and let the user create new tokens
- **Review rule**: every route in `routes/api.go` behind `auth.Authenticate` that changes data has `auth.RequireScopes` or `auth.RequireAnyScope`, or a policy that calls `auth.TokenCanFor`

Reference: `<docs>/api-authentication.md` (Token scopes, Token expiration, Checking scopes, Revoking tokens) · `<docs>/authentication.md` (Logging out other devices) · Internal: `auth-two-factor-on-every-login`, `auth-scope-nested-routes`

---

## Read Settings in services.New, Not with os.Getenv in Handlers

**Impact: HIGH (Prevents settings tests cannot change, and missing keys that surface as 500s instead of a startup error)**

## Why It Matters

- **Tests do not see `.env` through `os.Getenv`**: "Before it builds your application, `laravel.Run` copies variables from your `.env` file into the process's environment. That way, a library that calls `os.Getenv` can read them as soon as `services.New` runs". Tests build the app with `tests.New` and never call `laravel.Run`, so nothing copies `.env` for them. A handler that calls `os.Getenv("STRIPE_KEY")` reads an empty string in tests (unless the shell running them exports it) while working in production
- **And a test cannot change it**: "To change a variable for one test, pass `laraveltest.Env` to `tests.New`. It applies to both Laravel's settings and your own settings", meaning what Laravel reads through its `*config.Env`, not `os.Getenv`
- **A missing key should stop the start, not one request**: "Use `Require` for a variable your application can't start without. If it's missing, Laravel reports it alongside any other invalid variables at startup". With `os.Getenv`, the first customer to pay finds out
- **Build clients once**: "When your application talks to an external service such as Stripe, write the client in a package of its own, such as `billing`, and wire an instance of it in `services/services.go`"
- **Tested on go.laravel.com v0.7.0**: with `laraveltest.Env(map[string]string{"STRIPE_KEY": "stripe-test-key"})`, the `os.Getenv` handler found no key and returned `500`, the `services` handler found it, and `services.From(ctx).StripeKey` was `stripe-test-key`; with `STRIPE_KEY` only in `.env`, `os.Getenv` in a test returned an empty string

## Incorrect

```go
package billing

import (
	"errors"
	"os"

	"go.laravel.com/web"
)

// ❌ Empty in tests unless the shell exports it, unchangeable by laraveltest.Env, and a missing key
// is a 500 at checkout
func Store(r *web.Request) *web.Response {
	key := os.Getenv("STRIPE_KEY")
	if key == "" {
		return web.Fail(errors.New("billing: STRIPE_KEY is not set"))
	}

	return web.JSON(map[string]bool{"configured": true})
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

// ✅ Read once at startup through Laravel's env; a missing key stops the app from starting
func New(env *config.Env, app *laravel.App) Services {
	return Services{StripeKey: env.Require("STRIPE_KEY")}
}

func From(ctx context.Context) *Services {
	return laravel.ServicesOf[*Services](ctx)
}
```

```go
package billing

import (
	"go.laravel.com/web"

	"app/services"
)

// ✅ The handler reads the setting the app was built with; tests set it with laraveltest.Env
func Store(r *web.Request) *web.Response {
	key := services.From(r).StripeKey

	return web.JSON(map[string]bool{"configured": key != ""})
}
```

## Why

- **One place reads the environment**, at startup, and fails fast when something is missing
- **Tests control every setting** through `laraveltest.Env`
- **In real code, store the client, not the key**: `Billing *billing.Client` built in `services.New`, as the docs' Stripe example does

Reference: `<docs>/configuration.md` (Environment configuration, Reading environment variables, Configuration in tests) · `<docs>/lifecycle.md` (Creating the application) · `<docs>/services.md` (Building your services, Testing with services) · Internal: `arch-services-hold-no-request-state`

---

## Services Are Shared by Every Request: Keep Request Values Out of Them

**Impact: HIGH (Prevents one user's value leaking into another user's request, and data races on shared service fields)**

## Why It Matters

- **One instance for everything**: "Every HTTP request, queued job, listener, and console command shares the same `*services.Services` instance that `services.New` built. Each service you store on `Services` must therefore be safe to call from several goroutines at once"
- **So a field set for one request is seen by all of them**: "Never store per-request values, such as the logged-in user or a request's locale, in fields on a service struct. Pass request-specific values as method arguments or read them from the `ctx` argument instead"
- **It is a data race as well as a leak**: "If a service holds mutable in-memory state, such as a cache map or a metrics buffer, protect that state with a `sync.Mutex` or atomic values, and run your test suite with `go test -race ./...` to catch data races early"
- **Tested on go.laravel.com v0.7.0**: every request received the same `*Services` pointer; with the client below, a request that set its customer and then charged sent another request's customer when that request set its own in between; run concurrently under `go test -race`, the same code reported `DATA RACE`

## Incorrect

```go
package billing

import (
	"context"

	"go.laravel.com/httpclient"
)

// Client is built once in services.New and shared by every request
type Client struct {
	key      string
	customer string
}

func NewClient(key string) *Client { return &Client{key: key} }

// ❌ Stores the request's customer on the shared client
func (c *Client) ForCustomer(id string) *Client {
	c.customer = id
	return c
}

// ❌ Charges whichever customer the last request set
func (c *Client) Charge(ctx context.Context, cents int64) error {
	_, err := httpclient.Token(c.key).
		JSON(map[string]any{"customer": c.customer, "amount": cents}).
		EnsureSuccessful().
		Post(ctx, "https://payments.example.com/charges")
	return err
}
```

## Correct

```go
package billing

import (
	"context"

	"go.laravel.com/httpclient"
)

// Client is built once in services.New and shared by every request
type Client struct {
	key string
}

func NewClient(key string) *Client { return &Client{key: key} }

// ✅ The customer is an argument, so each call carries its own
func (c *Client) Charge(ctx context.Context, customer string, cents int64) error {
	_, err := httpclient.Token(c.key).
		JSON(map[string]any{"customer": customer, "amount": cents}).
		EnsureSuccessful().
		Post(ctx, "https://payments.example.com/charges")
	return err
}
```

## Why

- **A service holds only what every request shares**: keys, clients, connections, and state guarded by a mutex
- **Request values travel as arguments or in `ctx`**, so concurrent requests cannot see each other's

Reference: `<docs>/services.md` (Building your services, Shared state and concurrency) · `<docs>/lifecycle.md` (Creating the application) · Internal: `arch-env-through-services`

---

## Use validation.Sometimes So a PATCH Does Not Clear What It Leaves Out

**Impact: HIGH (Prevents partial updates that set every field the client did not send to NULL)**

## Why It Matters

- **A pointer cannot tell "left out" from "sent null"**: "A pointer can't tell a field the request left out from one it sent empty. An HTML form sends every field, so that's usually fine. A JSON `PATCH` request, or an Inertia form that sends only what changed, leaves out the fields the user didn't touch"
- **So writing the pointer clears the column**: a PATCH that sends only `title` leaves `Body` nil, and `db.Values{"body": form.Body}` stores NULL. The user changed one field and lost another
- **`Sometimes` knows which fields were sent**: "When the request leaves a field out, its `Present` is `false`, and validation skips all of its rules, `rule.Required` included". "You may pass `Sometimes` fields directly into `db.Values`: Laravel writes the fields the request sent and leaves out the ones it didn't"
- **`Required` on a `Sometimes` field means "not empty, if sent"**, so a client can still not blank the title
- **Tested on go.laravel.com v0.7.0**: a PATCH with only `title` set `body` to NULL through `*string` fields, and kept it through `validation.Sometimes`; a PATCH with `"body": null` cleared it through `Sometimes`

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
)

type PatchPost struct {
	Title *string `json:"title"`
	Body  *string `json:"body"`
}

func (f *PatchPost) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Title, rule.Max(255)),
		rule.Field(&f.Body, rule.Max(5000)),
	)
}

// ❌ A PATCH without "body" stores NULL in body
func Patch(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.UpdatePost(&post)); err != nil {
		return web.Fail(err)
	}
	form, err := r.Validate[PatchPost]()
	if err != nil {
		return web.Fail(err)
	}

	values := db.Values{"body": form.Body}
	if form.Title != nil {
		values["title"] = *form.Title
	}
	if err := model.Update(r, &post, values); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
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
)

type PatchPost struct {
	Title validation.Sometimes[string]  `json:"title"`
	Body  validation.Sometimes[*string] `json:"body"`
}

func (f *PatchPost) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Title, rule.Required, rule.Max(255)),
		rule.Field(&f.Body, rule.Max(5000)),
	)
}

// ✅ Only the fields the request sent are written; "body": null still clears body
func Patch(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.UpdatePost(&post)); err != nil {
		return web.Fail(err)
	}
	form, err := r.Validate[PatchPost]()
	if err != nil {
		return web.Fail(err)
	}

	if err := model.Update(r, &post, db.Values{"title": form.Title, "body": form.Body}); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Why

- **The client changes only what it sends**, which is what PATCH and Inertia's partial forms mean
- **Plain fields are still right for a full HTML form**, which always sends every field; `Sometimes` is for requests that may leave fields out

Reference: `<docs>/validation.md` (Fields a request may leave out) · `<docs>/models.md` (Updating only the fields a request sends) · Internal: `data-update-not-save`

---

## Give Expected Errors a Status; Plain Errors Are 500s

**Impact: HIGH (Prevents user mistakes from showing as "Server Error", being logged as failures and waking up on-call)**

## Why It Matters

- **An error without a status is a server failure** (apart from a few the framework maps itself, such as a request body over the size limit): "Unless the error chooses a status code, Laravel responds with `500 Internal Server Error`". "When a handler fails with this error, Laravel treats it as a `500` failure, logging the message while showing "Server Error" to users outside debug mode"
- **So a rule the user broke looks like a crash**: `errors.New("The amount is below the minimum.")` from domain code reaches the user as "Server Error", and the error tracker counts it as a failure
- **Two kinds of error**: "**Failures** have a `5xx` server status ... Laravel reports them by logging the error and passing it to your report hook, and hides their message from users outside debug mode". "**Expected outcomes** have any other status ... Laravel doesn't report them. JSON responses include the error's message"
- **Give the error its status where it is defined**: "give the error a `StatusCode` method. Every handler that fails with the error then responds with that status". "A sentinel error from `errors.New` has no methods of its own, so a sentinel that needs a status is a value of an unexported type instead". Below the handler, `web.Errorf(status, ..)` does the same for a one-off error
- **Tested on go.laravel.com v0.7.0** (`APP_DEBUG=false`): an `errors.New` sentinel returned `500` with the message "Server Error" and was reported; the same message on a type with `StatusCode() int` returned `422` with the message and was not reported

## Incorrect

```go
package billing

import (
	"context"
	"errors"

	"go.laravel.com/web"
)

// ❌ No status: every handler that returns it answers 500 "Server Error" and reports a failure
var ErrBelowMinimum = errors.New("The amount is below the minimum.")

func Charge(ctx context.Context, amount int64) error {
	if amount < 50 {
		return ErrBelowMinimum
	}
	return nil
}

type ChargeForm struct {
	Amount int64 `json:"amount"`
}

func Store(r *web.Request) *web.Response {
	form, err := r.Bind[ChargeForm]()
	if err != nil {
		return web.Fail(err)
	}
	if err := Charge(r, form.Amount); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Correct

```go
package billing

import (
	"context"
	"net/http"

	"go.laravel.com/web"
)

// ✅ The sentinel carries its status: a 422 with the message, not reported as a failure
var ErrBelowMinimum = belowMinimum{}

type belowMinimum struct{}

func (belowMinimum) Error() string   { return "The amount is below the minimum." }
func (belowMinimum) StatusCode() int { return http.StatusUnprocessableEntity }

func Charge(ctx context.Context, amount int64) error {
	if amount < 50 {
		return ErrBelowMinimum
	}
	return nil
}

type ChargeForm struct {
	Amount int64 `json:"amount"`
}

func Store(r *web.Request) *web.Response {
	form, err := r.Bind[ChargeForm]()
	if err != nil {
		return web.Fail(err)
	}
	if err := Charge(r, form.Amount); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Why

- **Users see what they did wrong**, and the logs and error tracker show only real failures
- **`errors.Is(err, ErrBelowMinimum)` still works**, because the sentinel is still one comparable value
- **Keep secrets out of messages that have a 4xx status**: they are sent to the client (`ops-debug-and-error-messages`)

Reference: `<docs>/errors.md` (Returning errors, Defining your own errors, Errors with their own status, HTTP errors, Failures and expected outcomes) · Internal: `ops-debug-and-error-messages`

---

## Send Response Structs, Not Models, in Props and JSON

**Impact: HIGH (Prevents every column of a model, and of its loaded relationships, reaching the browser)**

## Why It Matters

- **A model is sent as its JSON**: "Models serialize directly to JSON when returned from `web.JSON` or passed as Inertia props using standard `json` struct tags". Every field without `json:"-"` is sent, and so is every relationship you loaded with `With`
- **Props are public**: "Every prop is sent to the browser and visible to anyone inspecting the page. Send only what the page needs, and leave a struct's private fields out of its JSON with `json:"-"`"
- **`json:"-"` is a blocklist**: a column added next month (an admin flag, a Stripe ID, a 2FA secret) is sent by every page that passes the model until someone remembers to tag it. A response struct is an allow-list: a new column is not sent until a page asks for it
- **Relationships multiply it**: `"post": post` loaded `With("user")` sends the author's email and flags to every visitor of the post
- **Tested on go.laravel.com v0.7.0**: a post page that passed the post loaded `With("user")` sent `post.user.email` and `post.user.is_admin` to a guest; with a response struct only the author's name was sent

## Incorrect

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/inertia"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

// ❌ Every post column, and the author's email and is_admin, go to every visitor
func Show(r *web.Request) *web.Response {
	post, err := model.Query[models.Post]().With("user").FromRoute(r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	return inertia.Render("Posts/Show", inertia.Props{"post": post})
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
)

type PostPage struct {
	ID     int64   `json:"id"`
	Title  string  `json:"title"`
	Body   *string `json:"body"`
	Author string  `json:"author"`
}

// ✅ The page gets the four fields it shows, whatever columns the tables gain later
func Show(r *web.Request) *web.Response {
	post, err := model.Query[models.Post]().With("user").FromRoute(r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.ViewPost(&post)); err != nil {
		return web.Fail(err)
	}

	page := PostPage{ID: post.ID, Title: post.Title, Body: post.Body}
	if post.User != nil {
		page.Author = post.User.Name
	}

	return inertia.Render("Posts/Show", inertia.Props{"post": page})
}
```

## Why

- **The page contract is explicit**: the struct lists what the browser may see, and a review of the struct is a review of what leaks
- **Keep `json:"-"` on secret fields as well**, for the places that still send a model
- **Paginators**: `Map` turns a paginator of models into a paginator of response structs (`data-pagination-keep-filters`)
- **Shared props** follow the same rule (`http-inertia-shared-props`)

Reference: `<docs>/inertia.md` (Props, Shared data) · `<docs>/models.md` (Serializing models) · `<docs>/model-relationships.md` (Serializing relationships) · Internal: `http-inertia-shared-props`, `data-pagination-keep-filters`

---

## Share a User Summary, and Make Shared Props the Handler Changes Lazy

**Impact: HIGH (Prevents every page sending the whole user model, and shared values that are one request out of date)**

## Why It Matters

- **Shared props are on every full page visit**: "Some data belongs on every page, such as the logged-in user shown in your navigation bar ... return it from the `Share` function of `inertia.Middleware` so every page receives it". The docs' own example shares `models.CurrentUser(r)`, the whole model: every field without `json:"-"` goes to every page, including fields added later
- **`Share` runs before the handler**: "`Share` runs on every request before your handler. If a shared prop is expensive to compute or may be modified by your handler (like a shopping cart count stored in the session), wrap it in `inertia.Lazy` so Inertia evaluates it when the page renders, after your handler returns". Without it, the page that adds an item still shows the old count
- **Login and logout**: "Because `Share` reads the authenticated user before your handler runs, always redirect after logging a user in or out so the next page receives the updated user"
- **Tested on go.laravel.com v0.7.0**: sharing `models.CurrentUser(r)` sent `auth.user.is_admin` with the page, while the summary sent neither `is_admin` nor `email_verified_at`, and guests received `null`; a handler that added an item to the session cart rendered `cartCount` 0 with an eager shared prop and 1 with `inertia.Lazy`

## Incorrect

```go
package bootstrap

import (
	"go.laravel.com/inertia"
	"go.laravel.com/web"

	"app/models"
)

// ❌ The whole user model on every page, and a cart count computed before the handler adds to it
func Share(r *web.Request) (inertia.Props, error) {
	cart, _ := r.Session().Value[[]string]("cart")

	return inertia.Props{
		"auth.user": models.CurrentUser(r),
		"cartCount": len(cart),
	}, nil
}
```

## Correct

```go
package bootstrap

import (
	"context"

	"go.laravel.com/inertia"
	"go.laravel.com/web"

	"app/models"
)

type UserSummary struct {
	ID    int64  `json:"id"`
	Name  string `json:"name"`
	Email string `json:"email"`
}

// ✅ Only the fields the layout shows, and a count read after the handler ran
func Share(r *web.Request) (inertia.Props, error) {
	var user *UserSummary
	if current := models.CurrentUser(r); current != nil {
		user = &UserSummary{ID: current.ID, Name: current.Name, Email: current.Email}
	}

	return inertia.Props{
		"auth.user": user,
		"cartCount": inertia.Lazy(func(context.Context) (int, error) {
			cart, _ := r.Session().Value[[]string]("cart")
			return len(cart), nil
		}),
	}, nil
}
```

## Why

- **Every page carries the minimum**, and a new column on `users` never reaches the browser by accident
- **Shared values match the handler's work**, and guests still receive `null` for `auth.user`

Reference: `<docs>/inertia.md` (Props, Shared data, Lazy and other props) · Internal: `http-responses-send-only-needed`

---

## Add Middleware That Reads the User After auth.Session

**Impact: HIGH (Prevents every page returning 500 for logged-in users, in a way acting-as tests do not catch)**

## Why It Matters

- **Order is the order you add them**: "Within each step, middleware run in the order you added them"
- **The user exists only after `auth.Session`**: global middleware "run before the `web` group starts the session, so they can't read the current route, the session, or the signed-in user. A middleware that needs any of these belongs on your routes, or in the `web` group. Middleware on your routes always run after `StartSession` and `auth.Session`. If you append a middleware to the `web` group, append it after the line in `bootstrap/app.go` that adds `auth.Session`"
- **Before it, reading the user panics**: `models.CurrentUser(r)` in a middleware that runs before `auth.Session` panics with `auth: ctx has no authentication for models.User`, so every page answers `500`
- **`ActingAs` hides it**: the test helper puts the user straight into the context, "bypassing passwords, sessions, and route request guards", so a test that uses `client.ActingAs` passes while real logins fail
- **Tested on go.laravel.com v0.7.0**: a middleware that reads `models.CurrentUser(r)`, appended to the `web` group before `auth.Session`, made every web request return `500` (the login request itself included), while a test of the same app with `ActingAs` passed; appended after `auth.Session`, the real login and the next page worked

## Incorrect

```go
package bootstrap

import (
	laravel "go.laravel.com"
	"go.laravel.com/auth"
	"go.laravel.com/config"
	"go.laravel.com/inertia"
	"go.laravel.com/web"

	"app/models"
)

// NoStoreForUsers keeps browsers and proxies from storing pages that belong to a logged-in user
func NoStoreForUsers(r *web.Request, next web.Next) *web.Response {
	signedIn := models.CurrentUser(r) != nil
	res := next(r)
	if signedIn || models.CurrentUser(r) != nil {
		res = res.WithHeader("Cache-Control", "no-store")
	}
	return res
}

// ❌ NoStoreForUsers runs before auth.Session, so CurrentUser panics on every web request
func Middleware(m *laravel.Middleware, cfg *config.Config) {
	m.Web.Append(web.MiddlewareFunc(NoStoreForUsers))
	m.Web.Append(auth.Session[models.User]{})
	m.Web.Append(inertia.Middleware{ErrorPage: "Error"})
}
```

## Correct

```go
package bootstrap

import (
	laravel "go.laravel.com"
	"go.laravel.com/auth"
	"go.laravel.com/config"
	"go.laravel.com/inertia"
	"go.laravel.com/web"

	"app/models"
)

// NoStoreForUsers keeps browsers and proxies from storing pages that belong to a logged-in user
func NoStoreForUsers(r *web.Request, next web.Next) *web.Response {
	signedIn := models.CurrentUser(r) != nil
	res := next(r)
	if signedIn || models.CurrentUser(r) != nil {
		res = res.WithHeader("Cache-Control", "no-store")
	}
	return res
}

// ✅ auth.Session first, then everything that reads the user
func Middleware(m *laravel.Middleware, cfg *config.Config) {
	m.Web.Append(auth.Session[models.User]{})
	m.Web.Append(web.MiddlewareFunc(NoStoreForUsers))
	m.Web.Append(inertia.Middleware{ErrorPage: "Error"})
}
```

## Why

- **Middleware that read the user always find it**
- **Check the order with `laravel route:list --middleware`**: "Each route's middleware appear under its handler, in the order they run, without the global middleware"
- **Test logins at least once through the real session** (`client.Post` to the login route), not only with `ActingAs`

Reference: `<docs>/middleware.md` (Ordering, Middleware groups, Global middleware) · `<docs>/testing.md` (Acting as a user)

---

## On Signed Routes, Read Values from the URL, Never the Body

**Impact: HIGH (Prevents a valid signed link for one user acting on any user the client names in the body)**

## Why It Matters

- **The signature covers the URL only**: "The signature covers the URL, not the request body. Read signed values from route parameters with `r.PathValue` or from the query string with `r.Query`, never from `r.Validate` or `r.Bind`"
- **So a body field is whatever the client sends**: with a signed unsubscribe link for user 1, a POST whose body says `user_id: 999` passes `ValidateSignature` and unsubscribes user 999
- **Ignored parameters are not signed either**: "Because ignored parameters aren't covered by the signature, anyone can modify them, so never trust their values"
- **Tested on go.laravel.com v0.7.0**: opening the signed link rendered the confirmation page and changed nothing; a POST to the link with `{"user_id": <another user>}` in the body unsubscribed that other user through `r.Bind`, and unsubscribed the user in the URL through the route parameter; the same signature on another user's URL returned `403`

## Incorrect

```go
package newsletter

import (
	"go.laravel.com/db"
	"go.laravel.com/inertia"
	"go.laravel.com/middleware"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

// Show answers the link in the email with a page whose form posts back to the same signed URL
func Show(r *web.Request) *web.Response {
	if _, err := model.FromRoute[models.User](r, "user"); err != nil {
		return web.Fail(err)
	}
	return inertia.Render("Newsletter/Unsubscribe", inertia.Props{"action": r.URL.String()})
}

type Unsubscribe struct {
	UserID int64 `json:"user_id"`
}

// ❌ The user comes from the body, which the signature does not cover
func Store(r *web.Request) *web.Response {
	form, err := r.Bind[Unsubscribe]()
	if err != nil {
		return web.Fail(err)
	}
	if _, err := model.Query[models.User]().WhereEq("id", form.UserID).Update(r, db.Values{"subscribed": false}); err != nil {
		return web.Fail(err)
	}

	return inertia.Render("Newsletter/Unsubscribe", inertia.Props{"done": true})
}

func Routes(route *routing.Router) {
	route.Get("/unsubscribe/{user}", Show).Name("unsubscribe").Middleware(middleware.ValidateSignature{})
	route.Post("/unsubscribe/{user}", Store).Middleware(middleware.ValidateSignature{})
}
```

## Correct

```go
package newsletter

import (
	"go.laravel.com/db"
	"go.laravel.com/inertia"
	"go.laravel.com/middleware"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

// Show answers the link in the email with a page whose form posts back to the same signed URL
func Show(r *web.Request) *web.Response {
	if _, err := model.FromRoute[models.User](r, "user"); err != nil {
		return web.Fail(err)
	}
	return inertia.Render("Newsletter/Unsubscribe", inertia.Props{"action": r.URL.String()})
}

// ✅ The user comes from the signed route parameter
func Store(r *web.Request) *web.Response {
	user, err := model.FromRoute[models.User](r, "user")
	if err != nil {
		return web.Fail(err)
	}
	if err := model.Update(r, &user, db.Values{"subscribed": false}); err != nil {
		return web.Fail(err)
	}

	return inertia.Render("Newsletter/Unsubscribe", inertia.Props{"done": true})
}

func Routes(route *routing.Router) {
	route.Get("/unsubscribe/{user}", Show).Name("unsubscribe").Middleware(middleware.ValidateSignature{})
	route.Post("/unsubscribe/{user}", Store).Middleware(middleware.ValidateSignature{})
}
```

The email carries `urls.TemporarySignedRoute(ctx, "unsubscribe", 30*24*time.Hour, user.ID)`, so old links stop working and an old `APP_KEY` can be retired (`ops-app-key-rotation`). Opening it only shows the page, whose form posts to `action`; the change happens on that POST, which carries the same signature and the session's CSRF protection, so link previews and prefetches change nothing (`http-no-writes-on-get`).

## Why

- **The link does exactly what it was signed for**, for exactly the user it names
- **Signed links are bearer tokens**: anyone holding one can use it, so sign the smallest action (one user, one list) and use `urls.TemporarySignedRoute` for links that should expire

Reference: `<docs>/urls.md` (Signed URLs, Validating signed route requests) · `<docs>/csrf.md` (How Laravel protects your application) · Internal: `http-no-writes-on-get`, `ops-app-key-rotation`

---

## Never Change Data on GET Routes

**Impact: HIGH (Prevents cross-site requests from deleting or changing data for a logged-in user)**

## Why It Matters

- **CSRF protection skips GET**: "The `web` middleware group includes a middleware that checks every request except `GET`, `HEAD`, and `OPTIONS` requests. Since those three methods are never checked, make sure your routes that respond to them don't change any data"
- **Authorization does not help**: the request carries the victim's own session, so the policy check passes. A link on another site, or a page that sends the user's browser to the URL, triggers it
- **Other requests need the token**: a request whose `Sec-Fetch-Site` header does not show it comes from the app's own origin must carry the CSRF token stored in the user's session. "If the token is missing or doesn't match, the middleware rejects the request with a `403` response carrying an `X-CSRF-Error: token-mismatch` header"
- **Tested on go.laravel.com v0.7.0**: after a real session login, a cross-site `GET /posts/{post}/delete` deleted the post (`204`); a cross-site `DELETE /posts/{post}` without a token returned `403` with `X-CSRF-Error: token-mismatch` and the post stayed, and the same `DELETE` from the app's own origin deleted it

## Incorrect

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

func Destroy(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.DeletePost(&post)); err != nil {
		return web.Fail(err)
	}
	if err := model.Delete(r, &post); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

// ❌ A GET route that deletes: no CSRF check, so another site can trigger it
func Routes(route *routing.Router) {
	route.Get("/posts/{post}/delete", Destroy).Middleware(auth.Authenticate{})
}
```

## Correct

```go
package posts

import (
	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/routing"
	"go.laravel.com/web"

	"app/models"
)

func Destroy(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.DeletePost(&post)); err != nil {
		return web.Fail(err)
	}
	if err := model.Delete(r, &post); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}

// ✅ DELETE is checked for the CSRF token (or a same-origin Sec-Fetch-Site)
func Routes(route *routing.Router) {
	route.Delete("/posts/{post}", Destroy).Middleware(auth.Authenticate{})
}
```

After a dropped connection, a delete that already committed is retried and `model.Delete` returns `*db.NotFoundError` (`data-side-effects-after-commit`); a handler that must report it as done can treat `db.IsNotFound(err)` after `Delete` as success.

## Why

- **Only your own pages can change data**
- **Links in emails** (unsubscribe, confirm) open a page with a GET, and the change happens on a POST from that page (`http-signed-urls-read-the-url`). A signed GET that writes still runs for link previews and prefetches
- **Links that act, such as logout, become small forms** (Inertia's `router.post` or `<Link method="post">`, or an HTML form with the token)

Reference: `<docs>/csrf.md` (Introduction, How Laravel protects your application) · `<docs>/routing.md` (Form method spoofing) · Internal: `http-signed-urls-read-the-url`

---

## Run Work That Should Not Hold Up the Response with r.Background, Not a Bare go

**Impact: HIGH (Prevents work that fails silently once the response is sent, and panics that end the whole server)**

## Why It Matters

- **`r` ends with the response**: "A goroutine you start with `go` gets only the context you pass it. If you pass `r`, the goroutine's queries fail as soon as the response is sent, because the request's context has ended by then, and a panic in the goroutine ends your whole application"
- **`r.Background` gives the work its own context**: the work's `ctx` "doesn't end when the response is sent, so pass that `ctx` to the work, not `r`". "When the work returns an error or panics, Laravel reports it", and "When the server shuts down, it waits for background work, up to `SERVER_SHUTDOWN_TIMEOUT`"
- **Read the request first**: "Read what the work needs from the request before you start it", because the body and uploads are cleaned up once the handler returns
- **Inside a transaction it waits, given the transaction's `ctx`**: "If you start the work inside a transaction, it starts once the transaction commits, and a rollback discards it". `r.Background` uses the request's own context, which is outside a `db.Transaction(r, ..)` callback, so inside the callback start the work with `laravel.Background(ctx, ..)` and the callback's `ctx`
- **It is still not a queue**: "Background work isn't a queue. Nothing retries it, and a crash or a deploy that outlasts the shutdown timeout loses it. For work that must happen, such as charging a card or sending a receipt, dispatch a queued job instead"
- **The same applies to functions Laravel runs in the background**: `cache.Flexible` refreshes a stale value in a goroutine that may outlive the request, so its function "receives a context that the end of the request doesn't cancel. Use that `ctx`, not the request"
- **Tested on go.laravel.com v0.7.0**: a query in a bare goroutine that ran after the response failed with `context canceled`; a panic in a bare goroutine ended the test process, while the same panic in `r.Background` left the process running; the Correct handler returned `403` to a customer, sent the webhook once for an admin (recorded by the HTTP fake), and sent nothing when the same request was repeated; a `cache.Flexible` refresh function that used `r` kept serving the stale value, and one that used its `ctx` refreshed it; inside `db.Transaction(r, ..)` with a rollback, `r.Background` work ran and `laravel.Background(ctx, ..)` work did not

## Incorrect

```go
package orders

import (
	"log/slog"

	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/httpclient"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

// ❌ r is cancelled once the response is sent, so the call usually fails and is only logged;
// a panic here ends the whole server
func Ship(r *web.Request) *web.Response {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.ManageOrders(&order)); err != nil {
		return web.Fail(err)
	}
	shipped, err := model.Query[models.Order]().WhereEq("id", order.ID).WhereEq("status", "pending").
		Update(r, db.Values{"status": "shipped"})
	if err != nil {
		return web.Fail(err)
	}
	if shipped == 0 {
		return web.NoContent() // not pending (already shipped, for example): no notification
	}

	go func() {
		_, err := httpclient.JSON(map[string]int64{"order_id": order.ID}).
			EnsureSuccessful().
			Post(r, "https://warehouse.example.com/webhooks/shipped")
		if err != nil {
			slog.Error("webhook failed", "error", err)
		}
	}()

	return web.NoContent()
}
```

## Correct

```go
package orders

import (
	"context"

	"go.laravel.com/auth"
	"go.laravel.com/db"
	"go.laravel.com/httpclient"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

// ✅ The work gets a ctx that the end of the request does not cancel; errors and panics are
// reported, and the server waits for it on shutdown
func Ship(r *web.Request) *web.Response {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.ManageOrders(&order)); err != nil {
		return web.Fail(err)
	}
	shipped, err := model.Query[models.Order]().WhereEq("id", order.ID).WhereEq("status", "pending").
		Update(r, db.Values{"status": "shipped"})
	if err != nil {
		return web.Fail(err)
	}
	if shipped == 0 {
		return web.NoContent() // not pending (already shipped, for example): no notification
	}

	r.Background(func(ctx context.Context) error {
		_, err := httpclient.JSON(map[string]int64{"order_id": order.ID}).
			EnsureSuccessful().
			Post(ctx, "https://warehouse.example.com/webhooks/shipped")
		return err
	})

	return web.NoContent()
}
```

`models.ManageOrders` is the app's policy for staff actions on orders. After a dropped connection, the retried update can return 0 for an order this request shipped, so the webhook is skipped; dispatching a queued job with the update inside `db.Transaction` covers a drop during the update (the request fails and the order stays pending), but not one during `COMMIT`, which needs a scheduled task that re-queues shipped orders without a sent mark (`data-side-effects-after-commit`).

## Why

- **The response does not wait for the work, and the end of the request does not stop it**: the work may start before or after the response is written, and runs to the end or has its failure reported, unless the shutdown deadline cuts it off (that cancellation is not reported)
- **Code without a request** (a job, a command, a scheduled task) uses `laravel.Background(ctx, ..)`; to run several things at once and wait for them, use the `task` package
- **Work that must not be lost goes on the queue** (`jobs-retries-are-opt-in`)

Reference: `<docs>/context.md` (Background work) · `<docs>/tasks.md` (Introduction, Background work) · `<docs>/errors.md` (Panics) · `<docs>/cache.md` (Stale while revalidate) · Internal: `jobs-retries-are-opt-in`

---

## Check the HTTP Status, Bound the Time, and Retry Only Safe Requests

**Impact: HIGH (Prevents failed calls treated as success, pages stuck on slow services, and double charges from retries)**

## Why It Matters

- **A 500 is not an error**: "You get the response back whatever its status, so a `404` or a `500` isn't an error. The error is non-nil only when the request couldn't be sent or never got a response". Code that checks only `err` treats a failed webhook or a refused payment as done
- **Ask for the error**: "To treat a failed status as an error, call `EnsureSuccessful` on the client. Sending then returns a `*httpclient.StatusError` for any status outside 2xx"
- **The default wait is long**: "By default, a request waits up to 30 seconds for its whole response, and up to 10 seconds to connect". A page that calls a slow service needs its own `Timeout`, and "Each attempt gets its own timeout, so several retries can keep a page waiting far longer than you'd like. To limit the attempts and the waits between them together, use `TotalTimeout`"
- **A retry repeats the request**: "A retry sends the same request again. Retry only requests that are safe to repeat, such as a read or a payment with an idempotency key". A charge that succeeded but answered `502` is charged again
- **Tested on go.laravel.com v0.7.0** (with `httpclienttest`): a `500` came back with `err == nil` without `EnsureSuccessful`, and as a `*httpclient.StatusError` with it; `Retry(3, ..)` on a charge that got `502` then `200` sent the charge twice, and with the idempotency key both attempts carried the same key

## Incorrect

```go
package warehouse

import (
	"context"
	"time"

	"go.laravel.com/httpclient"
)

// ❌ A 500 from the warehouse returns err == nil, so the caller marks the order as notified
func NotifyShipped(ctx context.Context, orderID int64) error {
	_, err := httpclient.JSON(map[string]int64{"order_id": orderID}).
		Post(ctx, "https://warehouse.example.com/webhooks/shipped")

	return err
}

// ❌ A charge that went through but answered 502 is sent again: the customer pays twice
func Charge(ctx context.Context, orderID, amount int64) error {
	_, err := httpclient.JSON(map[string]int64{"order_id": orderID, "amount": amount}).
		Retry(3, 200*time.Millisecond).
		Post(ctx, "https://payments.example.com/charges")

	return err
}
```

## Correct

```go
package warehouse

import (
	"context"
	"fmt"
	"time"

	"go.laravel.com/httpclient"
)

// ✅ A failed status is an error, and the call cannot hold the caller for 30 seconds
func NotifyShipped(ctx context.Context, orderID int64) error {
	_, err := httpclient.Timeout(5*time.Second).
		JSON(map[string]int64{"order_id": orderID}).
		EnsureSuccessful().
		Post(ctx, "https://warehouse.example.com/webhooks/shipped")

	return err
}

// ✅ Every attempt carries the same idempotency key, so the provider charges once;
// TotalTimeout bounds all attempts together
func Charge(ctx context.Context, orderID, amount int64) error {
	_, err := httpclient.Header("Idempotency-Key", fmt.Sprintf("order-%d", orderID)).
		Timeout(2*time.Second).
		JSON(map[string]int64{"order_id": orderID, "amount": amount}).
		Retry(3, 200*time.Millisecond, 800*time.Millisecond).
		TotalTimeout(5*time.Second).
		EnsureSuccessful().
		Post(ctx, "https://payments.example.com/charges")

	return err
}
```

## Why

- **Success means the other side said yes**
- **Retries help without repeating side effects**: use a key the provider dedupes on, or retry only requests that are safe to repeat (reads, a PUT that replaces a resource). `RetryWhen` narrows which failures retry, but it cannot tell whether the provider already acted on the request
- **For work that must eventually succeed**, put the call in a queued job with `Tries`, so retries survive a deploy (`jobs-retries-are-opt-in`)

Reference: `<docs>/http-client.md` (Making requests, Timeouts, Retries, Error handling) · Internal: `jobs-retries-are-opt-in`

---

## Read the Time with date.Now, Store UTC, Convert Only to Show It

**Impact: MEDIUM (Prevents expiry logic that time-travel tests cannot reach, and times shown in UTC or compared against values the database changed)**

## Why It Matters

- **Tests move Laravel's clock, not Go's**: "Always read the time with `date.Now`, not the standard library's `time.Now`, so your tests can move the clock". An `Expired()` method that calls `time.Now()` never sees `client.Travel`, so a test of the expiry cannot pass without waiting
- **Times come back in UTC**: "Laravel writes every `time.Time` in UTC, whatever its location, and reads times back in UTC". "Laravel has no application-wide timezone setting ... Keep your dates in UTC while you calculate and store them, and convert them with the time's `In` method when you show a user their local time"
- **And truncated**: "Before a query writes a `time.Time`, Laravel truncates it to the connection's precision". A time read back is not `==` the value you wrote (location and nanoseconds differ); compare with `Equal`, after truncating to the connection's precision (microseconds by default)
- **The scheduler is UTC too**: see `jobs-schedule-utc-names-and-locks`
- **Tested on go.laravel.com v0.7.0**: after `client.Travel(2 * time.Hour)`, an invitation that expires in one hour was still valid by `time.Now()` and expired by `date.Now(ctx)`; a timestamp written as 09:30:00.123456789 in Asia/Kuala_Lumpur read back as 01:30:00.123456 UTC, not `==` the original and `Equal` to it truncated to microseconds

## Incorrect

```go
package invites

import (
	"time"
)

type Invite struct {
	ExpiresAt time.Time `json:"expires_at"`
}

// ❌ Go's clock: client.Travel cannot move it, so the expiry cannot be tested
func (i Invite) Expired() bool {
	return time.Now().After(i.ExpiresAt)
}

// ❌ A stored time is UTC, so this shows the wrong hour to everyone outside UTC
func ExpiryLabel(i Invite) string {
	return i.ExpiresAt.Format("2 Jan 15:04")
}
```

## Correct

```go
package invites

import (
	"context"
	"time"

	"go.laravel.com/date"
)

type Invite struct {
	ExpiresAt time.Time `json:"expires_at"`
}

// ✅ Laravel's clock: the same code moves with client.Travel in tests
func (i Invite) Expired(ctx context.Context) bool {
	return date.Now(ctx).After(i.ExpiresAt)
}

// ✅ Converted to the reader's location only to show it
func ExpiryLabel(i Invite, reader *time.Location) string {
	return i.ExpiresAt.In(reader).Format("2 Jan 15:04")
}
```

## Why

- **Time-dependent code is testable** with `client.Travel` and `client.TravelTo`
- **Every stored time means one instant**, and each user sees it in their own zone

Reference: `<docs>/time.md` (The current time, Timezones, Storing dates, Testing) · `<docs>/database.md` (Time precision, Dates, times, and decimals) · `<docs>/testing.md` (Time travel) · Internal: `jobs-schedule-utc-names-and-locks`

---

## Jobs Run Once by Default: Set Tries or RetryFor

**Impact: HIGH (Prevents one temporary failure sending a job straight to failed_jobs, and self-releasing jobs that fail instead of waiting)**

## Why It Matters

- **No retries unless you ask**: "By default, a job that returns an error or panics is attempted once and not retried. A job that calls another service may succeed on a second try, so you may configure retries, backoff delays, and execution timeouts in a `JobOptions` method"
- **Other parts of Laravel do retry**, which makes jobs easy to misjudge: queued mail ("A worker tries to send each queued email three times") and workflow steps ("By default, Laravel tries a failing step up to three times") retry on their own; your own jobs do not
- **A release is an attempt**: `Tries` is the "Maximum number of attempts, including releases", default `1`. A job that calls `queue.Release` to wait for something (an upload, a rate limit) fails on its second attempt unless it has more tries, or `RetryFor` ("Time window after dispatch during which the job may be retried, replacing `Tries`")
- **Retries need a safe `Handle`**: a retried job runs again from the top, so its side effects must be safe to repeat (`run-http-client`). A database write outside a transaction can also apply twice after a dropped connection (`data-side-effects-after-commit`)
- **Tested on go.laravel.com v0.7.0** (database queue on PostgreSQL 18, `queue:work --stop-when-empty`): a job whose call failed once went to `failed_jobs` after one attempt with the default options; with `Tries: 3` and the backoff it was still queued 5 seconds after the failure and succeeded once the clock passed 10 seconds; a job that released itself once failed with "attempted more than its 1 Tries allow", and ran again with `RetryFor`

## Incorrect

```go
package jobs

import (
	"context"

	"go.laravel.com/httpclient"
)

type SyncContacts struct {
	TeamID int64 `json:"team_id"`
}

// ❌ One 502 from the CRM and the job is in failed_jobs: there is no second attempt
func (j SyncContacts) Handle(ctx context.Context) error {
	_, err := httpclient.JSON(map[string]int64{"team_id": j.TeamID}).
		EnsureSuccessful().
		Put(ctx, "https://crm.example.com/contacts/sync")

	return err
}
```

## Correct

```go
package jobs

import (
	"context"
	"time"

	"go.laravel.com/httpclient"
	"go.laravel.com/queue"
)

type SyncContacts struct {
	TeamID int64 `json:"team_id"`
}

// ✅ Three attempts, 10 seconds and then a minute apart
func (SyncContacts) JobOptions() queue.Options {
	return queue.Options{
		Tries:   3,
		Backoff: []time.Duration{10 * time.Second, time.Minute},
	}
}

// The PUT replaces the team's contact list, so running it again is safe
func (j SyncContacts) Handle(ctx context.Context) error {
	_, err := httpclient.JSON(map[string]int64{"team_id": j.TeamID}).
		EnsureSuccessful().
		Put(ctx, "https://crm.example.com/contacts/sync")

	return err
}
```

A job that releases itself while it waits uses a window instead of a count: `queue.Options{RetryFor: time.Hour, MaxErrors: 3}` keeps releasing for an hour but fails after three real errors ("Pair `RetryFor` with `MaxErrors`"). Workers count those errors in the cache, so this needs a shared cache store (`ops-shared-cache-store`).

## Why

- **Temporary failures heal on their own**, and only real failures reach `failed_jobs`
- **Every job's `JobOptions` is a decision**: how many tries, how far apart, and whether its `Handle` is safe to repeat

Reference: `<docs>/queues.md` (Retries and timeouts, Limiting errors, Releasing, deleting, and failing) · `<docs>/mail.md` (Queueing mail) · `<docs>/workflows.md` (Retries and timeouts) · Internal: `run-http-client`, `jobs-missing-models`, `data-side-effects-after-commit`

---

## Set FailWhenMissingModels When a Missing Row Means Something Went Wrong

**Impact: HIGH (Prevents jobs that are deleted without running, with no failed job and no alert, when their model's row is gone)**

## Why It Matters

- **A missing model deletes the job silently**: "If a model's row no longer exists when the job runs, the worker deletes the job without running it". It is logged at `INFO` and reported to `JobProcessed` listeners as a missing-models outcome: no failed job, no error report, and in a chain "the rest of the chain doesn't run, and the chain's `Catch` callback isn't called, since no job failed"
- **That is right for a welcome email and wrong for money**: "If a deleted row means something went wrong, such as a payment job whose invoice should never disappear, or a chain that must undo its earlier steps in `Catch`, set the `FailWhenMissingModels` option to fail the job permanently with a `*queue.MissingModelsError` instead"
- **`Failed` still does not run**: "Even when using `FailWhenMissingModels`, the failed job's `Failed` method does not run, since the worker can't read the job's models to pass to it". The failed job is in `failed_jobs`, and the error is reported
- **Single model fields only**: a model in a slice field (`[]models.Order` with `queue:"model"`) that is gone is left out of the slice, and the job runs with the rest, even with `FailWhenMissingModels`
- **Tested on go.laravel.com v0.7.0** (database queue on PostgreSQL 18): with the order row deleted before the worker ran, the default job was deleted without calling `payments.Charge` and left `failed_jobs` empty; with `FailWhenMissingModels` it was recorded in `failed_jobs`, also without a charge

## Incorrect

```go
package jobs

import (
	"context"

	"app/models"
	"app/payments"
)

type ChargeOrder struct {
	Order models.Order `queue:"model"`
}

// ❌ If the order row is gone when the worker runs, the job disappears: nothing is charged,
// nothing fails, nobody is told
func (j ChargeOrder) Handle(ctx context.Context) error {
	return payments.Charge(ctx, j.Order)
}
```

## Correct

```go
package jobs

import (
	"context"

	"go.laravel.com/queue"

	"app/models"
	"app/payments"
)

type ChargeOrder struct {
	Order models.Order `queue:"model"`
}

// ✅ A missing order fails the job, so it shows in failed_jobs and is reported; for the retries
// to be safe, payments.Charge must send an idempotency key (run-http-client)
func (ChargeOrder) JobOptions() queue.Options {
	return queue.Options{Tries: 3, FailWhenMissingModels: true}
}

func (j ChargeOrder) Handle(ctx context.Context) error {
	return payments.Charge(ctx, j.Order)
}
```

`app/payments` stands for a package of your own.

## Why

- **A charge job whose order is gone is visible** in `failed_jobs` and in your error reports
- **Decide per job**: keep the default for work that no longer matters once the row is gone (a welcome email to a deleted account), and fail for work that must not vanish

Reference: `<docs>/queues.md` (Models in jobs, Retries and timeouts, Failed jobs) · Internal: `jobs-retries-are-opt-in`

---

## Keep Every Side Effect of a Workflow Inside a Named Step

**Impact: HIGH (Prevents emails and calls repeated on every advance, runs that fail on a reused step name, and steps that charge twice)**

## Why It Matters

- **`Handle` runs again from the top on every advance**: "`Handle` runs from the top on every advance, so it must take the same path each time it reaches the same point". Only steps are saved; everything else runs again
- **So I/O belongs in steps**: "**Do all I/O inside steps.** A query or an HTTP call outside a step may return something different on the next advance". `*workflow.Run` is a `context.Context`, so a query with `run` compiles anywhere in `Handle`
- **`defer` runs on every suspend**: "When an operation suspends the run, it doesn't return, and code after it doesn't run in that advance. Deferred functions in `Handle` still run, so don't defer work that should happen once, like sending an email"
- **Step names are keys**: "Each name must be unique within a run, so include an index or a key when you call a step in a loop". "Reusing a step's name or a wait's token fails the run". Renaming a step later makes runs in flight run it again: "Rename a step | The run runs the step again under its new name, so don't rename a step that has side effects"
- **A step can run twice anyway**: "If a worker crashes after a step's work is done but before Laravel saves its result, the step runs again, so make your steps safe to repeat". For a payment, pass `workflow.CurrentStep(ctx).Key` as the idempotency key, and start runs from forms and webhooks with `workflow.StartOnce`
- **Tested on go.laravel.com v0.7.0** (`workflowtest`): the Incorrect run queued the "all set" summary on each of its three advances, starting before the first tip, and failed on the third advance with "runs twice" when the loop reused the step name `send tip`; the Correct run completed with one email per tip and one summary, in order, with no tip before 24 hours and the day-3 tip not before 72 hours

## Incorrect

```go
package workflows

import (
	"context"
	"fmt"
	"time"

	"go.laravel.com/mail"
	"go.laravel.com/model"
	"go.laravel.com/workflow"

	"app/models"
)

type OnboardUser struct {
	UserID int64 `json:"user_id"`
}

// ❌ The query runs on every advance, the deferred email is queued every time the run
// suspends, and the second "send tip" reuses a step name, which fails the run
func (o OnboardUser) Handle(run *workflow.Run) error {
	user, err := model.Find[models.User](run, o.UserID)
	if err != nil {
		return err
	}
	defer func() {
		_ = mail.To(mail.Addr(user.Email)).Queue(run, mail.Message{Subject: "You're all set", Text: "Onboarding finished."})
	}()

	previous := 0
	for _, day := range []int{1, 3} {
		if err := run.Sleep(time.Duration(day-previous)*24*time.Hour, workflow.Named(fmt.Sprintf("wait %d", day))); err != nil {
			return err
		}
		if err := run.Do("send tip", sendTip(user.Email, day)); err != nil {
			return err
		}
		previous = day
	}

	return nil
}

func sendTip(email string, day int) func(ctx context.Context) error {
	return func(ctx context.Context) error {
		return mail.To(mail.Addr(email)).Queue(ctx, mail.Message{Subject: fmt.Sprintf("Tip for day %d", day), Text: "Here is a tip."})
	}
}
```

## Correct

```go
package workflows

import (
	"context"
	"fmt"
	"time"

	"go.laravel.com/mail"
	"go.laravel.com/model"
	"go.laravel.com/workflow"

	"app/models"
)

type OnboardUser struct {
	UserID int64 `json:"user_id"`
}

// ✅ The lookup and every email are named steps: each runs on one advance, and its saved
// result is replayed on later ones
func (o OnboardUser) Handle(run *workflow.Run) error {
	email, err := run.Step("load user", func(ctx context.Context) (string, error) {
		user, err := model.Find[models.User](ctx, o.UserID)
		return user.Email, err
	})
	if err != nil {
		return err
	}

	previous := 0
	for _, day := range []int{1, 3} {
		if err := run.Sleep(time.Duration(day-previous)*24*time.Hour, workflow.Named(fmt.Sprintf("wait %d", day))); err != nil {
			return err
		}
		if err := run.Do(fmt.Sprintf("send tip %d", day), sendTip(email, day)); err != nil {
			return err
		}
		previous = day
	}

	return run.Do("send summary", func(ctx context.Context) error {
		return mail.To(mail.Addr(email)).Queue(ctx, mail.Message{Subject: "You're all set", Text: "Onboarding finished."})
	})
}

func sendTip(email string, day int) func(ctx context.Context) error {
	return func(ctx context.Context) error {
		return mail.To(mail.Addr(email)).Queue(ctx, mail.Message{Subject: fmt.Sprintf("Tip for day %d", day), Text: "Here is a tip."})
	}
}
```

## Why

- **Each email is queued once per step on normal advances**, however many times the run wakes up. A worker that crashes after a step's work but before its result is saved runs that step again, so the step's work must be safe to repeat (the idempotency key above)
- **The run survives deploys**: names are stable, so a new version of `Handle` finds the saved steps

Reference: `<docs>/workflows.md` (How a run advances, Steps, Retries and timeouts, Rules for `Handle`, Changing a workflow with runs in flight, Starting a run once)

---

## A Listener's Error Fails the Dispatch: Queue Slow Listeners, Report the Rest

**Impact: MEDIUM (Prevents a failing email or API call answering 500 for an order that was saved, and skipping the listeners after it)**

## Why It Matters

- **Listeners run in the dispatch, one after another**: "If a listener returns an error, the event's remaining listeners don't run, and `Dispatch` returns that error. A handler that passes the error to `web.Fail` responds with an error response"
- **The write already happened**: the user sees a `500`, submits again, and gets a second order. "The order is already saved, so to keep a failing listener from failing the request, report the error with `laravel.Report` instead of returning it"
- **Slow or flaky work belongs on the queue**: "When a listener performs slow work, such as sending an email or calling another service, run it on your queue instead". With `laravel.ListenQueued`, "Dispatching `OrderPlaced` now pushes a `SendReceipt` job, so a queue worker runs the listener's work, while the event's other listeners still run in the dispatch"
- **Tested on go.laravel.com v0.7.0**: with a CRM listener that got a `500`, the handler that returned the dispatch error answered `500` after the order was saved, and the audit listener after it did not run; with the Correct listeners, the handler answered `204`, the audit ran and the CRM job was pushed; with the Correct handler and a failing synchronous listener, it answered `204` and reported the listener's error

## Incorrect

```go
package orders

import (
	"context"

	laravel "go.laravel.com"
	"go.laravel.com/db"
	"go.laravel.com/event"
	"go.laravel.com/httpclient"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/events"
	"app/models"
)

func NotifyCRM(ctx context.Context, e events.OrderPlaced) error {
	_, err := httpclient.JSON(map[string]int64{"order_id": e.OrderID}).EnsureSuccessful().Post(ctx, "https://crm.example.com/orders")
	return err
}

func RecordAudit(ctx context.Context, e events.OrderPlaced) error {
	_, err := model.Query[models.Order]().WhereEq("id", e.OrderID).Update(ctx, db.Values{"status": "recorded"})
	return err
}

// ❌ The CRM call runs in the request; when it fails, RecordAudit is skipped
var Listeners = []laravel.Listener{
	laravel.Listen(NotifyCRM),
	laravel.Listen(RecordAudit),
}

// ❌ The order is saved, then the request answers 500 because a listener failed
func Store(r *web.Request) *web.Response {
	user := models.CurrentUser(r) // the route is behind auth.Authenticate, so user is not nil
	order := models.Order{UserID: user.ID, Email: user.Email, Total: 100}
	if err := model.Create(r, &order); err != nil {
		return web.Fail(err)
	}
	if err := event.Dispatch(r, events.OrderPlaced{OrderID: order.ID, Email: order.Email}); err != nil {
		return web.Fail(err)
	}

	return web.NoContent()
}
```

## Correct

```go
package orders

import (
	"context"
	"fmt"

	laravel "go.laravel.com"
	"go.laravel.com/db"
	"go.laravel.com/event"
	"go.laravel.com/httpclient"
	"go.laravel.com/model"
	"go.laravel.com/queue"
	"go.laravel.com/web"

	"app/events"
	"app/models"
)

type SyncOrderToCRM struct {
	OrderID int64 `json:"order_id"`
}

func (SyncOrderToCRM) JobOptions() queue.Options { return queue.Options{Tries: 3} }

func (j SyncOrderToCRM) Handle(ctx context.Context) error {
	_, err := httpclient.JSON(map[string]int64{"order_id": j.OrderID}).
		EnsureSuccessful().
		Put(ctx, fmt.Sprintf("https://crm.example.com/orders/%d", j.OrderID))
	return err
}

func QueueCRMSync(e events.OrderPlaced) SyncOrderToCRM {
	return SyncOrderToCRM{OrderID: e.OrderID}
}

func RecordAudit(ctx context.Context, e events.OrderPlaced) error {
	_, err := model.Query[models.Order]().WhereEq("id", e.OrderID).Update(ctx, db.Values{"status": "recorded"})
	return err
}

// ✅ The audit runs first, in the dispatch; the CRM call is a queued job whose PUT is safe to retry
var Listeners = []laravel.Listener{
	laravel.Listen(RecordAudit),
	laravel.ListenQueued(QueueCRMSync),
}

// ✅ The order exists, so a listener failure is reported, not returned to the user
func Store(r *web.Request) *web.Response {
	user := models.CurrentUser(r) // the route is behind auth.Authenticate, so user is not nil
	order := models.Order{UserID: user.ID, Email: user.Email, Total: 100}
	if err := model.Create(r, &order); err != nil {
		return web.Fail(err)
	}
	if err := event.Dispatch(r, events.OrderPlaced{OrderID: order.ID, Email: order.Email}); err != nil {
		laravel.Report(r, err)
	}

	return web.NoContent()
}
```

## Why

- **The response says what happened to the order**, and side effects fail, retry and alert on their own
- **Order matters**: listeners run in the order listed, and a queue push that fails stops the ones after it, so list the work that must happen in the request first
- **Make the order itself safe to repeat**: `model.Create` outside a transaction can insert twice after a dropped connection, so a real store gives each order an idempotency key with a unique index and creates it with `model.FirstOrCreate` keyed on the user and the key (`data-side-effects-after-commit`)
- **Inside a transaction**, listeners wait for the commit and `db.Transaction` reports their errors (`data-transactions-use-the-callback-ctx`)

Reference: `<docs>/events.md` (Dispatching events, Failures, Queued listeners, Queue options) · `<docs>/errors.md` (Reporting and carrying on) · Internal: `data-transactions-use-the-callback-ctx`, `jobs-retries-are-opt-in`

---

## Give Long-Lived Jobs a Stable JobName and Dispatch Values

**Impact: MEDIUM (Prevents every queued job failing for good after a type is renamed or moved, and dispatches that fail on a pointer)**

## Why It Matters

- **The queue stores the Go type's path**: "By default, the name is the type's package path and name (`app/jobs.ProcessPodcast`, for example). If you rename or move the type, jobs already sitting on the queue have no type to run. To keep a job's name stable across refactors, give it a `JobName` method"
- **An unknown name is not retried**: the worker fails such a job permanently, whatever its `Tries` ("Because retrying cannot resolve an unknown type, the worker fails the job permanently"). Delayed jobs and jobs waiting in a backlog are the ones caught by a deploy
- **Fields need the same care**: "When renaming a field, keep its old name in a `json` tag so previously queued jobs still decode", and "If you add a new model field to a job, make it a pointer or a slice"
- **Queued listeners and workflows too**: a queued listener's job takes a `JobName` the same way, and "give a workflow you might move a `WorkflowName` method"
- **Dispatch the value you registered**: `&jobs.SendInvoice{..}` is a different type from the `jobs.SendInvoice{}` in `jobs.All`, and `queue.Dispatch` returns an error for it
- **Tested on go.laravel.com v0.7.0** (database queue on PostgreSQL 18): a queued payload whose job name no longer matched a registered type went to `failed_jobs` with "no job type is named app/jobs.SendInvoice", although the job has `Tries: 3`; a job with `JobName` was stored as `invoices.send` and ran; dispatching a pointer returned "isn't a job the application knows"

## Incorrect

```go
package billing

import (
	"context"

	"go.laravel.com/queue"
)

// ❌ Stored as "app/billing.SendInvoice": moving or renaming the type strands every queued copy
type SendInvoice struct {
	InvoiceID int64 `json:"invoice_id"`
}

func (SendInvoice) JobOptions() queue.Options { return queue.Options{Tries: 3} }

func (j SendInvoice) Handle(ctx context.Context) error { return nil }

// ❌ A pointer is not the registered type, so this returns an error
func QueueInvoice(ctx context.Context, invoiceID int64) error {
	_, err := queue.Dispatch(ctx, &SendInvoice{InvoiceID: invoiceID})

	return err
}
```

## Correct

```go
package billing

import (
	"context"

	"go.laravel.com/queue"
)

// ✅ The stored name stays "invoices.send" wherever the type lives
type SendInvoice struct {
	InvoiceID int64 `json:"invoice_id"`
}

func (SendInvoice) JobName() string { return "invoices.send" }

func (SendInvoice) JobOptions() queue.Options { return queue.Options{Tries: 3} }

func (j SendInvoice) Handle(ctx context.Context) error { return nil }

// ✅ The value type that jobs.All registers
func QueueInvoice(ctx context.Context, invoiceID int64) error {
	_, err := queue.Dispatch(ctx, SendInvoice{InvoiceID: invoiceID})

	return err
}
```

## Why

- **Refactors and deploys do not drop queued work**
- **Set `JobName` before the first deploy**: the name a job was stored under is the name it must keep

Reference: `<docs>/queues.md` (Job names, Creating jobs, Dispatching jobs) · `<docs>/events.md` (Queue options) · `<docs>/workflows.md` (Defining workflows)

---

## Schedule in UTC, Name Repeated Job Tasks, and Lock in a Shared Cache

**Impact: MEDIUM (Prevents tasks that run at the wrong hour, scheduled jobs that silently never run, and tasks run on every server)**

## Why It Matters

- **Times are UTC, with no setting to change it**: "The scheduler evaluates cron expressions, days of the week, and time windows in UTC". `DailyAt("08:00")` meant for 08:00 in Kuala Lumpur runs at 16:00 there
- **Repeated job tasks need names**: "A job's task is named after the job's type, so if you schedule one job type several times with different values, give each task its own name with `Name`. Otherwise, the servers can't tell the tasks apart, and only one of them runs". This happens on one server too, whenever both tasks use `OnOneRunner` on the same schedule
- **Several servers run every task**: "When `schedule:run` runs on several servers, every server runs every task ... `OnOneRunner` lets only one server run the task each minute". "`OnOneRunner` doesn't stop a long task from overlapping the next minute's run, so combine it with `WithoutOverlapping`"
- **The locks live in the cache**: "`WithoutOverlapping` holds a lock in your cache while the task runs ... the lock needs a store that every process shares". The `memory` store is the default when `CACHE_STORE` is not set (`ops-shared-cache-store`)
- **Long work goes on the queue**: "For work that takes more than a few seconds, schedule a queued job with `Job`"
- **Tested on go.laravel.com v0.7.0**: with the clock at 08:00 in Kuala Lumpur, `DailyAt("08:00")` pushed nothing, and at 08:00 UTC the two unnamed `SendDigest` tasks pushed only one digest; with names and `DailyAt("00:00")`, both digests were pushed at 08:00 in Kuala Lumpur

## Incorrect

```go
package commands

import (
	"context"

	"go.laravel.com/schedule"
)

type SendDigest struct {
	Plan string `json:"plan"`
}

func (SendDigest) Handle(ctx context.Context) error { return nil }

// ❌ Meant 08:00 in Kuala Lumpur, runs at 08:00 UTC; and the two tasks share one name,
// so only one of the digests is sent
func Schedule(ctx context.Context, s *schedule.Schedule) {
	s.Job(SendDigest{Plan: "pro"}).DailyAt("08:00").OnOneRunner()
	s.Job(SendDigest{Plan: "free"}).DailyAt("08:00").OnOneRunner()
}
```

## Correct

```go
package commands

import (
	"context"

	"go.laravel.com/schedule"
)

type SendDigest struct {
	Plan string `json:"plan"`
}

func (SendDigest) Handle(ctx context.Context) error { return nil }

// ✅ 08:00 in Kuala Lumpur (UTC+8, no daylight saving) is 00:00 UTC, and each task has its own
// name; OnOneRunner needs CACHE_STORE set to a shared store such as database or redis
func Schedule(ctx context.Context, s *schedule.Schedule) {
	s.Job(SendDigest{Plan: "pro"}).Name("pro-digest").DailyAt("00:00").OnOneRunner()
	s.Job(SendDigest{Plan: "free"}).Name("free-digest").DailyAt("00:00").OnOneRunner()
}
```

## Why

- **Each task runs at the hour meant, and each named `OnOneRunner` task runs on at most one server each minute it is due**
- **Zones with daylight saving** move against UTC twice a year, so a fixed UTC time drifts by an hour there; write the UTC time for the season you care about, or check the local time inside the task
- **`laravel schedule:list` shows each task's next run in UTC** and warns when the cache store cannot hold the locks

Reference: `<docs>/scheduling.md` (Scheduling queued jobs, Frequencies and constraints, Preventing overlap, Running on one runner, Naming tasks) · Internal: `ops-shared-cache-store`, `run-time-and-clock`

---

## Turn Debug Off in Production, and Keep Internal Messages Out of Abortf and Render

**Impact: HIGH (Prevents internal error messages, hosts and credentials reaching users even with debug mode off)**

## Why It Matters

- **Debug mode shows everything**: "When `APP_DEBUG=true`, a failure's error page shows the error's message and its Go type, the source around the line that failed or panicked, the errors it wraps, and the request's headers and route". "Always set `APP_DEBUG` to `false` in production"
- **New apps turn it on**: the `.env.example` a new app copies to `.env` sets `APP_DEBUG=true`, and so does `tests/tests.go`; a server that reuses that `.env` shows debug pages
- **`Abortf` messages are always public**: with debug off, "Laravel replaces failure messages with "Server Error" ... The only exception is a failure you raised intentionally for clients with `web.Abort` or `web.Abortf`". `web.Abortf(500, "charge failed: %v", err)` sends the internal error to every client, and "A status you chose with `web.Abort`, `web.Abortf`, or a `web.Error` without an `Err` field isn't a fault, so Laravel doesn't report it, even a `503`"
- **A `Render` function decides what is shown**: "Laravel sends whatever response `Render` returns, so set its status with `WithStatus` when it shows an error, or the response will be `200 OK`. When `Render` builds a page of its own, show the error with `web.PublicMessage(r, err)` rather than `err.Error()`"
- **Tested on go.laravel.com v0.7.0** (`APP_DEBUG=false`): for a staff user, `web.Abortf(500, "refund failed: %v", err)` returned the provider's internal message, host and user included, and reported nothing; `web.Fail` with the wrapped error returned "Server Error" and reported an error that still holds the internal message; a `Render` that wrote `err.Error()` sent the internal message with status `200`, and with `web.PublicMessage` and `WithStatus` it sent "Server Error" with `500`

## Incorrect

```go
package refunds

import (
	"net/http"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
	"app/payments"
)

// ❌ The provider's internal error goes to the client, and is never reported
func Store(r *web.Request) *web.Response {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.ManageOrders(&order)); err != nil {
		return web.Fail(err)
	}
	if err := payments.Refund(r, order); err != nil {
		return web.Abortf(http.StatusInternalServerError, "refund failed: %v", err)
	}

	return web.NoContent()
}

// ❌ Shows every error's text, with status 200
func RenderError(r *web.Request, err error) *web.Response {
	return web.JSON(map[string]string{"error": err.Error()})
}
```

## Correct

```go
package refunds

import (
	"fmt"

	"go.laravel.com/auth"
	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
	"app/payments"
)

// ✅ A failure: logged and reported with its cause, shown as "Server Error" with debug off
func Store(r *web.Request) *web.Response {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, models.ManageOrders(&order)); err != nil {
		return web.Fail(err)
	}
	if err := payments.Refund(r, order); err != nil {
		return web.Fail(fmt.Errorf("refunding order %d: %w", order.ID, err))
	}

	return web.NoContent()
}

// ✅ The public message and the error's own status
func RenderError(r *web.Request, err error) *web.Response {
	return web.JSON(map[string]string{"error": web.PublicMessage(r, err)}).WithStatus(web.StatusOf(err))
}
```

The refund route is behind `auth.Authenticate`, and `models.ManageOrders` is the app's policy for staff actions. `RenderError` is set as `Errors: web.Errors{Render: refunds.RenderError}` in `laravel.Options`. In production, set `APP_DEBUG=false` in the server's environment.

## Why

- **Users see "Server Error"; your logs and error reports see the cause**
- **Keep `Abortf` for messages written for users**, such as "We're upgrading. Back in a minute."
- **4xx messages are public too**: write them for the user (`http-errors-with-status`)

Reference: `<docs>/errors.md` (Debug mode, HTTP errors, Failures and expected outcomes, Customizing the error handler, Rendering errors) · `<docs>/configuration.md` (Debug mode) · `<docs>/deployment.md` (Environment configuration) · Internal: `http-errors-with-status`

---

## Keep Private Files Off the Public Disk and Serve Them Through a Handler

**Impact: HIGH (Prevents invoices, exports and ID scans being downloadable by anyone who has or guesses the URL)**

## Why It Matters

- **The `public` disk has no access control**: its files are open to "Anyone, from `/storage`". "The `public` disk stores files that anyone may download, like user avatars". No route, middleware or policy runs; a file at `invoices/42.pdf` is at `/storage/invoices/42.pdf` for anyone, and sequential IDs are easy to guess
- **The default disk is private unless you change it**: `local` is "`storage/app/private` (the default disk)", reached by "Your handlers and temporary URLs". `FILESYSTEM_DISK` picks the default, so check that it names a private disk (not `public`, nor a public bucket) wherever the code relies on it
- **Serve private files from a handler that authorizes**: "Because downloads pass through your handler, you can authorize every request. Use `web.DiskDownload` for private files such as invoices rather than exposing a public URL"
- **Local disks belong to one server**: "A local `storage/` directory belongs to one server, and many hosts erase it on every deploy", so with several servers or ephemeral hosts, use S3-compatible storage (`s3` disk) with the same private-by-default rule
- **Tested on go.laravel.com v0.7.0**: an invoice stored on the `public` disk was served to a guest at `/storage/invoices/<id>.pdf` with `200`; stored on the default disk, it was served to its owner through the handler below, `404` to another user, and not at `/storage` (`route:list` shows the public disk's mount as a regular `GET|HEAD|PUT /storage/{path...}` route; the default disk's mount, `/storage/private/local/{path...}`, answered `404` without a signed URL)

## Incorrect

```go
package invoices

import (
	"context"
	"fmt"

	"go.laravel.com/storage"
)

// ❌ Anyone can download /storage/invoices/<id>.pdf, no login needed
func Save(ctx context.Context, orderID int64, pdf []byte) error {
	return storage.Use("public").Put(ctx, fmt.Sprintf("invoices/%d.pdf", orderID), pdf)
}
```

## Correct

```go
package invoices

import (
	"context"
	"fmt"
	"net/http"

	"go.laravel.com/model"
	"go.laravel.com/storage"
	"go.laravel.com/web"

	"app/models"
)

// ✅ The default disk (FILESYSTEM_DISK) is a private one
func Save(ctx context.Context, orderID int64, pdf []byte) error {
	return storage.Put(ctx, fmt.Sprintf("invoices/%d.pdf", orderID), pdf)
}

// ✅ Only the order's owner gets the file; everyone else gets 404
func Download(r *web.Request) *web.Response {
	order, err := model.FromRoute[models.Order](r, "order")
	if err != nil {
		return web.Fail(err)
	}
	if user := models.CurrentUser(r); user == nil || user.ID != order.UserID {
		return web.Abort(http.StatusNotFound)
	}

	return web.DiskDownload(storage.From(r), fmt.Sprintf("invoices/%d.pdf", order.ID), "Invoice.pdf")
}
```

## Why

- **Every download is authorized**, and a guessed URL leads nowhere
- **Use the `public` disk only for files meant for everyone**, such as avatars and product images

Reference: `<docs>/filesystem.md` (Configuration, The public disk, Downloading files, Temporary URLs) · `<docs>/deployment.md` (What goes on the server)

---

## Use a Shared Cache Store in Production

**Impact: MEDIUM (Prevents worker restarts that never reach the workers, scheduler locks and throttles that each process keeps to itself)**

## Why It Matters

- **The default store is per process**: `memory` keeps values "In each process's memory, for as long as the process runs. Laravel uses it when `CACHE_STORE` isn't set". New apps set `CACHE_STORE=database` in `.env`, so a server configured only through environment variables, without that line, is on `memory`
- **Several features coordinate through the cache**:
  - Worker restarts: "Restart signals are coordinated through your default cache store, so use a shared store like `database` or `redis`". On `memory`, `queue:restart` reaches only its own process, so workers keep running the old code
  - Scheduler locks: "`WithoutOverlapping` holds a lock in your cache while the task runs ... the lock needs a store that every process shares", and `OnOneRunner` uses the same locks
  - Throttles: "Because the `memory` store is local to a single process and resets when the process restarts, use it only for local development and tests"
  - Atomic locks and cached values, which each server and worker would otherwise keep separately
- **The warning is easy to miss**: `queue:restart` on `memory` prints a warning, then "Restart signal sent." and exits `0`, so a deploy script carries on
- **Tested on go.laravel.com v0.7.0**: with `CACHE_STORE=memory`, `queue:restart` printed "Cache store `memory` only reaches this process" and exited successfully; for a schedule with `OnOneRunner` tasks, `schedule:list` printed that the store "keeps its locks in one process"

## Incorrect

```ini
# Production environment: no CACHE_STORE, so every process has its own memory cache
APP_ENV=production
APP_DEBUG=false
QUEUE_CONNECTION=database
```

## Correct

```ini
# Production environment: one cache that every server, worker and scheduler run shares
APP_ENV=production
APP_DEBUG=false
QUEUE_CONNECTION=database
CACHE_STORE=database
```

The `database` store needs the `cache` and `cache_locks` tables from the `create_cache_table` migration; `redis` works the same way across servers.

## Why

- **Deploys reach every worker**, `OnOneRunner` and `WithoutOverlapping` locks hold across servers, and so do limits
- **Check the commands' output in deploy logs**: `queue:restart` and `schedule:interrupt` warn when the store cannot coordinate, and `schedule:list` does when a task uses `OnOneRunner` or `WithoutOverlapping`

Reference: `<docs>/cache.md` (Configuration, The database store, Atomic locks) · `<docs>/queues.md` (Restarting workers) · `<docs>/scheduling.md` (Preventing overlap, Running on one runner) · `<docs>/rate-limiting.md` (Cache configuration) · Internal: `jobs-schedule-utc-names-and-locks`, `ops-deploy-checklist`

---

## Deploy Checklist: Listen Address, Graceful Stop, Migrations, Workers, Health Check

**Impact: MEDIUM (Prevents unreachable containers, requests cut off on deploy, hung migrations, workers on old code, and health checks that hide a broken database)**

## Why It Matters

- **The server listens on localhost**: "The server listens on `127.0.0.1:8000` by default, which only your own machine can reach. In a container, or anywhere the server must accept connections from other machines, listen on every interface instead"
- **The stop timeout must be shorter than the kill timeout**: "The server waits up to 20 seconds. To change that limit, set `SERVER_SHUTDOWN_TIMEOUT` to a number of seconds a little below the time your process manager waits before it kills the process". "If a request is still running when the limit runs out, Laravel cancels the request's context and answers with a `503`"
- **`migrate` asks in production**: "In production, `migrate` asks you to confirm before it runs, so pass `--force` in a deploy script". Migrations are compiled into the binary ("with your migrations, seeders, and views built in"), so run the new release's binary. "When `APP_ENV` isn't set, your application runs as `production`"
- **Workers and the scheduler run the old binary until told**: "A worker runs the code it was built with, so restart your workers on every deploy ... Run `./app queue:restart` after you replace the binary", and run `./app schedule:interrupt` when the schedule has sub-minute tasks. Both signal through the cache (`ops-shared-cache-store`)
- **`/up` means the process is up, nothing more**: "The health route answers `GET` requests with a `200` before any middleware runs", and Laravel "doesn't connect to the database until the first query". A load balancer that uses `/up` keeps sending traffic to an instance whose database is unreachable
- **There is no maintenance mode**: "Laravel no longer has a maintenance mode. The `down` and `up` commands, `laravel.IsDownForMaintenance`, and `middleware.PreventRequestsDuringMaintenance` have been removed". "To take an application offline during a deploy, use your load balancer or hosting platform instead". A deploy script written for an older release that still runs `./app down` stops at that line under `set -e`
- **Tested on go.laravel.com v0.7.0**: with `DATABASE_URL` pointing at a PostgreSQL port where no server listens, `/up` returned `200` while a route that queries returned `500`; `./app down` and `./app up` failed with "unknown command"; started without `SERVER_HOST`, the server listened on `127.0.0.1` only, and on `SIGTERM` it logged "Waiting up to 20s for the work in progress"; with `APP_ENV` unset and no answer to the prompt, `./app migrate` printed "The application is in production." and "Command cancelled." and exited `1` without running

## Incorrect

```shell
# Container entrypoint and deploy script
./app migrate          # prompts in production; without an answer the migrations do not run
./app                  # listens on 127.0.0.1: unreachable from outside the container
# process manager stops the old server after 10 seconds, the server waits 20
# no queue:restart: workers keep running the previous build
```

## Correct

```shell
set -e                         # stop at the first failing step
# Environment
#   APP_ENV=production  APP_DEBUG=false  CACHE_STORE=database
#   SERVER_HOST=0.0.0.0
#   SERVER_SHUTDOWN_TIMEOUT=25   (process manager kill timeout: 30 seconds)
# Upload the new build as app.new; migrations are built into the binary, so run the new one
./app.new migrate --force      # once per deploy, from one server or step
mv app.new app                 # then restart the server process
./app queue:restart            # workers finish their jobs and restart on the new binary
./app schedule:interrupt       # only when the schedule has sub-minute tasks
```

For a readiness check that also covers the database, add your own route that runs a query and answers `503` on failure, and keep `/up` for liveness.

## Why

- **Each deploy reaches every process**, without cutting requests off or leaving the old code running
- **The load balancer's check matches what it is used for**: `/up` to restart dead processes, a readiness route to stop sending traffic

Reference: `<docs>/deployment.md` (Running the server, Stopping gracefully, Health checks, Running migrations, Queue workers and the scheduler) · `<docs>/upgrade.md` (Maintenance mode has been removed) · `<docs>/routing.md` (The health route) · `<docs>/lifecycle.md` (Creating the application) · `<docs>/configuration.md` (Determining the current environment) · Internal: `ops-shared-cache-store`, `ops-debug-and-error-messages`

---

## Rotate APP_KEY with APP_PREVIOUS_KEYS, Never by Replacing It

**Impact: MEDIUM (Prevents logging every user out, breaking sent links, and leaving encrypted columns unreadable when the key changes)**

## Why It Matters

- **Everything encrypted depends on the key**: "If you change your application's key, every encrypted cookie becomes unreadable, including the session cookie, so all your users are logged out. Anything else you encrypted with the old key can't be decrypted either". That includes `crypt.Encrypted` columns, and signed URLs and password reset links already sent
- **Keep the old key as a previous key**: "list your old keys in `APP_PREVIOUS_KEYS` ... Laravel always encrypts with the current key. To decrypt, it tries the current key first, then each previous key, so your users stay logged in, and the signed URLs and password reset links you've already sent keep working"
- **Columns stay on the old key until rewritten**: "The values in your database stay encrypted with the old key until something writes them again, so keep the old key in `APP_PREVIOUS_KEYS` until you've moved those rows to the new key"
- **The cipher is not rotatable this way**: "Changing the cipher later makes everything you've encrypted unreadable", even with previous keys
- **Tested on go.laravel.com v0.7.0**: a value encrypted with key A failed to decrypt with only key B ("the MAC is invalid") and decrypted with key B and `APP_PREVIOUS_KEYS` set to A

## Incorrect

```shell
# ❌ The old key is gone: every session, sent link and encrypted column stops working
laravel key:generate --force
```

## Correct

```shell
# ✅ 1. Copy the current APP_KEY into APP_PREVIOUS_KEYS, then generate the new key
#       (key:generate writes .env; where APP_KEY comes from the server's environment or a
#       secret store, set both values there and restart every process)
#       APP_PREVIOUS_KEYS=base64:<the old key>
laravel key:generate --force
# ✅ 2. Re-encrypt the encrypted columns; remove the old key once no row needs it, the links
#       signed with it have expired, and no queued email encrypted with it is still waiting
#       (one that no longer decrypts fails for good). Links from urls.SignedRoute never expire:
#       keep the old key as long as those links must work, or accept that they stop; prefer
#       urls.TemporarySignedRoute for links you email from now on
```

## Why

- **Users stay logged in and links keep working** through the rotation
- **A leaked key is different**: "Anyone who has it can read your encrypted values, forge your cookies, and create signed URLs that your application trusts", and a key in `APP_PREVIOUS_KEYS` is still trusted. Replace it without listing it as a previous key (users are logged out and sent links stop working), and give the old key only to a one-off re-encryption run of the encrypted columns

Reference: `<docs>/encryption.md` (Configuration, Rotating your encryption key, Re-encrypting columns with a new key)

---

## Build File Paths from the Base Path, Not the Working Directory

**Impact: MEDIUM (Prevents file reads that fail under go test or under a process manager started in another directory)**

## Why It Matters

- **Relative paths follow the working directory**: `os.ReadFile("storage/app/..")` resolves against wherever the process was started. `go test` runs each package in its own directory (`tests/feature`, for example), and a process manager may start the binary anywhere
- **Laravel resolves its own paths against the base path**: "To build a path to a file in one of them, use the `App` section's `StoragePath` and `PublicPath` methods, which join their arguments onto the directory". "While you develop, the base path is the directory that holds your `go.mod` file, whichever directory you run `laravel` or `go test` from. A deployed binary has no `go.mod` file beside it, so its base path is the directory you start it from"
- **`APP_BASE_PATH` does not move `.env`**: "If a process manager starts your binary from somewhere else, set `APP_BASE_PATH` to the directory that holds `public` and `storage`". But "Laravel still reads `.env` from the directory that holds `go.mod`, or from the directory you start a deployed binary in, rather than from the base path", so started elsewhere, the other settings must come from the process environment too
- **Tested on go.laravel.com v0.7.0**: under `go test`, reading a file with a path relative to the working directory failed with "no such file or directory", while the same file read through `config.From(ctx).App.StoragePath(..)` returned its contents

## Incorrect

```go
package reports

import (
	"context"
	"os"
	"path/filepath"
)

// ❌ Relative to the working directory: fails under go test and when started elsewhere
func Latest(ctx context.Context) ([]byte, error) {
	return os.ReadFile(filepath.Join("storage", "app", "reports", "latest.csv"))
}
```

## Correct

```go
package reports

import (
	"context"
	"os"

	"go.laravel.com/config"
)

// ✅ Relative to the application's base path, wherever the process runs
func Latest(ctx context.Context) ([]byte, error) {
	return os.ReadFile(config.From(ctx).App.StoragePath("app", "reports", "latest.csv"))
}
```

## Why

- **The same code works locally, in tests and in production**
- **For files your app stores, prefer the `storage` package** (`storage.Get`, `storage.Put`), which uses the disk's configured root and also works with S3 (`ops-private-files`)

Reference: `<docs>/configuration.md` (The base path) · `<docs>/deployment.md` (What goes on the server) · Internal: `ops-private-files`

---

## Build Assets Before the Binary, and Never Ship public/hot

**Impact: MEDIUM (Prevents production pages that load scripts from a Vite dev server or an empty CDN, unstyled pages, and stale assets after a rebuild)**

## Why It Matters

- **A leftover `public/hot` switches every page to the dev server**: the `vite` package's own description says "While the development server runs, it writes its URL to public/hot, and [Vite.Tags] loads entry points directly from that server". Nothing checks the environment: a `hot` file copied to a server (by `rsync`, or a `COPY public/` in a container build) makes production pages load scripts from `http://localhost:5173`, which fails for every visitor. New apps list `/public/hot` in `.gitignore`, which protects git deploys only
- **Build in order**: "Build your frontend assets first, then the binary". "Until you run `npm run build` or start the development server, `vite` writes an HTML comment in place of the tags and logs a warning", so a forgotten build is an unstyled site, not an error
- **Restart after rebuilding**: "Outside debug mode, Laravel reads the manifest only once, so restart your application after you rebuild"
- **`ASSET_URL` moves every script to the CDN**: "If your environment sets `ASSET_URL`, your pages now load their built Vite assets from that URL" (since 0.7.0; earlier versions ignored it at runtime). "To serve your Vite build from a CDN, set `ASSET_URL` both where you run `npm run build` and where your application runs", then "upload `public/build` to the CDN as `/build`, and keep the manifest on your server too". A server that inherited `ASSET_URL` from an old `.env`, with nothing uploaded, serves pages whose scripts all fail to load
- **Server-side rendering has its own build**: "If you use Inertia's server-side rendering, build with `npm run build:ssr` instead, and set `INERTIA_SSR=true` in your production environment"
- **Tested on go.laravel.com v0.7.0**: with a `public/hot` file containing `http://localhost:5173`, an Inertia page loaded `http://localhost:5173/@vite/client`; without it, the page did not reference the dev server; with `ASSET_URL=https://cdn.example.com`, the page loaded its entry script from `https://cdn.example.com/build/assets/`

## Incorrect

```shell
# ❌ Copies public/ as it is on the build machine, hot file included; assets never built
go build -o app .
rsync -a public/ server:/srv/app/public/
```

## Correct

```shell
# ✅ Assets first, then the binary; never ship public/hot; restart so the new manifest is read
npm ci
npm run build                     # npm run build:ssr with INERTIA_SSR=true for SSR
go build -o app .
rsync -a --delete --delete-excluded --exclude hot public/ server:/srv/app/public/   # removes a hot file already there
# with SSR (built with npm run build:ssr), also ship the server bundle:
# rsync -a --delete bootstrap/ssr/ server:/srv/app/bootstrap/ssr/
# with ASSET_URL set (in the build and on the server), upload public/build to the CDN as /build first
# then restart the server process (and the node bootstrap/ssr/app.js process, if used)
```

## Why

- **Production pages load the built, versioned assets**, never a developer's machine
- **Add a deploy check**: fail the deploy if `public/hot` exists in the artifact, and if `public/build/manifest.json` (or `public/build/.vite/manifest.json`) does not

Reference: `<docs>/deployment.md` (Building for production, What goes on the server) · `<docs>/vite.md` (Running Vite, Loading your scripts and styles, Serving assets from a CDN) · `<docs>/inertia.md` (Server-side rendering)

---

## Log with the Context and Structured Fields, and No Secrets

**Impact: MEDIUM (Prevents log lines without request, job or command IDs, messages that cannot be searched, and secrets exported to log and tracing services)**

## Why It Matters

- **The context carries the IDs**: "Pass the request `r` as the context in a handler, and the `ctx` your code receives everywhere else. Each message then automatically includes the context of the active request, command, or job". "A message logged without a context (with `slog.Info`, for example) doesn't carry it, so always use the functions whose names end in `Context`"
- **Requests interleave**: "Because your application handles many requests concurrently, log lines from different requests are interleaved". Without `request_id`, the lines of one failing request cannot be put back together
- **Fields, not formatted text**: "When a log message refers to a specific record such as an order or a user, pass its details as structured fields rather than formatting them into the message's text. A message whose text never changes is one you can search for and count"
- **Your lines leave the server as written**: with tracing on, "Lines you log yourself are exported as you write them, as are URL paths, route parameters, and cache keys, so keep secrets out of them". Laravel redacts its own lines, not yours
- **Tested on go.laravel.com v0.7.0**: in a command, a line logged with `slog.Info` had no `command=` field, and a line logged with `slog.InfoContext(ctx, ..)` had `command=<name>`

## Incorrect

```go
package orders

import (
	"fmt"
	"log/slog"

	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

// ❌ No request_id, the ID is baked into the text, and the card token is logged
func Store(r *web.Request) *web.Response {
	user := models.CurrentUser(r) // the route is behind auth.Authenticate, so user is not nil
	order := models.Order{UserID: user.ID, Email: user.Email, Total: 100}
	if err := model.Create(r, &order); err != nil {
		return web.Fail(err)
	}
	slog.Info(fmt.Sprintf("Order %d placed with card token %s", order.ID, r.Header.Get("X-Card-Token")))

	return web.NoContent()
}
```

## Correct

```go
package orders

import (
	"log/slog"

	"go.laravel.com/model"
	"go.laravel.com/web"

	"app/models"
)

// ✅ The request's context, a fixed message, structured fields, nothing secret
func Store(r *web.Request) *web.Response {
	user := models.CurrentUser(r) // the route is behind auth.Authenticate, so user is not nil
	order := models.Order{UserID: user.ID, Email: user.Email, Total: 100}
	if err := model.Create(r, &order); err != nil {
		return web.Fail(err)
	}
	slog.InfoContext(r, "Order placed.", "order", order.ID, "total", order.Total)

	return web.NoContent()
}
```

The order is created outside a transaction, so a dropped connection can create it twice; see `data-side-effects-after-commit` for the unique key that prevents it.

## Why

- **Every line can be traced to its request, job or command**, and counted by its message
- **Use `LOG_FORMAT=json` for log services** so fields stay fields

Reference: `<docs>/logging.md` (Writing log messages, Structured fields, Request context, Commands, jobs, and scheduled tasks, Formats) · `<docs>/tracing.md` (What spans export)
