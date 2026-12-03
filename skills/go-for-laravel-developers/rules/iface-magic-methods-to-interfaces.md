---
title: Replace Magic Methods With Standard Interfaces and Struct Tags
impact: HIGH
impactDescription: Avoids JSON responses that come out as {} and values that print as raw structs, with no error
tags: go, php, laravel, magic-methods, tostring, jsonserializable, stringer, json, struct-tags
---

## Replace Magic Methods With Standard Interfaces and Struct Tags

**Impact: HIGH (Avoids JSON responses that come out as {} and values that print as raw structs, with no error)**

## In PHP

```php
<?php

class Money implements JsonSerializable
{
    public function __construct(private int $cents, private string $currency) {}

    public function __toString(): string
    {
        $sign = $this->cents < 0 ? '-' : '';
        $abs = abs($this->cents);
        return sprintf('%s %s%d.%02d', $this->currency, $sign, intdiv($abs, 100), $abs % 100);
    }

    public function jsonSerialize(): array
    {
        return ['cents' => $this->cents, 'currency' => $this->currency];
    }
}

$price = new Money(1999, 'MYR');
assert("$price" === 'MYR 19.99');
assert((string) new Money(-50, 'MYR') === 'MYR -0.50');
assert(json_encode($price) === '{"cents":1999,"currency":"MYR"}');

// Without jsonSerialize(), private properties are left out
class Plain
{
    public function __construct(private int $cents) {}
}
assert(json_encode(new Plain(1999)) === '{}');

// __get answers for any property name at run time
class Attributes
{
    public function __get(string $name): string
    {
        return "attribute $name";
    }
}
assert((new Attributes())->title === 'attribute title');
```

## What Changes

- **Magic methods become ordinary methods that standard interfaces name**: packages check for them at run time, and a typo or the wrong receiver means the method is silently not used
- **`__toString` becomes `String() string` (`fmt.Stringer`)**: "The String method is used to print values passed as an operand to any format that accepts a string or to an unformatted printer such as [Print]." Declare it on the value receiver (`func (m Money) String()`). With a pointer receiver, only `*Money` has the method, so `fmt.Sprint(price)` prints the raw struct `{1999 MYR}`
- **`json_encode` sees only exported fields**: "Each exported struct field becomes a member of the object, using the field name as the object key, unless the field is omitted for one of the reasons given below." A struct with lowercase fields encodes as `{}` with a `nil` error, like PHP skipping private properties
- **Struct tags replace `jsonSerialize()` for naming**: `json:"cents"` sets the key, and the `encoding/json` docs say a field tagged `json:"-"` is always omitted. That is `$hidden` on a model. `go vet` reports a json tag on an unexported field (`struct field currency has json tag but is not exported`), but says nothing about an unexported field without a tag
- **`jsonSerialize()` with a custom shape becomes `MarshalJSON`**: "Marshaler is the interface implemented by types that can marshal themselves into valid JSON." Implement it when the JSON is not just the fields, such as money as a `"19.99"` string
- **Mind negative amounts when formatting cents**: integer `/` and `%` truncate toward zero, so `-150 % 100` is `-50` and a plain `%d.%02d` prints `-1.-50`. Take the sign off first, as `formatCents` below does
- **`__get`, `__set` and `__call` have no equivalent**: a selector must name a field or method that exists when the code compiles. For attributes known only at run time, use a `map[string]string` (or `map[string]any`) and a method that returns a value and a found flag
- **Other magic**: `__construct` becomes a `NewX` function, `__invoke` becomes a function value, `__destruct` becomes `defer x.Close()`, `__clone` is the default (assigning a struct copies it, `val-structs-copy-and-pointers`)

| PHP | Go |
|---|---|
| `__toString()` | `func (m Money) String() string` |
| `JsonSerializable::jsonSerialize()` | Struct tags, or `MarshalJSON() ([]byte, error)` |
| `protected $hidden = ['password']` | `json:"-"` |
| Private properties left out of `json_encode` | Unexported fields left out of `json.Marshal` |
| `__get($name)` / `__call($name, $args)` | A map, or explicit methods |

- **Tested with Go 1.27**: with the incorrect `Money`, `fmt.Sprint(price)` gave `{1999 MYR}` while `fmt.Sprint(&price)` gave `MYR 19.99`, and `ToJSON` returned `{}` with a `nil` error; `go vet` passed on the incorrect package; with the correct `Money`, `fmt.Sprint` gave `MYR 19.99` for the value and the pointer, `json.Marshal` gave `{"cents":1999,"currency":"MYR"}` without the `json:"-"` field, and `Price` encoded as `{"total":"19.99"}`; a plain `%d.%02d` of `-150` gave `-1.-50`, while `Money` with `-150` and `-50` cents printed `MYR -1.50` and `MYR -0.50`, and `Price` values of `-150`, `-50` and `5` encoded as `["-1.50","-0.50","0.05"]`; `Attributes.Get` returned `Invoice, true` and `false` for a missing name; `go vet` on a struct with one tagged and one untagged unexported field reported only the tagged one

## Incorrect

```go
package incorrect

import (
	"encoding/json"
	"fmt"
)

// ❌ Lowercase fields are unexported: encoding/json skips them without an error
type Money struct {
	cents    int
	currency string
}

// ❌ A pointer receiver: a Money value is not a fmt.Stringer, so fmt prints the raw struct
func (m *Money) String() string {
	return m.currency + " " + formatCents(m.cents)
}

func ToJSON(m Money) (string, error) {
	b, err := json.Marshal(m)
	return string(b), err
}

// formatCents writes -150 as -1.50: / and % truncate toward zero, so take the sign off first
func formatCents(cents int) string {
	sign := ""
	if cents < 0 {
		sign, cents = "-", -cents
	}
	return fmt.Sprintf("%s%d.%02d", sign, cents/100, cents%100)
}
```

## Correct

```go
package correct

import (
	"encoding/json"
	"fmt"
)

// ✅ Exported fields with json tags; "-" hides a field, like $hidden on a model
type Money struct {
	Cents    int    `json:"cents"`
	Currency string `json:"currency"`
	Note     string `json:"-"`
}

// ✅ __toString becomes String() with a value receiver, so Money and *Money are both fmt.Stringer
func (m Money) String() string {
	return m.Currency + " " + formatCents(m.Cents)
}

// ✅ jsonSerialize() becomes MarshalJSON when the JSON shape differs from the fields
type Price struct {
	cents int
}

func (p Price) MarshalJSON() ([]byte, error) {
	return json.Marshal(formatCents(p.cents))
}

// ✅ __get has no equivalent: dynamic attributes are an explicit map
type Attributes map[string]string

func (a Attributes) Get(name string) (string, bool) {
	v, ok := a[name]
	return v, ok
}

// formatCents writes -150 as -1.50: / and % truncate toward zero, so take the sign off first
func formatCents(cents int) string {
	sign := ""
	if cents < 0 {
		sign, cents = "-", -cents
	}
	return fmt.Sprintf("%s%d.%02d", sign, cents/100, cents%100)
}
```

Reference: The Go Specification (Selectors, Struct types, Method sets) · package `fmt` · package `encoding/json` · Internal: `iface-implicit-small-interfaces`, `types-php-arrays-to-slices-maps-structs`, `val-structs-copy-and-pointers`
