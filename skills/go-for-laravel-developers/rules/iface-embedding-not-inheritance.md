---
title: Use Embedding to Share Code, Not to Override Methods
impact: HIGH
impactDescription: Avoids template methods that silently call the base version instead of the override
tags: go, php, laravel, embedding, inheritance, extends, composition
---

## Use Embedding to Share Code, Not to Override Methods

**Impact: HIGH (Avoids template methods that silently call the base version instead of the override)**

## In PHP

```php
<?php

abstract class Notification
{
    public function subject(): string
    {
        return 'Notification';
    }

    public function render(): string
    {
        return "[{$this->subject()}]"; // $this is the child object
    }
}

class InvoicePaid extends Notification
{
    public function subject(): string
    {
        return 'Invoice paid';
    }
}

function send(Notification $notification): string
{
    return $notification->render();
}

// The parent's render() calls the child's subject()
assert((new InvoicePaid())->render() === '[Invoice paid]');
// A child object is accepted where the parent type is declared
assert(send(new InvoicePaid()) === '[Invoice paid]');
```

Laravel uses this pattern everywhere: a base `Notification`, `Mailable` or `Model` calls methods that each child overrides.

## What Changes

- **Go has no classes and no `extends`**: a struct can embed another type, and the embedded type's fields and methods are promoted. "A field or method f of an embedded field in a struct x is called promoted if x.f is a legal selector that denotes that field or method f."
- **A promoted method still runs on the embedded value**: `InvoicePaid{}.Render()` is `InvoicePaid{}.Notification.Render()`. Inside `Render`, the receiver is the `Notification`, so `n.Subject()` calls `Notification.Subject`. There is no `$this` that points back to the outer struct, so an "override" in the outer type is never called from the embedded type's methods
- **The outer method only shadows**: `InvoicePaid{}.Subject()` returns `Invoice paid`, because "x.f denotes the field or method at the shallowest depth in T where there is such an f." Only calls written on the outer type see it
- **The outer type is not the embedded type**: passing `InvoicePaid{}` where a `Notification` struct is expected fails with `cannot use InvoicePaid{} (value of struct type InvoicePaid) as Notification value in argument to send`. Code that takes "any notification" takes an interface
- **What replaces the template method**: make the part that varies an interface (`Subject() string`), and write the shared steps as a function that takes the interface. Each type implements only its own part
- **Embedding is still useful** for sharing fields and helper methods that do not call back into the outer type, like a trait: `Recipient` below

| PHP | Go |
|---|---|
| `abstract class Notification` with `render()` calling `$this->subject()` | `type Notification interface { Subject() string }` plus `func Render(n Notification)` |
| `class InvoicePaid extends Notification` | `type InvoicePaid struct{ Recipient; ... }` with its own `Subject()` |
| `use HasRecipient;` (trait) | An embedded `Recipient` struct |
| `parent::subject()` | `paid.Recipient.To()`: name the embedded field |

- **Tested with Go 1.27**: with the incorrect types, `InvoicePaid{}.Subject()` returned `Invoice paid` but `InvoicePaid{}.Render()` returned `[Notification]`; `go build` on a file that passes `InvoicePaid{}` to `send(n Notification)` failed with the message above; with the correct types, `Render` returned `[Invoice paid]` and `[Welcome]`, and the promoted `To()` and `Email` both gave `aisyah@example.com`

## Incorrect

```go
package incorrect

type Notification struct{}

func (Notification) Subject() string { return "Notification" }

func (n Notification) Render() string { return "[" + n.Subject() + "]" }

// ❌ Embedding is not extends: Render is promoted, but its receiver is the embedded
// Notification, so it calls Notification.Subject, never InvoicePaid.Subject
type InvoicePaid struct {
	Notification
}

func (InvoicePaid) Subject() string { return "Invoice paid" }
```

## Correct

```go
package correct

// ✅ The part that varies is an interface
type Notification interface {
	Subject() string
}

// ✅ The shared behaviour is a function that takes the interface
func Render(n Notification) string {
	return "[" + n.Subject() + "]"
}

// ✅ Embedding still shares fields and methods that do not call back into the outer type
type Recipient struct {
	Email string
}

func (r Recipient) To() string { return r.Email }

type InvoicePaid struct {
	Recipient
	Cents int
}

func (InvoicePaid) Subject() string { return "Invoice paid" }

type Welcome struct {
	Recipient
}

func (Welcome) Subject() string { return "Welcome" }
```

Reference: The Go Specification (Struct types, Selectors, Method sets) · Internal: `iface-implicit-small-interfaces`, `val-structs-copy-and-pointers`
