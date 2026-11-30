---
title: Eloquent Model Attributes
impact: MEDIUM
impactDescription: Model configuration declared next to the class instead of spread across protected properties and magic method names
tags: eloquent, models, php-attributes, fillable, table, scopes, laravel-13
---

## Eloquent Model Attributes

**Impact: MEDIUM (Model configuration declared next to the class instead of spread across protected properties and magic method names)**

Laravel 13 lets you configure a model with PHP attributes from `Illuminate\Database\Eloquent\Attributes`: `#[Table]` for the table, key, key type, incrementing and timestamps; `#[Fillable]`, `#[Guarded]` and `#[Unguarded]` for mass assignment; `#[Hidden]` / `#[Visible]` for serialization. Query scopes use `#[Scope]` on a normal method (Laravel 12.4+) and `#[ScopedBy]` registers global scopes (Laravel 10+). The Laravel 13 docs use these attributes in their examples; the older protected properties still work.

## Bad Example

```php
// Configuration scattered across properties, magic method names and boot code
namespace App\Models;

use App\Models\Scopes\TenantScope;
use Illuminate\Database\Eloquent\Builder;
use Illuminate\Database\Eloquent\Model;

class Invoice extends Model
{
    protected $table = 'billing_invoices';

    protected $primaryKey = 'uuid';

    protected $keyType = 'string';

    public $incrementing = false;

    protected $fillable = ['number', 'customer_id', 'total', 'due_at'];

    protected $hidden = ['internal_notes'];

    protected static function booted(): void
    {
        static::addGlobalScope(new TenantScope);
    }

    // Called as Invoice::overdue() — the "scope" prefix is magic
    public function scopeOverdue(Builder $query): void
    {
        $query->where('due_at', '<', now())->whereNull('paid_at');
    }
}
```

## Good Example

```php
// Same model, declared with attributes
namespace App\Models;

use App\Models\Scopes\TenantScope;
use Illuminate\Database\Eloquent\Attributes\Fillable;
use Illuminate\Database\Eloquent\Attributes\Hidden;
use Illuminate\Database\Eloquent\Attributes\Scope;
use Illuminate\Database\Eloquent\Attributes\ScopedBy;
use Illuminate\Database\Eloquent\Attributes\Table;
use Illuminate\Database\Eloquent\Builder;
use Illuminate\Database\Eloquent\Model;

#[Table('billing_invoices', key: 'uuid', keyType: 'string', incrementing: false)]
#[Fillable(['number', 'customer_id', 'total', 'due_at'])]
#[Hidden(['internal_notes'])]
#[ScopedBy([TenantScope::class])]
class Invoice extends Model
{
    // Called as Invoice::overdue() — the method name is the scope name
    #[Scope]
    protected function overdue(Builder $query): void
    {
        $query->where('due_at', '<', now())->whereNull('paid_at');
    }
}

$overdue = Invoice::overdue()->orderBy('due_at')->get();
```

```php
// Other #[Table] options
use Illuminate\Database\Eloquent\Attributes\Table;

#[Table(timestamps: false)]          // no created_at / updated_at
class ReportLine extends Model {}

#[Table(dateFormat: 'U')]            // store dates as Unix timestamps
class AuditEntry extends Model {}
```

```php
// Mass assignment: pick exactly one approach per model
use Illuminate\Database\Eloquent\Attributes\Fillable;
use Illuminate\Database\Eloquent\Attributes\Guarded;

#[Fillable(['name', 'options->enabled'])]   // nested JSON keys are mass-assignable only via Fillable
class Product extends Model {}

#[Guarded(['id', 'is_admin'])]
class Customer extends Model {}
```

## Why

- **Colocated**: the table, keys, mass-assignment and serialization rules are visible at the top of the class
- **No magic names**: `#[Scope]` marks a scope explicitly instead of relying on the `scope` prefix
- **No boot code for global scopes**: `#[ScopedBy]` replaces `addGlobalScope()` in `booted()`
- **Same behaviour**: attributes configure the same features as the protected properties — mass-assignment protection still applies by default
- **Don't mix**: use either the attribute or the property for a setting on a model, not both, so readers have one place to look

Reference: [Laravel 13 — Eloquent: Table Names](https://laravel.com/docs/13.x/eloquent#table-names) · [Laravel 13 — Eloquent: Mass Assignment](https://laravel.com/docs/13.x/eloquent#mass-assignment) · [Laravel 13 — Eloquent: Local Scopes](https://laravel.com/docs/13.x/eloquent#local-scopes) · [Laravel 13 — Eloquent: Global Scopes](https://laravel.com/docs/13.x/eloquent#global-scopes)
