---
title: Map Namespaces to Packages, Capital Letters and internal/
impact: MEDIUM
impactDescription: Avoids JSON that comes out empty, fields other packages cannot reach, and package layouts that end in import cycles
tags: go, php, laravel, packages, namespaces, psr-4, exported, internal, imports
---

## Map Namespaces to Packages, Capital Letters and internal/

**Impact: MEDIUM (Avoids JSON that comes out empty, fields other packages cannot reach, and package layouts that end in import cycles)**

## In PHP

```php
<?php
namespace App\Billing {
    // PSR-4: App\Billing\Invoice lives in app/Billing/Invoice.php; "private" is a keyword on each member
    final class Invoice implements \JsonSerializable
    {
        public function __construct(private string $number, private int $total)
        {
        }

        public function jsonSerialize(): array
        {
            return ['number' => $this->number, 'total' => $this->total];
        }
    }
}

namespace App\Http {
    use App\Billing\Invoice;

    // Any namespace can use any public class: a namespace does not limit who calls it
    $json = json_encode(new Invoice('INV-1', 1250), JSON_THROW_ON_ERROR);
    assert($json === '{"number":"INV-1","total":1250}');
}
```

In PHP, a namespace is a name prefix mapped to a folder by Composer's autoloader, and visibility is a keyword (`public`, `protected`, `private`) on each class member.

## What Changes

- **A package is a directory**: all `.go` files in one directory share one `package` clause (the one exception: `_test.go` files may use `package billing_test` for black-box tests, see `tool-tests`), and the import path is the module path plus the directory (`example.com/shop/billing`). There is no autoloader and no class-per-file rule: one package can hold many types and functions
- **Visibility is the first letter**: "An identifier is exported if both: the first character of the identifier's name is a Unicode uppercase letter (Unicode character category Lu); and the identifier is declared in the package block or it is a field name or method name." "All other identifiers are not exported." There is no `public`/`private` keyword, and no `protected`
- **Unexported means this package only**: a lowercase field is invisible to every other package, including `encoding/json`, which encodes only exported fields ("Each exported struct field becomes a member of the object"). A PHP-style struct with lowercase, PHP-private-style fields marshals to `{}`. Export the fields and use `json:"name"` tags for lowercase keys
- **`internal/` is enforced by the go tool**: "Code in or below a directory named 'internal' is importable only by code that shares the same import path above the internal directory." Use it for code other modules must not import; PHP's `@internal` docblock is only a hint
- **Import cycles do not compile**: "It is illegal for a package to import itself, directly or indirectly". Laravel models can reference each other freely; Go packages cannot. Keep related types (`User`, `Order`) in one package, or move the shared part to a third package
- **Package name vs import path**: you import a path and use the package name: "If the PackageName is omitted, it defaults to the identifier specified in the package clause of the imported package." By convention they match the last path element (`example.com/money/v2` is package `money`). Name packages for what they provide (`billing`, `invoice`), not `helpers` or `models`, and avoid repeating the name (`billing.Service`, not `billing.BillingService`)

| PHP | Go |
|---|---|
| `namespace App\Billing;` and PSR-4 | A directory `billing/` with `package billing` |
| `use App\Billing\Invoice;` | `import "example.com/shop/billing"`, then `billing.Invoice` |
| `public` | Capital first letter: `Invoice`, `Total` |
| `private` / `protected` | Lowercase first letter: visible in the whole package |
| `@internal` (not enforced) | An `internal/` directory (enforced) |
| Classes that use each other | Packages that import each other: an error |

- **Tested with Go 1.27**: the struct with lowercase fields marshaled to `{}`; the exported one to `{"number":"INV-1","total":1250}`; reading `inv.total` from another package failed to build with `inv.total undefined (cannot refer to unexported field total)`; a package under `app/billing` built while importing `app/billing/internal/tax`, and `app/http` failed with `use of internal package lab/mod_namespaces_to_packages/testdata/app/billing/internal/tax not allowed`; two packages importing each other failed with `import cycle not allowed`

## Incorrect

```go
package incorrect

import "encoding/json"

// ❌ PHP habit: "private" properties, so the fields start with a lowercase letter.
// Lowercase means unexported: no other package can read them, not even encoding/json
type Invoice struct {
	number string
	total  int
}

func NewInvoice(number string, total int) Invoice {
	return Invoice{number: number, total: total}
}

func (i Invoice) JSON() (string, error) {
	b, err := json.Marshal(i)
	return string(b), err
}
```

## Correct

```go
package correct

import "encoding/json"

// ✅ Exported (capitalized) fields, with json tags for the lowercase keys
type Invoice struct {
	Number string `json:"number"`
	Total  int    `json:"total"`
}

func (i Invoice) JSON() (string, error) {
	b, err := json.Marshal(i)
	return string(b), err
}
```

Reference: The Go Specification (Exported identifiers, Packages, Package clause, Import declarations) · package `encoding/json` · package `cmd/go` (Internal packages) · Internal: `mod-composer-to-go-modules`, `iface-implicit-small-interfaces`, `laravel-php-to-go`
