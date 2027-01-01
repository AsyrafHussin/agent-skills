---
title: Port Jobs to Structs Whose Exported Fields Carry Everything the Worker Needs
impact: HIGH
impactDescription: Prevents jobs that run with a zero ID and succeed, jobs dropped silently when their model is gone, and retries that never happen
tags: laravel-go, laravel-php, porting, queues, jobs, serializesmodels, retries, shouldqueue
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
