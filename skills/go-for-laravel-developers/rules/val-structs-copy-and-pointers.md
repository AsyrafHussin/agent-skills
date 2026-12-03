---
title: Structs Copy on Assignment; Use Pointers to Share
impact: CRITICAL
impactDescription: Avoids methods and loops that change a copy while the caller's value stays the same
tags: go, php, laravel, structs, pointers, receivers, methods, copy
---

## Structs Copy on Assignment; Use Pointers to Share

**Impact: CRITICAL (Avoids methods and loops that change a copy while the caller's value stays the same)**

## In PHP

```php
<?php
class Cart
{
    public array $items = [];

    public function add(string $item): void
    {
        $this->items[] = $item; // $this is the caller's object
    }
}

$cart = new Cart();
$cart->add('book');
assert($cart->items === ['book']);

$other = $cart;          // objects: both variables point to one object
$other->add('pen');
assert(count($cart->items) === 2);

$a = ['name' => 'ana'];  // arrays: assignment copies
$b = $a;
$b['name'] = 'ben';
assert($a['name'] === 'ana');
```

PHP objects are handles: assigning or passing one shares the object, and `$this` is always the caller's object. PHP arrays are the opposite: they are copied.

## What Changes

- **A Go struct behaves like a PHP array, not a PHP object**: "Values of predeclared types (see below for the interfaces any and error), arrays, and structs are self-contained: Each such value contains a complete copy of all its data". `b := a` copies every field; changing `b` leaves `a` alone
- **Arguments and receivers are copies too**: when a function is called, "new storage is allocated for the function's variables, which includes its parameters and results". A method with a value receiver (`func (c Cart) Add`) changes its own copy, and the change is lost when it returns
- **A pointer receiver changes the caller's value**: `func (c *Cart) Add`. You can still call it as `cart.Add(...)` on a variable, because "t.Mp is equivalent to (&t).Mp". Use pointer receivers for methods that change the struct, and keep all of a type's methods on the same kind of receiver
- **`for _, u := range users` copies each element**: the loop variable is a copy of `users[i]`. Change `users[i].Active` through the index, or hold a slice of pointers (`[]*User`)
- **Copies share what they point to**: a struct copy still points to the same slice backing array, map and pointed-to values (`val-slices-share-backing-arrays`)
- **Tested with Go 1.27**: with the Incorrect value receiver, `c.Add("book")` leaves `c.Items` empty, and `ActivateAll` leaves both users inactive; `b := a` then `b.Name = "ben"` leaves `a.Name` as `"ana"`, while a change through `p := &a` changes `a`; the Correct versions keep both items and activate both users. A test runs `go vet` on the Incorrect package, and it prints nothing and succeeds

## Incorrect

```go
package incorrect

type Cart struct {
	Items []string
}

// ❌ PHP habit: $this is the object, so changing it sticks
func (c Cart) Add(item string) {
	c.Items = append(c.Items, item) // changes a copy of the cart
}

type User struct {
	Name   string
	Active bool
}

// ❌ PHP habit: foreach over objects changes the objects
func ActivateAll(users []User) {
	for _, u := range users {
		u.Active = true // u is a copy of the element
	}
}
```

## Correct

```go
package correct

type Cart struct {
	Items []string
}

// ✅ A pointer receiver changes the caller's cart
func (c *Cart) Add(item string) {
	c.Items = append(c.Items, item)
}

type User struct {
	Name   string
	Active bool
}

// ✅ Change the element through its index
func ActivateAll(users []User) {
	for i := range users {
		users[i].Active = true
	}
}
```

Reference: The Go Specification (Representation of values, Calls, Method sets, For statements with range clause) · Internal: `val-slices-share-backing-arrays`, `iface-embedding-not-inheritance`
