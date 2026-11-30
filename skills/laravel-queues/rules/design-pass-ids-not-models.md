---
title: Models in Job Constructors — Know What SerializesModels Stores
impact: HIGH
impactDescription: "Loaded relations come back unconstrained on the worker; deleted rows fail the job; unsaved changes are lost"
tags: design, serialization, models, without-relations
---

## Models in Job Constructors — Know What SerializesModels Stores

**Impact: HIGH (Loaded relations come back unconstrained on the worker; deleted rows fail the job; unsaved changes are lost)**

Passing an Eloquent model to a queued job is the documented default — the `make:job` stub uses `Illuminate\Foundation\Queue\Queueable`, which already includes `SerializesModels`. The trait does **not** put the model's attributes on the queue. At dispatch it stores a model identifier: the **class, the primary key, the names of the loaded relations, and the connection**. On the worker it re-queries the row (on the write connection) and calls `loadMissing()` with those relation names.

What that means in practice:

- The worker sees the row **as it is in the database when the job runs** — not a stale copy. Unsaved changes made on the model before dispatch are gone.
- Every relation that was loaded at dispatch is **reloaded in full** on the worker. Constraints used when eager-loading (`load(['items' => fn ($q) => $q->where(...)])`) are **not** re-applied.
- If the row is deleted before the job runs, restoration throws `ModelNotFoundException` and the job fails (unless the job uses `#[DeleteWhenMissingModels]`).
- For a collection of models, the identifier holds the class and the list of keys; relations are **not** restored for models inside a collection.

## Incorrect

```php
// ❌ Relations loaded for the controller leak into the job

class SendOrderConfirmation implements ShouldQueue
{
    use Queueable;

    public function __construct(public Order $order) {}

    public function handle(): void
    {
        Mail::to($this->order->customer)->send(new OrderConfirmation($this->order));
    }
}

// Dispatch from a controller that had loaded a lot for its own page:
$order->load(['items', 'shipments', 'customer.addresses', 'auditLogs']);
SendOrderConfirmation::dispatch($order);
// → The worker re-queries the order AND reloads items, shipments,
//   customer.addresses and auditLogs in full — work the job never uses.
```

```php
// ❌ Relying on a constrained eager load surviving the queue

$invoice->load(['lines' => fn ($q) => $q->where('voided', false)]);
SendInvoice::dispatch($invoice);
// → On the worker `lines` is reloaded WITHOUT the where — voided lines appear.
```

```php
// ❌ Expecting unsaved changes to reach the worker

$order->status = 'confirmed';          // not saved
SendOrderConfirmation::dispatch($order);
// → The worker re-queries the row; status is whatever is in the database.
```

## Correct

```php
// ✅ Pass the model, but drop the relations; load what handle() needs

use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Foundation\Queue\Queueable;
use Illuminate\Queue\Attributes\WithoutRelations;

class SendOrderConfirmation implements ShouldQueue
{
    use Queueable;

    public function __construct(
        #[WithoutRelations]
        public Order $order,
    ) {}

    public function handle(): void
    {
        $this->order->loadMissing(['customer', 'items']);   // exactly what this job needs

        Mail::to($this->order->customer)->send(new OrderConfirmation($this->order));
    }
}

// Save first, then dispatch:
$order->update(['status' => 'confirmed']);
SendOrderConfirmation::dispatch($order);
```

```php
// ✅ #[WithoutRelations] on the class covers every model property

#[WithoutRelations]
class RebuildReport implements ShouldQueue
{
    use Queueable;

    public function __construct(
        public Report $report,
        public Customer $customer,
    ) {}
}
```

```php
// ✅ Option: pass the ID when you want the job to own the lookup
//    (e.g. the row may be deleted and that is not an error)

class ExpireQuote implements ShouldQueue
{
    use Queueable;

    public function __construct(public int $quoteId) {}

    public function handle(): void
    {
        $quote = Quote::find($this->quoteId);

        if ($quote === null) {
            return;   // already removed — nothing to do
        }

        $quote->expire();
    }
}
```

**Why it works:**
- `#[WithoutRelations]` (or `$model->withoutRelations()` in the constructor) keeps the worker from reloading relations it does not use
- `handle()` loads exactly the relations — and constraints — it needs
- Saving before dispatching means the database row, which the worker reads, already holds the change
- Passing an ID is a valid choice when the job should decide what a missing row means; it is not required for payload size, because a model is already stored as a key

## Choosing between the options

| Situation | Use |
|---|---|
| Job needs the model and nothing loaded with it | Model + `#[WithoutRelations]` |
| Job needs specific relations, possibly constrained | Model + `#[WithoutRelations]`, then `loadMissing()` / `load()` in `handle()` |
| Row may legitimately be gone when the job runs | `#[DeleteWhenMissingModels]` on the class, or pass the ID and `find()` |
| Many models | Pass a collection (keys only, no relations restored) or an array of IDs and `chunkById()` in `handle()` |

## Detection

```bash
# Job constructors that accept models (check each dispatch site for loaded relations)
grep -rEn 'public (readonly )?[A-Z][A-Za-z]+ \$[a-z]+' --include='*.php' app/Jobs/

# Job files that never use WithoutRelations
grep -rL 'WithoutRelations' --include='*.php' app/Jobs/
```

Reference: [Laravel 13 — Queues: Class Structure](https://laravel.com/docs/13.x/queues#class-structure) · [Laravel 13 — Queues: Queued Relationships](https://laravel.com/docs/13.x/queues#handling-relationships) · [Laravel 13 — Queues: Ignoring Missing Models](https://laravel.com/docs/13.x/queues#ignoring-missing-models)
