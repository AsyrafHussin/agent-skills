---
title: Port Observers That Guard a Write to Hooks, Not Model Event Listeners
impact: CRITICAL
impactDescription: Prevents checks that no longer roll the write back, because model event listeners in a transaction run after the commit
tags: laravel-go, laravel-php, porting, observers, model-events, hooks, transactions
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
- **Tested on go.laravel.com v0.1.0**: the Incorrect `PlaceOrder` for `bad@blocked.test` returned `nil`, the order stayed in the table, and the test's `AssertReported(ErrBlockedDomain)` passed. The Correct `PlaceOrder` returned an error matching `errors.Is(err, ErrBlockedDomain)` for both `evil@blocked.test` and `evil@BLOCKED.TEST`, and neither order was stored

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
